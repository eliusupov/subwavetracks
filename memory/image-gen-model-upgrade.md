---
name: image-gen-model-upgrade
description: art.py is dual-engine — FLUX.1-dev (NF4-quantized, GPU-resident, default) or SDXL DreamShaper+refiner, both finished with a Real-ESRGAN x4 upscale pass
metadata:
  node_type: memory
  type: project
  originSessionId: afa0e1a4-7247-4d4c-8db0-6492d9f16692
---

`art.py`'s `generate()` (called by both itself and `cover_art.py`, dispatched via
`gen_image.py`) supports two engines via an `engine` param / `--engine` CLI flag
(default `"flux"`), both finished with the same post-processing upscale:

- **`flux`** — FLUX.1-dev (Black Forest Labs, 12B rectified-flow transformer,
  `diffusers.FluxPipeline`). **4-bit NF4 quantized via `bitsandbytes`** (`pip install
  bitsandbytes`, native win_amd64 wheels, no torch/torchvision conflict) — both the
  transformer (`FluxTransformer2DModel.from_pretrained(..., subfolder="transformer",
  quantization_config=diffusers.BitsAndBytesConfig(load_in_4bit=True,
  bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16))`) AND the T5 text
  encoder (`transformers.T5EncoderModel.from_pretrained(..., subfolder="text_encoder_2",
  quantization_config=transformers.BitsAndBytesConfig(same kwargs))`) — the two
  multi-GB pieces. Both pre-quantized components get passed into
  `FluxPipeline.from_pretrained(transformer=..., text_encoder_2=..., torch_dtype=bf16)`
  then `.to("cuda")`, so the **whole pipeline sits resident on the GPU at once**, no
  `enable_model_cpu_offload`. Runs `FLUX_STEPS=28`, `FLUX_TRUE_CFG_SCALE=4.0` (real
  negative-prompt CFG, confirmed necessary by test: at `true_cfg_scale=1.0`
  — FLUX's single-pass distilled guidance, which has no concept of a negative prompt —
  a neon-cityscape test prompt rendered garbled pseudo-text on every sign; with CFG
  back on the same prompt/seed came out clean). ~90-100s per image total.

  **War story — don't repeat the fp8+offload design:** the first working version of
  this engine stored the transformer in fp8 (`enable_layerwise_casting`) and
  CPU-offloaded everything else (`enable_model_cpu_offload`) to fit 16GB. It was
  *correct* but pathologically slow — a single image ran past a 30-minute subprocess
  timeout without ever finishing (confirmed via `nvidia-smi` showing 100% GPU util and
  climbing process CPU-time throughout, i.e. it wasn't hung, just absurdly slow). Root
  cause: combining `enable_layerwise_casting` with `enable_model_cpu_offload` on a 12B
  model means constant CPU<->GPU shuttling on top of the fp8<->bf16 cast hooks, and that
  shuttling — not the step count, not CFG's 2x cost — was the actual bottleneck. Fully
  quantizing to NF4 and going GPU-resident instead (no offload at all) eliminated it:
  same 28×2 (CFG) forward passes now take under 2 minutes including model load. If a
  future "fits in X GB" pressure comes up again, prefer shrinking weights enough to go
  fully resident over any offload scheme — offload looks like the memory-safe choice but
  was the actual perf killer here.

  Gated HF repo — the account behind `HF_TOKEN` must accept the license once at
  https://huggingface.co/black-forest-labs/FLUX.1-dev (confirmed via
  `GatedRepoError`/403 before acceptance, success after). License permits commercial use
  of Outputs (generated images); only model redistribution/distillation is restricted.
- **`sdxl`** — the original two-stage "ensemble of expert denoisers" pipeline: base
  `Lykon/dreamshaper-xl-1-0` (SDXL finetune, openrail++) + refiner
  `stabilityai/stable-diffusion-xl-refiner-1.0`, sharing `text_encoder_2`/`vae` between
  the two, `denoising_end`/`denoising_start` handoff at `SDXL_HIGH_NOISE_FRAC=0.8`. This
  was the sole engine from the 2026-06-17 upgrade (replacing plain SDXL base 1.0) until
  flux was added alongside it 2026-06-18 — kept, not replaced, because it's faster and
  ungated, useful when flux's extra latency/VRAM isn't worth it for a given run.

**Post-processing (2026-06-18, applies to both engines):** a Real-ESRGAN x4 upscale via
`spandrel` (`ModelLoader(device=...).load_from_file(path)` on `RealESRGAN_x4plus.safetensors`
from the ungated `Comfy-Org/Real-ESRGAN_repackaged` HF repo, ~67MB) — deterministic
super-resolution, not a second generative denoise, so it sharpens without hallucinating
new content. Chosen over the `realesrgan` PyPI package because that depends on `basicsr`,
which has a documented broken import (`torchvision.transforms.functional_tensor`, removed
in modern torchvision). Final image is saved at the upscaled (4x) resolution;
`video.py`'s ffmpeg scale and `cover_art.py`'s PIL resize already handle arbitrary input
resolution, so neither needed changes.

**Upscaler model is now SELECTABLE, default = anime6b (2026-06-24).** `art.py` has an
`UPSCALE_MODELS` registry + `UPSCALE_MODEL` default + `--upscale-model {anime6b,general}` CLI flag
(global set from args in `main()`, so all upscale call sites read it). **Default = `anime6b` =
`RealESRGAN_x4plus_anime_6B.pth` from HF repo `ximso/RealESRGAN_x4plus_anime_6B`** — purpose-built
for anime line art (our girls are anime → cleaner linework, no photo-noise) AND ~3.7× fewer params
(4.5M vs ~16.7M) → faster. `general` = the old `RealESRGAN_x4plus.safetensors` (`Comfy-Org/Real-ESRGAN_repackaged`),
KEPT for photographic content. spandrel auto-detects the arch from the file (RRDBNet-6B vs -23B), so
swapping is just a different file. The `anime6b` repackaged file isn't in the Comfy-Org repo (only
the general one is) — hence the `ximso/...` .pth source.

**Shorts 4K upscale is PIPED / in-memory now (2026-06-24) — `src/music_channel/shorts/upscale_4k.py`.**
For upscaling a whole short clip to 4K vertical (2160×3840), the old extract-to-PNG → `art.py
--upscale-batch` per-chunk → reassemble → delete-frames flow was replaced by a **piped in-memory**
path: decode the source mp4 in-process (`cv2.VideoCapture`), upscale each frame group with the SAME
`art._load_upscaler` (loaded ONCE) + `art._apply_upscale_group`, and **pipe raw `bgr24` frames
straight to one `ffmpeg` process's stdin, encoded by NVENC** (`-f rawvideo … -i - -i src -map 0:v
-map 1:a hevc_nvenc -preset p6 -cq 19 -tag:v hvc1 -shortest`). Why piped: the GPU was sitting **idle
waiting on 4K PNG encode/read-back** — the per-frame disk round-trip, not the upscale, was the
bottleneck. Piping removed it (no temp frames left at all — solves the [[clean-intermediate-cache]]
problem for free). **Why NVENC (the load-bearing detail):** software `libx265` can't encode 4K as
fast as the upscaler produces frames, so `ffmpeg` buffered the raw 4K frames in **SYSTEM RAM** (its
RSS climbed to ~9 GB) — *that* was the spill (system memory, **not** VRAM; an early `nvidia-smi`
misread blamed VRAM). NVENC encodes 4K in real-time on the GPU's dedicated encoder block, so it drains
the pipe and keeps `ffmpeg` RAM **bounded** (≈0.8 GB on short clips; a longer one plateaus at a steady few GB — ~8 GB on the 33 s short — vs libx265's unbounded climb). **`BATCH=2` is mandatory** — `BATCH=3` keeps more
frames in flight = more system RAM (the original user finding: "leaking into system mem"); do NOT
raise it even with the lighter anime6b model. (`PYTORCH_CUDA_ALLOC_CONF=expandable_segments` was tried
but is unsupported on this Windows torch build — a no-op; the fix was the encoder, not VRAM.)

**The upscale is TILED (2026-06-18) — never make it whole-image again.** Real-ESRGAN's
VRAM scales with the *input* pixel count; a whole-image forward at sdxl's then-1536×864
overran 16GB and *froze the process* (Windows spills VRAM to system RAM → ~100× slower,
no crash, no log — looked hung). This was **resolution-driven, not count-driven**: a
1-image run froze identically; an earlier "worked with 2 images" run was just at a smaller
resolution. Fix: `_apply_upscale` tiles the input into `UPSCALE_TILE=512`px tiles with a
`UPSCALE_OVERLAP=32`px halo (upscaled then trimmed so the receptive field straddles
borders), capping per-forward VRAM to a constant regardless of image size. Verified
bit-identical to a whole-image pass across all resolutions (incl. odd sizes) with a
nearest-neighbor fake model. `_upscale` was split into `_load_upscaler` (load once per
batch) + `_apply_upscale` (per-image, frees only per-tile tensors); single-image
`generate()` uses the `_upscale` convenience wrapper (load→apply→free). **Measured VRAM
(2026-06-19, 1024²→4096², `torch.cuda.max_memory_*`): peak ~3.5GB allocated / ~5.4GB
reserved, model weights only 128MiB, ~6s/image.** Bounded by the 512² tile, not the input
— a 1920×1088 render peaks the same. The ~5.4GB reserved is the figure that has to co-fit
with anything else: 13GB FLUX + 5.4GB > 16GB, which is exactly why the generator is freed
before the upscaler loads.

**Why both engines instead of replacing SDXL with flux:** initial ask was "way better
quality" + "get the highest-quality model that fits us, I want both [refiner AND new
model]" (flux was first added as a straight replacement) — then the user explicitly
asked to keep SDXL available too ("I still want to freely use the sdxl path with
upscaling and all, so let me choose before I generate"), making engine choice a
per-generation decision rather than a fixed pick. `gen_image.py` forwards `--engine`
through to `art.py` for the whole batch in one dispatch call; `cover_art.py`'s
`generate_art()` takes the same `engine` kwarg.

**Multi-image batch keeps the generator model resident — TWO-PHASE on purpose
(2026-06-18):** `art.py` accepts repeated `--prompt`/`--out` OR a single pair plus
`--count N` (N variations of one prompt, `_0`/`_1`/... appended to the `--out` stem, each
its own random seed; `--seed` can't combine with `--count > 1`). For a multi-image batch
it loads the generator (flux/sdxl) **once** and renders every image **one-by-one with the
model resident** — no reload between images (that's the whole point: the disk→GPU model
load, not the denoising steps, dominates per-image cost). The critical constraint: the
generator and the Real-ESRGAN upscaler **cannot co-reside in 16GB** — together they peak
~15.7GB and thrash, and the first naive attempt (upscale each image inline while the
generator stayed resident) **froze the process indefinitely with no crash or log output**
(GPU pegged near-full). The fix is two phases in `main()`: phase 1 loads the generator
once and produces every *raw* (pre-upscale) image sequentially, **saving each raw to its
final path as it lands** (so a real file appears per image during generation instead of
nothing until the end, and so phase 2 needn't hold them all in RAM) and clearing per-image
GPU buffers (`gc.collect()`+`empty_cache()`) each iteration; phase 2 frees the generator
(`_free()`), loads the upscaler **once** (`_load_upscaler`), then reloads each raw **from
its on-disk PNG** one at a time, upscales (tiled), and overwrites in place. The duplicated
`_generate_flux`/`_generate_sdxl` were refactored into `_load_*` / `_run_*` helpers
(`ENGINES` maps name → `(load_fn, run_fn, default_w, default_h)`); the single-image
`generate()` (used by `cover_art.py`, signature unchanged) reuses them and still frees the
generator before upscaling, so its memory behavior is identical to before. `gen_image.py`
expands `--count` into numbered out paths up front (for accurate dispatch + DONE logging),
then forwards the whole batch as a SINGLE `art.py` call (no longer one subprocess per
image).

**Nothing in the batch scales with image count (2026-06-18, after a 5-image SDXL run
froze):** generator + upscaler each load once; per-image GPU is cleared each iteration; the
upscale is tiled (capped VRAM); and raws round-trip through disk rather than accumulating in
a `raws` list in CPU RAM (the original two-phase design held every PIL in RAM — ~4MB each,
fine at 5 but unbounded at thousands; reloading from the already-saved PNG removed it). Net:
a 10,000-image batch has the same peak GPU **and** CPU memory as a 1-image one.

**`--no-upscale` (2026-06-18) — skip the Real-ESRGAN pass for quick drafts.** A flag on
both `art.py` and `gen_image.py` (and `generate(..., upscale=False)` for the in-process
single-image path); saves the raw render at its generation resolution. Works for single,
batch and `--count` runs — in the batch path it just returns after phase 1 (raws are
already written to their final paths), so phase 2 never loads the upscaler.

**img2img — refine/improve an existing image (2026-06-18, flux-only).** `art.enhance()` +
`--init-image <path>` / `--strength` (also on `gen_image.py`). Uses
`FluxImg2ImgPipeline`, sharing the SAME NF4 transformer+T5 as text2img via the new
`_flux_components()` helper (refactored out of `_load_flux`). `strength` = drift from input
(0 = identical, 1 = ignore it = pure text2img, drops the init; default 0.35 keeps
composition and just cleans/sharpens linework + detail; effective steps = `FLUX_STEPS×strength`).
**GOTCHA fixed in testing:** FLUX img2img defaults to a square 1024×1024 when width/height
aren't passed — it ignored the 1344×768 init and output a squished 4096×4096;
`_run_flux_img2img` now passes `width=image.width, height=image.height` (init resized to /16
first). Verified on `cover_v3.png`: at strength 0.35 it cleaned the linework, made the
garbled car badge read a legible "RX-7", and kept the exact composition; correct 16:9
5376×3072 out. SDXL img2img is a separate pipeline, not wired up — `enhance()` raises if
engine != flux.

**img2img is BATCHED like text2img (2026-06-18, later same day).** Originally single-image;
now one init image → several variations of it in one model-load via `--count N` (or repeated
`--prompt`/`--out`). `_img2img_batch(jobs, init, strength, negative, upscale)` preps the init
ONCE (`_prep_init`: open + resize to /16), loads `FluxImg2ImgPipeline` once, renders every
variation with the model resident (saving each raw to disk as it lands), frees it, then
loads Real-ESRGAN once and upscales all from disk — the same two-phase, count-independent-
memory design as the text2img batch. `enhance()` is now a one-job wrapper over it. `gen_image.py`
allows `--init-image` with `--count N` (relaxed from "single only") and forwards through the
detached dispatch. Empirically (cover-art iteration): on a fixed prompt+init, **strength
0.25–0.3 barely reworks** (re-renders what's there, won't fix a bad hand/arm — low strength
just cleans), **0.35 is the sweet spot** for genuine cleanup that still holds the pose,
**0.5+ drifts** the composition, **0.8–1.0 ≈ a new image**.

**Masked inpaint / target-fix was built then REMOVED (2026-06-18).** A `FluxInpaintPipeline`
mode (`--mask`, `repair()`, `_load_flux_inpaint`/`_run_flux_inpaint`, mask handling in
`_prep_init`/`_img2img_batch`) was added to fix one region (e.g. a hand) without touching the
rest, then the user had it ripped out the same session. Reasons it didn't earn its keep:
(1) getting the mask onto the right pixels was fiddly and error-prone (repeatedly masked the
wrong area — needed coordinate-grid overlays to locate features); (2) full-frame img2img at a
moderate strength was the workflow the user actually preferred. Don't re-add inpaint without a
concrete, repeated need — and if you do, build a mask-placement aid first.

**Render resolutions (2026-06-18, user-tuned down for VRAM headroom):** flux 1920×1088
(full-HD), sdxl **1280×720** (720p, just under SDXL's 1024² native bucket → low generation
VRAM + no native-bucket duplication artifacts). `WIDTH`/`HEIGHT` = sdxl default,
`FLUX_WIDTH`/`FLUX_HEIGHT` = flux. The tiled x4 upscale takes either well past the 1920×1080
video target, so render res is now a free VRAM/quality knob, not constrained by the upscale.
The user walked sdxl 1344→1920→1536→1280 to find the comfortable point; 720p is where it sat.

**Two resolution flags (2026-06-19) — `--render-res` and `--out-res`.** Originally a single
overloaded `--res` (render-res in gen mode, target-res in upscale-only); the user found that
confusing AND wanted to set render+final in ONE generate call, so it was split:
- **`--render-res WxH`** — the resolution to RENDER at. Overrides the engine default and
  `--square`/`--cover`. Generation only (errors in `--input` mode); rejected with
  `--init-image` (img2img uses the init's own dims).
- **`--out-res WxH`** — the FINAL output resolution AFTER the fixed x4 upscale: the x4 runs
  first, then the result is Lanczos-resized to exactly this. Requires the upscale pass (errors
  with `--no-upscale`). Works while generating OR in `--input` mode.

The split is load-bearing because **the generation upscale is ALWAYS a bare x4** — a lone
`--render-res 1920x1080` outputs 7680×4320 (render×4), not 4K. `--out-res` is the only knob
for the final size. So 1080p→4K in one call: `--render-res 1920x1080 --out-res 3840x2160`
(FLUX can't do 1080 since 1080 isn't ÷16 → use `--engine sdxl|wai`, or FLUX's `1920x1088`).
Both dims ÷8. `_parse_res(ap, flag, s)` validates both; threaded into `generate(out_res=)`, the
batch phase-2 resize, and `_upscale_only_batch(inputs, outs, out_res=None)`. **Direct `art.py`
only — `gen_image.py` forwards neither** (its generation jobs are always `--square` covers;
`--upscale-input` doesn't pass `--out-res` either).

**Lesson:** when fitting two GPU-heavy models in tight VRAM, run
them in separate phases rather than co-resident — and when a batch hangs with the GPU
pegged, suspect co-residence (or a single oversized forward spilling to system RAM)
before suspecting a logic bug. (Also: stale CUDA memory after
a `kill -9` doesn't release instantly on Windows — always confirm `nvidia-smi` shows free
VRAM before launching a new run, or you'll OOM/thrash a perfectly correct script.)

**Sharp edges hit during install — don't repeat:**
- `pip install spandrel ...` pulls in `torchvision` as a dependency; an unpinned install
  silently upgraded `torch` away from the project's required `torch==2.7.1+cu126` in the
  `.venv`, breaking `stable_audio_3`/`torchaudio`. Fixed with
  `pip install --no-deps --force-reinstall torch==2.7.1+cu126 torchvision==0.22.1+cu126 --index-url https://download.pytorch.org/whl/cu126`
  (0.22.1 is the correct official pairing for torch 2.7.1).
- `pip install bitsandbytes` (0.49.2) was clean by contrast — checked with
  `pip install --dry-run` first, confirmed it only needs `torch<3,>=2.3` (already
  satisfied) and ships native `win_amd64` wheels, no Windows build step needed.
- General rule: before installing anything new into `.venv`, check it for the
  silent-torch/torchvision-upgrade risk first (dry-run or read its declared deps).

See [[retro-cover-art-frame]] for the cover-frame redesign that happened alongside the
original SDXL upgrade, [[never-use-c-drive-nvme-only]] for the cache-pinning rule both
engines still rely on, and [[lmstudio-gpu-management]] for how `gen_image.py` dispatches
`--engine` through the detached unload/generate/reload cycle.

**Upscale-only mode (2026-06-18).** `art.py --input <path> --out <path>` (repeatable 1:1
pairs) Real-ESRGAN x4's an already-rendered still with no generation step — reuses
`_load_upscaler`/`_apply_upscale` (same tiled, load-once-per-batch discipline). `gen_image.py
--upscale-input <path> --out <path>` dispatches it through the same detached Task Scheduler
unload/reload cycle as generation (the upscaler is small but still wants the LLM's VRAM
freed). Built so a candidate still picked by eye (raw, unupscaled) can be sharpened on its
own without re-rolling the generation seed.

**`--upscale-batch N` (2026-06-22) — batched-tile upscale, the speedup for many same-size
frames (e.g. upscaling a video clip frame-by-frame).** Upscale-only mode (`--input`) processes
N frames per batched forward: `_apply_upscale_group` stacks the tile at each grid position
across N frames into ONE `model(batch)` call, so the per-tile `gc.collect()`+`empty_cache()`
sync (the real cost — Real-ESRGAN compute is tiny) is paid once per N frames instead of per
frame. Output is **quality-identical** to batch=1 (verified: max diff 2/255 on <3% of px = pure
cuDNN conv nondeterminism, imperceptible — same tiling/stitching). **Default 1** (unchanged
single-frame behavior everywhere; generation paths untouched). **N=2 is the chosen optimum for
frame upscaling** (user, 2026-06-22) — ~2× faster than serial; N=3 ≈ 3.6× but 2 was picked.
VRAM scales with N (batch=2 ~peaks low single-digit GB on the 1280×736 clips, fits easily).
Falls back to per-image if a chunk isn't uniform-size. Wired: `_upscale_only_batch(..., batch=N)`,
CLI `--upscale-batch N`. Used to push the Wan cover-animation clips ([[cover-animation-wan]]) to 4K.

**`art.py --square` (2026-06-18) — generate at `SQUARE_SIZE=1024` instead of the engine's
16:9 default, to fit `cover_art.py`'s square art window with no cropping.** `gen_image.py`
now ALWAYS passes `--square` for generation jobs (not upscale-only jobs) — these stills exist
solely to become a video's cover art, so there's no case where a 16:9 render from
`gen_image.py` is actually wanted; cropping a 16:9 down to square afterward was strictly worse
than generating square to begin with. If `art.py` is ever used directly for some other 16:9
purpose, omit `--square` (it defaults off there).

**`cover_art.py`'s non-square-art crop now takes the RIGHT side, not the center (2026-06-18).**
`compose_frame`'s fallback crop (for art that wasn't generated square, e.g. older 16:9 stills)
changed from a center-crop to a right-aligned crop (`left = w - side`, vertically still
centered) — the user's candidate renders consistently framed their subject toward the right
of the 16:9 canvas, and a center-crop was cutting into it. Don't revert to centering without
checking new art's framing first.
