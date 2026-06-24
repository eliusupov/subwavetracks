#!/usr/bin/env python
"""Generate a Mira volume: N instrumental + N vocal tracks per profile via ACE-Step 1.5.

Per-kind LoRA split (the project's chosen sweet spots):
  - instrumental: yaml `lora.scale` (0.353) via --instrumental flag
  - vocal:        0.403 via ALLOW_VOCALS=1 env + --lora-scale

Usage:
  D:/ai-music/.venv-ace15/Scripts/python.exe gen_mira_vol1.py [--instr N] [--vocal N] [--out-dir DIR]
"""
import argparse
import os
import random
import subprocess
import sys
from pathlib import Path

os.environ["PYTHONUTF8"] = "1"

PY_ACE15 = r"D:\ai-music\.venv-ace15\Scripts\python.exe"
REPO = Path(__file__).resolve().parent
ACE15 = str(REPO / "src/music_channel/ace15.py")

# All 8 liquid-DnB profiles. Each gets BOTH instrumental and vocal takes — the
# male profiles (pendulum/chester) shine on vocals; the rest carry the inherited
# female voice. Instrumental takes work for every profile.
PROFILES = [
    "liquid_dnb",
    "liquid_dnb_more_melody",
    "liquid_dnb_less_melody",
    "liquid_dnb_breakdown",
    "liquid_dnb_psychedelic",
    "liquid_dnb_vocal",
    "liquid_dnb_male_pendulum",
    "liquid_dnb_male_chester",
]

VOCAL_LORA_SCALE = 0.403   # vocal sweet spot (instrumental uses yaml lora.scale = 0.353)


def run_take(profile: str, kind: str, seed: int, out_dir: Path, idx: int, total: int, no_lora: bool = False) -> bool:
    cmd = [PY_ACE15, ACE15, profile, "--seed", str(seed), "--out-dir", str(out_dir)]
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    if kind == "instrumental":
        cmd.append("--instrumental")                       # force instrumental @ yaml scale (0.353)
        if no_lora:
            cmd.append("--no-lora")                        # base DiT only
    else:
        env["ALLOW_VOCALS"] = "1"                          # let the profile sing
        if no_lora:
            cmd.append("--no-lora")                        # base DiT only (overrides scale)
        else:
            cmd += ["--lora-scale", str(VOCAL_LORA_SCALE)] # vocal sweet spot 0.403
    print(f"[{idx:2d}/{total}] {profile:28s} {kind:12s} seed={seed}", flush=True)
    return subprocess.run(cmd, cwd=str(REPO), env=env).returncode == 0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--instr", type=int, default=2, help="instrumental takes per profile")
    ap.add_argument("--vocal", type=int, default=2, help="vocal takes per profile")
    ap.add_argument("--out-dir", default="output/mira_vol1")
    ap.add_argument("--no-lora", action="store_true", help="disable the style LoRA (base DiT only) for ALL takes")
    args = ap.parse_args()

    out_dir = REPO / args.out_dir
    instr_dir = out_dir / "instrumental"
    vocal_dir = out_dir / "vocal"
    instr_dir.mkdir(parents=True, exist_ok=True)
    vocal_dir.mkdir(parents=True, exist_ok=True)

    total = len(PROFILES) * (args.instr + args.vocal)
    print(f"Mira volume: {args.instr} instr + {args.vocal} vocal x {len(PROFILES)} profiles = {total} tracks")
    if args.no_lora:
        print("LoRA: DISABLED (base DiT only) for all takes")
    else:
        print(f"Instrumental LoRA: yaml (0.353)  |  Vocal LoRA: {VOCAL_LORA_SCALE}")
    print(f"Output: {out_dir}/ (instrumental/ + vocal/)\n")

    def have(d: Path, profile: str) -> int:
        # count existing takes for this profile/kind (refill respects user-curated keepers).
        # Match EXACTLY `<profile>_<seed>.wav` (seed = digits) — a plain `{profile}_*` glob
        # would over-count, since the base name "liquid_dnb" is a prefix of every fork
        # ("liquid_dnb_more_melody_123.wav" etc.).
        import re
        pat = re.compile(rf"^{re.escape(profile)}_\d+\.wav$")
        return sum(1 for f in d.glob("*.wav") if pat.match(f.name))

    idx = 0
    for profile in PROFILES:
        for d, kind, target in ((instr_dir, "instrumental", args.instr), (vocal_dir, "vocal", args.vocal)):
            need = max(0, target - have(d, profile))
            for _ in range(need):
                idx += 1
                if not run_take(profile, kind, random.randint(0, 2**31 - 1), d, idx, total, no_lora=args.no_lora):
                    print(f"FAILED [{idx}] {profile} {kind}", file=sys.stderr)
                    sys.exit(1)

    print(f"\nDONE -> {out_dir}/ (instrumental/ + vocal/)")


if __name__ == "__main__":
    main()
