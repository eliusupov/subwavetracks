"""master_try.py -- evaluate ONE candidate recipe for the agent-driven mastering optimizer.

Renders a recipe (ozone_tune flags) then scores it (master_grade soft score), returns JSON
{score, worst, pass, recipe, out} and appends a line to a search log. The AI agent PROPOSES the
flags (reasoning from the previous candidate's `worst` list); this evaluates them objectively.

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
"""
import os, sys, json, subprocess, shlex, argparse, datetime
HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
TUNE = os.path.join(HERE, "ozone_tune.py")
GRADE = os.path.join(HERE, "master_grade.py")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("--flags", required=True, help="ozone_tune recipe as one quoted string")
    ap.add_argument("--stats", default="dnb_ref_stats.json")
    ap.add_argument("--target", type=float, default=-14.0, help="score target LUFS (put the same in --flags --lufs)")
    ap.add_argument("--out", default=None, help="candidate wav (default: a temp next to source)")
    ap.add_argument("--log", default=None, help="search log (default: <source dir>/master_search.log)")
    a = ap.parse_args()

    out = a.out or os.path.join(os.path.dirname(a.source), "_try.wav")
    subprocess.run([PY, TUNE, a.source, out, *shlex.split(a.flags)], check=True, capture_output=True)
    r = subprocess.run([PY, GRADE, out, "--stats", a.stats, "--score", "--target-lufs", str(a.target)],
                       capture_output=True, text=True)
    sc = json.loads(r.stdout.strip().splitlines()[-1])
    result = {"score": sc["score"], "worst": sc["worst"], "pass": sc["pass"], "recipe": a.flags, "out": out}

    log = a.log or os.path.join(os.path.dirname(a.source), "master_search.log")
    with open(log, "a", encoding="utf-8") as f:
        f.write(f"{datetime.datetime.now():%H:%M:%S}\t{sc['score']:>5}\t{a.flags}\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
