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
  Renders at **1920x1088** (`FLUX_WIDTH`/`FLUX_HEIGHT`, full-HD; sdxl renders smaller at
  720p 1280x720 to stay near its native bucket and keep its generation VRAM peak low) so
  real detail is generated pre-upscale instead of relying on Real-ESRGAN to invent it
  from a smaller canvas, and at `FLUX_STEPS=30`. `true_cfg_scale=4.0` -- FLUX.1-dev's default guidance is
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
- **sdxl** -- DreamShaper XL base + official SDXL refiner two-stage "ensemble of expert
  denoisers" pipeline. Faster, smaller download, ungated. Good general-purpose photorealistic
  / cinematic style.
- **wai** -- WAI-Illustrious-SDXL v17 (`frankjoshua/waiIllustriousSDXL_v170`).
  Tuned for the "sexy" style; best for auto_cover.py's cover-art QC loop.

It's a single-stage SDXL fine-tune (no refiner -- the generic SDXL refiner
degrades quality on fine-tuned checkpoints) with the UNet **4-bit NF4** quantized via
bitsandbytes (~3.3GB vs ~6.5GB FP16). Same loader, same runner, same pipeline.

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

from music_channel import (
    cache_env,  # noqa: E402, F401  pins HF cache to NVMe (import before model libs)
    characters,  # noqa: E402  personality tags pulled from characters/<name>.md
)

MODEL_FLUX = "black-forest-labs/FLUX.1-dev"
MODEL_SDXL = "Lykon/dreamshaper-xl-1-0"
REFINER_SDXL = "stabilityai/stable-diffusion-xl-refiner-1.0"
# Anime SDXL fine-tune -- NF4-quantized UNet, no refiner, same pipeline
MODEL_WAI = "frankjoshua/waiIllustriousSDXL_v170"    # WAI Illustrious v17 -- strong "sexy" style
# flux-anime: FLUX.1-dev + two LoRAs stacked via PEFT adapter API
LORA_ANIME = "alfredplpl/flux.1-dev-modern-anime-lora"
LORA_ANIME_FILE = "modern-anime-lora_diffusers.safetensors"
LORA_NSFW = "Heartsync/Flux-NSFW-uncensored"
LORA_NSFW_FILE = "lora.safetensors"
# Real-ESRGAN upscaler models (spandrel auto-detects the architecture from the file).
# DEFAULT = anime6b: purpose-built for anime line art, ~3.7x fewer params than the general x4plus
# -> better quality on our anime girls AND faster. 'general' kept for photographic content.
UPSCALE_MODELS = {
    "anime6b": ("ximso/RealESRGAN_x4plus_anime_6B", "RealESRGAN_x4plus_anime_6B.pth"),
    "general": ("Comfy-Org/Real-ESRGAN_repackaged", "RealESRGAN_x4plus.safetensors"),
}
UPSCALE_MODEL = "anime6b"   # project-wide default (override per-run with --upscale-model)
# SDXL renders at 720p 1280x720 (16:9, divisible by 8) -- ~0.92MP, just UNDER SDXL's
# 1024x1024 (~1.05MP) native area, so it sidesteps the duplicated/stretched-subject
# native-bucket artifacts AND keeps the generation-time VRAM peak low (SDXL holds
# base+refiner resident). The tiled Real-ESRGAN x4 pass (capped VRAM regardless of input
# size) then sharpens 1280x720 -> 5120x2880, well above the 1920x1080 video target.
# flux (rectified-flow, no native-bucket limit) renders straight at full-HD 1920x1088 --
# 1088 not 1080 because FLUX needs sizes divisible by 16; video.py's crop/scale to
# 1920x1080 at compile absorbs the 8px difference.
WIDTH, HEIGHT = 1280, 720
FLUX_WIDTH, FLUX_HEIGHT = 1920, 1088
SQUARE_SIZE = 1024  # matches cover_art.py's ART_SIZE -- the cover frame's square art window
# Wide ~4:3 cover illustration (1216x896 == 1.357, divisible by 16 for FLUX, ~1.09MP near
# SDXL's native area). Matches cover_art.py's 65%-width art window aspect so the rendered
# image fills it with no crop. Use via --cover.
COVER_W, COVER_H = 1216, 896
FLUX_STEPS = 30
FLUX_GUIDANCE = 3.5         # FLUX.1-dev's own distilled guidance_scale
FLUX_TRUE_CFG_SCALE = 4.0   # >1 activates real negative-prompt CFG (2nd pass/step -- cheap now that
                            # the transformer/T5 are NF4 and GPU-resident, no offload thrashing)
SDXL_STEPS = 50
SDXL_GUIDANCE = 7.0
SDXL_HIGH_NOISE_FRAC = 0.8  # base handles steps [0, 0.8), refiner finishes [0.8, 1.0)
ANIME_STEPS = 50            # wai: DPM++ 2M Karras, 50 steps per user
WAI_GUIDANCE = 8.0          # wai-specific CFG (kept separate so sdxl/DreamShaper stays at SDXL_GUIDANCE)
# Set by main() when --character names a girl whose sheet carries a render recipe (lora_path[+
# lora_scale]); read by _load_wai() to attach her LoRA UNet-only. Empty => plain wai (default,
# unchanged for cover_art/auto_cover). cfg/steps from the recipe override WAI_GUIDANCE/ANIME_STEPS.
_CHAR_RECIPE: dict = {}
# Set True by main() for --hidiffusion: _load_wai() then patches the UNet (HiDiffusion RAU-Net)
# so wai renders DIRECTLY at --render-res (e.g. 1080x1920) in one pass without duplication --
# the single-pass alternative to the --hires img2img second pass.
_HIDIFFUSION = False
# Animagine XL 3.1 recommended negatives (quality tags + anatomy); applied by _run_sdxl in
# addition to NEGATIVE_CORE. The generic SDXL refiner is NOT used -- it degrades quality on
# fine-tuned checkpoints like Animagine.
SDXL_NEGATIVE_EXTRA = (
    "lowres, (bad), error, fewer, extra, missing, worst quality, jpeg artifacts, "
    "bad quality, watermark, unfinished, displeasing, chromatic aberration, "
    "signature, extra digits, artistic error, username, scan, [abstract]"
)
NEGATIVE_TEXT = "text, watermark, logo, signature"
NEGATIVE_CORE = "blurry, lowres, jpeg artifacts, deformed, ugly, oversaturated, frame, border"
NEGATIVE = f"{NEGATIVE_TEXT}, {NEGATIVE_CORE}"
NEGATIVE_SDXL = f"{NEGATIVE_CORE}, {SDXL_NEGATIVE_EXTRA}"
# Forced on EVERY wai/character render: the non-negotiable SAFETY default for ALL profiles.
# `child, loli` (age, user 2026-06-29) + `nsfw` (user 2026-07-30) -- WAI is NSFW-trained and renders
# explicit output from tame prompts, and every still we ship is brand/YouTube-facing, so it is forced
# here rather than left to each caller's --negative. _fit_negative puts these FIRST and drops tail
# terms, so they survive CLIP's 77-token cap; closed-clothing positives carry the rest.
NEGATIVE_SFW = "nsfw, child, loli"


def _load_upscaler(device: str = "cuda", model: str | None = None):
    """Load the Real-ESRGAN model (spandrel auto-detects the arch). Cheap but worth doing ONCE
    per batch rather than per image -- see _apply_upscale. `model` -> a key of UPSCALE_MODELS
    (default UPSCALE_MODEL = anime6b)."""
    from huggingface_hub import hf_hub_download
    from spandrel import ModelLoader

    repo, fname = UPSCALE_MODELS[model or UPSCALE_MODEL]
    weights = hf_hub_download(repo, fname)
    model = ModelLoader(device=device).load_from_file(weights)
    model.eval()
    return model


UPSCALE_TILE = 512       # input-pixel tile edge; upscale runs per-tile to bound VRAM
UPSCALE_OVERLAP = 32     # input-pixel halo per tile, trimmed after upscaling (hides seams)


def _apply_upscale(model, image, device: str = "cuda"):
    """Sharpen + 4x upscale one image via an already-loaded Real-ESRGAN model (no
    generative re-denoise).

    TILED on purpose: Real-ESRGAN's VRAM scales with the INPUT pixel count, and a
    whole-image forward at 1536x864+ overruns the 16GB 4080 -- on Windows the driver
    then spills VRAM to system RAM and the upscale appears to hang forever (no crash, no
    progress). Tiling caps each forward at UPSCALE_TILE^2 input pixels regardless of the
    full image size, so VRAM is bounded and constant. Tiles carry an UPSCALE_OVERLAP halo
    that is upscaled then trimmed, so the receptive field straddles tile borders and the
    stitched result is visually identical to a single whole-image pass. Frees per-tile GPU
    tensors as it goes; never frees the model."""
    import torch
    from PIL import Image

    scale = int(getattr(model, "scale", 4))
    arr = np.array(image.convert("RGB")).astype(np.float32) / 255.0
    h, w, _ = arr.shape
    out = np.zeros((h * scale, w * scale, 3), dtype=np.uint8)

    for y in range(0, h, UPSCALE_TILE):
        for x in range(0, w, UPSCALE_TILE):
            # input tile + overlap halo (clamped to image bounds)
            x0, y0 = max(0, x - UPSCALE_OVERLAP), max(0, y - UPSCALE_OVERLAP)
            x1, y1 = min(w, x + UPSCALE_TILE + UPSCALE_OVERLAP), min(h, y + UPSCALE_TILE + UPSCALE_OVERLAP)
            tile = torch.from_numpy(arr[y0:y1, x0:x1]).permute(2, 0, 1).unsqueeze(0).to(device)
            with torch.no_grad():
                up = model(tile)
            up = up.squeeze(0).clamp(0, 1).mul(255).byte().permute(1, 2, 0).cpu().numpy()

            # the real (non-halo) region of this tile, in input coords, and where the
            # corresponding pixels live inside the upscaled tile
            rx1, ry1 = min(w, x + UPSCALE_TILE), min(h, y + UPSCALE_TILE)
            ox0, oy0 = (x - x0) * scale, (y - y0) * scale
            ox1, oy1 = ox0 + (rx1 - x) * scale, oy0 + (ry1 - y) * scale
            out[y * scale:ry1 * scale, x * scale:rx1 * scale] = up[oy0:oy1, ox0:ox1]

            del tile, up
            gc.collect()
            torch.cuda.empty_cache()
    return Image.fromarray(out)


def _apply_upscale_group(model, images, device: str = "cuda"):
    """Upscale several SAME-SIZE images in one tiled sweep, stacking the tile at each grid
    position across all N images into a SINGLE batched forward pass (N,3,th,tw). Same tiling
    and stitching as _apply_upscale -- output is bit-identical per image -- but N frames share
    each forward and each cuda sync, so the per-tile launch + empty_cache overhead is paid once
    per N frames instead of once per frame. The optimization for upscaling many frames of one
    video (all frames share dims). VRAM scales with N * one tile, so keep N small (2-4). Falls
    back to per-image _apply_upscale if the group isn't uniform-size or N==1."""
    import torch
    from PIL import Image

    if len(images) == 1:
        return [_apply_upscale(model, images[0], device)]
    scale = int(getattr(model, "scale", 4))
    arrs = [np.array(im.convert("RGB")).astype(np.float32) / 255.0 for im in images]
    if any(a.shape != arrs[0].shape for a in arrs):
        return [_apply_upscale(model, im, device) for im in images]  # mixed sizes -> no batching
    h, w, _ = arrs[0].shape
    outs = [np.zeros((h * scale, w * scale, 3), dtype=np.uint8) for _ in arrs]

    for y in range(0, h, UPSCALE_TILE):
        for x in range(0, w, UPSCALE_TILE):
            x0, y0 = max(0, x - UPSCALE_OVERLAP), max(0, y - UPSCALE_OVERLAP)
            x1, y1 = min(w, x + UPSCALE_TILE + UPSCALE_OVERLAP), min(h, y + UPSCALE_TILE + UPSCALE_OVERLAP)
            batch = torch.stack(
                [torch.from_numpy(a[y0:y1, x0:x1]).permute(2, 0, 1) for a in arrs]
            ).to(device)
            with torch.no_grad():
                up = model(batch)
            up = up.clamp(0, 1).mul(255).byte().permute(0, 2, 3, 1).cpu().numpy()

            rx1, ry1 = min(w, x + UPSCALE_TILE), min(h, y + UPSCALE_TILE)
            ox0, oy0 = (x - x0) * scale, (y - y0) * scale
            ox1, oy1 = ox0 + (rx1 - x) * scale, oy0 + (ry1 - y) * scale
            for i in range(len(arrs)):
                outs[i][y * scale:ry1 * scale, x * scale:rx1 * scale] = up[i][oy0:oy1, ox0:ox1]

            del batch, up
            gc.collect()
            torch.cuda.empty_cache()
    return [Image.fromarray(o) for o in outs]


def _upscale(image, device: str = "cuda"):
    """Single-image convenience: load the upscaler, apply it, free it. Used by the
    single-image path (generate()); batches load the model once via _load_upscaler."""
    import torch
    model = _load_upscaler(device)
    try:
        return _apply_upscale(model, image, device)
    finally:
        del model
        gc.collect()
        torch.cuda.empty_cache()


def _flux_components():
    """Load the two multi-GB FLUX pieces (transformer + T5) as 4-bit NF4 -- shared by both
    the text2img and img2img pipelines so each fits resident on the GPU with no offload."""
    import torch
    from diffusers import BitsAndBytesConfig, FluxTransformer2DModel
    from transformers import BitsAndBytesConfig as TFBitsAndBytesConfig
    from transformers import T5EncoderModel

    nf4_kwargs = dict(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16)
    transformer = FluxTransformer2DModel.from_pretrained(
        MODEL_FLUX, subfolder="transformer",
        quantization_config=BitsAndBytesConfig(**nf4_kwargs), torch_dtype=torch.bfloat16,
    )
    text_encoder_2 = T5EncoderModel.from_pretrained(
        MODEL_FLUX, subfolder="text_encoder_2",
        quantization_config=TFBitsAndBytesConfig(**nf4_kwargs), torch_dtype=torch.bfloat16,
    )
    return transformer, text_encoder_2


def _load_flux():
    """Load the FLUX.1-dev text2img pipeline (NF4, GPU-resident). Expensive -- do once per batch."""
    import torch
    from diffusers import FluxPipeline

    transformer, text_encoder_2 = _flux_components()
    return FluxPipeline.from_pretrained(
        MODEL_FLUX, transformer=transformer, text_encoder_2=text_encoder_2,
        torch_dtype=torch.bfloat16,
    ).to("cuda")


def _load_flux_img2img():
    """Load the FLUX.1-dev img2img pipeline (same NF4 components as _load_flux)."""
    import torch
    from diffusers import FluxImg2ImgPipeline

    transformer, text_encoder_2 = _flux_components()
    return FluxImg2ImgPipeline.from_pretrained(
        MODEL_FLUX, transformer=transformer, text_encoder_2=text_encoder_2,
        torch_dtype=torch.bfloat16,
    ).to("cuda")


def _run_flux_img2img(pipe, prompt, seed, image, strength, negative):
    """Refine an init image via FLUX img2img. strength = how far to drift from the input
    (0 = identical, 1 = ignore it); effective steps = FLUX_STEPS * strength.
    width/height MUST be passed explicitly = the init's own size -- FLUX img2img otherwise
    defaults to a square 1024x1024 and squishes the aspect ratio."""
    import torch
    gen = torch.Generator(device="cuda").manual_seed(seed)
    return pipe(
        prompt=prompt, negative_prompt=negative, true_cfg_scale=FLUX_TRUE_CFG_SCALE,
        image=image, strength=strength, width=image.width, height=image.height,
        num_inference_steps=FLUX_STEPS, guidance_scale=FLUX_GUIDANCE,
        generator=gen,
    ).images[0]


def _run_flux(pipe, prompt: str, seed: int, width: int, height: int, negative: str):
    """Generate one raw (pre-upscale) image from an already-loaded FLUX pipe."""
    import torch
    gen = torch.Generator(device="cuda").manual_seed(seed)
    return pipe(
        prompt=prompt, negative_prompt=negative, true_cfg_scale=FLUX_TRUE_CFG_SCALE,
        width=width, height=height,
        num_inference_steps=FLUX_STEPS, guidance_scale=FLUX_GUIDANCE,
        generator=gen,
    ).images[0]


def _load_sdxl():
    """Load the DreamShaper XL base+refiner pipeline. Expensive -- do once per batch."""
    import torch
    from diffusers import StableDiffusionXLImg2ImgPipeline, StableDiffusionXLPipeline

    base = StableDiffusionXLPipeline.from_pretrained(
        MODEL_SDXL, torch_dtype=torch.float16, variant="fp16", use_safetensors=True,
    ).to("cuda")
    # Keep the VAE in fp16 and rely on diffusers' force_upcast: the pipeline upcasts the
    # VAE to fp32 *and* casts the fp16 latents to match only during decode. Manually
    # forcing vae.to(float32) breaks this -- diffusers then sees vae.dtype==float32, skips
    # the upcast/latent-cast path (which only auto-fixes the mismatch on MPS), and fp16
    # latents hit a fp32 VAE -> "Input type (Half) and bias type (float) should be the same".
    base.vae.config.force_upcast = True
    base.enable_vae_tiling()

    refiner = StableDiffusionXLImg2ImgPipeline.from_pretrained(
        REFINER_SDXL, text_encoder_2=base.text_encoder_2, vae=base.vae,
        torch_dtype=torch.float16, variant="fp16", use_safetensors=True,
    ).to("cuda")
    refiner.enable_vae_tiling()
    return (base, refiner)


def _run_sdxl(pipe, prompt: str, seed: int, width: int, height: int, negative: str):
    """Generate one raw (pre-upscale) image from an already-loaded SDXL base+refiner."""
    import torch
    base, refiner = pipe
    gen = torch.Generator(device="cuda").manual_seed(seed)
    latents = base(
        prompt=prompt, negative_prompt=negative,
        width=width, height=height,
        num_inference_steps=SDXL_STEPS, guidance_scale=SDXL_GUIDANCE,
        denoising_end=SDXL_HIGH_NOISE_FRAC, output_type="latent",
        generator=gen,
    ).images
    return refiner(
        prompt=prompt, negative_prompt=negative,
        num_inference_steps=SDXL_STEPS, denoising_start=SDXL_HIGH_NOISE_FRAC,
        image=latents, generator=gen, guidance_scale=SDXL_GUIDANCE,
    ).images[0]


def _load_anime(model_id: str):
    """Load an anime SDXL fine-tune single-stage in FP16 (~6.5GB, fits 16GB without NF4).
    No refiner -- the generic SDXL refiner degrades quality on fine-tuned checkpoints.
    Works for wai -- uses the same SDXL pipeline."""
    import torch
    from diffusers import DPMSolverMultistepScheduler, StableDiffusionXLPipeline

    pipe = StableDiffusionXLPipeline.from_pretrained(
        model_id, torch_dtype=torch.float16, use_safetensors=True,
    ).to("cuda")
    pipe.scheduler = DPMSolverMultistepScheduler.from_config(
        pipe.scheduler.config, use_karras_sigmas=True,
    )
    pipe.enable_vae_tiling()
    return pipe


def _load_wai():
    """wai-engine loader. Loads WAI, then -- if a character recipe is active (`art.py --character`
    with a `lora_path` in her sheet) -- attaches HER trained LoRA UNet-only at her scale, so
    --character renders her as herself (her trained identity), not merely her text tags. This is
    what makes the --character path on-recipe. No active recipe => plain WAI (unchanged)."""
    pipe = _load_anime(MODEL_WAI)
    lora = _CHAR_RECIPE.get("lora_path")
    if lora:
        from safetensors.torch import load_file
        sd = load_file(lora)
        # UNet-only: kohya SDXL LoRAs with a trained text encoder crash diffusers (char playbook).
        unet = {k: v for k, v in sd.items() if k.startswith("lora_unet")}
        scale = _CHAR_RECIPE.get("lora_scale", 1.5)
        pipe.load_lora_weights(unet, adapter_name="char")
        pipe.set_adapters(["char"], adapter_weights=[scale])
        print(f"[art][wai] character LoRA UNet-only @ {scale} ({len(unet)}/{len(sd)} keys) <- {lora}")
    if _HIDIFFUSION:
        # Patch AFTER the LoRA attach -- HiDiffusion wraps the UNet forward, the LoRA adapters
        # ride on the same modules, so both stay live. RAU-Net switches dynamically on the latent
        # size at inference, so applying at load time is correct regardless of render res.
        from hidiffusion import apply_hidiffusion
        # apply_window_attn=False: MSW-MSA is a SPEED optimization only; when the latent feature
        # size doesn't partition into windows cleanly (e.g. 9:16 at 1080x1920) it interpolates and
        # "largely decreases" quality (its own warning). We render quality-first, so drop it and
        # keep just the RAU-Net anti-duplication. No effect on duplication handling.
        apply_hidiffusion(pipe, apply_window_attn=False)
        print("[art][wai] HiDiffusion applied (single-pass high-res, RAU-Net anti-duplication, "
              "window-attn off for quality)")
    return pipe


def _load_flux_anime():
    """FLUX.1-dev + modern anime LoRA + NSFW unlock LoRA, stacked via PEFT adapter API.
    Reuses _load_flux() (NF4 transformer + T5 already GPU-resident), then loads both LoRAs."""
    pipe = _load_flux()
    pipe.load_lora_weights(LORA_ANIME, weight_name=LORA_ANIME_FILE, adapter_name="anime")
    pipe.load_lora_weights(LORA_NSFW, weight_name=LORA_NSFW_FILE, adapter_name="nsfw")
    pipe.set_adapters(["anime", "nsfw"], adapter_weights=[0.85, 0.65])
    return pipe


def _load_flux_anime_img2img():
    """FluxImg2ImgPipeline variant of _load_flux_anime."""
    pipe = _load_flux_img2img()
    pipe.load_lora_weights(LORA_ANIME, weight_name=LORA_ANIME_FILE, adapter_name="anime")
    pipe.load_lora_weights(LORA_NSFW, weight_name=LORA_NSFW_FILE, adapter_name="nsfw")
    pipe.set_adapters(["anime", "nsfw"], adapter_weights=[0.85, 0.65])
    return pipe


def _run_flux_anime(pipe, prompt: str, seed: int, width: int, height: int, negative: str):
    return _run_flux(pipe, f"modern anime style, {prompt}", seed, width, height, negative)


def _clip_token_count(pipe, text: str) -> int:
    """Exact CLIP token count for the wai/sdxl pipeline's own tokenizer (excludes BOS/EOS)."""
    return len(pipe.tokenizer(text, add_special_tokens=False)["input_ids"])


CLIP_LIMIT = 77  # CLIP ViT-L hard token limit (BOS + content + EOS = 77; content = 75)


def _fit_negative(pipe, text: str) -> str:
    """Dedupe a comma-joined negative and TRIM it to fit CLIP's 77-token cap. SDXL/CLIP
    hard-truncates a longer negative at 77 (the 'indices > 77' warning) -- which silently drops
    whatever falls past the limit. We order highest-priority terms FIRST (forced SFW/safety, then
    the per-character/user negatives) and drop low-priority TAIL terms (generic quality) until it
    fits, so safety always survives and nothing truncates mid-render."""
    seen, terms = set(), []
    for t in (x.strip() for x in text.split(",")):
        k = t.lower()
        if t and k not in seen:
            seen.add(k)
            terms.append(t)
    while terms and _clip_token_count(pipe, ", ".join(terms)) > CLIP_LIMIT - 2:  # leave room for BOS/EOS
        terms.pop()
    return ", ".join(terms)


def _run_anime(pipe, prompt: str, seed: int, width: int, height: int, negative: str):
    """Generate from the anime SDXL fine-tune (wai). Prepends quality boosters and merges negatives."""
    import torch
    gen = torch.Generator(device="cuda").manual_seed(seed)
    full_prompt = f"masterpiece, best quality, very aesthetic, absurdres, {prompt}"
    n = _clip_token_count(pipe, full_prompt)
    if n > CLIP_LIMIT:
        print(f"[art][wai] WARNING: {n} tokens > CLIP limit {CLIP_LIMIT} — {n - CLIP_LIMIT} tokens truncated (tail of prompt lost)")
    else:
        print(f"[art][wai] prompt: {n}/{CLIP_LIMIT} tokens")
    # SFW/safety leads (never trimmed), then the per-character/user negatives; deduped + capped to 77.
    full_negative = _fit_negative(pipe, f"{NEGATIVE_SFW}, {negative}")
    print(f"[art][wai] negative: {_clip_token_count(pipe, full_negative)}/{CLIP_LIMIT} tokens")
    return pipe(
        prompt=full_prompt, negative_prompt=full_negative,
        width=width, height=height,
        num_inference_steps=ANIME_STEPS, guidance_scale=WAI_GUIDANCE,
        generator=gen,
    ).images[0]


def _load_wai_img2img(text2img_pipe):
    """Build an SDXL img2img pipe that SHARES the loaded WAI text2img pipe's weights (UNet +
    her LoRA, VAE, encoders, scheduler) via from_pipe -- zero extra VRAM. For the hires-fix
    second pass. Adapters live on the shared UNet, so the character LoRA stays active."""
    from diffusers import StableDiffusionXLImg2ImgPipeline
    return StableDiffusionXLImg2ImgPipeline.from_pipe(text2img_pipe)


def _run_anime_hires(pipe, image, prompt: str, seed: int, width: int, height: int,
                     strength: float, negative: str):
    """Hires-fix: resize the native render to (width,height) and img2img-refine it in WAI's
    own style (+ her LoRA), so the model SYNTHESIZES real detail at the higher resolution
    instead of letting the upscaler guess it. The native first pass already laid out one
    correctly-proportioned figure; low strength refines it without moving the pose, so 1080p
    stays distortion-free (the duplication risk is only in cold text2img above ~1536)."""
    import torch
    from PIL import Image
    gen = torch.Generator(device="cuda").manual_seed(seed)
    init = image.resize((width, height), Image.LANCZOS)
    full_prompt = f"masterpiece, best quality, very aesthetic, absurdres, {prompt}"
    full_negative = _fit_negative(pipe, f"{NEGATIVE_SFW}, {negative}")
    print(f"[art][wai] hires-fix img2img {width}x{height} strength {strength}")
    return pipe(
        prompt=full_prompt, negative_prompt=full_negative, image=init, strength=strength,
        num_inference_steps=ANIME_STEPS, guidance_scale=WAI_GUIDANCE, generator=gen,
    ).images[0]


# engine name -> (loader, runner, default_width, default_height)
ENGINES = {
    "flux":       (_load_flux,       _run_flux,       FLUX_WIDTH, FLUX_HEIGHT),
    "flux-anime": (_load_flux_anime, _run_flux_anime, FLUX_WIDTH, FLUX_HEIGHT),
    "sdxl":       (_load_sdxl,       _run_sdxl,       WIDTH, HEIGHT),
    "wai":        (_load_wai,                         _run_anime, WIDTH, HEIGHT),
}


def _free(pipe) -> None:
    """Drop a loaded pipe and reclaim its GPU memory."""
    import torch
    del pipe
    gc.collect()
    torch.cuda.empty_cache()


def generate(prompt: str, out: Path, seed: int, *, width: int | None = None, height: int | None = None,
             negative: str = NEGATIVE, engine: str = "flux", upscale: bool = True,
             out_res: tuple[int, int] | None = None,
             hires: tuple[int, int] | None = None, hires_strength: float = 0.4) -> Path:
    """Single-image entry point (used by cover_art.py). Loads the model, generates, frees
    the model BEFORE upscaling (the upscale + a resident generator won't co-fit in 16GB),
    upscales, saves. Pass upscale=False to skip the Real-ESRGAN pass (quick draft; saves
    the raw render at its generation resolution). out_res=(w, h) Lanczos-resizes the x4
    result to an exact final resolution (requires upscale=True)."""
    if engine not in ENGINES:
        raise ValueError(f"engine must be one of {sorted(ENGINES)}, got {engine!r}")
    load_fn, run_fn, def_w, def_h = ENGINES[engine]
    if width is None:
        width = def_w
    if height is None:
        height = def_h

    print(f"[art][{engine}][seed {seed}] {width}x{height} :: {prompt}")
    print(f"[art][{engine}][seed {seed}] negative :: {negative}")
    pipe = load_fn()
    img2img = _load_wai_img2img(pipe) if hires else None
    try:
        image = run_fn(pipe, prompt, seed, width, height, negative)
        if img2img is not None:
            image = _run_anime_hires(img2img, image, prompt, seed, hires[0], hires[1],
                                     hires_strength, negative)
    finally:
        if img2img is not None:
            del img2img  # shares pipe's weights; drop before _free so the GPU mem actually frees
        _free(pipe)  # free generator before the upscale model loads -- both won't fit at once
    if upscale:
        image = _upscale(image)
        if out_res:
            from PIL import Image
            image = image.resize(out_res, Image.LANCZOS)

    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out)
    return out


def _prep_init(init: Path):
    """Open the init image and resize it to dims divisible by 16 (FLUX requirement). Done
    ONCE per batch -- every variation reuses the same prepared init."""
    from PIL import Image
    img = Image.open(init).convert("RGB")
    w, h = (img.width // 16) * 16, (img.height // 16) * 16
    if (w, h) != img.size:
        img = img.resize((w, h))
    return img


def _img2img_batch(jobs, init: Path, strength: float, negative: str, upscale: bool,
                   engine: str = "flux") -> None:
    """Load the FLUX img2img pipe ONCE, render every job one-by-one with the model resident
    (no reload between variations), free it, then upscale all from disk -- the same
    load-once, two-phase, count-independent-memory design as the text2img batch. The init
    is prepared once and shared across all jobs, so N variations of one image cost one model
    load + N renders, not N loads."""
    import torch
    img = _prep_init(init)

    if engine == "flux-anime":
        pipe = _load_flux_anime_img2img()
        def _run(pipe, prompt, seed, img, strength, neg):
            return _run_flux_img2img(pipe, f"modern anime style, {prompt}", seed, img, strength, neg)
    else:
        pipe = _load_flux_img2img()
        _run = _run_flux_img2img

    try:
        for prompt, out_str, seed in jobs:
            print(f"[art][{engine} img2img][seed {seed}][strength {strength}] {img.width}x{img.height} :: {prompt}")
            print(f"[art][{engine} img2img][seed {seed}] negative :: {negative}")
            image = _run(pipe, prompt, seed, img, strength, negative)
            out = Path(out_str)
            out.parent.mkdir(parents=True, exist_ok=True)
            image.save(out)
            print(f"Wrote {out}" if not upscale else f"[art] raw saved (upscale pending) -> {out}")
            del image
            gc.collect()
            torch.cuda.empty_cache()
    finally:
        _free(pipe)  # free generator before the upscale model loads -- both won't fit at once

    if not upscale:
        return
    from PIL import Image
    upscaler = _load_upscaler()
    try:
        for _prompt, out_str, _seed in jobs:
            out = Path(out_str)  # the raw PNG written above
            up = _apply_upscale(upscaler, Image.open(out))
            up.save(out)
            print(f"Wrote {out}")
            del up
            gc.collect()
    finally:
        del upscaler
        gc.collect()
        torch.cuda.empty_cache()


def enhance(prompt: str, init: Path, out: Path, seed: int, *, strength: float = 0.35,
            negative: str = NEGATIVE, engine: str = "flux", upscale: bool = True) -> Path:
    """img2img: refine an existing image instead of generating from scratch. flux or flux-anime.
    Low strength keeps the composition and just sharpens/cleans it, higher strength reworks
    it. Then the same Real-ESRGAN upscale (unless upscale=False). Single-image wrapper over
    _img2img_batch (use that directly, or art.py --count N, for several variations at once)."""
    if engine not in ("flux", "flux-anime"):
        raise ValueError("img2img (--init-image) requires flux or flux-anime engine")
    _img2img_batch([(prompt, str(out), seed)], init, strength, negative, upscale, engine=engine)
    return out


def _numbered(out: str, n: int) -> str:
    """`take.png`, 0 -> `take_0.png` (suffix N appended to the stem)."""
    p = Path(out)
    return str(p.with_name(f"{p.stem}_{n}{p.suffix}"))


def _build_jobs(prompts, outs, seeds, count):
    """Flatten (prompt, out, seed) triples into the per-image job list, expanding --count
    into _0/_1/... numbered out paths. Returns [(prompt, out_str, seed), ...]."""
    seeds = seeds or [None] * len(prompts)
    jobs = []
    for prompt, out, seed in zip(prompts, outs, seeds, strict=False):
        if count == 1:
            jobs.append((prompt, out, seed if seed is not None else random.randint(0, 2**31 - 1)))
        else:
            # count > 1: one prompt -> N numbered images, each its own random seed
            for n in range(count):
                jobs.append((prompt, _numbered(out, n), random.randint(0, 2**31 - 1)))
    return jobs


def _upscale_only_batch(inputs: list[Path], outs: list[Path],
                        out_res: tuple[int, int] | None = None, batch: int = 1) -> None:
    """Real-ESRGAN x4 a batch of already-rendered stills, no generation. Loads the
    upscaler ONCE for the whole batch, same load-once discipline as generation. The model
    is a fixed 4x; pass out_res=(w, h) to Lanczos-resize each 4x result to an exact target
    resolution afterward (the upscale still runs first so the resize works from sharpened,
    detail-rich pixels rather than the raw input).

    batch>1 upscales N inputs per tiled sweep (one batched forward per tile across the N
    frames, via _apply_upscale_group) -- ~Nx fewer cuda syncs, the speedup for upscaling many
    same-size video frames. VRAM scales with batch; 2-4 fits the 16GB 4080 with headroom."""
    from PIL import Image
    upscaler = _load_upscaler()
    try:
        for i in range(0, len(inputs), batch):
            chunk_in, chunk_out = inputs[i:i + batch], outs[i:i + batch]
            imgs = [Image.open(p).convert("RGB") for p in chunk_in]
            ups = (_apply_upscale_group(upscaler, imgs) if batch > 1
                   else [_apply_upscale(upscaler, imgs[0])])
            for out, image in zip(chunk_out, ups, strict=False):
                if out_res:
                    image = image.resize(out_res, Image.LANCZOS)
                out.parent.mkdir(parents=True, exist_ok=True)
                image.save(out)
                print(f"Wrote {out}")
            del imgs, ups
            gc.collect()
    finally:
        import torch
        del upscaler
        gc.collect()
        torch.cuda.empty_cache()


def _parse_res(ap, flag: str, s: str) -> tuple[int, int]:
    """Parse a 'WIDTHxHEIGHT' resolution value; both dims must be divisible by 8."""
    try:
        w, h = (int(v) for v in s.lower().split("x"))
    except ValueError:
        ap.error(f"{flag} must be WIDTHxHEIGHT (e.g. 1920x1080), got {s!r}")
    if w <= 0 or h <= 0 or w % 8 or h % 8:
        ap.error(f"{flag} dims must be positive and divisible by 8, got {w}x{h}")
    return w, h


def main() -> None:
    global ANIME_STEPS, WAI_GUIDANCE, _CHAR_RECIPE, UPSCALE_MODEL, _HIDIFFUSION
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", action="append")
    ap.add_argument("--out", action="append", required=True)
    ap.add_argument("--input", action="append",
                    help="upscale-only mode: Real-ESRGAN x4 an already-rendered still, no "
                         "generation. Pairs 1:1 with --out; mutually exclusive with --prompt")
    ap.add_argument("--seed", type=int, action="append")
    ap.add_argument("--count", type=int, default=1,
                    help="images per --prompt/--out pair; with count > 1, _0/_1/... is "
                         "appended to each --out stem (each gets its own random seed)")
    ap.add_argument("--engine", choices=sorted(ENGINES), default="flux",
                     help="flux (default) | flux-anime (FLUX + anime LoRA + NSFW unlock) | "
                          "sdxl | wai (WAI-NSFW)")
    ap.add_argument("--render-res", metavar="WxH",
                     help="resolution to RENDER at 'WIDTHxHEIGHT' (e.g. 1920x1080), divisible "
                          "by 8 (FLUX needs 16). Overrides the engine default and --square/"
                          "--cover. Generation only -- N/A in upscale-only (--input) mode")
    ap.add_argument("--out-res", metavar="WxH",
                     help="FINAL output resolution after the x4 upscale: the x4 runs first, "
                          "then the result is Lanczos-resized to exactly this (e.g. render "
                          "1080p then --out-res 3840x2160 -> exact 4K). Requires the upscale "
                          "pass (not --no-upscale). Works while generating OR in --input mode")
    ap.add_argument("--square", action="store_true",
                     help=f"render {SQUARE_SIZE}x{SQUARE_SIZE} instead of the engine's default "
                          "16:9, to fit cover_art.py's square art window with no cropping")
    ap.add_argument("--cover", action="store_true",
                     help=f"render {COVER_W}x{COVER_H} (wide ~4:3) to fill cover_art.py's "
                          "65%%-width art window with no cropping")
    ap.add_argument("--allow-text", action="store_true",
                     help="drop 'text/watermark/logo/signature' from the negative prompt, "
                          "for renders that want legible text/branding to actually render")
    ap.add_argument("--no-upscale", action="store_true",
                     help="skip the Real-ESRGAN x4 upscale pass -- quick draft; saves the raw "
                          "render at its generation resolution")
    ap.add_argument("--upscale-batch", type=int, default=1, metavar="N",
                     help="upscale-only (--input) mode: process N same-size frames per batched "
                          "forward pass (one forward per tile across the N frames). ~Nx fewer "
                          "cuda syncs -- speeds up upscaling many video frames. VRAM scales with "
                          "N; 2-4 fits the 16GB 4080. Default 1 (one frame at a time)")
    ap.add_argument("--upscale-model", choices=sorted(UPSCALE_MODELS), default=UPSCALE_MODEL,
                     help=f"Real-ESRGAN model for the x4 upscale (default {UPSCALE_MODEL}: best for "
                          "anime line art + faster; 'general' = RealESRGAN_x4plus for photos)")
    ap.add_argument("--steps", type=int,
                     help=f"override the inference step count for the wai/anime SDXL engines "
                          f"(default {ANIME_STEPS}); no effect on flux/sdxl")
    ap.add_argument("--cfg", type=float,
                     help=f"override the guidance scale (CFG) for the wai/anime SDXL engines "
                          f"(default {WAI_GUIDANCE}); explicit value wins over a character recipe; "
                          f"no effect on flux/sdxl")
    ap.add_argument("--lora-scale", type=float,
                     help="override a --character's LoRA scale for this render only (her sheet's "
                          "locked lora_scale, e.g. Mira 1.5, stays canonical). Use to A/B her "
                          "identity strength, e.g. --lora-scale 1.0. wai engine + --character only")
    ap.add_argument("--negative",
                     help="extra negative-prompt terms, prepended to the engine's default "
                          "negative (works for all engines incl. wai)")
    ap.add_argument("--character", choices=characters.available(),
                     help="append a recurring character's personality tags to every prompt, so "
                          "the render carries her documented personality, not just a generic "
                          "scene. Tags are pulled live from her characters/<name>.md profile "
                          "(single source of truth). The standard way to render a channel girl "
                          "in-character (e.g. --character mira)")
    ap.add_argument("--persona",
                     help="which persona preset of a --character to use (default = her base/stage "
                          "preset). Swaps her image_tags + image_negatives + name to the persona "
                          "variant in her sheet, e.g. --character kira --persona nadia (her real, "
                          "reserved, at-home self vs. the stage Kira). Same face/LoRA either way")
    ap.add_argument("--init-image",
                     help="img2img: refine this existing image instead of generating from "
                          "scratch (flux-only). One init image; use --count N (or repeat "
                          "--prompt/--out) for several variations of it in one model-load")
    ap.add_argument("--strength", type=float, default=0.35,
                     help="how far to drift from the init image: 0 = identical, 1 = ignore it. "
                          "Default 0.35 (keeps composition, cleans/sharpens)")
    ap.add_argument("--hires", metavar="WxH",
                     help="WAI hires-fix: after the native render, img2img-refine it at this "
                          "HIGHER resolution so the model synthesizes REAL detail (not upscaler "
                          "guesswork) while the native pass keeps proportions. Render at a native "
                          "bucket (e.g. --render-res 864x1536) then --hires 1080x1920. wai only")
    ap.add_argument("--hires-strength", type=float, default=0.4,
                     help="hires-fix denoise strength: lower keeps pose/identity, higher adds "
                          "more detail but can drift. Default 0.4")
    ap.add_argument("--hidiffusion", action="store_true",
                     help="WAI single-pass high-res: patch the UNet (HiDiffusion RAU-Net) so it "
                          "renders DIRECTLY at --render-res (e.g. --render-res 1080x1920) without "
                          "duplication -- no hires-fix second pass. wai only; alternative to --hires")
    args = ap.parse_args()
    UPSCALE_MODEL = args.upscale_model   # all upscale call sites read this global

    if args.steps is not None:
        if args.steps < 1:
            ap.error("--steps must be >= 1")
        ANIME_STEPS = args.steps
    if args.cfg is not None:
        if args.cfg <= 0:
            ap.error("--cfg must be > 0")
        WAI_GUIDANCE = args.cfg

    render_res = _parse_res(ap, "--render-res", args.render_res) if args.render_res else None
    out_res = _parse_res(ap, "--out-res", args.out_res) if args.out_res else None
    if out_res and args.no_upscale:
        ap.error("--out-res needs the upscale pass (it resizes the x4 result); drop --no-upscale")

    hires = _parse_res(ap, "--hires", args.hires) if args.hires else None
    if hires and args.engine != "wai":
        ap.error("--hires (WAI hires-fix img2img) requires --engine wai")
    if hires and args.init_image:
        ap.error("--hires and --init-image are both img2img passes; use one")

    if args.hidiffusion and args.engine != "wai":
        ap.error("--hidiffusion (HiDiffusion single-pass high-res) requires --engine wai")
    if args.hidiffusion and hires:
        ap.error("--hidiffusion and --hires are alternative high-res paths; use one")
    _HIDIFFUSION = args.hidiffusion   # read by _load_wai() when it builds the pipe

    if args.input:
        if args.prompt:
            ap.error("--input (upscale-only) and --prompt are mutually exclusive")
        if args.render_res:
            ap.error("--render-res is generation-only; in upscale-only (--input) mode use --out-res")
        if len(args.input) != len(args.out):
            ap.error("--input and --out counts must match")
        if args.upscale_batch < 1:
            ap.error("--upscale-batch must be >= 1")
        _upscale_only_batch([Path(i) for i in args.input], [Path(o) for o in args.out],
                            out_res, batch=args.upscale_batch)
        return
    if not args.prompt:
        ap.error("either --prompt (generate) or --input (upscale-only) is required")

    if len(args.prompt) != len(args.out):
        ap.error("--prompt and --out counts must match")
    if args.count < 1:
        ap.error("--count must be >= 1")
    if args.count > 1 and args.seed:
        ap.error("--seed cannot be combined with --count > 1 (each image needs its own seed)")
    if args.seed and len(args.seed) != len(args.prompt):
        ap.error("--seed count must match --prompt count")

    if args.init_image and args.engine not in ("flux", "flux-anime"):
        ap.error("--init-image (img2img) requires flux or flux-anime engine")

    if render_res and args.init_image:
        ap.error("--render-res does not apply to img2img (--init-image) -- the init's own dims are used")
    if out_res and args.init_image:
        ap.error("--out-res does not apply to img2img (--init-image)")

    char_neg = ""   # a --character's standing negative defaults (folded into the negative below)
    if args.persona and not args.character:
        print("[art] note: --persona ignored without --character")
    if args.character:
        persona = args.persona or ""
        if persona and persona not in characters.personas(args.character):
            print(f"[art] note: --persona {persona} not defined for {args.character}; "
                  f"using her base (stage) preset")
            persona = ""
        elif persona:
            print(f"[art] --persona {persona}: {args.character}'s {persona} preset (tags + negatives)")
        # The girl is the brand: load her actual identity, not just her words. If her sheet carries
        # a render recipe (lora_path[, lora_scale, cfg, steps]) AND we're on the wai engine, attach
        # her LoRA (UNet-only @ her scale) and apply her cfg/steps so --character renders her as
        # HERSELF. No recipe, or a non-wai engine, => tags-only (the original behavior, preserved).
        recipe = characters.render_recipe(args.character)
        if recipe.get("lora_path") and args.engine == "wai":
            if args.lora_scale is not None:
                recipe = {**recipe, "lora_scale": args.lora_scale}  # per-render A/B; her sheet stays canonical
                print(f"[art] --lora-scale {args.lora_scale}: overriding {args.character}'s sheet scale for this render")
            _CHAR_RECIPE = recipe                       # _load_wai() reads this to attach the LoRA
            if "cfg" in recipe and args.cfg is None:
                WAI_GUIDANCE = recipe["cfg"]            # her CFG overrides the wai default (8 -> her 7); explicit --cfg wins
            if "steps" in recipe and args.steps is None:
                ANIME_STEPS = recipe["steps"]           # explicit --steps still wins
            print(f"[art] --character {args.character}: LoRA @ {recipe.get('lora_scale', 1.5)} "
                  f"UNet-only, cfg {WAI_GUIDANCE}, steps {ANIME_STEPS}")
        elif recipe.get("lora_path"):
            print(f"[art] note: --character {args.character} has a LoRA recipe but --engine "
                  f"{args.engine} can't use it; appending her text tags only "
                  f"(use --engine wai to render her identity)")
        # Always prepend her personality tags too (single source of truth in her sheet) --
        # PREPENDED, not appended: CLIP truncates the TAIL at the 77-token cap, so her identity
        # scaffold must survive first; a long scene prompt should lose its own tail, never her ID.
        tags = characters.image_tags(args.character, persona)
        if tags:
            args.prompt = [f"{tags}, {p}" for p in args.prompt]
        # Her standing negative defaults (persona-aware) ride ahead of the engine defaults so they
        # survive the 77-token CLIP cap (the forced SFW/safety block is prepended later, in _run_anime).
        char_neg = characters.image_negatives(args.character, persona)

    jobs = _build_jobs(args.prompt, args.out, args.seed, args.count)
    negative = NEGATIVE_CORE if args.allow_text else NEGATIVE
    extra_neg = ", ".join(x for x in (args.negative, char_neg) if x)
    if extra_neg:
        negative = f"{extra_neg}, {negative}"

    if args.init_image:
        # img2img -- one init applied to every job, so the model loads ONCE for all
        # variations (--count N or repeated --prompt/--out), same as the text2img batch below.
        _img2img_batch(jobs, Path(args.init_image), args.strength, negative,
                       upscale=not args.no_upscale, engine=args.engine)
        return

    if len(jobs) == 1:
        # single image -- reuse generate() (loads, generates, frees, upscales, saves)
        prompt, out_str, seed = jobs[0]
        dims = render_res if render_res else (COVER_W, COVER_H) if args.cover else (SQUARE_SIZE, SQUARE_SIZE) if args.square else (None, None)
        out = generate(prompt, Path(out_str), seed, width=dims[0], height=dims[1],
                       engine=args.engine, negative=negative, upscale=not args.no_upscale,
                       out_res=out_res, hires=hires, hires_strength=args.hires_strength)
        print(f"Wrote {out}")
        return

    engine = args.engine
    load_fn, run_fn, width, height = ENGINES[engine]
    if render_res:
        width, height = render_res
    elif args.cover:
        width, height = COVER_W, COVER_H
    elif args.square:
        width, height = SQUARE_SIZE, SQUARE_SIZE

    # Two phases so the generator model and the Real-ESRGAN upscaler never co-reside on
    # the GPU (together they exceed 16GB and thrash). Phase 1: load the generator ONCE
    # and produce every raw image 1-by-1 (the slow, model-resident part the user wants to
    # pay for only once -- no reload between images), saving each raw to its final path as
    # it lands so a file appears per image during generation. Phase 2: free the generator,
    # load the upscaler ONCE, reload each raw FROM DISK one at a time, and overwrite it in
    # place with its upscaled version.
    #
    # NOTHING here scales with image count: the generator/upscaler are loaded once; GPU use
    # per image is constant (transient buffers cleared each iter; the upscale is tiled, so
    # its VRAM is capped regardless of resolution); and raws are NOT accumulated in RAM --
    # they round-trip through their on-disk PNGs, so only one image is ever in memory. A
    # batch of 10,000 has the same peak memory as a batch of 1.
    import torch
    pipe = load_fn()
    hires_pipe = _load_wai_img2img(pipe) if hires else None
    try:
        for prompt, out_str, seed in jobs:
            print(f"[art][{engine}][seed {seed}] {width}x{height} :: {prompt}")
            print(f"[art][{engine}][seed {seed}] negative :: {negative}")
            image = run_fn(pipe, prompt, seed, width, height, negative)
            if hires_pipe is not None:
                image = _run_anime_hires(hires_pipe, image, prompt, seed, hires[0], hires[1],
                                         args.hires_strength, negative)
            # Save the raw (pre-upscale) image to its final path immediately, so a real
            # file appears per image DURING generation instead of nothing until phase 2,
            # and so phase 2 can reload it instead of us holding every raw in RAM.
            out = Path(out_str)
            out.parent.mkdir(parents=True, exist_ok=True)
            image.save(out)
            print(f"Wrote {out}" if args.no_upscale else f"[art] raw saved (upscale pending) -> {out}")
            # Reclaim this render's transient GPU buffers + drop the PIL before the next
            # one, so neither GPU nor CPU memory grows across the batch.
            del image
            gc.collect()
            torch.cuda.empty_cache()
    finally:
        if hires_pipe is not None:
            del hires_pipe  # shares pipe's weights; drop before _free so GPU mem actually frees
        _free(pipe)  # generator gone before any upscale model loads

    if args.no_upscale:
        return  # raws are already the final output; skip the Real-ESRGAN phase entirely

    # Phase 2: generator is freed, so load the Real-ESRGAN upscaler ONCE and apply it to
    # every raw (no per-image model reload), reloading each raw from its on-disk PNG so
    # only one image is in memory at a time, then free the upscaler.
    from PIL import Image
    upscaler = _load_upscaler()
    try:
        for _prompt, out_str, _seed in jobs:
            out = Path(out_str)  # the raw PNG written in phase 1 (dir already exists)
            up = _apply_upscale(upscaler, Image.open(out))
            if out_res:
                up = up.resize(out_res, Image.LANCZOS)
            up.save(out)  # overwrite the raw in place with the upscaled version
            print(f"Wrote {out}")
            del up
            gc.collect()
    finally:
        del upscaler
        gc.collect()
        torch.cuda.empty_cache()


if __name__ == "__main__":
    main()
