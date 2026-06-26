"""Assemble a combined run_full_flow --reuse-report from per-source remix reports.

For each of the given source slices (in the order given = mix order), pick that
source's best take (highest rank_score) and emit ONE combined report whose takes are
ordered by mix position. rank_score is rewritten descending by mix index so
run_full_flow's (passed, rank_score) sort preserves mix order; the real PQ/CE are kept
under score for reference. Usage:

    python src/music_channel/build_combined_report.py --out <path.md> --src <wav> [--src <wav> ...]
"""
import argparse
import json
import re
from pathlib import Path

# Mirror remix.py's workspace layout: per-source reports live on D: under output/remix.
REPORTS = Path(__file__).resolve().parents[2] / "output" / "remix" / "reports"


def batch_name(src: str) -> str:
    return re.sub(r"\W+", "_", Path(src).stem)[-24:].strip("_") or "input"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="combined .md path (sibling .json written too)")
    ap.add_argument("--src", action="append", required=True, help="source slice (mix order)")
    args = ap.parse_args()

    n = len(args.src)
    takes = []
    for i, src in enumerate(args.src):
        name = batch_name(src)
        rep = REPORTS / f"{name}.json"
        data = json.loads(rep.read_text(encoding="utf-8"))
        best = max(data["takes"], key=lambda t: t["score"].get("rank_score", -1))
        if not Path(best["path"]).exists():
            raise SystemExit(f"missing winner file: {best['path']}")
        sc = dict(best["score"])
        sc["passed"] = True                 # it's the chosen winner regardless of gate
        sc["rank_score"] = float(n - i)     # descending by mix index -> sort yields mix order
        takes.append({"file": best["file"], "path": best["path"],
                      "seed": best["seed"], "score": sc,
                      "source": Path(src).name})
        print(f"{i+1:2d}. {Path(src).name:48s} -> {best['file']}  "
              f"(PQ {best['score']['PQ']} CE {best['score']['CE']})")

    out_md = Path(args.out)
    out_json = out_md.with_suffix(".json")
    out_json.write_text(json.dumps({"name": out_md.stem, "mode": "vol2-combined",
                                    "takes": takes}, indent=2), encoding="utf-8")
    lines = [f"# {out_md.stem}", "", f"{n} tracks, mix order. Best-of-2 per source.", "",
             "| # | source | take | PQ | CE |", "|---|--------|------|----|----|"]
    for i, t in enumerate(takes):
        lines.append(f"| {i+1} | {t['source']} | {t['file'][:40]} | "
                     f"{t['score']['PQ']} | {t['score']['CE']} |")
    out_md.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n[combined] wrote {out_md} ({n} tracks)")


if __name__ == "__main__":
    main()
