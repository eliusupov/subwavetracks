---
name: video-stage-art-and-compile
description: "Video stage: dual-engine still (art.py: flux/sdxl) + ffmpeg mix compile (video.py); runs in .venv, no new venv"
metadata: 
  node_type: memory
  type: project
  originSessionId: afa0e1a4-7247-4d4c-8db0-6492d9f16692
---

The YouTube video stage (2026-06-17). Two scripts, both run under **`.venv`** —
diffusers 0.38 + torch 2.7.1+cu126 were ALREADY installed there, so **no new venv was
needed for SDXL** (don't create one); FLUX.1-dev, the Real-ESRGAN upscale, and
`bitsandbytes` (all added 2026-06-18) also reuse this same venv.

- **`src/music_channel/art.py`** — one 16:9 still (or square, for `cover_art.py`), via
  a selectable `--engine`: `flux` (default, FLUX.1-dev, highest quality, 4-bit NF4
  quantized + GPU-resident, ~90-100s/image, gated HF repo) or `sdxl` (the two-stage
  ensemble: base `Lykon/dreamshaper-xl-1-0` + the official
  `stabilityai/stable-diffusion-xl-refiner-1.0` refiner, upgraded 2026-06-17 from plain
  SDXL base 1.0, faster ~30-45s/image, ungated). 1344×768 native bucket. Both engines
  finish through a Real-ESRGAN x4 upscale pass. See [[image-gen-model-upgrade]] for the
  full model/VRAM details (incl. why flux is NF4 now, not fp8+offload) and
  [[lmstudio-gpu-management]] for how `--engine` is dispatched through `gen_image.py`'s
  detached unload/generate/reload cycle. torchvision IS now in `.venv` (added for the
  `spandrel` upscaler) — pinned to `0.22.1+cu126` to match torch 2.7.1+cu126, don't let
  a later pip install silently bump it.
- **`src/music_channel/video.py`** — ordered WAVs + one looping still → **3840×2160 (4K/UHD,
  default)** **H.264/AAC** MP4 + a `<out>.tracklist.md` (per-track timestamps for the description).
  **Default bumped 1440p→4K 2026-06-21** because **YouTube tiers AUDIO quality by video
  resolution**: 1080p/1440p land on the crushed ~126k AAC path, 4K (2160p) gets the high-bitrate
  Opus tier (~160-256k). User reported the 1440p upload "crushed" the WAV sound — 4K is the fix.
  `RES_MAP`/`DEFAULT_RES="4k"` + a `--res {1440,2160,4k}` flag; the orchestrator calls video.py
  with no `--res`, so every future video is 4K automatically. Lanczos scale flag added for the
  upscale. **`cover_art.py` now ALSO renders natively at 4K** (see [[retro-cover-art-frame]] —
  `RENDER_SCALE=2` supersamples the whole frame), so the still is a true 3840×2160 PNG and
  video.py's `scale=3840:2160…,crop=3840:2160` is a no-op on it (no upscale of a 1080p frame).
  Tracks joined with a short **equal-power crossfade** (`acrossfade c1=c2=qsin`, default **0.25 s**,
  `--crossfade` tunable). **Codec DEFAULT switched H.264→H.265/HEVC 2026-06-21** (user: "do h265,
  next videos will be 265"): `CODEC_ARGS`/`DEFAULT_CODEC="h265"` + a `--codec {h264,h265}` flag;
  orchestrator passes none, so all future videos are H.265. **H.265 ~halves the ~850MB-at-4K
  upload file at equal quality, with ZERO audio impact** (audio is a separate AAC 320k stream — the
  video codec never touches it) and no delivered-quality change (YouTube re-encodes on upload; the
  audio tier is RESOLUTION-driven, not codec-driven). Caveat: **libx265 has no `-tune stillimage`**
  (x264-only), so that still-image optimization stays on the h264 path only; the h265 path adds
  `-tag:v hvc1` for Apple/QuickTime playback and encodes slower than x264. libx265 confirmed present
  in the winget ffmpeg build. **Pad a track with trailing silence** via
  `ffmpeg -af "apad=pad_dur=N"` (used to add 2s to nocturne for Vol 1 — re-run the frame +
  metadata after so the runtime total / timestamps update; metadata.py `--llm none` keeps it
  GPU-free, then restore the hand-written blurb).
- First output: 2 mixes from session `output/20260617_172943/` — 7 unique songs each, no overlap,
  SA3/ACE engines interleaved, each profile once per video. See [[two-engine-music-pipeline]],
  [[never-use-c-drive-nvme-only]] (caches pinned via `cache_env`, imported first in `art.py`).
- PENDING next: YouTube upload (no upload script exists yet, needs Google Cloud OAuth
  credentials set up first). Jinja2 metadata is done — `metadata.py`, see
  [[channel-brand-identity]]; no AI-content disclaimer is included anywhere — removed
  2026-06-17, same memory. A third video ("Volume 1", combining all 14 tracks from this same
  session) is in progress — see [[retro-cover-art-frame]]'s resume-here section.
