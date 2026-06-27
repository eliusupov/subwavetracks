# Character animation exploration (parked WIP)

Goal: animate a character girl (Mira) — either bring a still "alive" (breath/stretch/bounce) or
**drive her with a motion video** (dance) — in clean **anime/WAI-Illustrious style**, on an
**RTX 4080 SUPER 16 GB**, no paid APIs. Parked on this branch; `main` is clean of it.

> All these scripts are **prototypes** with hardcoded absolute paths (`D:\ai-music\...`,
> `output/test/...`). They are not wired into the repo's pipelines. They run against a separate
> **ComfyUI install at `D:\ai-music\ComfyUI`** (custom nodes: `ComfyUI-GGUF`,
> `comfyui_controlnet_aux`, `ComfyUI-VideoHelperSuite`) reusing `D:\ai-music\.venv`.

## What works (the validated pipeline)

**ComfyUI Wan 2.2 **5B Fun Control** (GGUF Q8) is the sweet spot for our 16 GB** — near-lossless,
fits with headroom (~8 GB), anime-capable, pose-driveable. Pipeline:

1. **DWPose detect** the character's pose from her anime image — the trick: anime defeats the
   person-detector, so run the **pose estimator with NO bbox detector** (`det_filename=None`,
   whole-image). OpenPose returns 0 poses on anime; DWPose-no-bbox works (15/18 kpts).
   → `detect_pose.py`, `detect_pose2.py`, `dwpose_nobbox.py`.
2. **Animate the skeleton** — two families:
   - *Procedural* (good for simple motions): `animate_detected.py` (bounce: IK arms + easing +
     lat-press biomechanics + arm-damp to keep hands still), `animate_stretch.py` (chin-up stretch,
     pure vertical lift = NO frame rotation), `skel_quality.py` (2-bone IK + asymmetric easing).
   - *Motion transfer* (real dance): `motion_transfer.py` — DWPose-extract a driving video, then
     **FK retarget** (keep the CHARACTER's bone lengths, apply only the driver's joint ANGLES) so
     her proportions are preserved (a naive root+scale retarget CRUNCHES her). `--arm-damp` holds
     arms at rest so hands don't jumble.
3. **Render** via `run_fun.py` (Wan22FunControlToVideo workflow, headless ComfyUI API):
   reference image + control skeleton video → KSampler (uni_pc/simple, 30 steps, cfg 5) → mp4.
   Resolution MUST be /32 (480×832 ✓, **704×1280** ✓; 720 is NOT /32 → tensor-size crash).
4. Upscale: Real-ESRGAN anime via `src/music_channel/shorts/upscale_4k.py` (patched here to handle
   audio-less clips).

## Key findings / dead ends (don't relearn these)

- **AnimateDiff (SDXL) is a dead end** — only the weak `sdxl-beta` motion adapter exists → a
  flickery slideshow, not motion (`animatediff_mira.py`). The *good* AnimateDiff (Lightning/v3) is
  SD1.5 → can't load Mira's SDXL LoRA (`animatediff_sd15.py`).
- **VACE 1.3B → renders realistic, not anime** (too weak to hold the anime reference).
- **14B (VACE / Fun Control / Animate) thrashes in *diffusers*** on 16 GB (transformer + video
  activations overflow; `sequential_cpu_offload` is INCOMPATIBLE with GGUF → KeyError). BUT it
  **fits in *ComfyUI*** thanks to native block/T5 offload (umt5 to system RAM; needs 24–32 GB RAM).
  `vace_bounce14b.py` = the failed diffusers VACE-14B attempt.
- **Wan 2.2 Animate (14B)** RUNS on 16 GB via ComfyUI (~15.4 GB peak) and does full-body dance
  with auto-retarget + hands + (optional) face/expression — BUT it's a *replacement* model: it
  **re-synthesizes the character and loses exact identity / proportions / color** (pulls toward the
  driver). For *preserving a specific anime character*, image-conditioned **Fun Control beats it**.
  `run_animate.py` = the Animate workflow.
- Resolution must be divisible by 32 for Wan; quant ladder: Q4_K_M = good floor, Q2 = too lossy
  (a smaller model at high quant beats a bigger model at Q2).

## Recommended next step when resumed

Fun Control 5B + FK retarget at **704×1280** + Real-ESRGAN upscale (preserves her identity,
proportions, color), choosing arms-locked (clean hands, body dances) or arm-damp ~0.5 (some arm
motion). Wan-Animate only if exact-identity preservation stops mattering.

## Models pulled (on D:, not in git)

`ComfyUI/models/`: `unet/Wan2.2-Fun-5B-Control-Q8_0.gguf`, `unet/Wan2.2-Animate-14B-Q4_K_M.gguf`,
`vae/Wan2.2_VAE.safetensors`, `vae/wan_2.1_vae.safetensors`, `clip_vision/clip_vision_h.safetensors`,
`text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors`. Anti-realistic Wan2.1 LoRA at
`D:\ai-music\lora\wan-anime\`. `dl_*.py` document each download.
