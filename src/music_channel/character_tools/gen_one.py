"""Render ONE image with Mira's locked recipe (WAI + bwtgirl LoRA loaded UNet-only @ 1.5, CFG 7,
50 steps DPM++ 2M Karras, vertical 832x1216). Single scenario, single image -- for quick pasteable
one-offs. This is the SAME path gen_shorts_pool.py uses, NOT art.py --engine wai (that one loads no
LoRA and hardcodes CFG 8 -- off-recipe for Mira).

  D:/ai-music/.venv/Scripts/python.exe src/music_channel/character_tools/gen_one.py --prompt "<full prompt>" --out "<path.png>"

Optional: --negative "<extra terms>" (APPENDED to the default guard)  --scale 1.5  --cfg 7  --steps 50
          --w 832 --h 1216  --seed N (omit=random)  --count N.
--character <name> pulls her LoRA path + scale + cfg + steps from docs/characters/<name>.md (her locked
recipe) as the defaults -- so the LoRA tracks her sheet instead of the hardcoded bwtgirl path. Any
explicit flag (--scale/--cfg/--steps) still overrides the recipe. Without --character it falls back
to the bwtgirl defaults below. You still put the trigger (`bwtgirl`) + her tags in --prompt yourself.
GPU must be FREE (no LM Studio model loaded, no other render running) -- this loads the full WAI pipe.
"""
import argparse
import os
import sys

os.environ.setdefault("HF_HOME", "D:/ai-music/hf-cache")
os.environ.setdefault("HF_HUB_CACHE", "D:/ai-music/hf-cache/hub")
from pathlib import Path

import torch
from diffusers import DPMSolverMultistepScheduler, StableDiffusionXLPipeline
from safetensors.torch import load_file

LORA_DEFAULT = "D:/ai-music/lora/bwtgirl/bwtgirl.safetensors"
DEFAULT_NEG = ("nsfw, nudity, overexposed, blown out highlights, high key, washed out, bright, "
               "child, loli, underage, baby face, chibi, multicolored hair, colored hair streaks, "
               "six pack, defined abs, muscular, lowres, bad anatomy, worst quality")

ap = argparse.ArgumentParser()
ap.add_argument("--prompt", required=True)
ap.add_argument("--neg", "--negative", dest="neg_extra", default="",
                help="extra negative terms, APPENDED to the default negative (not a replacement)")
ap.add_argument("--out", required=True)
ap.add_argument("--character", help="pull lora_path/scale/cfg/steps from docs/characters/<name>.md")
ap.add_argument("--scale", type=float, default=None)
ap.add_argument("--cfg", type=float, default=None)
ap.add_argument("--steps", type=int, default=None)
ap.add_argument("--w", type=int, default=832)
ap.add_argument("--h", type=int, default=1216)
ap.add_argument("--seed", type=int, default=None)
ap.add_argument("--count", type=int, default=1, help="how many images (seedless = each random)")
a = ap.parse_args()

# Resolve LoRA + recipe: explicit flag > character recipe (her sheet) > hardcoded bwtgirl defaults.
recipe = {}
if a.character:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
    from music_channel import characters
    recipe = characters.render_recipe(a.character)
    if not recipe.get("lora_path"):
        ap.error(f"--character {a.character} has no lora_path in its sheet")
lora = recipe.get("lora_path", LORA_DEFAULT)
scale = a.scale if a.scale is not None else recipe.get("lora_scale", 1.5)
cfg = a.cfg if a.cfg is not None else recipe.get("cfg", 7.0)
steps = a.steps if a.steps is not None else recipe.get("steps", 50)
# --negative APPENDS to the default guard (keeps overexposed/anatomy/etc.), never replaces it.
neg = DEFAULT_NEG if not a.neg_extra else f"{DEFAULT_NEG}, {a.neg_extra}"

pipe = StableDiffusionXLPipeline.from_pretrained(
    "stablediffusionapi/wai-nsfw-illustrious-sdxl", torch_dtype=torch.float16,
    use_safetensors=True).to("cuda")
pipe.scheduler = DPMSolverMultistepScheduler.from_config(pipe.scheduler.config, use_karras_sigmas=True)
sd = load_file(lora)
unet = {k: v for k, v in sd.items() if k.startswith("lora_unet")}
pipe.load_lora_weights(unet, adapter_name="char")
pipe.set_adapters(["char"], adapter_weights=[scale])
who = a.character or "bwtgirl"
print(f"loaded {who} @ {scale}  cfg={cfg} steps={steps} {a.w}x{a.h}  <- {lora}", flush=True)

base = Path(a.out)
base.parent.mkdir(parents=True, exist_ok=True)
for i in range(a.count):
    # seedless => fresh random each call; if --seed given, step it so the N images still differ.
    gen = None if a.seed is None else torch.Generator(device="cuda").manual_seed(a.seed + i)
    img = pipe(prompt=a.prompt, negative_prompt=neg, width=a.w, height=a.h,
               num_inference_steps=steps, guidance_scale=cfg, generator=gen).images[0]
    out = base if a.count == 1 else base.with_name(f"{base.stem}_{i:02d}{base.suffix}")
    img.save(out)
    print(f"[{i + 1}/{a.count}] WROTE {out}", flush=True)
