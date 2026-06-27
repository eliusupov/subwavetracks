"""PROTOTYPE — AnimateDiff-SDXL I2V experiment for a character girl (Mira).

Alternative to Wan (animate_cover.py): AnimateDiff layers a motion module on the SAME
WAI-Illustrious SDXL checkpoint we render Mira's stills with, so it can load HER trained
`bwtgirl` LoRA UNet-only — far better identity than Wan's single-latent lock, natively anime.

Reality check (read before judging output): plain AnimateDiff-SDXL is TEXT-TO-VIDEO. It
re-generates Mira from her LoRA + prompt; it does NOT pixel-lock an input still like Wan.
Biasing it toward a specific image needs an IP-Adapter (a follow-up). This script is the
base T2V smoke test: does AnimateDiff render her moving, as herself, clean anime?

# ponytail: prototype. One model, hardcoded recipe pulled from her sheet, mp4 out. No CLI
# zoo, no batching beyond --count, no IP-Adapter yet — add those once the base proves out.

  PY=D:/ai-music/.venv/Scripts/python.exe
  $PY src/music_channel/animatediff_mira.py --prompt "<motion>" --out output/test/mira_ad.mp4
"""
from __future__ import annotations
import music_channel.cache_env  # noqa: F401  pins caches to NVMe — MUST be first
import argparse
import torch
from pathlib import Path
from PIL import Image
from safetensors.torch import load_file
from diffusers import AnimateDiffSDXLPipeline, MotionAdapter, DDIMScheduler, AutoencoderKL
from diffusers.utils import export_to_video
from music_channel import characters as C

WAI = "stablediffusionapi/wai-nsfw-illustrious-sdxl"
ADAPTER = "guoyww/animatediff-motion-adapter-sdxl-beta"
# Always-on quality prefix (matches art.py _run_anime) + her negative defaults.
QUALITY = "masterpiece, best quality, very aesthetic, absurdres"
NEG = ("realistic, photorealistic, 3d render, photograph, real person, distorted anatomy, "
       "bad anatomy, deformed hands, extra limbs, extra fingers, blurry, low quality, "
       "flickering, deformed eyes, distorted eyes, crossed eyes, lazy eye, melting eyes, "
       "child, loli, underage, chibi, six pack, defined abs, muscular, worst quality")


def build(character: str, ip_scale: float = 0.0):
    rec = C.render_recipe(character)
    adapter = MotionAdapter.from_pretrained(ADAPTER, torch_dtype=torch.float16)
    # SDXL's stock VAE NaNs/dtype-errors in fp16 — the fp16-fix VAE is the standard cure.
    vae = AutoencoderKL.from_pretrained("madebyollin/sdxl-vae-fp16-fix", torch_dtype=torch.float16)
    pipe = AnimateDiffSDXLPipeline.from_pretrained(
        WAI, motion_adapter=adapter, vae=vae, torch_dtype=torch.float16)
    pipe.scheduler = DDIMScheduler.from_config(
        pipe.scheduler.config, beta_schedule="linear", clip_sample=False,
        timestep_spacing="linspace", steps_offset=1)
    # Her LoRA, UNet-only (kohya SDXL LoRA w/ trained TE crashes diffusers — same rule as art.py).
    if rec.get("lora_path"):
        sd = load_file(rec["lora_path"])
        unet = {k: v for k, v in sd.items() if k.startswith("lora_unet")}
        pipe.load_lora_weights(unet, adapter_name="char")
        pipe.set_adapters("char", [rec.get("lora_scale", 1.0)])
        print(f"[ad] char LoRA UNet-only @ {rec.get('lora_scale')} "
              f"({len(unet)}/{len(sd)} keys)")
    # IP-Adapter = image conditioning. Plain AnimateDiff is T2V; without this every frame is a
    # fresh independent render (the slideshow). Pointing it at the still pulls all frames toward
    # ONE reference -> kills inter-frame drift AND makes it OUR image, not a new Mira.
    if ip_scale > 0:
        pipe.load_ip_adapter("h94/IP-Adapter", subfolder="sdxl_models",
                             weight_name="ip-adapter_sdxl.safetensors")
        pipe.set_ip_adapter_scale(ip_scale)
        print(f"[ad] IP-Adapter @ {ip_scale}")
    pipe.enable_model_cpu_offload()  # 16 GB: offload + VAE slicing or it OOMs at 16 frames
    pipe.enable_vae_slicing()
    return pipe, rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--character", default="mira")
    ap.add_argument("--prompt", required=True, help="motion + scene clause; trigger/identity auto-added")
    ap.add_argument("--out", default="output/test/mira_ad.mp4")
    ap.add_argument("--frames", type=int, default=16)   # SDXL-beta is trained at 16
    ap.add_argument("--steps", type=int, default=25)
    ap.add_argument("--cfg", type=float, default=7.0)
    ap.add_argument("--width", type=int, default=768)
    ap.add_argument("--height", type=int, default=1024)
    ap.add_argument("--fps", type=int, default=8)
    ap.add_argument("--count", type=int, default=1)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--image", default=None, help="IP-Adapter reference still (the image to animate)")
    ap.add_argument("--ip-scale", type=float, default=0.0, help="IP-Adapter strength, e.g. 0.7")
    a = ap.parse_args()

    ip_img = Image.open(a.image).convert("RGB") if a.image else None
    pipe, _ = build(a.character, ip_scale=a.ip_scale if ip_img else 0.0)
    tags = C.image_tags(a.character).strip('"')
    ident = "bwtgirl, 1girl, solo, black hair, green eyes, medium breasts, large breasts"
    prompt = f"{QUALITY}, {ident}, {a.prompt}, detailed face" + (f", {tags}" if tags else "")
    print(f"[ad] prompt: {prompt}")

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    extra = {"ip_adapter_image": ip_img} if ip_img and a.ip_scale > 0 else {}
    for i in range(a.count):
        seed = a.seed if a.seed is not None else torch.randint(0, 2**31, (1,)).item()
        gen = torch.Generator("cpu").manual_seed(seed)
        frames = pipe(prompt=prompt, negative_prompt=NEG, num_frames=a.frames,
                      num_inference_steps=a.steps, guidance_scale=a.cfg,
                      width=a.width, height=a.height, generator=gen, **extra).frames[0]
        p = out if a.count == 1 else out.with_name(f"{out.stem}_{i}{out.suffix}")
        export_to_video(frames, str(p), fps=a.fps)
        print(f"[ad] wrote {p} (seed {seed})")


if __name__ == "__main__":
    main()
