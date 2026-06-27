"""PROTOTYPE — the GOOD AnimateDiff: SD1.5 + AnimateDiff-Lightning.

Why this exists: the SDXL AnimateDiff (animatediff_mira.py) only has the weak `sdxl-beta`
motion adapter -> a slideshow, not motion. The motion modules that actually WORK are SD1.5
(AnimateDiff-Lightning / v3). This probe proves SD1.5 AnimateDiff makes real motion at all.
If it does, the plan is: train an SD1.5 Mira LoRA (her current LoRA is SDXL -> incompatible)
and load it here for real videos of her.

  PY=D:/ai-music/.venv/Scripts/python.exe
  PYTHONPATH=src $PY src/music_channel/animatediff_sd15.py --prompt "1girl ... dancing" --out output/test/ad15.mp4

# ponytail: hardcoded best-known Lightning recipe, T2V only, no LoRA yet. Add --lora once an
# SD1.5 Mira LoRA exists; add IP-Adapter/ControlNet only if the bare engine proves out.
"""
from __future__ import annotations
import music_channel.cache_env  # noqa: F401  pins caches to NVMe — MUST be first
import argparse
import torch
from pathlib import Path
from safetensors.torch import load_file
from huggingface_hub import hf_hub_download
from diffusers import AnimateDiffPipeline, MotionAdapter, EulerDiscreteScheduler
from diffusers.utils import export_to_video

# AnimateDiff-Lightning = ByteDance distill of AnimateDiff v2 (SD1.5). Real motion, 4–8 steps.
LIGHTNING = "ByteDance/AnimateDiff-Lightning"
# SD1.5 anime base (diffusers format, ungated — same host as our WAI SDXL checkpoint).
BASE = "stablediffusionapi/anything-v5"
QUALITY = "masterpiece, best quality, highly detailed, anime"
NEG = ("realistic, photorealistic, 3d, photograph, worst quality, low quality, blurry, "
       "distorted, bad anatomy, deformed, extra limbs, extra fingers, watermark, text, "
       "deformed eyes, crossed eyes, lazy eye")


def build(step: int, base: str):
    dtype = torch.float16
    adapter = MotionAdapter().to("cuda", dtype)
    ckpt = f"animatediff_lightning_{step}step_diffusers.safetensors"
    adapter.load_state_dict(load_file(hf_hub_download(LIGHTNING, ckpt), device="cuda"))
    pipe = AnimateDiffPipeline.from_pretrained(base, motion_adapter=adapter, torch_dtype=dtype)
    pipe.scheduler = EulerDiscreteScheduler.from_config(
        pipe.scheduler.config, timestep_spacing="trailing", beta_schedule="linear")
    pipe.enable_vae_slicing()
    pipe.enable_model_cpu_offload()
    return pipe


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--out", default="output/test/ad15.mp4")
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--step", type=int, default=8, choices=[1, 2, 4, 8])  # 8 = best quality
    ap.add_argument("--frames", type=int, default=16)
    ap.add_argument("--width", type=int, default=512)
    ap.add_argument("--height", type=int, default=768)
    ap.add_argument("--fps", type=int, default=8)
    ap.add_argument("--count", type=int, default=1)
    ap.add_argument("--seed", type=int, default=None)
    a = ap.parse_args()

    pipe = build(a.step, a.base)
    prompt = f"{QUALITY}, {a.prompt}"
    print(f"[ad15] base={a.base} step={a.step} prompt: {prompt}")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    for i in range(a.count):
        seed = a.seed if a.seed is not None else torch.randint(0, 2**31, (1,)).item()
        gen = torch.Generator("cpu").manual_seed(seed)
        frames = pipe(prompt=prompt, negative_prompt=NEG, num_frames=a.frames,
                      guidance_scale=1.0, num_inference_steps=a.step,
                      width=a.width, height=a.height, generator=gen).frames[0]
        p = out if a.count == 1 else out.with_name(f"{out.stem}_{i}{out.suffix}")
        export_to_video(frames, str(p), fps=a.fps)
        print(f"[ad15] wrote {p} (seed {seed})")


if __name__ == "__main__":
    main()
