"""Background art — one still image via SDXL (local, GPU).

Runs under `D:\\ai-music\\.venv` (diffusers + torch 2.7.1+cu126 already installed).
Generates a single 16:9 still for a music video's looping background. SDXL base
1.0 is fetched to the D: HF cache on first run (per the never-use-C rule).

Usage:
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/art.py \
      --prompt "neon liquid cityscape at night, cinematic" --out output/<ts>/vol1.png [--seed N]
Prints `Wrote <path>`.
"""
import argparse
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from music_channel import cache_env  # noqa: F401  pins HF cache to NVMe (import before model libs)

MODEL = "stabilityai/stable-diffusion-xl-base-1.0"
# 1344x768 is a native SDXL 16:9 bucket; ffmpeg upscales to 1920x1080 at compile.
WIDTH, HEIGHT = 1344, 768
STEPS = 35
GUIDANCE = 7.0
NEGATIVE = ("text, watermark, logo, signature, blurry, lowres, jpeg artifacts, "
            "deformed, ugly, oversaturated, frame, border")


def generate(prompt: str, out: Path, seed: int, *, width: int = WIDTH, height: int = HEIGHT,
             negative: str = NEGATIVE) -> Path:
    import torch
    from diffusers import StableDiffusionXLPipeline

    pipe = StableDiffusionXLPipeline.from_pretrained(
        MODEL, torch_dtype=torch.float16, variant="fp16", use_safetensors=True,
    )
    pipe = pipe.to("cuda")
    pipe.enable_vae_tiling()

    gen = torch.Generator(device="cuda").manual_seed(seed)
    print(f"[art][seed {seed}] {width}x{height} :: {prompt}")
    image = pipe(
        prompt=prompt, negative_prompt=negative,
        width=width, height=height,
        num_inference_steps=STEPS, guidance_scale=GUIDANCE,
        generator=gen,
    ).images[0]

    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=None)
    args = ap.parse_args()

    seed = args.seed if args.seed is not None else random.randint(0, 2**31 - 1)
    out = generate(args.prompt, Path(args.out), seed)
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
