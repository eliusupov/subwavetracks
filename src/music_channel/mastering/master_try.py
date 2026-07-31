"""master_try.py -- evaluate mastering candidate recipe(s) for the agent-driven mastering optimizer.

Renders a recipe (ozone_tune flags) then scores it (master_grade soft score), returns JSON
{score, worst, pass, recipe, out} and appends a line to a search log. The AI agent PROPOSES the
flags (reasoning from the previous candidate's `worst` list); this evaluates them objectively.

IN-PROCESS (2026-07-08, Phase 1): renders via ozone_tune.render_file + grades via master_grade,
both imported directly (same venv) instead of shelled subprocesses -- a warm `_CACHE` keeps every
VST3 plugin loaded across candidates (was: cold VST load + a second subprocess PER candidate, same
pattern auto_master_loop.py already uses). `--recipes FILE` batch-evaluates many flag-strings in one
process so the VSTs load ONCE for the whole batch instead of once per candidate.

The optimize loop (run BY the agent):
  1. start from the curve-matched baseline
  2. master_try it -> read score + `worst` (where it loses points)
  3. propose a recipe change aimed at the top `worst` lane -> master_try again
  4. keep the highest score; branch a few directions; stop when score plateaus or budget hit
  5. finalize the winning TONE recipe through stem_master (higher quality) for the deliverable

Fast/2-buss (ozone_tune) for exploration -- stems only to finalize the winner.

USAGE
  MPY=D:/ai-music/.venv-matchering/Scripts/python.exe
  $MPY master_try.py SRC --stats techno_ref_stats.json --target -11 \
       --flags "--bass -2.5 --brilliance 4 --lowpass 15954 --comp 4 --tape 3 --clip 2 --maxdrive 3 --lufs -11"
  $MPY master_try.py SRC --stats techno_ref_stats.json --target -11 --recipes recipes.txt
  $MPY master_try.py SRC --stats techno_ref_stats.json --flags "...--lufs -14 --maxdrive 2" \
       --sweep-lufs "-14,-12,-11,-10,-9"   # drive-coupled loudness sweep, see Task 2.1 below

SWEEP (Phase 2, 2026-07-08): `ozone_tune.render_file`'s finalize gain can only turn a render DOWN
(it's clamped to `ceiling - TP`, and post-Maximizer TP already sits at the ceiling) -- so re-rendering
the same recipe with a hotter `--lufs` alone silently produces a near-identical file. `--sweep-lufs`
fixes this by coupling each rung to a derived `--maxdrive` (pre-limiter input, the ONE knob that can
actually push a render louder) so every rung really lands where it claims to.
"""
import argparse
import datetime
import json
import os
import shlex
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import master_grade as mg
import ozone_tune as oz

_CACHE = {}   # persistent VST cache: plugins load from disk ONCE, stay warm across every candidate render


def render(src, out, flags_str):
    p = vars(oz.build_parser().parse_args([src, out, *shlex.split(flags_str)]))
    oz.render_file(p, _CACHE)


def run_one(source, out, flags_str, stats, target, score_lufs, log):
    render(source, out, flags_str)
    pq, ce, sharp = mg.perceptual(out)                       # routes to the resident daemon when up
    r = mg.grade(out, stats, target, pq, ce, sharp)
    sc = mg.soft_score(r, stats, score_lufs)
    result = {"score": sc["score"], "worst": sc["worst"], "pass": r["pass"], "recipe": flags_str, "out": out}
    with open(log, "a", encoding="utf-8") as f:
        f.write(f"{datetime.datetime.now():%H:%M:%S}\t{sc['score']:>5}\t{flags_str}\n")
    return result


def _out_base(source, out, stub):
    """Resolve the shared <out-base> for a batch/sweep run: --out as a dir -> <dir>/<stub>;
    --out as a base path -> strip a trailing .wav; unset -> <source dir>/<stub>."""
    if out and os.path.isdir(out):
        return os.path.join(out, stub)
    base = out or os.path.join(os.path.dirname(source), stub)
    return base[:-4] if base.lower().endswith(".wav") else base


def _with_overrides(flags_str, lufs, maxdrive):
    # argparse's default store action keeps the LAST occurrence of a repeated flag, so appending
    # overrides is enough -- no need to strip --lufs/--maxdrive out of the base flags string first.
    return f"{flags_str} --lufs {lufs} --maxdrive {round(maxdrive, 3)}"


def _sweep(source, out_base, base_flags, rungs, stats, target, score_lufs, log, dry_run=False, early_stop=False):
    """Drive-coupled loudness sweep (Phase 2). For each rung L (ascending loudness), derive
    maxdrive = base_drive + (L - base_lufs) -- i.e. push the pre-limiter input UP by the same dB
    the target RISES over the base recipe's own --lufs (clamped [0.5, 12], sweep-only -- the gate
    loop's normal clamp stays (0.5, 3)). Render, measure real LUFS (master_grade.loudness), and if
    it undershoots the rung by > 0.7 dB bump maxdrive +1.5 and re-render (<= 2 corrections/rung); a
    rung that still can't reach target is marked "clamped": true -- that IS the song's ceiling, not
    a failure. Grades+scores every rung. Reusable: Phase 4's auto_master_loop imports this directly.
    dry_run=True skips rendering and just returns the derived {lufs_rung, maxdrive} per rung.
    early_stop=True (Phase 4): stop after a rung comes back "clamped" or "ceiling-clamped; rungs
    identical" -- higher rungs would just re-confirm the same song ceiling, so the caller's render
    budget isn't spent proving that twice. Off by default -- CLI behavior unchanged."""
    base = vars(oz.build_parser().parse_args([source, out_base, *shlex.split(base_flags)]))
    base_lufs, base_drive = base["lufs"], base["maxdrive"]
    rungs = sorted(rungs)

    if dry_run:
        out, prev = [], None
        for L in rungs:
            d = round(min(12.0, max(0.5, base_drive + (L - base_lufs))), 3)
            assert prev is None or d >= prev, f"maxdrive not ascending at rung {L}: {d} < {prev}"
            out.append({"lufs_rung": L, "maxdrive": d}); prev = d
        return out

    results, prev_measured = [], None
    for i, L in enumerate(rungs, 1):
        drive = min(12.0, max(0.5, base_drive + (L - base_lufs)))
        out = f"{out_base}_{i}.wav"
        flags_str = _with_overrides(base_flags, L, drive)
        render(source, out, flags_str)
        measured = mg.loudness(out)[0]
        corrections = 0
        while (L - measured) > 0.7 and corrections < 2 and drive < 12.0:
            drive = min(12.0, drive + 1.5)
            flags_str = _with_overrides(base_flags, L, drive)
            render(source, out, flags_str)
            measured = mg.loudness(out)[0]
            corrections += 1
        clamped = (L - measured) > 0.7

        pq, ce, sharp = mg.perceptual(out)
        r = mg.grade(out, stats, target, pq, ce, sharp)
        sc = mg.soft_score(r, stats, score_lufs)
        result = {"score": sc["score"], "worst": sc["worst"], "pass": r["pass"], "recipe": flags_str,
                  "out": out, "lufs_rung": L, "lufs_measured": round(measured, 2), "maxdrive": round(drive, 2)}
        if clamped:
            result["clamped"] = True
        if prev_measured is not None and abs(measured - prev_measured) < 0.2:
            result["note"] = "ceiling-clamped; rungs identical"
        prev_measured = measured

        with open(log, "a", encoding="utf-8") as f:
            f.write(f"{datetime.datetime.now():%H:%M:%S}\t{sc['score']:>5}\tsweep{L:+.1f}\t{flags_str}\n")
        results.append(result)
        if early_stop and (clamped or "note" in result):
            break
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--flags", help="ozone_tune recipe as one quoted string (also the SWEEP base recipe)")
    g.add_argument("--recipes", help="text file, one ozone_tune flag-string per line (# comments / blanks skipped)")
    ap.add_argument("--stats", default="dnb_ref_stats.json")
    ap.add_argument("--target", type=float, default=-14.0, help="grade target LUFS (put the same in --flags --lufs)")
    ap.add_argument("--score-lufs", type=float, default=mg.LOUD_AIM,
                    help="soft-score loudness AIM -- matches master_grade's own --score-lufs default "
                         "(NOT --target; master_grade.main scores against LOUD_AIM regardless of the grade target)")
    ap.add_argument("--out", default=None, help="candidate wav (single mode: default a temp next to source; "
                    "batch/sweep mode: base path or an existing directory, candidates land at <out-base>_<i>.wav)")
    ap.add_argument("--log", default=None, help="search log (default: <source dir>/master_search.log)")
    ap.add_argument("--sweep-lufs", help='comma-separated ascending LUFS rungs, e.g. "-14,-12,-11,-10,-9" -- '
                    "drive-coupled loudness sweep on top of --flags (mutually exclusive with --recipes)")
    ap.add_argument("--dry-run", action="store_true", help="sweep only: print derived per-rung "
                    "{lufs_rung, maxdrive} without rendering")
    a = ap.parse_args()

    stats = mg.load_stats(a.stats)
    if stats is None:                                # fail loud -- grading with no envelope silently drops gates
        sys.exit(f"ERROR: --stats '{a.stats}' not found (tried as-given, under {HERE}, and by basename).")
    log = a.log or os.path.join(os.path.dirname(a.source), "master_search.log")

    if a.sweep_lufs:
        if a.recipes:
            sys.exit("ERROR: --sweep-lufs is mutually exclusive with --recipes.")
        rungs = [float(x) for x in a.sweep_lufs.split(",")]
        out_base = _out_base(a.source, a.out, "_sweep")
        results = _sweep(a.source, out_base, a.flags, rungs, stats, a.target, a.score_lufs, log, a.dry_run)
        for r in results:
            print(json.dumps(r))
        if a.dry_run:
            return
        best = max(results, key=lambda c: c["score"])
        print(json.dumps({"best": best, "knee": best["lufs_rung"], "n": len(results)}))
        return

    if a.recipes:
        lines = [ln.strip() for ln in open(a.recipes, encoding="utf-8")]
        lines = [ln for ln in lines if ln and not ln.startswith("#")]
        out_base = _out_base(a.source, a.out, "_try")
        results = []
        for i, flags_str in enumerate(lines, 1):
            cand = run_one(a.source, f"{out_base}_{i}.wav", flags_str, stats, a.target, a.score_lufs, log)
            print(json.dumps(cand))
            results.append(cand)
        best = max(results, key=lambda c: c["score"])
        print(json.dumps({"best": best, "n": len(results)}))
        return

    out = a.out or os.path.join(os.path.dirname(a.source), "_try.wav")
    result = run_one(a.source, out, a.flags, stats, a.target, a.score_lufs, log)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
