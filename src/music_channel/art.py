"""Background art — one still image via FLUX.1-dev or SDXL, + Real-ESRGAN upscale (local, GPU).

Runs under `D:\\ai-music\\.venv`. Generates a single 16:9 still for a music video's
looping background. Two selectable engines (`--engine`), both finished with the same
Real-ESRGAN upscale pass:

- **flux** (default) -- FLUX.1-dev (Black Forest Labs, 12B rectified-flow transformer),
  the highest-quality locally-runnable open-weight model that still fits the 16GB 4080
  Super: the transformer AND the T5 text encoder (the two multi-GB pieces) are loaded
  as **4-bit NF4** (`bitsandbytes` via `diffusers`/`transformers` `BitsAndBytesConfig`),
  so the whole pipeline sits resident on the GPU at once -- no `enable_model_cpu_offload`
  CPU<->GPU shuttling, which was the dominant cost of an earlier fp8-cast +
  offload version of this function (a single image ran past 30 minutes without
  finishing; the NF4 version does the same job, steps included, in under a minute).
  Renders at **1920x1088** (`FLUX_WIDTH`/`FLUX_HEIGHT`, full-HD-class, bigger than
  sdxl's shared 1344x768 default) so more real detail is generated pre-upscale instead
  of relying on Real-ESRGAN to invent it from a smaller canvas, and at `FLUX_STEPS=50`
  (up from 1344x768/28 steps) -- both bumped once the NF4 fix made the extra time
  budget affordable. `true_cfg_scale=4.0` -- FLUX.1-dev's default guidance is
  distillation-baked into a single forward pass per step (that's the "dev" speed
  advantage over classic CFG's two passes), but that distilled guidance has no concept
  of `negative_prompt`; a quick test at `true_cfg_scale=1.0` confirmed it's needed here,
  not just theoretical -- a neon-cityscape prompt rendered garbled pseudo-text on
  every sign with no negative-prompt enforcement. `true_cfg_scale>1` restores it at a
  real but now-affordable 2x per-step cost (the GPU-resident NF4 setup, not the CFG
  pass count, was the actual bottleneck before). Gated HF repo: the account behind
  `HF_TOKEN` must accept its license at
  https://huggingface.co/black-forest-labs/FLUX.1-dev once before this will download.
  Its license lets you use Outputs (the generated images) for any purpose including
  commercial -- the non-commercial restriction is on the model weights/usage itself,
  not on what you do with what it generates.
- **sdxl** -- the original DreamShaper XL base + official SDXL refiner two-stage
  "ensemble of expert denoisers" pipeline. Faster, smaller download, ungated.

Either engine's output then goes through a Real-ESRGAN x4 upscale (`spandrel` + the
`Comfy-Org/Real-ESRGAN_repackaged` weights, ungated, ~67MB) as a sharpening pass --
deterministic super-resolution rather than a second generative denoise, so it adds
clarity without hallucinating new content. The final image is saved at the
upscaled (4x) resolution; downstream consumers (`video.py`'s ffmpeg scale,
`cover_art.py`'s PIL resize) already handle arbitrary input resolution, so this
needs no changes on their end.

Usage:
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/art.py \
      --prompt "neon liquid cityscape at night, cinematic" --out output/<ts>/vol1.png \
      [--seed N] [--engine flux|sdxl]
Prints `Wrote <path>`.
"""
import argparse
import gc
import random
import sys
from pathlib import Path

import numpy as np
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Load .env (HF_TOKEN) BEFORE importing the model lib -- FLUX.1-dev is gated.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

from music_channel import cache_env  # noqa: E402, F401  pins HF cache to NVMe (import before model libs)

MODEL_FLUX = "black-forest-labs/FLUX.1-dev"
MODEL_SDXL = "Lykon/dreamshaper-xl-1-0"
REFINER_SDXL = "stabilityai/stable-diffusion-xl-refiner-1.0"
UPSCALE_REPO = "Comfy-Org/Real-ESRGAN_repackaged"
UPSCALE_FILE = "RealESRGAN_x4plus.safetensors"
# 1344x768 is a native FLUX/SDXL 16:9 bucket; ffmpeg upscales to 1920x1080 at compile.
WIDTH, HEIGHT = 1344, 768
# flux gets its own (bigger) default canvas -- more real generated detail pre-upscale,
# not just a bigger SDXL-style "native bucket". 1088 (not 1080) because FLUX needs
# height/width divisible by 16; video.py's own crop/scale to 1920x1080 at compile time
# already absorbs the 8px difference, so this is full-HD in every way that matters.
FLUX_WIDTH, FLUX_HEIGHT = 1920, 1088
FLUX_STEPS = 50
FLUX_GUIDANCE = 3.5         # FLUX.1-dev's own distilled guidance_scale
FLUX_TRUE_CFG_SCALE = 4.0   # >1 activates real negative-prompt CFG (2nd pass/step -- cheap now that
                            # the transformer/T5 are NF4 and GPU-resident, no offload thrashing)
SDXL_STEPS = 35
SDXL_GUIDANCE = 7.0
SDXL_HIGH_NOISE_FRAC = 0.8  # base handles steps [0, 0.8), refiner finishes [0.8, 1.0)
NEGATIVE = ("text, watermark, logo, signature, blurry, lowres, jpeg artifacts, "
            "deformed, ugly, oversaturated, frame, border")


def _upscale(image, device: str = "cuda"):
    """Sharpen + 4x upscale via Real-ESRGAN (spandrel-loaded, no generative re-denoise)."""
    import torch
    from huggingface_hub import hf_hub_download
    from spandrel import ModelLoader
    from PIL import Image

    weights = hf_hub_download(UPSCALE_REPO, UPSCALE_FILE)
    model = ModelLoader(device=device).load_from_file(weights)
    model.eval()

    arr = np.array(image.convert("RGB")).astype(np.float32) / 255.0
    tensor = torch.from_numpy(arr).permute(2, 0, 1).unsqueeze(0).to(device)
    with torch.no_grad():
        out = model(tensor)
    out = out.squeeze(0).clamp(0, 1).mul(255).byte().permute(1, 2, 0).cpu().numpy()

    del model
    gc.collect()
    torch.cuda.empty_cache()
    return Image.fromarray(out)


def _generate_flux(prompt: str, seed: int, width: int, height: int, negative: str):
    import torch
    from diffusers import BitsAndBytesConfig, FluxPipeline, FluxTransformer2DModel
    from transformers import BitsAndBytesConfig as TFBitsAndBytesConfig, T5EncoderModel

    nf4_kwargs = dict(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16)
    transformer = FluxTransformer2DModel.from_pretrained(
        MODEL_FLUX, subfolder="transformer",
        quantization_config=BitsAndBytesConfig(**nf4_kwargs), torch_dtype=torch.bfloat16,
    )
    # T5 (text_encoder_2) is the other multi-GB piece -- 4-bit it too so the whole
    # pipeline fits resident on the GPU at once, no enable_model_cpu_offload() needed.
    text_encoder_2 = T5EncoderModel.from_pretrained(
        MODEL_FLUX, subfolder="text_encoder_2",
        quantization_config=TFBitsAndBytesConfig(**nf4_kwargs), torch_dtype=torch.bfloat16,
    )
    pipe = FluxPipeline.from_pretrained(
        MODEL_FLUX, transformer=transformer, text_encoder_2=text_encoder_2,
        torch_dtype=torch.bfloat16,
    ).to("cuda")

    gen = torch.Generator(device="cuda").manual_seed(seed)
    image = pipe(
        prompt=prompt, negative_prompt=negative, true_cfg_scale=FLUX_TRUE_CFG_SCALE,
        width=width, height=height,
        num_inference_steps=FLUX_STEPS, guidance_scale=FLUX_GUIDANCE,
        generator=gen,
    ).images[0]

    del pipe, transformer, text_encoder_2
    gc.collect()
    torch.cuda.empty_cache()
    return image


def _generate_sdxl(prompt: str, seed: int, width: int, height: int, negative: str):
    import torch
    from diffusers import StableDiffusionXLImg2ImgPipeline, StableDiffusionXLPipeline

    base = StableDiffusionXLPipeline.from_pretrained(
        MODEL_SDXL, torch_dtype=torch.float16, variant="fp16", use_safetensors=True,
    ).to("cuda")
    base.enable_vae_tiling()

    refiner = StableDiffusionXLImg2ImgPipeline.from_pretrained(
        REFINER_SDXL, text_encoder_2=base.text_encoder_2, vae=base.vae,
        torch_dtype=torch.float16, variant="fp16", use_safetensors=True,
    ).to("cuda")
    refiner.enable_vae_tiling()

    gen = torch.Generator(device="cuda").manual_seed(seed)
    latents = base(
        prompt=prompt, negative_prompt=negative,
        width=width, height=height,
        num_inference_steps=SDXL_STEPS, guidance_scale=SDXL_GUIDANCE,
        denoising_end=SDXL_HIGH_NOISE_FRAC, output_type="latent",
        generator=gen,
    ).images
    image = refiner(
        prompt=prompt, negative_prompt=negative,
        num_inference_steps=SDXL_STEPS, denoising_start=SDXL_HIGH_NOISE_FRAC,
        image=latents, generator=gen, guidance_scale=SDXL_GUIDANCE,
    ).images[0]

    del base, refiner
    gc.collect()
    torch.cuda.empty_cache()
    return image


ENGINES = {"flux": _generate_flux, "sdxl": _generate_sdxl}


def generate(prompt: str, out: Path, seed: int, *, width: int | None = None, height: int | None = None,
             negative: str = NEGATIVE, engine: str = "flux") -> Path:
    if engine not in ENGINES:
        raise ValueError(f"engine must be one of {sorted(ENGINES)}, got {engine!r}")
    # no explicit override (e.g. cover_art.py's square ART_SIZE) -> each engine's own default
    if width is None:
        width = FLUX_WIDTH if engine == "flux" else WIDTH
    if height is None:
        height = FLUX_HEIGHT if engine == "flux" else HEIGHT

    print(f"[art][{engine}][seed {seed}] {width}x{height} :: {prompt}")
    image = ENGINES[engine](prompt, seed, width, height, negative)
    image = _upscale(image)

    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--engine", choices=sorted(ENGINES), default="flux")
    args = ap.parse_args()

    seed = args.seed if args.seed is not None else random.randint(0, 2**31 - 1)
    out = generate(args.prompt, Path(args.out), seed, engine=args.engine)
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
