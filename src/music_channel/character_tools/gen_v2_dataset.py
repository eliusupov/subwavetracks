"""Generate the v2-LoRA dataset CANDIDATE pool for Mira: ~100 SEEDLESS renders (random each) at her
locked canonical look (bwtgirl + black hair + green eyes + medium breasts, large breasts blend),
~20% face close-ups + ~80% varied body/scene/pose shots, 1024x1024 (SDXL train res). Curate the
on-model ones for kohya. Current bwtgirl LoRA @1.5/CFG7 bootstraps v2.
"""
import os

os.environ.setdefault("HF_HOME", "D:/ai-music/hf-cache")
os.environ.setdefault("HF_HUB_CACHE", "D:/ai-music/hf-cache/hub")
from pathlib import Path

import torch
from diffusers import DPMSolverMultistepScheduler, StableDiffusionXLPipeline
from safetensors.torch import load_file

OUT = Path(r"C:\Users\elius\Documents\projects\youtube-music-channel\output\mira_shorts_pool\lora pool v2\candidates_1p5")
OUT.mkdir(parents=True, exist_ok=True)
LORA = "D:/ai-music/lora/bwtgirl/bwtgirl.safetensors"
QP = "masterpiece, best quality, very aesthetic, absurdres, "
ID = "bwtgirl, 1girl, solo, black hair, green eyes, medium breasts, large breasts, "
NEG = ("nsfw, nudity, overexposed, blown out highlights, high key, washed out, bright, child, loli, underage, "
       "baby face, chibi, multicolored hair, colored hair streaks, six pack, defined abs, "
       "muscular, lowres, bad anatomy, worst quality")

N_FACES, N_BODIES = 20, 80

# --- face close-ups (~20%): cycle angle x expression x light x crop for variety ---
ANGLES = ["front view", "three-quarter view", "three-quarter view from the left", "profile view",
          "looking over shoulder", "slight high angle", "slight low angle", "looking up",
          "head tilt", "looking at viewer"]
EXPR = ["gentle smile", "soft expression", "calm", "shy smile", "soft laugh", "light blush",
        "serene", "content smile", "soft pout", "dreamy"]
LIGHT = ["soft natural light", "golden hour", "window light", "warm indoor light", "cool tone",
         "studio light", "rim light", "soft overcast light"]
CROP = ["portrait, close-up, face focus", "headshot, face focus", "upper body, face focus"]
FACES = [f"{CROP[i % len(CROP)]}, {ANGLES[i % len(ANGLES)]}, {EXPR[(i * 3) % len(EXPR)]}, "
         f"{LIGHT[(i * 5) % len(LIGHT)]}" for i in range(N_FACES)]

# --- body shots (~80%): plausible (outfit, scene) pairs x varied pose/framing ---
PAIRS = [
    ("white sundress", "tropical beach"), ("casual hoodie and jeans", "cozy cafe"),
    ("knit sweater", "cozy living room"), ("floral summer dress", "flower park"),
    ("black bikini", "poolside"), ("white blouse and pencil skirt", "modern office"),
    ("athleisure sportswear", "gym"), ("raincoat", "rainy city street"),
    ("elegant evening gown", "ballroom"), ("t-shirt and shorts", "bedroom"),
    ("oversized sweater", "by a large window"), ("casual jacket and skirt", "city street at dusk"),
    ("traditional yukata", "summer festival"), ("winter coat and scarf", "snowy street"),
    ("tank top and jeans", "rooftop at sunset"), ("blouse and skirt", "library"),
    ("hoodie with headphones", "lo-fi room"), ("one-piece swimsuit", "beach"),
    ("running outfit", "park trail"), ("cardigan", "autumn park"),
    ("off-shoulder top and jeans", "urban rooftop"), ("denim jacket and skirt", "street art alley"),
    ("sweater dress", "coffee shop"), ("summer top and skirt", "sunflower field"),
    ("satin slip dress", "dim cocktail bar"), ("casual dress", "rooftop garden"),
    ("hoodie and leggings", "home"), ("blazer and blouse", "city balcony"),
    ("crop sweater and high-waist jeans", "shopping street"), ("kimono", "temple garden"),
    ("sundress", "seaside boardwalk"), ("puffer jacket", "snowy mountain"),
    ("tennis outfit", "tennis court"), ("turtleneck sweater", "cozy reading nook"),
    ("school blouse and skirt", "classroom"), ("bikini top and shorts", "beach"),
    ("long coat", "autumn city street"), ("party dress", "neon-lit room"),
    ("summer blouse", "balcony at golden hour"), ("casual shirt and jeans", "bookstore"),
]
POSES = ["standing, cowboy shot", "sitting, cowboy shot", "leaning, upper body",
         "walking, full body", "sitting on a chair, cowboy shot", "standing, full body",
         "looking over shoulder, cowboy shot", "sitting cross-legged, cowboy shot",
         "from the side, cowboy shot", "hands in pockets, cowboy shot",
         "arms behind back, full body", "stretching, full body"]
B_EXPR = ["soft smile", "gentle smile", "calm", "relaxed", "looking at viewer"]
# Cycle explicit outfit COLORS (NO green -- green eyes were biasing outfits/tints green). Strip any
# built-in color word from the outfit so the cycling color is the only one applied.
COLORS = ["red", "blue", "white", "black", "pink", "yellow", "navy", "beige", "lavender",
          "burgundy", "teal", "orange", "cream", "charcoal", "coral", "sky blue", "maroon",
          "mustard", "powder blue", "rose"]
COLOR_WORDS = {"white", "black", "blue", "red", "floral", "denim"}
BODIES = []
for i in range(N_BODIES):
    outfit, scene = PAIRS[i % len(PAIRS)]
    base = " ".join(w for w in outfit.split() if w not in COLOR_WORDS)
    color = COLORS[(i * 7) % len(COLORS)]
    pose = POSES[(i * 5) % len(POSES)]
    expr = B_EXPR[(i * 2) % len(B_EXPR)]
    BODIES.append(f"{color} {base}, {scene}, {pose}, {expr}")

pipe = StableDiffusionXLPipeline.from_pretrained(
    "stablediffusionapi/wai-nsfw-illustrious-sdxl", torch_dtype=torch.float16,
    use_safetensors=True).to("cuda")
pipe.scheduler = DPMSolverMultistepScheduler.from_config(pipe.scheduler.config, use_karras_sigmas=True)
sd = load_file(LORA)
unet = {k: v for k, v in sd.items() if k.startswith("lora_unet")}
pipe.load_lora_weights(unet, adapter_name="bwt")
pipe.set_adapters(["bwt"], adapter_weights=[1.5])
print(f"loaded bwtgirl @ 1.5 -- {N_FACES} faces + {N_BODIES} bodies, seedless, varied colors", flush=True)

jobs = [("face", v) for v in FACES] + [("body", v) for v in BODIES]
for n, (kind, var) in enumerate(jobs):
    prompt = QP + ID + var + ", detailed face"
    # SEEDLESS: no manual seed -> a fresh random generation each call.
    im = pipe(prompt=prompt, negative_prompt=NEG, width=1024, height=1024,
              num_inference_steps=50, guidance_scale=7.0).images[0]
    fp = OUT / f"{n:03d}_{kind}.png"
    im.save(fp)
    print(f"[{n+1}/{len(jobs)}] WROTE {fp}", flush=True)
print("DONE", flush=True)
