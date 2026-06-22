#!/usr/bin/env python
"""One-off: generate N vocal takes of a single profile in ONE process.

Loads the lyric LLM once (writes N distinct lyric sets), unloads it, loads ACE
once, then loops generate_one over N seeds -- so models load once, not per take.
Run under .venv-ace15.
"""
import os
import sys

os.environ["PYTHONUTF8"] = "1"
os.environ["ALLOW_VOCALS"] = "1"   # let the profile sing (per-run escape hatch)
# ACE logs emoji (✅) on LoRA load; cp1252 stdout can't encode them when piped to a file.
# Reconfigure here (PYTHONUTF8 set above is too late for the already-started interpreter's stdout).
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import random
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO / "src"))

from music_channel.profiles import load_genre
from music_channel.ace15 import init_models, write_lyrics, generate_one, DEFAULT_LORA

PROFILE = "liquid_dnb_vocal"
N = 7
VOCAL_LORA_SCALE = 0.403
OUT = REPO / "output/mira_vol1/vocal"
OUT.mkdir(parents=True, exist_ok=True)

genre = load_genre(PROFILE)
seeds = [random.randint(0, 2**31 - 1) for _ in range(N)]
# Unique keys -> same genre, distinct seeds, so write_lyrics makes distinct lyrics per take.
genres = {f"{PROFILE}#{i}": genre for i in range(N)}
seed_map = {f"{PROFILE}#{i}": seeds[i] for i in range(N)}

print(f"Generating {N} vocal takes of {PROFILE}", flush=True)
print(f"LoRA scale {VOCAL_LORA_SCALE} | out: {OUT}", flush=True)
print(f"seeds: {seeds}", flush=True)

lyrics = write_lyrics(genres, seed_map)            # lyric LLM: load -> write all -> unload

# Hard guard: the GUI-loaded LLM has an @quant-suffixed id; make ABSOLUTELY sure every LLM is
# unloaded (free the full 16GB) before ACE loads, regardless of how write_lyrics' unload matched.
subprocess.run([r"C:\Users\elius\.lmstudio\bin\lms.exe", "unload", "--all"], capture_output=True)
print("[gen_vocal7] all LLMs unloaded; loading ACE", flush=True)

lora_path = (genre.get("lora") or {}).get("path") or DEFAULT_LORA
dit, llm = init_models(lora_path=lora_path, lora_scale=VOCAL_LORA_SCALE)   # ACE loads once

ok = 0
for i in range(N):
    key = f"{PROFILE}#{i}"
    try:
        out = generate_one(dit, llm, genre, lyrics[key], OUT, seeds[i])
        ok += 1
        print(f"[{i + 1}/{N}] wrote {out}", flush=True)
    except Exception as e:
        print(f"[{i + 1}/{N}] FAILED seed={seeds[i]}: {e}", flush=True)

print(f"\nDONE -> {ok}/{N} written to {OUT}", flush=True)
