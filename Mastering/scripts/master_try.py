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
"""
import os, sys, json, shlex, argparse, datetime
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ozone_tune as oz
import master_grade as mg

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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--flags", help="ozone_tune recipe as one quoted string")
    g.add_argument("--recipes", help="text file, one ozone_tune flag-string per line (# comments / blanks skipped)")
    ap.add_argument("--stats", default="dnb_ref_stats.json")
    ap.add_argument("--target", type=float, default=-14.0, help="grade target LUFS (put the same in --flags --lufs)")
    ap.add_argument("--score-lufs", type=float, default=mg.LOUD_AIM,
                    help="soft-score loudness AIM -- matches master_grade's own --score-lufs default "
                         "(NOT --target; master_grade.main scores against LOUD_AIM regardless of the grade target)")
    ap.add_argument("--out", default=None, help="candidate wav (single mode: default a temp next to source; "
                    "batch mode: base path or an existing directory, candidates land at <out-base>_<i>.wav)")
    ap.add_argument("--log", default=None, help="search log (default: <source dir>/master_search.log)")
    a = ap.parse_args()

    stats = mg.load_stats(a.stats)
    if stats is None:                                # fail loud -- grading with no envelope silently drops gates
        sys.exit(f"ERROR: --stats '{a.stats}' not found (tried as-given, under {HERE}, and by basename).")
    log = a.log or os.path.join(os.path.dirname(a.source), "master_search.log")

    if a.recipes:
        lines = [ln.strip() for ln in open(a.recipes, encoding="utf-8")]
        lines = [ln for ln in lines if ln and not ln.startswith("#")]
        if a.out and os.path.isdir(a.out):
            out_base = os.path.join(a.out, "_try")
        else:
            out_base = a.out or os.path.join(os.path.dirname(a.source), "_try")
            out_base = out_base[:-4] if out_base.lower().endswith(".wav") else out_base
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
