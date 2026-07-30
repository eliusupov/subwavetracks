"""Animate a cover still into a seamless looping clip via Wan 2.2 image-to-video (local, GPU).

Runs under `D:\\ai-music\\.venv` (the SAME venv as art.py -- it already has torch 2.7.1+cu126
and diffusers 0.38, which ship `WanImageToVideoPipeline`; only `ftfy` + `imageio-ffmpeg`
were added). Takes ONE cover image (the girl in the picture) and produces a short MP4 where
she does a subtle pose / motion that **loops seamlessly**.

Model: **Wan-AI/Wan2.2-TI2V-5B-Diffusers** -- the dense 5B variant of Wan 2.2. Chosen over
the higher-quality 14B (A14B) I2V because:
  * it FITS 16GB comfortably (~8-12GB, the 4080 Super has a documented freeze history when
    a model overruns 16GB -- see CLAUDE.md), 720p/24fps, single transformer (no dual expert);
  * Apache-2.0 licensed -> commercial use of outputs is fine (this is a monetised channel);
  * it is meant to run inside the *automated* generation flow detached, where reliability
    and speed beat squeezing out the last bit of 14B-FP8 quality.
Graduate to `Wan-AI/Wan2.2-I2V-A14B-Diffusers` (FP8 + offload) later if more motion fidelity
is wanted and the VRAM is babysat.

`--gguf` / `--4bit` load a SECOND 5B in addition: the GGUF transformer from
`QuantStack/Wan2.2-TI2V-5B-GGUF` (same TI2V-5B architecture) via `from_single_file` +
`GGUFQuantizationConfig`. `--gguf` = Q8_0 (~5.4 GB, ~int8-class VRAM, near-lossless); `--4bit` =
Q4_K_M (~3.4 GB, ~nf4-class VRAM, best Q4 k-quant) and implies the GGUF engine on its own. The UMT5
text encoder + fp32 VAE still come from the diffusers `MODEL` repo (the GGUF repo ships only the
transformer). VRAM follows the matching bnb class for placement (resident; `--offload` for 121f).

**Feed the RAW (pre-upscale) cover, not the x4 `_enhanced` PNG.** Wan renders at <=720p and
just downscales anything bigger, so the Real-ESRGAN upscale is wasted before video; this hooks
into the cover flow at the raw render stage. A huge input still works (it's resized here) -- it
is just pointless.

**Seamless loop = first==last-frame conditioning.** Wan TI2V-5B accepts a `last_image`; we set
it to the SAME source image as the first frame, so the generated motion departs from and returns
to the original cover pose -> a natural loop with NO ping-pong reversal, and both endpoints pinned
to the source for image integrity. (image_dim is None on this transformer, so no CLIP image
encoder is involved -- last_image only feeds the VAE-latent conditioning.) `--no-loop` drops it
for an open-ended forward clip.

GPU note: loading Wan evicts whatever LLM is resident on the 4080. Run this only when the GPU
is free, or as a stage inside an already-detached worker (run_full_flow's worker unloads models
up front) -- never foreground it from a session whose own LM would be evicted.

    # Foreground (only when the GPU is already free):
    D:/ai-music/.venv/Scripts/python.exe src/music_channel/animate_cover.py \
        --image path/to/raw_cover.png --out path/to/cover_loop.mp4 [--prompt "..."] [--seed N]

    # Detached -- the same evict-LLM/run/reload Task Scheduler pattern as gen_image.py, so it
    # works even while an LLM (incl. the one serving this session) holds the GPU. The calling
    # session loses its model ~1s after dispatch; results land in the log + the out mp4.
    D:/ai-music/.venv/Scripts/python.exe src/music_channel/animate_cover.py --dispatch \
        --image path/to/raw_cover.png --out path/to/cover_loop.mp4 [--prompt "..."] [--seed N]
"""

import argparse
import datetime
import gc
import json
import subprocess
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

import os  # noqa: E402

from music_channel import (
    cache_env,  # noqa: E402, F401  pins HF cache to NVMe (import before model libs)
)

# Reduce allocator fragmentation so the GPU-resident transformer + tiled VAE fit 16 GB at 720p
# without a fragmentation-induced OOM (the margin is ~1 GB).
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

import torch  # noqa: E402
from diffusers import AutoencoderKLWan, WanImageToVideoPipeline, WanTransformer3DModel  # noqa: E402
from diffusers.utils import export_to_video, load_image  # noqa: E402

MODEL = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
# bf16 transformer produced by convert_wan_bf16.py -- loads ~10 GB instead of casting 19 GB of
# fp32 on every run (which spiked RAM -> C: pagefile -> PC freeze). Falls back to the fp32 repo.
BF16_TRANSFORMER = Path(r"D:\ai-music\wan-bf16\transformer")

# GGUF TI2V-5B transformers (QuantStack/Wan2.2-TI2V-5B-GGUF). A SECOND 5B in addition to the bf16/bnb
# one above -- the SAME TI2V-5B architecture, just a different quant. Loaded via `--gguf [q8|q4]`
# through WanTransformer3DModel.from_single_file + GGUFQuantizationConfig; the UMT5 text encoder + fp32
# VAE still come from the diffusers MODEL repo (the GGUF repo ships only the transformer).
#   q8 = Q8_0   (~5.4 GB, ~int8-class VRAM)  -- near-lossless; default.
#   q4 = Q4_K_M (~3.4 GB, ~nf4-class VRAM)   -- best Q4 (k-quant medium beats legacy Q4_0/Q4_1 + Q4_K_S).
# VRAM follows the matching bnb class (q8->int8, q4->nf4) for placement (resident; --offload for 121f).
GGUF_DIR = Path(r"D:\ai-music\wan-gguf")
GGUF_FILES = {"q8": "Wan2.2-TI2V-5B-Q8_0.gguf", "q4": "Wan2.2-TI2V-5B-Q4_K_M.gguf"}

# --- 14B (A14B) dual-expert I2V ----------------------------------------------------------------
# Wan2.2-I2V-A14B: two ~14B experts (transformer=high-noise, transformer_2=low-noise), switched at
# boundary_ratio=0.9. image_dim is null (no CLIP encoder; last_image loop works as on the 5B). Far
# too big to keep both resident -> NF4 each (~7 GB) + enable_model_cpu_offload (one expert on GPU at
# a time). `--arch 14b`. `--lightning` applies the 4-step distill LoRA per expert (the "14B turbo").
MODEL_14B = "Wan-AI/Wan2.2-I2V-A14B-Diffusers"

# --- Wan 2.1 I2V-14B (single dense transformer, Q6_K GGUF) -------------------------------------
# 2.1's I2V-14B is ONE dense transformer (unlike 2.2's A14B dual-expert), so it fits 16 GB as a
# single Q6_K GGUF (~14 GB) with enable_model_cpu_offload swapping UMT5/CLIP off-GPU during denoise
# -- i.e. UMT5 lives on CPU while the transformer denoises. UNLIKE the 5B/A14B (boundary_ratio set,
# image_dim null), 2.1-I2V uses a CLIP-ViT-H vision encoder (`image_encoder`); the seamless loop
# still works because the pipe encodes [first, last] through CLIP (diffusers pipeline_wan_i2v L697).
MODEL_21 = "Wan-AI/Wan2.1-I2V-14B-720P-Diffusers"
GGUF_FILE_21 = GGUF_DIR / "wan2.1-i2v-14b-720p-Q4_K_M.gguf"  # city96/Wan2.1-I2V-14B-720P-gguf
# Q4_K_M (11.3 GB) chosen over Q6_K (14.2 GB): on 16 GB the transformer stays GPU-resident under
# model_cpu_offload and must leave ~4 GB for 720p video activations; Q6_K spills, and sequential
# offload (which would fit Q6_K) is broken on GGUF in diffusers 0.38.
GUIDANCE_21 = 5.0   # Wan2.1 I2V-14B-720p default CFG
STEPS_21 = 40


def _lightning_dir() -> Path | None:
    import glob
    hits = glob.glob(r"D:\ai-music\hf-cache\hub\models--lightx2v--Wan2.2-Lightning\snapshots\*"
                     r"\Wan2.2-I2V-A14B-4steps-lora-rank64-Seko-V1")
    return Path(hits[0]) if hits else None

LMS = r"C:\Users\elius\.lmstudio\bin\lms.exe"
PYTHON = r"D:\ai-music\.venv\Scripts\python.exe"
SELF = Path(__file__).resolve()
REPO_ROOT = SELF.parents[2]
LOG_DIR = REPO_ROOT / "output" / "animate_logs"

# RIFE frame interpolation (Vulkan, runs on the 4080) lives in the torch-free `interpolate` module —
# render fewer frames + interpolate to smooth, or smooth/normalize any clip to a target fps with no
# diffusion re-render. `--interpolate N` here delegates to it; the pipeline calls it directly (cap 60).

# IDENTITY-PRESERVING "living portrait" motion: subtle enough that the model doesn't regenerate
# (and thus drift) the face/body. NO head turns / "look at camera" -- those force the face to be
# re-synthesized and break likeness. The subject breathes / sways; the camera + background do NOT.
DEFAULT_PROMPT = (
    "subtle living-portrait motion, she breathes gently and softly, her long hair and her dress "
    "sway slightly in a faint breeze, a small natural weight shift, soft eye blink, delicate "
    "micro-movements only, she keeps the exact same pose and expression, the camera and the "
    "background stay perfectly still and locked, cinematic, sharp focus, highly detailed, "
    "consistent character"
)
# Heavy on identity/quality preservation: fight face morphing, likeness drift and the soft/melty
# look that reads as "trash".
DEFAULT_NEG = (
    "face morphing, changing face, identity change, different person, distorted face, deformed "
    "face, warped features, melting, smearing, ghosting, double exposure, duplicate, extra limbs, "
    "deformed hands, broken fingers, mangled hands, raised arms, hands near face, touching face, "
    "touching hair, big movement, leaning far forward, bending over, crouching, looking down, "
    "turning away, walking, turning around, camera shake, zoom, pan, flicker, "
    "jitter, blurry, soft focus, low quality, low detail, pixelated, watermark, text"
)

MAX_SIDE = 1280        # Wan TI2V-5B native ~720p; render full-res for sharp, faithful detail
NUM_FRAMES = 65        # standard for ALL video animations — idle/cover AND Shorts (user, 2026-06-29).
                       # ~2.7s @ 24fps; with first==last conditioning this whole clip loops. VRAM-safe
                       # (73+ spills to system RAM and thrashes). Override per-call with --frames.
STEPS = 50
GUIDANCE = 5.0
FPS = 24


def _fit_dims(w: int, h: int, max_side: int = MAX_SIDE) -> tuple[int, int]:
    """Scale so the long side ~= max_side, both dims divisible by 32 (Wan patchifies on 32)."""
    scale = max_side / max(w, h)
    nw = max(32, round(w * scale / 32) * 32)
    nh = max(32, round(h * scale / 32) * 32)
    return nw, nh


def _free() -> None:
    gc.collect()
    torch.cuda.empty_cache()


def rife_interpolate(mp4_path: str, factor: int, fps: int = FPS) -> str:
    """RIFE-interpolate an mp4 in place by `factor`× (output fps = fps×factor → same duration, smoother).
    Delegates to the torch-free `interpolate` module (one RIFE implementation, not two)."""
    if factor <= 1:
        return mp4_path
    from music_channel.interpolate import rife_to_fps
    # animate path: per-clip render convenience — uncapped (a 3× draft can exceed 60), libx264 intermediate.
    return rife_to_fps(mp4_path, target_fps=fps * factor, cap=fps * factor, delivery=False)


def _apply_cadence(frames: list, cadence: int) -> list:
    """Anime 'on twos/threes': hold each frame for `cadence` display frames so the motion steps
    like hand-drawn anime instead of Wan's uncanny-smooth every-frame motion. Same fps + duration,
    just 1/cadence as many UNIQUE frames. cadence=1 leaves it smooth."""
    if cadence <= 1:
        return frames
    return [frames[(i // cadence) * cadence] for i in range(len(frames))]


def _numbered(path: str, n: int) -> str:
    """out.mp4 -> out_0.mp4 (suffix _N on the stem), matching art.py --count naming."""
    p = Path(path)
    return str(p.with_name(f"{p.stem}_{n}{p.suffix}"))


def animate(image_path: str, out_path: str, prompt: str, seed: int | None, loop: bool,
            steps: int = STEPS, frames: int = NUM_FRAMES, max_side: int = MAX_SIDE,
            pingpong: bool = False, cadence: int = 1, interpolate: int = 1,
            negative: str | None = None, nf4: bool = False, int8: bool = False,
            resident: bool = False, chain: int = 1, offload: bool = False,
            cfg: float | None = None, gguf: str | None = None,
            teacache: bool = False, teacache_thresh: float = 0.03, count: int = 1):
    guidance = GUIDANCE if cfg is None else cfg
    image = load_image(image_path)
    w, h = _fit_dims(*image.size, max_side=max_side)
    image = image.resize((w, h), Image.LANCZOS)  # Lanczos: anti-aliased downscale kills the busy-bg shimmer/crawl a bicubic resize bakes in
    print(f"[animate_cover] input -> {w}x{h}, frames={frames}, steps={steps}, "
          f"cfg={guidance}, loop={loop}", flush=True)

    # --- Phase A: text encoding only ---------------------------------------------------------
    # Load JUST the text encoder (transformer/vae skipped via =None) so the 11 GB UMT5 isn't
    # resident at the same time as the transformer. Encode, then free it. This is what keeps RAM
    # peak ~13 GB instead of the ~24 GB (-> C: pagefile freeze) of holding the whole pipeline.
    print("[animate_cover] phase A: encoding prompt (text encoder only)...", flush=True)
    enc = WanImageToVideoPipeline.from_pretrained(
        MODEL, transformer=None, vae=None, torch_dtype=torch.bfloat16)
    enc.to("cuda")
    with torch.no_grad():
        prompt_embeds, negative_prompt_embeds = enc.encode_prompt(
            prompt=prompt, negative_prompt=(negative or DEFAULT_NEG),
            do_classifier_free_guidance=True, device="cuda", dtype=torch.bfloat16)
    prompt_embeds = prompt_embeds.cpu()
    negative_prompt_embeds = negative_prompt_embeds.cpu() if negative_prompt_embeds is not None else None
    del enc
    _free()

    # --- Phase B: denoise with the bf16 transformer + fp32 VAE, no text encoder ---------------
    print("[animate_cover] phase B: loading transformer + vae, denoising...", flush=True)
    if gguf:
        # GGUF transformer (the second 5B). from_single_file reads the GGUF weights; the architecture
        # config comes from the diffusers MODEL repo's transformer subfolder, and GGUFQuantizationConfig
        # dequantizes each block to bf16 on the fly at compute time.
        from diffusers import GGUFQuantizationConfig  # noqa: E402
        gguf_path = GGUF_DIR / GGUF_FILES[gguf]
        if not gguf_path.exists():
            raise FileNotFoundError(
                f"GGUF transformer not found at {gguf_path} -- download "
                f"QuantStack/Wan2.2-TI2V-5B-GGUF ({GGUF_FILES[gguf]}) there first")
        print(f"[animate_cover] loading GGUF transformer ({gguf}): {gguf_path.name}", flush=True)
        transformer = WanTransformer3DModel.from_single_file(
            str(gguf_path),
            quantization_config=GGUFQuantizationConfig(compute_dtype=torch.bfloat16),
            config=MODEL, subfolder="transformer", torch_dtype=torch.bfloat16)
    else:
        if (BF16_TRANSFORMER / "config.json").exists():
            src = str(BF16_TRANSFORMER)
        else:
            src = MODEL
        load_kw = {"torch_dtype": torch.bfloat16}
        if nf4:
            # 4-bit NF4 (bitsandbytes) -> transformer ~3 GB instead of ~10 GB, so full 720p x 121 frames
            # (5 s) fits 16 GB VRAM and runs RESIDENT (no spill to system RAM). Same pattern as art.py/FLUX.
            from diffusers import BitsAndBytesConfig  # noqa: E402
            load_kw["quantization_config"] = BitsAndBytesConfig(
                load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16)
        elif int8:
            # 8-bit (bitsandbytes LLM.int8) -> transformer ~5 GB. Higher fidelity than NF4, still small
            # enough to run RESIDENT and fit a full ~121-frame (5 s) 720p clip in 16 GB.
            from diffusers import BitsAndBytesConfig  # noqa: E402
            load_kw["quantization_config"] = BitsAndBytesConfig(load_in_8bit=True)
        transformer = (WanTransformer3DModel.from_pretrained(src, **load_kw)
                       if src != MODEL else
                       WanTransformer3DModel.from_pretrained(MODEL, subfolder="transformer", **load_kw))
    if teacache:
        # First Block Cache (TeaCache family): reuse the cached block residual when the first
        # transformer block's relative change between steps < threshold. Lower thresh = STRICTER
        # (fewer skips, higher fidelity). Native in diffusers; no model-specific coeffs needed.
        from diffusers import FirstBlockCacheConfig  # noqa: E402
        transformer.enable_cache(FirstBlockCacheConfig(threshold=teacache_thresh))
        print(f"[animate_cover] TeaCache (FirstBlockCache) ON, relative threshold={teacache_thresh}", flush=True)
    vae = AutoencoderKLWan.from_pretrained(MODEL, subfolder="vae", torch_dtype=torch.float32)
    vae.enable_tiling()  # tile the fp32 VAE encode+decode so 720p x 81 frames fits 16 GB VRAM
    pipe = WanImageToVideoPipeline.from_pretrained(
        MODEL, transformer=transformer, vae=vae, text_encoder=None, tokenizer=None,
        torch_dtype=torch.bfloat16)
    # CPU offload (spillover to system RAM). The fully-GPU-resident path is faster per step but at
    # 720p it runs with only ~130 MB VRAM free, and since Windows has no expandable_segments the
    # allocator FRAGMENTS over many steps and OOMs mid-run (survived 18 steps, died at step 20/50).
    # Offload moves the transformer off-GPU between steps, so its VRAM is freed+refreshed each step
    # -> no fragmentation buildup, no OOM. Slower (CPU<->GPU shuttle) but reliable -- the only safe
    # choice at full 720p on 16 GB. (Lower --max-side if you want the faster resident path back.)
    if offload:
        # Force CPU offload even with a quantized transformer. Needed for the BASE (CFG doubles the
        # activation batch) at full 121f, where the resident int8/nf4 path OOM-CRASHES -- offload
        # spills gracefully to system RAM instead (slow, but completes). bnb-quant + offload works
        # (proven on the 14B dual-expert). The 5B is small, so the activation spill won't freeze RAM.
        pipe.enable_model_cpu_offload()
    elif nf4 or int8 or gguf or resident:
        # quantized (NF4/int8/GGUF) or explicitly-resident bf16: keep the whole pipe on the GPU (faster,
        # no CPU<->GPU shuttle). Frame ceiling is the VRAM limit per quant -- OOM => lower --frames.
        pipe.to("cuda")
    else:
        pipe.enable_model_cpu_offload()

    # Loop strategy:
    #  * flf (default, loop=True, not pingpong): condition the LAST frame on the SAME source image
    #    as the first so the motion departs from and returns to the source pose -> seamless,
    #    endpoints pinned. Best for SUBTLE motion that naturally returns (breath/sway).
    #  * pingpong: generate a free forward clip, then append it reversed -> guaranteed seam-free.
    #    Best for one-way GESTURES (e.g. raising a hand to her hair) that don't return on their own;
    #    reads as the gesture playing forward then back. No last_image (it would fight the gesture).
    #  * --no-loop: open-ended forward clip.
    base_kw = {}
    if negative_prompt_embeds is not None:
        base_kw["negative_prompt_embeds"] = negative_prompt_embeds.to("cuda")
    pe = prompt_embeds.to("cuda")
    # --count N: render N clips back-to-back reusing the LOADED pipe (no model reload between),
    # each a fresh random seed -> the right way to sweep seeds (the ~50s model load dominates a
    # single render). count==1 keeps the exact original behaviour + output name.
    n_frames = frames  # preserve the int frame count; `frames` gets reused as the list below
    cover = image
    outputs: list[str] = []
    for c in range(count):
        if count == 1:
            cur_seed = seed
        else:
            cur_seed = (seed + c) if seed is not None else (torch.seed() & 0x7FFFFFFF)
        gen = None if cur_seed is None else torch.Generator(device="cuda").manual_seed(cur_seed)

        # Chaining: render `chain` back-to-back segments, each starting from the PREVIOUS segment's
        # last frame, to exceed the single-gen ~5 s frame ceiling. The FINAL (or only) segment
        # conditions its last frame back to the cover (last_image=cover) so the clip still loops.
        seg_frames_all: list = []
        cur_init = cover
        for seg in range(chain):
            seg_kw = dict(base_kw)
            if loop and not pingpong and seg == chain - 1:
                seg_kw["last_image"] = cover  # close the loop on the last (or only) segment
            out = pipe(
                image=cur_init,
                prompt_embeds=pe,
                height=h,
                width=w,
                num_frames=n_frames,
                guidance_scale=guidance,
                num_inference_steps=steps,
                generator=gen,
                output_type="pil",
                **seg_kw,
            ).frames[0]
            seg_frames_all.extend(out if seg == 0 else out[1:])  # drop dup first frame on later segs
            cur_init = out[-1]
            if chain > 1:
                print(f"[animate_cover] chain seg {seg + 1}/{chain}: +{len(out)} frames "
                      f"(total {len(seg_frames_all)})", flush=True)
        clip_frames = seg_frames_all

        if pingpong:
            # mirror: forward + reverse (minus shared endpoints) -> seamless gesture loop, free.
            clip_frames = list(clip_frames) + list(clip_frames[-2:0:-1])
        clip_frames = _apply_cadence(clip_frames, cadence)  # anime on-twos/threes stepping

        out_c = out_path if count == 1 else _numbered(out_path, c)
        Path(out_c).parent.mkdir(parents=True, exist_ok=True)
        export_to_video(clip_frames, out_c, fps=FPS)
        outputs.append(out_c)
        tag = f" (seed {cur_seed})" if cur_seed is not None else ""
        print(f"[animate_cover] clip {c + 1}/{count} -> {out_c}{tag}", flush=True)

    del pipe, vae, transformer
    _free()

    for out_c in outputs:  # RIFE after the pipe is freed (clean VRAM for the Vulkan interpolator)
        rife_interpolate(out_c, interpolate)  # no-op if interpolate<=1
        print(f"Wrote {out_c}", flush=True)
    return outputs[0] if count == 1 else outputs


def animate_14b(image_path: str, out_path: str, prompt: str, seed: int | None, loop: bool,
                steps: int | None = None, frames: int = NUM_FRAMES, max_side: int = MAX_SIDE,
                pingpong: bool = False, cadence: int = 1, interpolate: int = 1,
                lightning: bool = False, nf4: bool = True, int8: bool = False,
                negative: str | None = None, chain: int = 1) -> str:
    """Wan2.2 I2V **A14B dual-expert** (high-noise `transformer` + low-noise `transformer_2`, switched
    at boundary_ratio). Both experts are ~14B -> NF4 each (~7 GB) + `enable_model_cpu_offload` (only
    the active expert sits on the GPU). `lightning=True` applies the 4-step distill LoRA per expert
    (the fast "14B turbo", guidance 1.0 / no CFG); else base ~40 steps + CFG = the quality reference."""
    cfg = not lightning
    if steps is None:
        steps = 4 if lightning else 40
    guidance = 1.0 if lightning else 3.5  # shared by both experts (guidance_scale + guidance_scale_2)
    image = load_image(image_path)
    w, h = _fit_dims(*image.size, max_side=max_side)
    image = image.resize((w, h), Image.LANCZOS)  # Lanczos: anti-aliased downscale kills the busy-bg shimmer/crawl a bicubic resize bakes in
    quant = "nf4" if nf4 else ("int8" if int8 else "bf16")
    print(f"[animate_14b] input -> {w}x{h}, frames={frames}, steps={steps}, "
          f"{'LIGHTNING 4-step' if lightning else f'base cfg={guidance}'}, quant={quant}, loop={loop}",
          flush=True)

    # --- Phase A: text encoding only (skip both experts + vae) ---
    print("[animate_14b] phase A: encoding prompt (text encoder only)...", flush=True)
    enc = WanImageToVideoPipeline.from_pretrained(
        MODEL_14B, transformer=None, transformer_2=None, vae=None, torch_dtype=torch.bfloat16)
    enc.to("cuda")
    with torch.no_grad():
        prompt_embeds, negative_prompt_embeds = enc.encode_prompt(
            prompt=prompt, negative_prompt=(None if lightning else (negative or DEFAULT_NEG)),
            do_classifier_free_guidance=cfg, device="cuda", dtype=torch.bfloat16)
    prompt_embeds = prompt_embeds.cpu()
    negative_prompt_embeds = negative_prompt_embeds.cpu() if negative_prompt_embeds is not None else None
    del enc
    _free()

    # --- Phase B: load BOTH experts (quantized) + optional Lightning LoRA + vae, offload, denoise ---
    print("[animate_14b] phase B: loading dual experts (slow -- 2x 14B from disk)...", flush=True)
    from diffusers import BitsAndBytesConfig  # noqa: E402
    if nf4:
        qcfg = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                  bnb_4bit_compute_dtype=torch.bfloat16)
    elif int8:
        qcfg = BitsAndBytesConfig(load_in_8bit=True)
    else:
        qcfg = None
    load_kw = {"torch_dtype": torch.bfloat16}
    if qcfg is not None:
        load_kw["quantization_config"] = qcfg
    t_high = WanTransformer3DModel.from_pretrained(MODEL_14B, subfolder="transformer", **load_kw)
    t_low = WanTransformer3DModel.from_pretrained(MODEL_14B, subfolder="transformer_2", **load_kw)
    if lightning:
        ld = _lightning_dir()
        if ld is None:
            raise FileNotFoundError("Lightning LoRA not found in HF cache (models--lightx2v--Wan2.2-Lightning)")
        print(f"[animate_14b] applying Lightning 4-step LoRA per expert: {ld}", flush=True)
        t_high.load_lora_adapter(str(ld), weight_name="high_noise_model.safetensors", adapter_name="light")
        t_low.load_lora_adapter(str(ld), weight_name="low_noise_model.safetensors", adapter_name="light")
    vae = AutoencoderKLWan.from_pretrained(MODEL_14B, subfolder="vae", torch_dtype=torch.float32)
    vae.enable_tiling()
    pipe = WanImageToVideoPipeline.from_pretrained(
        MODEL_14B, transformer=t_high, transformer_2=t_low, vae=vae,
        text_encoder=None, tokenizer=None, torch_dtype=torch.bfloat16)
    pipe.enable_model_cpu_offload()  # two 14B experts can't be resident -> offload swaps them at the boundary

    base_kw = {}
    if negative_prompt_embeds is not None:
        base_kw["negative_prompt_embeds"] = negative_prompt_embeds.to("cuda")
    pe = prompt_embeds.to("cuda")
    gen = None if seed is None else torch.Generator(device="cuda").manual_seed(seed)

    cover = image
    seg_frames_all: list = []
    cur_init = cover
    for seg in range(chain):
        seg_kw = dict(base_kw)
        if loop and not pingpong and seg == chain - 1:
            seg_kw["last_image"] = cover
        out = pipe(
            image=cur_init, prompt_embeds=pe, height=h, width=w, num_frames=frames,
            num_inference_steps=steps, guidance_scale=guidance, guidance_scale_2=guidance,
            generator=gen, output_type="pil", **seg_kw,
        ).frames[0]
        seg_frames_all.extend(out if seg == 0 else out[1:])
        cur_init = out[-1]
        if chain > 1:
            print(f"[animate_14b] chain seg {seg+1}/{chain}: +{len(out)} frames "
                  f"(total {len(seg_frames_all)})", flush=True)
    frames = seg_frames_all

    del pipe, vae, t_high, t_low
    _free()

    if pingpong:
        frames = list(frames) + list(frames[-2:0:-1])
    frames = _apply_cadence(frames, cadence)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    export_to_video(frames, out_path, fps=FPS)
    rife_interpolate(out_path, interpolate)
    print(f"Wrote {out_path}", flush=True)
    return out_path


def animate_21(image_path: str, out_path: str, prompt: str, seed: int | None, loop: bool,
               steps: int = STEPS_21, frames: int = NUM_FRAMES, max_side: int = MAX_SIDE,
               pingpong: bool = False, cadence: int = 1, interpolate: int = 1,
               cfg: float | None = None, negative: str | None = None, count: int = 1):
    """Wan 2.1 **I2V-14B** single dense transformer via Q6_K GGUF (~14 GB). PHASE-SPLIT load (encode
    text -> FREE UMT5 -> load the 14 GB transformer) so UMT5 (~11 GB) and the transformer are NEVER
    co-resident -- that ~24 GB RAM peak is the documented pagefile-FREEZE trap (same reason animate()
    splits phase A/B). CLIP (~1.3 GB) must stay in phase B: the pipeline needs `image` for VAE+CLIP
    conditioning and forbids a precomputed image_embeds (pipeline_wan_i2v check_inputs). Loop = PINGPONG
    mirror -- the diffusers `last_image` FLF path encodes 2 images into a batch-2 embed that mismatches
    the transformer concat on this model (transformer_wan L667), so we seam-loop in post instead."""
    from diffusers import GGUFQuantizationConfig  # noqa: E402
    from transformers import AutoTokenizer, CLIPVisionModel, UMT5EncoderModel  # noqa: E402
    guidance = GUIDANCE_21 if cfg is None else cfg
    image = load_image(image_path)
    w, h = _fit_dims(*image.size, max_side=max_side)
    image = image.resize((w, h), Image.LANCZOS)  # Lanczos: anti-aliased downscale kills the busy-bg shimmer/crawl a bicubic resize bakes in
    do_loop = loop or pingpong
    print(f"[animate_21] input -> {w}x{h}, frames={frames}, steps={steps}, "
          f"cfg={guidance}, loop={'pingpong' if do_loop else 'no'}", flush=True)
    if not GGUF_FILE_21.exists():
        raise FileNotFoundError(
            f"GGUF not found at {GGUF_FILE_21} -- download city96/Wan2.1-I2V-14B-720P-gguf "
            f"({GGUF_FILE_21.name}) there first")

    # --- Phase A: text encoding only (reuse cached 2.2-5B UMT5; no transformer/vae/CLIP) ----------
    # ponytail: reuse the cached 2.2-5B UMT5 (identical frozen umt5-xxl) -> skips a 22.7 GB re-download.
    print("[animate_21] phase A: encoding prompt (UMT5 only, then freed)...", flush=True)
    text_encoder = UMT5EncoderModel.from_pretrained(MODEL, subfolder="text_encoder", torch_dtype=torch.bfloat16)
    tokenizer = AutoTokenizer.from_pretrained(MODEL, subfolder="tokenizer")
    enc = WanImageToVideoPipeline.from_pretrained(
        MODEL_21, transformer=None, vae=None, image_encoder=None,
        text_encoder=text_encoder, tokenizer=tokenizer, torch_dtype=torch.bfloat16)
    enc.to("cuda")
    with torch.no_grad():
        prompt_embeds, negative_prompt_embeds = enc.encode_prompt(
            prompt=prompt, negative_prompt=(negative or DEFAULT_NEG),
            do_classifier_free_guidance=True, device="cuda", dtype=torch.bfloat16)
    prompt_embeds = prompt_embeds.cpu()
    negative_prompt_embeds = negative_prompt_embeds.cpu() if negative_prompt_embeds is not None else None
    del enc, text_encoder, tokenizer
    _free()

    # --- Phase B: GGUF transformer + VAE + CLIP, denoise (UMT5 gone from RAM) ---------------------
    print(f"[animate_21] phase B: loading GGUF transformer ({GGUF_FILE_21.name}) + vae + CLIP...", flush=True)
    transformer = WanTransformer3DModel.from_single_file(
        str(GGUF_FILE_21),
        quantization_config=GGUFQuantizationConfig(compute_dtype=torch.bfloat16),
        config=MODEL_21, subfolder="transformer", torch_dtype=torch.bfloat16)
    vae = AutoencoderKLWan.from_pretrained(MODEL_21, subfolder="vae", torch_dtype=torch.float32)
    vae.enable_tiling()
    image_encoder = CLIPVisionModel.from_pretrained(
        MODEL_21, subfolder="image_encoder", torch_dtype=torch.float32)
    pipe = WanImageToVideoPipeline.from_pretrained(
        MODEL_21, transformer=transformer, vae=vae, image_encoder=image_encoder,
        text_encoder=None, tokenizer=None, torch_dtype=torch.bfloat16)
    # model_cpu_offload keeps the transformer GPU-resident during denoise + offloads UMT5(gone)/CLIP/VAE.
    # On 16 GB the transformer must leave ~3-6 GB for 720p video activations, so GGUF_FILE_21 has to be
    # a quant <= ~12 GB (Q5_K_M and below). Q6_K (14 GB) spills here; sequential offload would fit but is
    # BROKEN on GGUF in diffusers 0.38 (accelerate meta round-trip drops quant_type -> KeyError), so a
    # smaller quant is the only path. ponytail: single offload mode -- nothing to configure.
    pipe.enable_model_cpu_offload()

    pe = prompt_embeds.to("cuda")
    ne = negative_prompt_embeds.to("cuda") if negative_prompt_embeds is not None else None
    outputs: list[str] = []
    for c in range(count):
        cur_seed = seed if count == 1 else ((seed + c) if seed is not None else (torch.seed() & 0x7FFFFFFF))
        gen = None if cur_seed is None else torch.Generator(device="cuda").manual_seed(cur_seed)
        clip_frames = pipe(
            image=image, prompt_embeds=pe, negative_prompt_embeds=ne,
            height=h, width=w, num_frames=frames, guidance_scale=guidance,
            num_inference_steps=steps, generator=gen, output_type="pil",
        ).frames[0]
        if do_loop:  # seam-free loop via mirror (last_image FLF is broken on this model)
            clip_frames = list(clip_frames) + list(clip_frames[-2:0:-1])
        clip_frames = _apply_cadence(clip_frames, cadence)
        out_c = out_path if count == 1 else _numbered(out_path, c)
        Path(out_c).parent.mkdir(parents=True, exist_ok=True)
        export_to_video(clip_frames, out_c, fps=FPS)
        outputs.append(out_c)
        tag = f" (seed {cur_seed})" if cur_seed is not None else ""
        print(f"[animate_21] clip {c + 1}/{count} -> {out_c}{tag}", flush=True)

    del pipe, vae, transformer, image_encoder
    _free()
    for out_c in outputs:
        rife_interpolate(out_c, interpolate)
        print(f"Wrote {out_c}", flush=True)
    return outputs[0] if count == 1 else outputs


# ponytail: --arch wan21 is foreground-only for now (no --dispatch/work wiring). Add it to dispatch()
# + work() once a quality test confirms 2.1-14B is worth adopting into the detached cover flow.


def loaded_models() -> list[str]:
    """Identifiers of whatever LLM(s) are currently loaded in LM Studio (queried fresh)."""
    r = subprocess.run([LMS, "ps", "--json"], capture_output=True,
                       encoding="utf-8", errors="replace", timeout=30)
    try:
        return [m["identifier"] for m in json.loads(r.stdout)]
    except (json.JSONDecodeError, KeyError, TypeError):
        return []


def dispatch(image: str, out: str, prompt: str, seed: int | None, loop: bool,
             steps: int = STEPS, frames: int = NUM_FRAMES, max_side: int = MAX_SIDE,
             pingpong: bool = False, cadence: int = 1, interpolate: int = 1,
             gguf: str | None = None, negative: str | None = None,
             cfg: float | None = None, count: int = 1) -> None:
    """Fire a detached one-shot Task Scheduler job (evict LLM -> animate -> reload), like
    gen_image.py. Survives this session dying when its LLM unloads ~1s after dispatch.

    CALLER MUST SERIALIZE: wait for one dispatch's output file to exist before firing the
    next --dispatch. Firing two within seconds of each other crashes both -- Windows Task
    Scheduler shares a console across one-shot tasks launched in quick succession, and the
    first task's process exit sends a close signal that kills its still-running sibling
    (`forrtl: error (200): program aborting due to window-CLOSE event`, confirmed 2026-07-02).
    This is independent of the GPU-wait loop in work()/ensure_gpu_free() -- that only guards
    the render itself, not Task Scheduler's console handling."""
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    task_name = f"AnimateCover_{ts}"
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    params_path = LOG_DIR / f"{task_name}.json"
    log_path = LOG_DIR / f"{task_name}.log"
    params = {"image": str(Path(image).resolve()), "out": str(Path(out).resolve()),
              "prompt": prompt, "seed": seed, "loop": loop,
              "steps": steps, "frames": frames, "max_side": max_side, "pingpong": pingpong,
              "cadence": cadence, "interpolate": interpolate, "gguf": gguf,
              "negative": negative, "cfg": cfg, "count": count,
              "task_name": task_name, "log": str(log_path)}
    params_path.write_text(json.dumps(params), encoding="utf-8")

    # Task Scheduler does NOT capture the /tr process's own stdout/stderr anywhere -- if the
    # process crashes before work() opens its log (argparse error, a module-level import
    # failure, an encoding crash under the task's console codepage, etc.), that failure is
    # totally invisible: `schtasks /query /v` shows `Last Result: 1` with NO log file at all
    # (seen 2026-07-02 -- two dispatches in a row failed to launch, root cause never
    # surfaced because there was nowhere for the crash to land). Fix: write a tiny .cmd
    # wrapper with the redirect baked in, and point /tr at that ONE file. Do NOT try to
    # inline a `cmd /c "..."` command with embedded quotes into /tr directly -- Python's
    # subprocess.run(list) re-escapes embedded quotes (list2cmdline) differently than a raw
    # shell invocation does, corrupting cmd.exe's doubled-outer-quote parsing and making
    # `schtasks /create` itself fail (confirmed 2026-07-02). A single quoted path to a
    # wrapper file needs no nested-quote gymnastics and matches the plain-path pattern that
    # has always worked for /tr.
    raw_log_path = LOG_DIR / f"{task_name}.raw.log"
    wrapper_path = LOG_DIR / f"{task_name}.cmd"
    wrapper_path.write_text(
        f'@echo off\r\nset PYTHONUTF8=1\r\n"{PYTHON}" "{SELF}" --params-file "{params_path}" > "{raw_log_path}" 2>&1\r\n',
        encoding="utf-8")
    tr = f'"{wrapper_path}"'
    subprocess.run(["schtasks", "/create", "/tn", task_name, "/tr", tr,
                    "/sc", "once", "/st", "23:59", "/f"],
                   check=True, capture_output=True, text=True)
    subprocess.run(["schtasks", "/run", "/tn", task_name],
                   check=True, capture_output=True, text=True)

    models = loaded_models()
    print(f"[animate_cover] dispatched detached task {task_name}")
    if models:
        print(f"[animate_cover] {', '.join(models)} will unload in ~1s -- this session loses its model now")
    else:
        print("[animate_cover] no LLM currently loaded -- nothing to unload")
    print(f"[animate_cover] log: {log_path}")
    print(f"[animate_cover] raw crash log (if the task fails to launch): {raw_log_path}")
    print(f"[animate_cover] output: {params['out']}")


def work(params_file: str) -> None:
    """Invoked BY the scheduled task: unload LLM(s), animate, reload, self-delete."""
    params = json.loads(Path(params_file).read_text(encoding="utf-8"))
    log_path = Path(params["log"])
    log_path.parent.mkdir(parents=True, exist_ok=True)

    with open(log_path, "a", encoding="utf-8") as log:
        def emit(line: str) -> None:
            print(line)
            log.write(line + "\n")
            log.flush()

        models = loaded_models()
        ok = False
        try:
            if models:
                emit(f"=== unloading {', '.join(models)} ===")
                for m in models:
                    subprocess.run([LMS, "unload", m], capture_output=True,
                                   encoding="utf-8", errors="replace", timeout=60)
                time.sleep(2)
            else:
                emit("=== no LLM currently loaded, skipping unload ===")

            # Full-flow GPU stage: wait for the VRAM to be free (unload settled, no parallel
            # render) before loading Wan. See cache_env.ensure_gpu_free.
            emit("=== waiting for GPU to be free ===")
            cache_env.ensure_gpu_free()

            count = params.get("count", 1)
            emit(f"=== animating {params['image']} -> {params['out']} (count={count}) ===")
            animate(params["image"], params["out"], params["prompt"],
                    params["seed"], loop=params["loop"],
                    steps=params.get("steps", STEPS), frames=params.get("frames", NUM_FRAMES),
                    max_side=params.get("max_side", MAX_SIDE), pingpong=params.get("pingpong", False),
                    cadence=params.get("cadence", 1), interpolate=params.get("interpolate", 1),
                    gguf=params.get("gguf"), negative=params.get("negative"),
                    cfg=params.get("cfg"), count=count)
            # count==1 writes the bare out path; count>1 writes out_0.mp4 .. out_(N-1).mp4
            # (see _numbered()) -- check whichever this run actually produced.
            expected = [params["out"]] if count == 1 else [_numbered(params["out"], c) for c in range(count)]
            ok = all(Path(p).exists() for p in expected)
        except Exception:
            import traceback
            emit("=== EXCEPTION during animation ===")
            emit(traceback.format_exc())
        finally:
            try:
                for m in models:
                    emit(f"=== reloading {m} ===")
                    subprocess.run([LMS, "load", m, "--gpu", "max", "-y"],
                                   capture_output=True, encoding="utf-8",
                                   errors="replace", timeout=300)
            except Exception:
                import traceback
                emit("=== EXCEPTION during reload ===")
                emit(traceback.format_exc())

        emit(f"=== DONE: {'OK' if ok else 'FAILED'} -> {params['out']} ===")
        task_name = params.get("task_name")
        if task_name:
            subprocess.run(["schtasks", "/delete", "/tn", task_name, "/f"],
                           capture_output=True, text=True)
            Path(LOG_DIR / f"{task_name}.cmd").unlink(missing_ok=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", help="cover still to animate (raw/pre-upscale)")
    ap.add_argument("--out", help="output mp4 path")
    ap.add_argument("--prompt", default=DEFAULT_PROMPT)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--no-loop", action="store_true", help="open-ended forward clip (no first==last loop)")
    ap.add_argument("--steps", type=int, default=STEPS, help=f"denoise steps (default {STEPS})")
    ap.add_argument("--cfg", type=float, default=None,
                    help=f"classifier-free guidance scale for the 5b path (default {GUIDANCE})")
    ap.add_argument("--frames", type=int, default=NUM_FRAMES, help=f"frame count (default {NUM_FRAMES})")
    ap.add_argument("--max-side", type=int, default=MAX_SIDE,
                    help=f"long-side render resolution (default {MAX_SIDE}; lower = faster test)")
    ap.add_argument("--count", type=int, default=1,
                    help="render N clips in one run, each a fresh random seed, WITHOUT reloading the "
                         "model between them (out.mp4 -> out_0.mp4, out_1.mp4 ...). Best for seed sweeps")
    ap.add_argument("--teacache", action="store_true",
                    help="enable First Block Cache (TeaCache family) to skip redundant steps -> faster")
    ap.add_argument("--teacache-thresh", type=float, default=0.03,
                    help="relative threshold for TeaCache; lower = STRICTER (fewer skips, higher fidelity)")
    ap.add_argument("--pingpong", action="store_true",
                    help="mirror-loop (forward+reverse) instead of first==last conditioning -- use "
                         "for one-way gestures (hair-play) that don't return to the start on their own")
    ap.add_argument("--cadence", type=int, default=1,
                    help="anime motion cadence: 1=smooth (every frame), 2='on twos', 3='on threes' "
                         "-- holds each frame N display-frames for hand-drawn anime stepping")
    ap.add_argument("--interpolate", type=int, default=1,
                    help="RIFE frame interpolation factor (1=off, 2/4): Nx frames at Nx fps (same "
                         "duration, smoother). Render fewer --frames + interpolate = faster + smooth")
    ap.add_argument("--nf4", action="store_true",
                    help="4-bit NF4 quantize the transformer (~10GB->3GB) so full 720p x 121 frames "
                         "(5s) fits 16GB VRAM and runs resident/fast. Small quality cost. Use for 5s clips")
    ap.add_argument("--int8", action="store_true",
                    help="8-bit (bitsandbytes) quantize the transformer (~10GB->5GB) -- higher fidelity "
                         "than --nf4, still fits a full ~121-frame 5s clip resident. Don't combine with --nf4")
    ap.add_argument("--gguf", action="store_true",
                    help="5b only: load the Q8_0 GGUF transformer (QuantStack/Wan2.2-TI2V-5B-GGUF, "
                         f"{GGUF_FILES['q8']}) instead of the bf16/bnb one -- a separate 5B in addition, "
                         "~int8-class VRAM (resident, --offload for full 121f). Don't combine with --nf4/--int8")
    ap.add_argument("--4bit", dest="gguf_q4", action="store_true",
                    help="5b only: load the Q4_K_M GGUF transformer (best Q4 k-quant, "
                         f"{GGUF_FILES['q4']}) -- implies the GGUF engine at 4-bit, ~nf4-class VRAM. "
                         "Smaller/faster than --gguf (Q8) at some fidelity cost. Don't combine with --nf4/--int8")
    ap.add_argument("--resident", action="store_true",
                    help="force the (unquantized bf16) pipe fully onto the GPU instead of CPU offload "
                         "-- faster, but only ~49-61 frames fit at 720p; pair with --chain for longer clips")
    ap.add_argument("--chain", type=int, default=1,
                    help="render N back-to-back segments (each from the prev last frame) to exceed the "
                         "single-gen ~5s ceiling; the final segment loops back to the cover. 1=single clip")
    ap.add_argument("--offload", action="store_true",
                    help="force CPU offload even with --nf4/--int8 (spills activations to RAM instead of "
                         "OOM-crashing) -- needed for the BASE (CFG) at full 121f. Slower but completes")
    ap.add_argument("--arch", choices=["5b", "14b", "wan21"], default="5b",
                    help="5b = Wan2.2 TI2V-5B (single transformer, default); 14b = Wan2.2 I2V-A14B "
                         "dual-expert (NF4 each + CPU offload); wan21 = Wan2.1 I2V-14B single dense "
                         "transformer via Q6_K GGUF + CPU offload. 14b/wan21 ignore --resident")
    ap.add_argument("--lightning", action="store_true",
                    help="14b only: apply the Lightning 4-step distill LoRA per expert (the '14B turbo', "
                         "4 steps / no CFG). Without it the 14b runs base ~40 steps + CFG (quality reference)")
    ap.add_argument("--negative", default=None,
                    help="override the negative prompt. "
                         "Use anti-distortion-only negatives when you WANT motion (turns/spins)")
    ap.add_argument("--dispatch", action="store_true",
                    help="run detached via Task Scheduler (evict LLM/animate/reload) -- use when "
                         "an LLM holds the GPU; this session loses its model")
    ap.add_argument("--params-file", help="internal: invoked by the scheduled task")
    args = ap.parse_args()

    if args.params_file:
        work(args.params_file)
        return
    if not args.image or not args.out:
        ap.error("--image and --out are required")
    # --4bit implies the GGUF engine at Q4_K_M; --gguf alone = Q8_0. None = the bf16/bnb path.
    gguf = "q4" if args.gguf_q4 else ("q8" if args.gguf else None)
    if gguf and (args.nf4 or args.int8):
        ap.error("--gguf/--4bit is its own quant; don't combine with --nf4/--int8")
    if args.dispatch:
        dispatch(args.image, args.out, args.prompt, args.seed, loop=not args.no_loop,
                 steps=args.steps, frames=args.frames, max_side=args.max_side,
                 pingpong=args.pingpong, cadence=args.cadence, interpolate=args.interpolate,
                 gguf=gguf, negative=args.negative, cfg=args.cfg, count=args.count)
    elif args.arch == "wan21":
        animate_21(args.image, args.out, args.prompt, args.seed, loop=not args.no_loop,
                   steps=(args.steps if args.steps != STEPS else STEPS_21), frames=args.frames,
                   max_side=args.max_side, pingpong=args.pingpong, cadence=args.cadence,
                   interpolate=args.interpolate, cfg=args.cfg, negative=args.negative,
                   count=args.count)
    elif args.arch == "14b":
        animate_14b(args.image, args.out, args.prompt, args.seed, loop=not args.no_loop,
                    steps=(args.steps if args.steps != STEPS else None), frames=args.frames,
                    max_side=args.max_side, pingpong=args.pingpong, cadence=args.cadence,
                    interpolate=args.interpolate, lightning=args.lightning,
                    nf4=args.nf4 or not args.int8, int8=args.int8,
                    negative=args.negative, chain=args.chain)
    else:
        animate(args.image, args.out, args.prompt, args.seed, loop=not args.no_loop,
                steps=args.steps, frames=args.frames, max_side=args.max_side,
                pingpong=args.pingpong, cadence=args.cadence, interpolate=args.interpolate,
                negative=args.negative, nf4=args.nf4,
                int8=args.int8, resident=args.resident, chain=args.chain, offload=args.offload,
                cfg=args.cfg, gguf=gguf, teacache=args.teacache, teacache_thresh=args.teacache_thresh,
                count=args.count)


if __name__ == "__main__":
    main()
