"""learn_vocal_balance.py -- learn the vocal-to-backing BALANCE envelope from reference masters.

Runs demucs (.venv-demucs) over a folder of references, measures each track's vocal-to-backing
RMS ratio (dB), keeps the ones with a real vocal (demucs_tool's instrumental classifier), and
writes the {mean,std,min,max} ratio envelope into the stats JSON under "vocal_ratio". This is the
genre DEFAULT the vocal-balance gate checks candidates against -- learned once per genre, so every
future track is graded for vocal balance with NO input song. Model loads once (cached), ~12 s/track.

USAGE
  DPY=D:/ai-music/.venv-demucs/Scripts/python.exe
  $DPY learn_vocal_balance.py "D:/ai-music/tuner-workspace/dataset" \
       --extra "D:/ai-music/lossless sources/liquid dnb/01_..._satellites.flac" \
       --stats dnb_ref_stats.json
"""
import argparse
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import demucs_tool as dt


def ratio_for(path):
    stems, sr = dt.separate(path)
    voc, back = stems["vocals"], stems["backing"]
    vdb, bdb = dt._rms_db(voc), dt._rms_db(back)
    vf = dt._voiced_frac(voc, sr)
    ratio = vdb - bdb
    instrumental = ratio < -18.0 or vf < 0.12      # demucs_tool's classifier
    return round(ratio, 2), round(vf, 3), instrumental


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--extra", nargs="*", default=[])
    ap.add_argument("--stats", default="dnb_ref_stats.json")
    a = ap.parse_args()
    files = sorted(glob.glob(os.path.join(a.folder, "*.wav")) +
                   glob.glob(os.path.join(a.folder, "*.flac"))) + list(a.extra)
    ratios = []
    print(f"demucs over {len(files)} refs (learning vocal-to-backing balance)...")
    for f in files:
        try:
            r, vf, instr = ratio_for(f)
            print(f"  {'INSTR' if instr else 'vocal'}  ratio {r:+6.2f}  voiced {vf:.2f}  {os.path.basename(f)[:46]}", flush=True)
            if not instr:
                ratios.append(r)
        except Exception as e:
            print(f"  ERR  {os.path.basename(f)[:46]}: {e}", flush=True)

    v = np.array(ratios, float)
    env = {"mean": round(float(v.mean()), 2), "std": round(float(v.std()), 2),
           "min": round(float(v.min()), 2), "max": round(float(v.max()), 2), "n": len(v)}
    print(f"\nvocal-to-backing ratio envelope (n={len(v)} vocal refs): "
          f"mean {env['mean']} dB  [{env['min']}..{env['max']}]  std {env['std']}")

    sp = os.path.join(HERE, a.stats)
    stats = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
    stats["vocal_ratio"] = env
    json.dump(stats, open(sp, "w"), indent=2)
    print(f"wrote vocal_ratio -> {a.stats}")


if __name__ == "__main__":
    main()
