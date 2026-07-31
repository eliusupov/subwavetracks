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

Quality gate (see quality_gate.py): Meta Audiobox Aesthetics PQ/CE (no-reference perceptual
quality) + waveform sanity/artifact veto. "off"-sounding AI music is a generation problem
mastering can't fix, so the fix is generate-many -> score -> keep the best / regenerate the
failures. The legacy --takes/--max-attempts modes below gate on a fixed PQ_MIN/CE_MIN pair
(this module's own thresholds); the autonomous --target mode instead uses quality_gate's
own per-genre pq_floor (PQ only — see quality_gate.py's docstring for why CE isn't gated).

Engines:
  ace15  ACE-Step 1.5 — full songs, instrumental or WITH vocals   (.venv-ace15)

Usage:
  # everything (all profiles), regenerate up to 3x per profile
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/run_full_generation.py
  ... run_full_generation.py --profile liquid_dnb --max-attempts 4
  ... run_full_generation.py --min-pq 6.8 --min-ce 5.5     # tighten the gate
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
# cache_env FIRST in this list and before any model lib: importing it pins HF/torch/temp to the
# NVMe drives (see cache_env.py) — `quality_gate` pulls in transformers, so a reorder would let
# it cache to C:. It also provides ensure_gpu_free, used at the GPU-stage boundary below.
from music_channel import cache_env, quality_gate, session

ROOT = Path(__file__).resolve().parents[2]
GENRES = ROOT / "config" / "genres"

# Legacy --takes/--max-attempts modes' own fixed gate (the autonomous --target mode uses
# quality_gate's per-genre pq_floor instead — see quality_gate.py, the CODE is authoritative).
PQ_MIN = 6.5
CE_MIN = 5.0


def _score_take(path: Path, genre: str | None = None) -> dict:
    """Score a mastered take for the legacy modes: quality_gate's Audiobox PQ/CE/CU/PC +
    artifact veto, gated here on this module's own PQ_MIN/CE_MIN (quality_gate itself only
    gates on PQ, per-genre — these legacy modes predate that and still check both)."""
    g = quality_gate.score_take(str(path), genre=genre)
    checks = {"pq": g["PQ"] >= PQ_MIN, "ce": g["CE"] >= CE_MIN, "sane": not g["veto"]}
    passed = all(checks.values())
    reasons = []
    if not checks["pq"]:
        reasons.append(f"PQ {g['PQ']} < {PQ_MIN}")
    if not checks["ce"]:
        reasons.append(f"CE {g['CE']} < {CE_MIN}")
    if g["veto"]:
        reasons.append(g["veto_reason"])
    return {"file": g["file"], "passed": passed, "PQ": g["PQ"], "CE": g["CE"],
            "CU": g["CU"], "PC": g["PC"], "checks": checks, "reasons": reasons,
            "rank_score": round(g["PQ"] + g["CE"], 3)}

# The orchestrator's own venv. Not an engine interpreter — it runs the .venv-side helpers
# (name_tracks.py), which is why it outlives the engine table below.
PY_VENV = r"D:\ai-music\.venv\Scripts\python.exe"
PY_ACE = r"D:\ai-music\.venv-ace15\Scripts\python.exe"

# multi=True -> the engine loads its model once and takes many profiles per call
# (worth it for the heavy vocal models); multi=False -> one profile per call.
ENGINES = {
    "ace15": {"py": PY_ACE, "script": "src/music_channel/ace15.py", "multi": True},
}
# ACE-Step 1.5 scores at/above pro level on the TURBO render (PQ~8.1/CE~7.5). NB: it must
# stay on turbo — a brief experiment with the SFT/50-step DiT made its output
# "incomprehensible as music"; turbo + pinned keyscale + warm-low voice is the working
# config (see ace15.py).
DEFAULT_ENGINES = ["ace15"]
DEFAULT_MAX_ATTEMPTS = 3
# How many of a profile's takes SING (ace15 only): the LAST N takes per profile are vocal,
# the rest instrumental. 2 (user 2026-06-20: "generate 7 more vocal tracks per run") -> with
# the prepare flow's 4 takes/profile that's 2 instrumental + 2 vocal per profile (each at the
# profile's own lora.scale).
VOCAL_TAKES = 2

# ace15 announces a file as "Wrote <path>" OR, on the --score-min path, "Wrote <path> score=… min=…"
# (path mid-line) / "KEPT BEST … <path> score=…". Grab the first .wav/.flac token after either marker
# — end-anchoring missed the score-min format and silently returned 0 files (2026-07-01 bug).
_WROTE = re.compile(r"(?:Wrote|KEPT BEST).*?(\S+\.(?:wav|flac))")  # accept legacy wav + new flac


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
             lyrics_file: str | None = None, score_min: float | None = None,
             count: int = 1) -> list[Path]:
    """Generate `profiles` with `engine` into out_dir; return the raw wav paths.

    `vocal`/`lora_scale` apply to ACE-Step 1.5 only: `vocal=True` flips a take to sung
    vocals (ALLOW_VOCALS=1, lyrics auto-written) and `lora_scale` overrides the style-LoRA
    strength (instrumentals 0.35 / vocals 0.4 — the user's chosen per-kind sweet spots).
    `lyrics_file` (ace15 only) feeds agent-written lyrics; ace15 applies them only to
    actually-vocal profiles."""
    eng = ENGINES[engine]
    if not (ROOT / eng["script"]).exists():
        print(f"  [{engine}] skipped — {eng['script']} not present yet")
        return []

    # Full-flow GPU stage: wait for the 16 GB to be free before launching the engine (don't collide
    # with a parallel render). See cache_env.ensure_gpu_free.
    cache_env.ensure_gpu_free()

    # ACE-Step-only knobs: the LoRA + the ALLOW_VOCALS escape hatch.
    ace_args: list[str] = []
    env: dict | None = None
    if engine == "ace15":
        if lora_scale is not None:
            ace_args += ["--lora-scale", str(lora_scale)]
        if vocal:
            env = {**os.environ, "ALLOW_VOCALS": "1"}
        if lyrics_file:
            ace_args += ["--lyrics-file", lyrics_file]
        if score_min is not None:                 # gated loop passes 0 → ace15 skips its own PMI gate,
            ace_args += ["--score-min", str(score_min)]  # emits raw take(s); quality_gate does the judging
        if count > 1:                             # batch: N takes/profile on ONE model load (amortized)
            ace_args += ["--count", str(count)]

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
            s = _score_take(mastered)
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
                     lora_scale: float | None = None, lyrics_file: str | None = None,
                     vocal_takes: int = VOCAL_TAKES, batch: int = 6) -> int:
    """Generate `takes` takes per profile and KEEP ALL of them (no pruning) — the
    pick-from-many mode (user, 2026-06-19): the channel generates N takes per profile so a
    human can later choose the keepers by ear. Returns total kept.

    **Scoring is OPTIONAL here (`score`, user 2026-06-20):** because the human picks the
    tracklist by ear, the Audiobox PQ/CE pass is never a gate in this mode and was just
    wasted compute, so the pick-yourself flow runs with `score=False` (no model load, no
    scores in the report). With `score=True` the old behaviour is kept (scores logged for
    guidance). Either way the report still tags each take `kind` (instr/vocal).

    **The LAST `VOCAL_TAKES` takes of each profile SING (ace15 only, user 2026-06-19/-06-20):**
    so the prepare flow's 6-enabled-profile × 4-take run yields 12 instrumental + 12 sung-vocal takes.
    LoRA scale is NOT forced per-kind here — each profile uses its own `lora.scale` from the yaml
    (default 1.0); pass `--lora-scale` to override all takes. Each qc_report row is tagged `kind`
    (instr/vocal) so the vocal candidates are findable.

    **Minimal reloads (user 2026-07-01, "on all generations"):** ace15.py already loads the model
    ONCE per subprocess and loops profiles x count in-process, so the reload axis here is per CALL,
    not per take. Each same-kind run (all-instrumental, then all-vocal) is issued as ONE call with
    `--count` = the block size, chunked to at most `batch` takes/profile per call — collapsing what
    used to be `takes` separate reloads down to ~`ceil(instr/batch) + ceil(vocal/batch)`."""
    kept = 0
    instr_n = max(0, takes - vocal_takes)
    blocks = [(False, instr_n)] if instr_n else []
    if vocal_takes:
        blocks.append((True, vocal_takes))

    take = 0   # running take index across both blocks, just for seed/attempt numbering
    for is_vocal, block_n in blocks:
        kind = "vocal" if (engine == "ace15" and is_vocal) else "instr"
        # LoRA scale: each profile carries its own `lora.scale` (default 1.0; user 2026-07-01),
        # so let ace15 read it from the yaml — pass --lora-scale ONLY when the caller explicitly
        # overrides (None => omit the flag => profile scale flows through). The old per-kind
        # 0.403/0.30 hardcode predated per-profile scales and silently clobbered them.
        scale = lora_scale  # None unless --lora-scale was passed
        remaining = block_n
        while remaining > 0:
            n = min(batch, remaining)
            # distinct seed per batch so takes differ; None => engine draws a fresh random seed.
            seed = None if base_seed is None else base_seed + take
            print(f"  [{engine}] {kind} batch of {n} (takes {take + 1}-{take + n}/{takes}, "
                  f"lora {scale or 'profile'}) — {len(profiles)} profile(s)")
            # score_min=0 → ace15 skips its INTERNAL PMI best-of-N. This keep-all pick-by-ear path
            # gates on NOTHING (the human picks by ear), so without this every take silently ran a
            # ~max_attempts× best-of-N against ACE's PMI metric — dead/inverted for this pipeline
            # (CLAUDE.md), so it never passed, wasted 6× compute, and kept only its "best" reject.
            raws = generate(engine, profiles, sub, seed, vocal=(engine == "ace15" and is_vocal),
                            lora_scale=scale, lyrics_file=lyrics_file, count=n, score_min=0)
            for i, raw in enumerate(raws):
                prof = _profile_of(raw, profiles)
                mastered = _master(raw)
                if not mastered:
                    continue
                row = {"engine": engine, "profile": prof or "?", "attempt": take + 1 + (i % n),
                       "kind": kind, "file": mastered.name}
                if score:
                    s = _score_take(mastered)
                    row.update(s)
                    tag = "PASS" if s["passed"] else "fail"
                    print(f"    {tag}  [{kind}]  PQ {s['PQ']} CE {s['CE']}  {mastered.name}"
                          + ("" if s["passed"] else f"  ({'; '.join(s['reasons'])})"))
                else:
                    print(f"    [{kind}]  {mastered.name}")
                rows.append(row)
                kept += 1
            take += n
            remaining -= n
    return kept


DEFAULT_GATE_ROUNDS = 0   # 0 = UNLIMITED: run until --target passers per profile (user 2026-07-01:
                          # "run forever until it gets to the target, unless I manually stop it").
                          # Set >0 to cap the cycles per profile (safety bound).


def run_engine_gated(engine: str, profiles: list[str], sub: Path, base_seed: int | None,
                     target: int, rows: list[dict], max_rounds: int = DEFAULT_GATE_ROUNDS,
                     lora_scale: float | None = None, lyrics_file: str | None = None,
                     vocal: bool = False, batch: int = 1, keep_rejects: bool = False,
                     lyrics_files: list[str] | None = None) -> int:
    """AUTONOMOUS quality loop (user 2026-07-01): generate RAW takes and keep only those that clear the
    per-genre quality gate (`quality_gate`: Audiobox **PQ** floor + artifact veto — the formula that
    reproduced the user's good/bad ear on techno, where PMI/CE/CLAP all failed). No human in the loop.
    PROFILE-SERIAL: finish one profile, then the next. Two shapes:

    INSTRUMENTAL / count mode (default): each **cycle** makes `batch` seedless songs on ONE ACE load
    (distinct songs, ace15 `--count`), gates them, repeats until the profile has `target` passers.

    VOCAL-SLOT mode (`vocal=True` + `lyrics_files`, user 2026-07-01): one distinct agent-written lyric
    per SONG (`lyrics_files` = N lyric paths, N = the target). Each lyric already fixes its own duration
    (vocal length is COUNTED from the lyric — `profiles.duration_for`), so a SLOT re-rolls the SAME
    lyric+duration with a fresh seed until that render clears the gate, then moves to the next lyric →
    N distinct, PQ-passed vocal songs (unique lyrics AND unique lengths).

    `max_rounds=0` (default) = UNLIMITED — run until every target/slot passes, or the user stops it;
    `max_rounds>0` caps cycles-per-profile (count mode) or takes-per-slot (vocal mode).

    Gates the RAW take (PRE-master): that's what the PQ floor was calibrated on. Rejects are DELETED by
    default (full-flow behavior, user 2026-07-01: a failed take isn't a deliverable — only good ones
    survive); `keep_rejects=True` (`--keep-rejects`) preserves them (tagged `fail` in qc_report) so a
    floor can be RE-CALIBRATED by ear. Either way the reject's score is logged first. Floor comes from
    `quality_gate.gate_params(profile)` (per-genre table, default for unknowns)."""
    from music_channel import quality_gate
    kept = 0

    def _judge(raw: Path, prof: str, floor: float, attempt: int) -> bool:
        """Score one raw take → log a qc row, keep-or-delete, return whether it passed."""
        g = quality_gate.score_take(str(raw), genre=prof)
        passed = (not g["veto"]) and g["PQ"] >= floor
        why = ([g["veto_reason"]] if g["veto"] else
               ([] if passed else [f"PQ {g['PQ']} < floor {floor}"]))
        rows.append({"engine": engine, "profile": prof, "attempt": attempt,
                     "kind": "vocal" if vocal else "instr", "file": raw.name,
                     "PQ": g["PQ"], "CE": g["CE"], "CU": g["CU"], "PC": g["PC"],
                     "passed": passed, "reasons": why})
        print(f"    {'PASS' if passed else 'fail'}  PQ {g['PQ']} (floor {floor})  {raw.name}"
              + ("" if passed else f"  ({'; '.join(why)})"))
        if not passed and not keep_rejects:
            raw.unlink(missing_ok=True)           # reject isn't a deliverable — drop it (scored above)
        return passed

    for prof in profiles:                          # PROFILE-SERIAL: finish one, then the next
        floor = quality_gate.gate_params(prof, vocal=vocal)["pq_floor"]   # vocal takes → the vocal floor

        if vocal and lyrics_files:                 # VOCAL-SLOT: one distinct lyric+duration per song
            for slot, lf in enumerate(lyrics_files, 1):
                take = 0
                while True:                        # re-roll THIS lyric (fresh seed) until it passes
                    if max_rounds and take >= max_rounds:
                        print(f"  [{engine}] {prof}: slot {slot}/{len(lyrics_files)} — {max_rounds} takes, no pass, SKIPPED")
                        break
                    take += 1
                    seed = None if base_seed is None else base_seed + slot * 1000 + take
                    print(f"  [{engine}] {prof}: slot {slot}/{len(lyrics_files)} take {take} — lyric {Path(lf).name}")
                    raws = generate(engine, [prof], sub, seed, vocal=True, lora_scale=lora_scale,
                                    lyrics_file=lf, score_min=0, count=1)
                    if any(_judge(raw, prof, floor, take) for raw in raws):
                        kept += 1
                        break                      # slot won — next distinct lyric
            continue

        got = 0                                    # INSTRUMENTAL / count mode
        cyc = 0
        while got < target:                        # max_rounds=0 ⇒ UNLIMITED: loop until `target` pass
            if max_rounds and cyc >= max_rounds:   # optional safety cap (>0)
                print(f"  [{engine}] {prof}: budget spent ({max_rounds} cycles) — got {got}/{target}, kept those")
                break
            cyc += 1
            # seedless by default (base_seed None → fresh random per take). If seeded, stride by
            # `batch` so cycles don't reuse seeds.
            seed = None if base_seed is None else base_seed + (cyc - 1) * batch
            cap = f"/{max_rounds}" if max_rounds else ""
            print(f"  [{engine}] {prof}: cycle {cyc}{cap} (batch {batch}) — have {got}/{target}")
            raws = generate(engine, [prof], sub, seed, vocal=vocal, lora_scale=lora_scale,
                            lyrics_file=lyrics_file, score_min=0, count=batch)  # `batch` songs this cycle
            for raw in raws:
                if _judge(raw, prof, floor, cyc):
                    kept += 1
                    got += 1
    return kept


def write_qc_report(out_dir: Path, rows: list[dict]) -> None:
    scored = any("PQ" in r for r in rows)
    header = (f"Quality gate: Audiobox PQ >= {PQ_MIN}, CE >= {CE_MIN} "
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
    global PQ_MIN, CE_MIN
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", default="all",
                    help="comma list of engines, or 'all' (default = ace15)")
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
    ap.add_argument("--target", type=int, default=None,
                    help="AUTONOMOUS QUALITY-GATE mode: keep generating RAW takes per profile until N "
                         "clear the per-genre quality_gate (Audiobox PQ floor + artifact veto). By "
                         "default runs until N pass (or you stop it). No human. Overrides "
                         "--takes/--max-attempts.")
    ap.add_argument("--max-rounds", type=int, default=DEFAULT_GATE_ROUNDS, dest="max_rounds",
                    help="--target mode: OPTIONAL safety cap on generate-rounds per profile. Default "
                         "0 = UNLIMITED (run until --target passers, or you manually stop). Set >0 to "
                         "give up after that many cycles.")
    ap.add_argument("--batch", type=int, default=6,
                    help="ALL modes: takes generated per model load (default 6 — ACE gen + PQ scoring "
                         "are cross-venv subprocesses so the model can't stay resident across the whole "
                         "run, but batching is the reload lever: N takes per subprocess instead of 1). "
                         "--target mode: takes/profile/round, higher = fewer reloads at the cost of "
                         "slight overshoot past --target within a round (extra passers are kept); set 1 "
                         "for exact target control. --takes mode: chunks each same-kind (instr/vocal) "
                         "block into calls of up to this size.")
    ap.add_argument("--keep-rejects", action="store_true", dest="keep_rejects",
                    help="--target mode: keep takes that FAIL the gate on disk (default: delete them — "
                         "a reject isn't a deliverable). Use when RE-CALIBRATING a PQ floor by ear "
                         "(you need to hear a good take the floor wrongly rejected).")
    ap.add_argument("--no-score", action="store_true",
                    help="skip the Audiobox PQ/CE scoring pass (--takes mode only): when you pick "
                         "the tracklist by ear the scores gate nothing, so this saves the score "
                         "compute. qc_report still lists every candidate + its kind (instr/vocal).")
    ap.add_argument("--out-dir", default=None,
                    help="session output dir (default: a fresh output/<timestamp>); used by "
                         "run_full_flow.py's prepare phase to control where the candidates land")
    ap.add_argument("--lora-scale", type=float, default=None, dest="lora_scale",
                    help="--takes mode: force a single LoRA scale on ALL takes, overriding each "
                         "profile's own `lora.scale` (default: omit => profiles use their yaml scale).")
    ap.add_argument("--lyrics-file", default=None, dest="lyrics_file",
                    help="feed agent-written lyrics to ace15; applied to vocal takes only "
                         "(instrumental profiles ignore it).")
    ap.add_argument("--vocal", action="store_true",
                    help="--target mode: generate SUNG vocal takes (ALLOW_VOCALS=1) instead of "
                         "instrumental. Pair with --lyrics-files (distinct lyric per song) or "
                         "--lyrics-file (same lyric every take). Default: instrumental.")
    ap.add_argument("--lyrics-files", default=None, dest="lyrics_files",
                    help="--target --vocal VOCAL-SLOT mode: comma-separated distinct lyric files, ONE "
                         "per song (each agent-written to its own vocal duration). N files = N songs; "
                         "the gate re-rolls a slot (same lyric+duration, fresh seed) until it passes.")
    ap.add_argument("--no-name", action="store_true", dest="no_name",
                    help="skip the final name_tracks.py pass. Use when the agent names tracks "
                         "itself, or to keep candidates' strain-tagged <profile>_<seed> names "
                         "for easier picking.")
    ap.add_argument("--min-pq", type=float, default=None, help="override PQ_MIN")
    ap.add_argument("--min-ce", type=float, default=None, help="override CE_MIN")
    ap.add_argument("--vocal-takes", type=int, default=VOCAL_TAKES, dest="vocal_takes",
                    help="--takes mode: how many of the LAST takes per profile sing (default "
                         f"{VOCAL_TAKES}). Set 0 for instrumental-only genres (e.g. techno).")
    args = ap.parse_args()

    if args.min_pq is not None:
        PQ_MIN = args.min_pq
    if args.min_ce is not None:
        CE_MIN = args.min_ce

    engines = list(DEFAULT_ENGINES) if args.engine == "all" else \
        [e.strip() for e in args.engine.split(",") if e.strip() in ENGINES]
    if not engines:
        sys.exit(f"no valid engines in '{args.engine}' (choose from {list(ENGINES)})")

    from music_channel.profiles import default_profiles
    profiles = args.profiles or default_profiles()   # default flow skips `disabled: true` profiles

    out_dir = Path(args.out_dir) if args.out_dir else session.new_session_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"session: {out_dir}")
    if args.target:
        mode = f"target={args.target} passers/profile, autonomous PQ gate (max {args.max_rounds} rounds)"
        gate_s = "gate: quality_gate per-genre PQ floor + artifact veto (on RAW takes)"
    elif args.takes:
        mode = f"takes={args.takes} (keep all{', no score' if args.no_score else ''})"
        gate_s = f"gate PQ>={PQ_MIN} CE>={CE_MIN}"
    else:
        mode = f"max-attempts={args.max_attempts}"
        gate_s = f"gate PQ>={PQ_MIN} CE>={CE_MIN}"
    print(f"engines: {engines}  |  profiles: {len(profiles)}  |  {mode}  |  {gate_s}")

    rows: list[dict] = []
    totals = {}
    for engine in engines:
        sub = out_dir / engine
        sub.mkdir(parents=True, exist_ok=True)
        print(f"\n=== {engine}: {len(profiles)} profile(s) ===")
        if args.target:
            lyrics_files = ([f.strip() for f in args.lyrics_files.split(",") if f.strip()]
                            if args.lyrics_files else None)
            kept = run_engine_gated(engine, profiles, sub, args.seed, args.target, rows,
                                    max_rounds=args.max_rounds, lora_scale=args.lora_scale,
                                    lyrics_file=args.lyrics_file, batch=args.batch,
                                    keep_rejects=args.keep_rejects, vocal=args.vocal,
                                    lyrics_files=lyrics_files)
        elif args.takes:
            kept = run_engine_takes(engine, profiles, sub, args.seed, args.takes, rows,
                                    score=not args.no_score, lora_scale=args.lora_scale,
                                    lyrics_file=args.lyrics_file, vocal_takes=args.vocal_takes,
                                    batch=args.batch)
        else:
            kept = run_engine(engine, profiles, sub, args.seed, args.max_attempts, rows,
                              lyrics_file=args.lyrics_file)

        if kept and not args.no_name:
            print(f"--- {engine}: naming {kept} track(s) ---")
            subprocess.run([PY_VENV, "src/music_channel/name_tracks.py", str(sub)], cwd=ROOT)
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
