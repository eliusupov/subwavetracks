"""Multi-engine generation run with QUALITY CONTROL -> one timestamped session folder.

For each profile/engine it generates, masters, then SCORES the result and regenerates
failures until one passes the quality gate (or a budget runs out), keeping only the
best-scoring mastered take per profile. Then it always names the survivors. Engines live
in separate venvs (conflicting deps), so each is driven as a subprocess with its own
interpreter; scoring runs in-process here (`.venv`, same as the orchestrator) — the engine
subprocess has already exited, so there's no 16 GB VRAM contention.

    output/<YYYYMMDD_HHmmss>/<engine>/<Name> [<profile>_<seed>].wav
                            /<engine>/track_names.md
                            /qc_report.md          # every take's scores + which won

Quality gate (see quality.py): Meta Audiobox Aesthetics PQ/CE (no-reference perceptual
quality) + waveform sanity. "off"-sounding AI music is a generation problem mastering can't
fix, so the fix is generate-many -> score -> keep the best / regenerate the failures.

Engines:
  sa3    Stable Audio 3 — instrumental            (.venv)
  ace15  ACE-Step 1.5  — full songs WITH vocals   (.venv-ace15)

Usage:
  # everything (default engines, all profiles), regenerate up to 3x per profile
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/run_full_generation.py
  ... run_full_generation.py --engine sa3,ace15 --profile liquid_dnb --max-attempts 4
  ... run_full_generation.py --min-pq 6.8 --min-ce 5.5     # tighten the gate
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from music_channel import cache_env, quality, session

ROOT = Path(__file__).resolve().parents[2]
GENRES = ROOT / "config" / "genres"

PY_SA3 = r"D:\ai-music\.venv\Scripts\python.exe"
PY_ACE = r"D:\ai-music\.venv-ace15\Scripts\python.exe"

# multi=True -> the engine loads its model once and takes many profiles per call
# (worth it for the heavy vocal models); multi=False -> one profile per call.
ENGINES = {
    "sa3":   {"py": PY_SA3, "script": "src/music_channel/music.py", "multi": False},
    "ace15": {"py": PY_ACE, "script": "src/music_channel/ace15.py", "multi": True},
}
# SA3 (instrumental) + ACE-Step 1.5 (vocals) both score at/above pro level on the TURBO
# render (SA3 PQ~7.9/CE~6.9; ACE-turbo PQ~8.1/CE~7.5). NB: ACE must stay on turbo — a brief
# experiment with the SFT/50-step DiT made its output "incomprehensible as music"; turbo +
# pinned keyscale + warm-low voice is the working config (see ace15.py).
DEFAULT_ENGINES = ["sa3", "ace15"]
DEFAULT_MAX_ATTEMPTS = 3
# How many of a profile's takes SING (ace15 only): the LAST N takes per profile are vocal,
# the rest instrumental. 2 (user 2026-06-20: "generate 7 more vocal tracks per run") -> with
# the prepare flow's 4 takes/profile that's 2 instrumental @ 0.35 + 2 vocal @ 0.4 per profile.
VOCAL_TAKES = 2

_WROTE = re.compile(r"Wrote (.+\.(?:wav|flac))\s*$")  # accept legacy wav + new flac


def _run(py: str, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([py, *args], cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env)


def _wrote_paths(stdout: str) -> list[Path]:
    return [Path(m.group(1).strip()) for m in (_WROTE.search(ln) for ln in stdout.splitlines()) if m]


def _profile_of(path: Path, profiles: list[str]) -> str | None:
    """Map a generated wav (`<profile>_<seed>.wav`) back to its profile name.

    Profile names contain underscores (liquid_dnb_vocal), so match the LONGEST
    profile that prefixes the stem followed by `_<digits>`.
    """
    stem = path.stem
    best = None
    for p in profiles:
        m = re.fullmatch(rf"{re.escape(p)}_\d+", stem)
        if m and (best is None or len(p) > len(best)):
            best = p
    return best


def generate(engine: str, profiles: list[str], out_dir: Path, seed: int | None,
             *, vocal: bool = False, lora_scale: float | None = None,
             lyrics_file: str | None = None) -> list[Path]:
    """Generate `profiles` with `engine` into out_dir; return the raw wav paths.

    `vocal`/`lora_scale` apply to ACE-Step 1.5 only: `vocal=True` flips a take to sung
    vocals (ALLOW_VOCALS=1, lyrics auto-written) and `lora_scale` overrides the style-LoRA
    strength (instrumentals 0.35 / vocals 0.4 — the user's chosen per-kind sweet spots).
    `lyrics_file` (ace15 only) feeds fixed lyrics (e.g. Claude-written) instead of the lyric
    LLM; ace15 applies them only to actually-vocal profiles."""
    eng = ENGINES[engine]
    if not (ROOT / eng["script"]).exists():
        print(f"  [{engine}] skipped — {eng['script']} not present yet")
        return []

    # Full-flow GPU stage: wait for the 16 GB to be free before launching the engine (don't collide
    # with the LLM or a parallel render). See cache_env.ensure_gpu_free.
    cache_env.ensure_gpu_free()

    # ACE-Step-only knobs: the LoRA + the ALLOW_VOCALS escape hatch. sa3 ignores them.
    ace_args: list[str] = []
    env: dict | None = None
    if engine == "ace15":
        if lora_scale is not None:
            ace_args += ["--lora-scale", str(lora_scale)]
        if vocal:
            env = {**os.environ, "ALLOW_VOCALS": "1"}
        if lyrics_file:
            ace_args += ["--lyrics-file", lyrics_file]

    raws: list[Path] = []
    if eng["multi"]:
        extra = (["--seed", str(seed)] if seed is not None else [])
        proc = _run(eng["py"], eng["script"], *profiles, "--out-dir", str(out_dir),
                    *ace_args, *extra, env=env)
        raws = _wrote_paths(proc.stdout)
        if not raws:
            print(f"  [{engine}] FAILED: {proc.stderr[-300:].strip()}")
    else:
        for p in profiles:
            extra = ([str(seed)] if seed is not None else [])
            proc = _run(eng["py"], eng["script"], p, *extra, "--out-dir", str(out_dir))
            got = _wrote_paths(proc.stdout)
            if got:
                raws += got
            else:
                print(f"  [{engine}] FAILED {p}: {proc.stderr[-300:].strip()}")
    return raws


def _master(raw: Path) -> Path | None:
    """Mastering REMOVED (2026-06-19): YouTube re-normalizes loudness on playback and our
    master pass was over-processing/coloring the generator output. We keep the raw take
    untouched and only rename it to the `_master.wav` name that downstream naming/scoring
    still key off (the suffix is now just a label, not a processing step)."""
    out = raw.with_name(raw.stem + "_master.flac")
    raw.replace(out)
    return out


def run_engine(engine: str, profiles: list[str], sub: Path, base_seed: int | None,
               max_attempts: int, rows: list[dict], lyrics_file: str | None = None) -> int:
    """Generate+master+score each profile, regenerating failures until one passes
    (or `max_attempts` runs out). Keeps only the best-scoring mastered take per profile.
    Appends a qc_report row per take to `rows`. Returns how many profiles were kept."""
    remaining = list(profiles)
    best: dict[str, dict] = {}   # profile -> {"path": Path, "score": float}

    for attempt in range(1, max_attempts + 1):
        if not remaining:
            break
        # vary the seed per attempt so regeneration actually differs; None => the engine
        # draws a fresh random seed per profile (the usual case).
        seed = None if base_seed is None else base_seed + attempt - 1
        print(f"  [{engine}] attempt {attempt}/{max_attempts} — {len(remaining)} profile(s)")
        raws = generate(engine, remaining, sub, seed, lyrics_file=lyrics_file)

        still: list[str] = []
        passed_this_round: set[str] = set()
        for raw in raws:
            prof = _profile_of(raw, remaining)
            mastered = _master(raw)
            if not mastered:
                continue
            s = quality.score_take(mastered)
            rows.append({"engine": engine, "profile": prof or "?", "attempt": attempt,
                         "file": mastered.name, **s})
            tag = "PASS" if s["passed"] else "fail"
            print(f"    {tag}  PQ {s['PQ']} CE {s['CE']}  {mastered.name}"
                  + ("" if s["passed"] else f"  ({'; '.join(s['reasons'])})"))

            prev = best.get(prof)
            if prev is None or s["rank_score"] > prev["score"]:
                if prev is not None:
                    prev["path"].unlink(missing_ok=True)   # drop the older, worse take
                best[prof] = {"path": mastered, "score": s["rank_score"]}
            else:
                mastered.unlink(missing_ok=True)            # not the best — discard

            if s["passed"]:
                passed_this_round.add(prof)

        # profiles that didn't pass (and were generated) get another attempt
        for p in remaining:
            if p not in passed_this_round:
                still.append(p)
        remaining = still

    for p in remaining:
        if p in best:
            print(f"  [{engine}] {p}: no take passed in {max_attempts} attempts — "
                  f"keeping best (score {best[p]['score']})")
    return len(best)


def run_engine_takes(engine: str, profiles: list[str], sub: Path, base_seed: int | None,
                     takes: int, rows: list[dict], score: bool = True,
                     lora_scale: float | None = None, lyrics_file: str | None = None) -> int:
    """Generate `takes` takes per profile and KEEP ALL of them (no pruning) — the
    pick-from-many mode (user, 2026-06-19): the channel generates N takes per profile so a
    human can later choose the keepers by ear. Returns total kept.

    **Scoring is OPTIONAL here (`score`, user 2026-06-20):** because the human picks the
    tracklist by ear, the Audiobox PQ/CE pass is never a gate in this mode and was just
    wasted compute, so the pick-yourself flow runs with `score=False` (no model load, no
    scores in the report). With `score=True` the old behaviour is kept (scores logged for
    guidance). Either way the report still tags each take `kind` (instr/vocal).

    **The LAST `VOCAL_TAKES` takes of each profile SING (ace15 only, user 2026-06-19/-06-20):**
    so the prepare flow's 7-profile × 4-take run yields 14 instrumental @ LoRA 0.35 + 14
    sung-vocal @ LoRA 0.4 (the per-kind sweet spots — instrumentals sound best at 0.35, vocals
    nail it at 0.4). Each qc_report row is tagged `kind` (instr/vocal) so the vocal candidates
    are findable."""
    kept = 0
    for take in range(1, takes + 1):
        # the last VOCAL_TAKES takes per profile sing (e.g. takes=4, VOCAL_TAKES=2 -> takes 3,4)
        is_vocal = (engine == "ace15" and take > takes - VOCAL_TAKES)
        kind = "vocal" if is_vocal else "instr"
        # Per-kind LoRA scale. The liquid-DnB LoRA was trained on atmospheric /
        # chopped-vocal-texture DnB (its profile even lists "chopped soulful
        # vocal-like textures" as a variation), so a HIGH scale on a SUNG take
        # biases the model toward treating the voice as instrumental texture —
        # the vocal gets baked into the bed instead of riding on top as a lead.
        # Pull the LoRA back for vocal takes so the base ACE-Step model's clean
        # lead-vocal capability comes through; instrumentals keep 0.403. These are
        # liquid-DnB-tuned; --lora-scale overrides them for another genre (vaporwave -> 0.7).
        scale = lora_scale if lora_scale is not None else (0.30 if is_vocal else 0.403)
        # distinct seed per take so takes differ; None => engine draws a fresh random seed.
        seed = None if base_seed is None else base_seed + take - 1
        print(f"  [{engine}] take {take}/{takes} ({kind}, lora {scale}) — {len(profiles)} profile(s)")
        raws = generate(engine, profiles, sub, seed, vocal=is_vocal, lora_scale=scale,
                        lyrics_file=lyrics_file)
        for raw in raws:
            prof = _profile_of(raw, profiles)
            mastered = _master(raw)
            if not mastered:
                continue
            row = {"engine": engine, "profile": prof or "?", "attempt": take,
                   "kind": kind, "file": mastered.name}
            if score:
                s = quality.score_take(mastered)
                row.update(s)
                tag = "PASS" if s["passed"] else "fail"
                print(f"    {tag}  [{kind}]  PQ {s['PQ']} CE {s['CE']}  {mastered.name}"
                      + ("" if s["passed"] else f"  ({'; '.join(s['reasons'])})"))
            else:
                print(f"    [{kind}]  {mastered.name}")
            rows.append(row)
            kept += 1
    return kept


def write_qc_report(out_dir: Path, rows: list[dict]) -> None:
    scored = any("PQ" in r for r in rows)
    header = (f"Quality gate: Audiobox PQ >= {quality.PQ_MIN}, CE >= {quality.CE_MIN} "
              "(+ waveform sanity). Best `rank_score` (PQ+CE) per profile is kept."
              if scored else
              "Scoring skipped (--no-score): pick-yourself run, so this is just the "
              "candidate list (the `kind` column flags the vocal takes).")
    lines = ["# QC report", "", header, "",
             "| engine | profile | attempt | kind | pass | PQ | CE | CU | PC | file |",
             "|--------|---------|---------|------|------|----|----|----|----|------|"]
    for r in rows:
        passed = r.get("passed")
        pass_s = "-" if passed is None else ("PASS" if passed else "fail")
        lines.append(f"| {r['engine']} | {r['profile']} | {r['attempt']} | {r.get('kind', '-')} "
                     f"| {pass_s} | {r.get('PQ', '-')} | {r.get('CE', '-')} "
                     f"| {r.get('CU', '-')} | {r.get('PC', '-')} | {r['file']} |")
    (out_dir / "qc_report.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", default="all",
                    help="comma list of: sa3, ace15, or 'all' (default = sa3,ace15)")
    ap.add_argument("--profile", action="append", dest="profiles",
                    help="profile name (repeatable); default = every config/genres/*.yaml")
    ap.add_argument("--seed", type=int, default=None, help="base seed (varied per attempt; default: random)")
    ap.add_argument("--max-attempts", type=int, default=DEFAULT_MAX_ATTEMPTS,
                    help=f"regenerate a failing profile up to N times (default {DEFAULT_MAX_ATTEMPTS}); "
                         "1 = generate once, keep best, no regeneration")
    ap.add_argument("--takes", type=int, default=None,
                    help="PICK-FROM-MANY mode: generate N takes per profile and KEEP ALL of them "
                         "(score+log but don't prune), so a human can choose the keepers later. "
                         "Overrides --max-attempts.")
    ap.add_argument("--no-score", action="store_true",
                    help="skip the Audiobox PQ/CE scoring pass (--takes mode only): when you pick "
                         "the tracklist by ear the scores gate nothing, so this saves the score "
                         "compute. qc_report still lists every candidate + its kind (instr/vocal).")
    ap.add_argument("--out-dir", default=None,
                    help="session output dir (default: a fresh output/<timestamp>); used by "
                         "run_full_flow.py's prepare phase to control where the candidates land")
    ap.add_argument("--lora-scale", type=float, default=None, dest="lora_scale",
                    help="--takes mode: override the per-kind LoRA scale (the hardcoded 0.403 instr "
                         "/ 0.30 vocal are liquid-DnB-tuned). Set the profile's own scale for a "
                         "non-DnB genre, e.g. --lora-scale 0.7 for vaporwave. Applies to all takes.")
    ap.add_argument("--lyrics-file", default=None, dest="lyrics_file",
                    help="feed fixed lyrics (e.g. Claude-written) to ace15 instead of the local "
                         "lyric LLM; applied to vocal takes only (instrumental profiles ignore it). "
                         "Skips QWOPUS for lyrics entirely.")
    ap.add_argument("--no-name", action="store_true", dest="no_name",
                    help="skip the final name_tracks.py pass (which loads the local naming LLM). Use "
                         "when the agent names tracks itself, or to keep candidates' strain-tagged "
                         "<profile>_<seed> names for easier picking. Nothing then touches QWOPUS.")
    ap.add_argument("--min-pq", type=float, default=None, help="override quality.PQ_MIN")
    ap.add_argument("--min-ce", type=float, default=None, help="override quality.CE_MIN")
    args = ap.parse_args()

    if args.min_pq is not None:
        quality.PQ_MIN = args.min_pq
    if args.min_ce is not None:
        quality.CE_MIN = args.min_ce

    engines = list(DEFAULT_ENGINES) if args.engine == "all" else \
        [e.strip() for e in args.engine.split(",") if e.strip() in ENGINES]
    if not engines:
        sys.exit(f"no valid engines in '{args.engine}' (choose from {list(ENGINES)})")

    profiles = args.profiles or sorted(p.stem for p in GENRES.glob("*.yaml"))

    out_dir = Path(args.out_dir) if args.out_dir else session.new_session_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"session: {out_dir}")
    mode = (f"takes={args.takes} (keep all{', no score' if args.no_score else ''})"
            if args.takes else f"max-attempts={args.max_attempts}")
    print(f"engines: {engines}  |  profiles: {len(profiles)}  |  "
          f"{mode}  |  gate PQ>={quality.PQ_MIN} CE>={quality.CE_MIN}")

    rows: list[dict] = []
    totals = {}
    for engine in engines:
        sub = out_dir / engine
        sub.mkdir(parents=True, exist_ok=True)
        print(f"\n=== {engine}: {len(profiles)} profile(s) ===")
        if args.takes:
            kept = run_engine_takes(engine, profiles, sub, args.seed, args.takes, rows,
                                    score=not args.no_score, lora_scale=args.lora_scale,
                                    lyrics_file=args.lyrics_file)
        else:
            kept = run_engine(engine, profiles, sub, args.seed, args.max_attempts, rows,
                              lyrics_file=args.lyrics_file)

        if kept and not args.no_name:
            print(f"--- {engine}: naming {kept} track(s) ---")
            subprocess.run([PY_SA3, "src/music_channel/name_tracks.py", str(sub)], cwd=ROOT)
        elif kept:
            print(f"--- {engine}: naming SKIPPED (--no-name); kept strain-tagged names ---")
        totals[engine] = kept

    write_qc_report(out_dir, rows)
    print("\n=== DONE ===")
    for engine in engines:
        print(f"  {engine}: {totals.get(engine, 0)}/{len(profiles)} kept -> {out_dir / engine}")
    if any("PQ" in r for r in rows):
        npass = sum(bool(r.get("passed")) for r in rows)
        print(f"  qc_report.md: {npass}/{len(rows)} takes passed the gate")
    else:
        print(f"  qc_report.md: {len(rows)} candidates listed (scoring skipped)")


if __name__ == "__main__":
    main()
