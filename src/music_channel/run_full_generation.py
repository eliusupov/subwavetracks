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
  yue    YuE (exllamav2) — full songs WITH vocals (.venv-yue)

Usage:
  # everything (default engines, all profiles), regenerate up to 3x per profile
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/run_full_generation.py
  ... run_full_generation.py --engine sa3,ace15 --profile liquid_dnb --max-attempts 4
  ... run_full_generation.py --min-pq 6.8 --min-ce 5.5     # tighten the gate
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from music_channel import quality, session

ROOT = Path(__file__).resolve().parents[2]
GENRES = ROOT / "config" / "genres"

PY_SA3 = r"D:\ai-music\.venv\Scripts\python.exe"
PY_ACE = r"D:\ai-music\.venv-ace15\Scripts\python.exe"
PY_YUE = r"D:\ai-music\.venv-yue\Scripts\python.exe"

# multi=True -> the engine loads its model once and takes many profiles per call
# (worth it for the heavy vocal models); multi=False -> one profile per call.
ENGINES = {
    "sa3":   {"py": PY_SA3, "script": "src/music_channel/music.py", "multi": False},
    "ace15": {"py": PY_ACE, "script": "src/music_channel/ace15.py", "multi": True},
    "yue":   {"py": PY_YUE, "script": "src/music_channel/yue.py",   "multi": True},
}
# SA3 (instrumental) + ACE-Step 1.5 (vocals) both score at/above pro level on the TURBO
# render (SA3 PQ~7.9/CE~6.9; ACE-turbo PQ~8.1/CE~7.5). NB: ACE must stay on turbo — a brief
# experiment with the SFT/50-step DiT made its output "incomprehensible as music"; turbo +
# pinned keyscale + warm-low voice is the working config (see ace15.py). YuE stays parked.
DEFAULT_ENGINES = ["sa3", "ace15"]
DEFAULT_MAX_ATTEMPTS = 3

_WROTE = re.compile(r"Wrote (.+\.wav)\s*$")


def _run(py: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([py, *args], cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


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


def generate(engine: str, profiles: list[str], out_dir: Path, seed: int | None) -> list[Path]:
    """Generate `profiles` with `engine` into out_dir; return the raw wav paths."""
    eng = ENGINES[engine]
    if not (ROOT / eng["script"]).exists():
        print(f"  [{engine}] skipped — {eng['script']} not present yet")
        return []

    raws: list[Path] = []
    if eng["multi"]:
        extra = (["--seed", str(seed)] if seed is not None else [])
        proc = _run(eng["py"], eng["script"], *profiles, "--out-dir", str(out_dir), *extra)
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
    """Master one raw wav (deleting the raw). Returns the mastered path or None."""
    mst = _run(PY_SA3, "src/music_channel/master.py", str(raw))
    out = _wrote_paths(mst.stdout)
    if out:
        raw.unlink(missing_ok=True)
        return out[0]
    print(f"  MASTER FAILED {raw.name}: {mst.stderr[-200:].strip()}")
    raw.unlink(missing_ok=True)
    return None


def run_engine(engine: str, profiles: list[str], sub: Path, base_seed: int | None,
               max_attempts: int, rows: list[dict]) -> int:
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
        raws = generate(engine, remaining, sub, seed)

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


def write_qc_report(out_dir: Path, rows: list[dict]) -> None:
    lines = ["# QC report", "",
             f"Quality gate: Audiobox PQ >= {quality.PQ_MIN}, CE >= {quality.CE_MIN} "
             "(+ waveform sanity). Best `rank_score` (PQ+CE) per profile is kept.", "",
             "| engine | profile | attempt | pass | PQ | CE | CU | PC | file |",
             "|--------|---------|---------|------|----|----|----|----|------|"]
    for r in rows:
        lines.append(f"| {r['engine']} | {r['profile']} | {r['attempt']} "
                     f"| {'PASS' if r['passed'] else 'fail'} | {r['PQ']} | {r['CE']} "
                     f"| {r['CU']} | {r['PC']} | {r['file']} |")
    (out_dir / "qc_report.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", default="all",
                    help="comma list of: sa3, ace15, yue, or 'all' (default = sa3,ace15; yue parked)")
    ap.add_argument("--profile", action="append", dest="profiles",
                    help="profile name (repeatable); default = every config/genres/*.yaml")
    ap.add_argument("--seed", type=int, default=None, help="base seed (varied per attempt; default: random)")
    ap.add_argument("--max-attempts", type=int, default=DEFAULT_MAX_ATTEMPTS,
                    help=f"regenerate a failing profile up to N times (default {DEFAULT_MAX_ATTEMPTS}); "
                         "1 = generate once, keep best, no regeneration")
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

    out_dir = session.new_session_dir()
    print(f"session: {out_dir}")
    print(f"engines: {engines}  |  profiles: {len(profiles)}  |  "
          f"max-attempts: {args.max_attempts}  |  gate PQ>={quality.PQ_MIN} CE>={quality.CE_MIN}")

    rows: list[dict] = []
    totals = {}
    for engine in engines:
        sub = out_dir / engine
        sub.mkdir(parents=True, exist_ok=True)
        print(f"\n=== {engine}: {len(profiles)} profile(s) ===")
        kept = run_engine(engine, profiles, sub, args.seed, args.max_attempts, rows)

        if kept:
            print(f"--- {engine}: naming {kept} track(s) ---")
            subprocess.run([PY_SA3, "src/music_channel/name_tracks.py", str(sub)], cwd=ROOT)
        totals[engine] = kept

    write_qc_report(out_dir, rows)
    print("\n=== DONE ===")
    for engine in engines:
        print(f"  {engine}: {totals.get(engine, 0)}/{len(profiles)} kept -> {out_dir / engine}")
    npass = sum(r["passed"] for r in rows)
    print(f"  qc_report.md: {npass}/{len(rows)} takes passed the gate")


if __name__ == "__main__":
    main()
