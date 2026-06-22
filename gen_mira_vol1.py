#!/usr/bin/env python
"""Generate 14 DnB tracks for Mira Vol 1: 2 per profile x 7 profiles, random seed."""
import subprocess
import random
import sys
import os
from pathlib import Path

os.environ["PYTHONUTF8"] = "1"

PY_ACE15 = r"D:\ai-music\.venv-ace15\Scripts\python.exe"
REPO = Path(__file__).resolve().parent

profiles = [
    "liquid_dnb",
    "liquid_dnb_more_melody",
    "liquid_dnb_less_melody",
    "liquid_dnb_vocal",
    "liquid_dnb_breakdown",
    "liquid_dnb_psychedelic",
    "liquid_dnb_male_pendulum"
]

out_dir = REPO / "output" / "mira_vol1"
out_dir.mkdir(parents=True, exist_ok=True)

print("Mira Vol 1: 2 tracks x 7 profiles = 14 tracks")
print("Engine: ACE-Step 1.5 (vocals capable)")
print("LoRA: liquid_dnb default @ 0.4 (vocals)")
print(f"Output: {out_dir}/\n")

count = 0
for prof in profiles:
    for i in range(2):
        seed = random.randint(0, 2**31 - 1)
        count += 1
        print(f"[{count:2d}/14] {prof:30s} seed={seed}", flush=True)
        cmd = [
            PY_ACE15,
            str(REPO / "src/music_channel/ace15.py"),
            prof,
            "--seed", str(seed),
            "--out-dir", str(out_dir)
        ]
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        result = subprocess.run(cmd, cwd=str(REPO), env=env)
        if result.returncode != 0:
            print(f"FAILED [{count}] {prof} seed={seed}", file=sys.stderr)
            sys.exit(1)

print(f"\nDONE: {count} tracks in {out_dir}/")
