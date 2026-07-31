"""Render Mira's VERTICAL Shorts hero-image pool (the user picks one to animate for a Vol 1 Short).

Two scenario families, ~half each:
  - SELFIES        : phone-in-hand / arm-up, close/upper-body framing, cozy habitats.
  - OUT AND ABOUT  : walking/standing cowboy shots in her documented habitats (cafe, dusk street,
                     park, golden-hour beach).
Different outfits + cycled outfit COLORS (no green -- green eyes bias). Personality flavor (calm,
warm, dreamy comfort girl) rides the expression/light/pose/outfit slots; identity + bust blend +
recipe are frozen.

`black hair` is REMOVED from the prompt -- the bwtgirl LoRA owns her identity (hair), so we let it.
green eyes + the `medium breasts, large breasts` blend stay (still load-bearing). Recipe: WAI base +
bwtgirl LoRA UNet-only @ 1.5, CFG 7, 50 steps DPM++ 2M Karras, vertical 832x1216, SEEDLESS.

Run in-session background (GPU must be free -- no LLM loaded):
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/character_tools/gen_shorts_pool.py
"""
import os

os.environ.setdefault("HF_HOME", "D:/ai-music/hf-cache")
os.environ.setdefault("HF_HUB_CACHE", "D:/ai-music/hf-cache/hub")
from pathlib import Path

import torch
from diffusers import DPMSolverMultistepScheduler, StableDiffusionXLPipeline
from safetensors.torch import load_file

OUT = Path(r"C:\Users\elius\Documents\projects\youtube-music-channel\output\mira_shorts_pool\lora pool v2\candidates-shorts-events2")
OUT.mkdir(parents=True, exist_ok=True)
LORA = "D:/ai-music/lora/bwtgirl/bwtgirl.safetensors"
W, H, SCALE, CFG, STEPS = 832, 1216, 1.5, 7.0, 50

QP = "masterpiece, best quality, very aesthetic, absurdres, "
# black hair tag back IN the positive (reinforces hair) + green eyes + bust blend (locked canonical).
ID = "bwtgirl, 1girl, solo, black hair, green eyes, medium breasts, large breasts, "
NEG = ("nsfw, nudity, overexposed, blown out highlights, high key, washed out, bright, child, loli, "
       "underage, baby face, chibi, multicolored hair, colored hair streaks, six pack, defined abs, "
       "muscular, lowres, bad anatomy, worst quality")

# Cycled outfit colors (NO green -- green eyes bias). i*7 stride decorrelates color from outfit/scene.
COLORS = ["red", "blue", "white", "black", "pink", "yellow", "navy", "beige", "lavender",
          "burgundy", "teal", "orange", "cream", "charcoal", "coral", "sky blue", "maroon",
          "mustard", "powder blue", "rose"]
COLOR_WORDS = {"white", "black", "blue", "red", "floral", "denim", "green"}

# LOCATION/EVENT-driven scenarios. Each pairs a location/event with an outfit Mira would wear FOR
# THAT OCCASION, drawn straight from her sheet's wardrobe (mira.md "Style"): casual-sporty by
# default (hoodies, athleisure, knit sweaters) + the occasional elegant turn (sundress, evening
# gown), comfortable never fussy -- in her documented habitats. (name, location/event, outfit base).
SCENARIOS = [
    ("morning_run",   "morning run on a park trail at sunrise",            "athletic running outfit"),
    ("gym",           "gym workout session",                               "athleisure sportswear"),
    ("yoga_home",     "yoga at home, sunlit room",                         "athleisure set"),
    ("tennis",        "on a tennis court, sunny day",                      "tennis outfit"),
    ("home_morning",  "cozy morning at home with coffee",                  "oversized knit sweater"),
    ("lazy_bed",      "lazy afternoon in bed, warm light",                 "comfy hoodie"),
    ("kitchen_tea",   "home kitchen making tea, warm light",               "oversized sweater"),
    ("reading_nook",  "reading in a cozy reading nook",                    "cardigan"),
    ("cafe_window",   "coffee at a cozy cafe by the window, afternoon",    "knit sweater and jeans"),
    ("cafe_terrace",  "cafe terrace at golden hour",                       "casual hoodie"),
    ("bookstore",     "browsing a bookstore aisle, warm light",            "cardigan and skirt"),
    ("shopping",      "walking a shopping street, daytime",                "casual sweater and jeans"),
    ("street_dusk",   "quiet city street at dusk, soft neon bokeh",        "casual jacket and jeans"),
    ("rooftop_set",   "rooftop at sunset, city skyline",                   "off-shoulder top and high-waist jeans"),
    ("rooftop_neon",  "city rooftop at night, soft neon",                  "casual jacket"),
    ("beach_golden",  "golden hour walk on the beach",                     "light sundress"),
    ("boardwalk",     "seaside boardwalk at sunset",                       "summer sundress"),
    ("lakeside",      "lakeside at golden hour",                           "flowy sundress"),
    ("flower_park",   "flower park in bloom, spring",                      "summer sundress"),
    ("autumn_park",   "autumn stroll in the park",                         "knit sweater and long coat"),
    ("spring_bench",  "sitting on a park bench in spring",                 "light knit sweater"),
    ("picnic",        "picnic in the park, sunny",                         "casual summer dress"),
    ("snowy_street",  "snowy winter street, cold air",                     "winter coat and scarf"),
    ("balcony_golden","relaxing on a balcony at golden hour",              "oversized cardigan"),
    ("bedroom_sun",   "sunlit bedroom in the morning",                     "loungewear hoodie"),
    ("lofi_room",     "lo-fi room with plants, headphones",                "comfy hoodie"),
    ("train_window",  "window seat on a train, traveling",                 "cozy knit sweater"),
    ("dinner",        "elegant dinner at a restaurant, evening",           "elegant evening gown"),
    ("cocktail_bar",  "cocktail bar, dim warm lighting",                   "satin cocktail dress"),
    ("gala",          "evening gala event",                                "elegant evening gown"),
]

# Framing + pose mix (NO phone/selfie). Cozy/indoor lean portrait/upper-body; active/event lean
# cowboy/full body. EXPR cycles her default warm expressions.
FRAMING = ["upper body", "cowboy shot", "portrait, upper body", "full body", "cowboy shot",
           "upper body"]
POSES = ["standing", "sitting", "leaning", "walking", "looking over shoulder", "hands in pockets",
         "sitting cross-legged", "arms relaxed at sides"]
EXPR = ["gentle smile", "soft smile", "calm, soft warm gaze", "serene", "shy smile", "relaxed, dreamy"]

# SELFIE scenarios: intimate/cozy spots where she'd snap a self-portrait. `selfie` framing +
# `holding phone` (the ONE tag that shows her actually taking the selfie). Outfit fits the spot.
SELFIE_SCENARIOS = [
    ("selfie_bedroom",  "cozy bedroom with plants, warm lamp light",   "oversized knit sweater"),
    ("selfie_morning",  "sunlit bedroom in the morning",               "loungewear hoodie"),
    ("selfie_mirror",   "bedroom mirror, soft light",                  "casual top and jeans"),
    ("selfie_cafe",     "cozy cafe by a window, afternoon",            "casual hoodie"),
    ("selfie_lofi",     "lo-fi room with plants, headphones",          "comfy hoodie"),
    ("selfie_rooftop",  "rooftop at golden hour, city skyline",        "off-shoulder top"),
    ("selfie_beach",    "tropical beach, golden hour",                 "light sundress"),
    ("selfie_car",      "car passenger seat, soft daylight",           "cozy sweater"),
    ("selfie_balcony",  "balcony at sunset",                           "oversized cardigan"),
    ("selfie_gym",      "gym mirror after a workout",                  "athleisure sportswear"),
    ("selfie_park",     "autumn park, soft light",                     "knit sweater and coat"),
    ("selfie_cocktail", "dim cocktail bar",                            "satin cocktail dress"),
]

jobs = []
for i, (name, scene, outfit) in enumerate(SCENARIOS):
    color = COLORS[(i * 7) % len(COLORS)]
    base = " ".join(w for w in outfit.split() if w not in COLOR_WORDS)
    framing = FRAMING[i % len(FRAMING)]
    pose = POSES[(i * 3) % len(POSES)]
    expr = EXPR[(i * 2) % len(EXPR)]
    var = f"{framing}, {pose}, {expr}, {color} {base}, {scene}, soft natural lighting"
    jobs.append((name, var))
for j, (name, scene, outfit) in enumerate(SELFIE_SCENARIOS):
    color = COLORS[((j + 2) * 7) % len(COLORS)]
    base = " ".join(w for w in outfit.split() if w not in COLOR_WORDS)
    expr = EXPR[(j * 2) % len(EXPR)]
    var = f"selfie, holding phone, upper body, {expr}, {color} {base}, {scene}, soft natural lighting"
    jobs.append((name, var))

pipe = StableDiffusionXLPipeline.from_pretrained(
    "stablediffusionapi/wai-nsfw-illustrious-sdxl", torch_dtype=torch.float16,
    use_safetensors=True).to("cuda")
pipe.scheduler = DPMSolverMultistepScheduler.from_config(pipe.scheduler.config, use_karras_sigmas=True)
sd = load_file(LORA)
unet = {k: v for k, v in sd.items() if k.startswith("lora_unet")}
pipe.load_lora_weights(unet, adapter_name="bwt")
pipe.set_adapters(["bwt"], adapter_weights=[SCALE])
print(f"loaded bwtgirl @ {SCALE} -- {len(jobs)} location/event scenarios, vertical {W}x{H}, seedless", flush=True)

for n, (name, var) in enumerate(jobs):
    prompt = QP + ID + var + ", detailed face"
    im = pipe(prompt=prompt, negative_prompt=NEG, width=W, height=H,
              num_inference_steps=STEPS, guidance_scale=CFG).images[0]
    fp = OUT / f"{n:02d}_{name}.png"
    im.save(fp)
    print(f"[{n+1}/{len(jobs)}] WROTE {fp}", flush=True)
print("DONE", flush=True)
