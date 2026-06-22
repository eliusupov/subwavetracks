"""One-off LoRA-scale sweep for the base vaporwave profile.

Loads ACE + the vaporwave LoRA ONCE, then renders N tracks per scale, changing
only the LoRA scale between renders (set_lora_scale, no model reload). Random seed
per track. Files renamed to vaporwave_s<scale>_<seed>.wav so the scale is in the name.
"""
import random
import sys
import time
from pathlib import Path

# Repo src pinned absolutely (output/ is a junction to D:, so __file__-relative
# resolution would follow the junction and miss the repo root).
sys.path.insert(0, r"C:\Users\elius\Documents\projects\youtube-music-channel\src")
from music_channel.ace15 import init_models, generate_one, DEFAULT_LORA
from music_channel.profiles import load_genre, lora_for

SCALES = [0.4, 0.401, 0.403, 0.405, 0.407, 0.409,
          0.411, 0.413, 0.415, 0.417, 0.419, 0.421]
PER_SCALE = 2
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)

genre = load_genre("vaporwave")
lora_path, _ = lora_for(genre)
lora_path = lora_path or DEFAULT_LORA

print(f"[sweep] loading ACE once with LoRA {lora_path} (initial scale {SCALES[0]})", flush=True)
dit, llm = init_models(lora_path=lora_path, lora_scale=SCALES[0])

total = len(SCALES) * PER_SCALE
done = 0
t0 = time.time()
for scale in SCALES:
    print(f"[sweep] set_lora_scale -> {scale}: {dit.set_lora_scale(scale)}", flush=True)
    for _ in range(PER_SCALE):
        seed = random.randint(0, 2**31 - 1)
        out = generate_one(dit, llm, genre, "[Instrumental]", OUT, seed)
        tag = f"{scale}".replace(".", "p")
        dst = out.with_name(f"vaporwave_s{tag}_{seed}.wav")
        out.replace(dst)
        done += 1
        el = time.time() - t0
        eta = el / done * (total - done)
        print(f"Wrote {dst}  [{done}/{total}]  elapsed {el/60:.1f}m  eta {eta/60:.1f}m", flush=True)

print(f"=== SWEEP DONE {done}/{total} in {(time.time()-t0)/60:.1f}m ===", flush=True)
