"""Score AND rank a folder of generated takes against the reference fingerprint.

Scoring and ranking are one workflow: score.py grades a single take on the OBJECTIVE
gate (bpm / key / quality / anti-boring battery) and also returns `centroid_sim` (CLAP
audio<->audio fit to the reference). Ranking is just sorting the scored takes by
`centroid_sim` (best fit first) — exactly what bake.py's write_report does per round.
This is that same step, standalone, for any folder of wavs (e.g. a bake round dir or an
output/<session>/<engine> dir) without re-running a whole bake.

    PY=D:/ai-music/.venv-baker/Scripts/python.exe
    $PY profile_baker/rank_takes.py candidates/baked_kairos_ace15/round_01 \
        [--analysis refs/analysis_kairos.json] [--bpm 174] [--out report.md] [--json]
"""
import argparse
import json
from pathlib import Path

import numpy as np

import score as scoring


def rank(folder: Path, agg: dict, target_bpm: float | None) -> list[dict]:
    wavs = sorted(folder.glob("*.wav")) if folder.is_dir() else [folder]
    if not wavs:
        raise SystemExit(f"[rank] no .wav under {folder}")
    results = [scoring.score_take(str(w), agg, target_bpm) for w in wavs]
    return sorted(results, key=lambda r: -r["centroid_sim"])   # best fit first


def render(ranked: list[dict], folder: Path) -> str:
    mean_csim = round(float(np.mean([r["centroid_sim"] for r in ranked])), 3) if ranked else 0.0
    npass = sum(r["passed"] for r in ranked)
    lines = [f"# Ranked takes — {folder}", "",
             f"gate = objective checks only (bpm/key/quality/not-boring). "
             f"csim = CLAP fit to the reference, ranking-only. "
             f"**{npass}/{len(ranked)}** passed; mean csim **{mean_csim}**.", "",
             "| rank | take | pass | csim (desc) | bpm | key | battery | failed |",
             "|------|------|------|------|-----|-----|---------|--------|"]
    for i, r in enumerate(ranked, 1):
        failed = ", ".join(k for k, v in r["checks"].items() if not v) or "—"
        lines.append(f"| {i} | {r['file'][:30]} | {'PASS' if r['passed'] else 'fail'} "
                     f"| {r['centroid_sim']} | {r['bpm']} | {r['key']} "
                     f"| {r['battery_passed']} | {failed} |")
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", help="dir of takes (or a single wav)")
    ap.add_argument("--analysis", default=None, help="reference analysis json (default refs/analysis.json)")
    ap.add_argument("--bpm", type=float, default=None, help="override target bpm (default = ref midpoint)")
    ap.add_argument("--out", default=None, help="also write the markdown table here")
    ap.add_argument("--json", action="store_true", help="print full per-take JSON too")
    args = ap.parse_args()

    agg = scoring.load_reference(Path(args.analysis) if args.analysis else None)
    ranked = rank(Path(args.folder), agg, args.bpm)
    table = render(ranked, Path(args.folder))
    print(table)
    if args.json:
        print("\n" + json.dumps(ranked, indent=2, default=lambda o: getattr(o, "item", lambda: o)()))
    if args.out:
        Path(args.out).write_text(table, encoding="utf-8")
        print(f"\n[rank] wrote {args.out}")
