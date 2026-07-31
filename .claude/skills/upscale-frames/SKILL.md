---
name: upscale-frames
description: Upscale a SHORT video clip to 4K — extract frames, Real-ESRGAN x4, reassemble, delete frames. Use to sharpen an animation clip or short mp4. NOT single stills (gen_image.py --upscale-input); NOT a generative re-render.
disable-model-invocation: false
---

# Upscale a video clip to 4K (Real-ESRGAN x4)

Upscales a short clip by running each frame through the same **Real-ESRGAN x4** pass `art.py`
uses on stills, then rebuilding the video. Deterministic sharpening (no hallucinated content),
no generative re-render. Runs in `.venv`, CPU-light + GPU for the upscale; **no LM Studio
conflict** (the upscaler is tiny, but still check the GPU is free — see notes). Validated
2026-06-22 on the Mira cover animations.

## PREFERRED for a whole 9:16 short → `src/music_channel/shorts/upscale_4k.py` (PIPED, 2026-06-24)

If you're finishing a **dance/motion short** to 4K vertical, use the piped tool instead of the
manual frame loop below — it decodes the mp4 in-process, upscales each frame group (anime6b model
loaded once), and **pipes raw frames straight to ffmpeg H.265 + the source audio**. **No PNG
round-trip and no temp frames** (the disk I/O, not the upscale, was the bottleneck — the GPU was
idle waiting on 4K PNG encode). No-args runs the 3 Mira finals; `python upscale_4k.py IN OUT` for one.
It encodes with **NVENC** (hardware HEVC) so the pipe stays drained — software libx265 couldn't keep
up and buffered raw 4K frames in **system RAM** (~9 GB RSS; the spill was system memory, not VRAM).
`BATCH=2` is mandatory (`BATCH=3` = more in-flight frames = more system RAM). The
frame-by-frame method below is the older, slower, frame-littering fallback (use it for odd one-offs
or non-9:16 crops the piped script doesn't handle).

## When to use

Short clips: Wan cover-idle loops (winks/blinks/wind, 1–3 s), any animation that needs to hit
the 4K video target. For a **single still**, skip this — use `art.py --input <png> --out <png>`
(or `gen_image.py --upscale-input`) directly.

## The pipeline (per clip)

1. **Extract frames** — `ffmpeg -i clip.mp4 frames/%04d.png`.
2. **Batched Real-ESRGAN x4** — `art.py --input <f> --out <f>` for every frame in ONE call with
   **`--upscale-batch 2`** (the chosen optimum: ~2× faster than serial via batched-tile forwards,
   **quality-identical** — max diff 2/255 = cuDNN nondeterminism; N=3 ≈ 3.6× but 2 was picked).
   1280×736 → x4 = 5120×2944 per frame, ~5 s/frame.
3. **Reassemble to 4K** — `ffmpeg -framerate <fps> -i up/%04d.png -vf
   "scale=3840:2160:force_original_aspect_ratio=increase,crop=3840:2160,setsar=1" -c:v libx265
   -crf 16 -pix_fmt yuv420p -tag:v hvc1 clip_4k.mp4` (cover-crop to 16:9, no distortion). Match
   the source fps (`ffprobe -show_entries stream=r_frame_rate`). **Note the deliberate difference from
   the piped `upscale_4k.py`:** that one (and `compose-video` §A) does a **straight `scale` to the 4K
   target, no crop** — Wan 720p is 1280×704 = 1.82:1 and the ~2% stretch to 16:9 is invisible, whereas
   this fallback crops. Either is acceptable; don't mix them within one deliverable.
4. **DELETE the intermediate frames** — remove the extract/upscale working dir when done (a 60-frame
   clip's raws are ~2.5 GB of PNGs). Always clean up; keep only the `*_4k.mp4`.

## How to run

There's no single wrapper script — drive it from a small bash/python loop (see the validated
builders in `output/anim_test/`). Key points:
- `PY=D:/ai-music/.venv/Scripts/python.exe`; build ONE `art.py --upscale-batch 2 --input … --out …`
  call per clip (loads the upscaler once). For many clips, one call per clip is fine (model load is
  ~cheap); keep per-clip arg lists short (≤~60 frames) to stay under the Windows command-length cap.
- **GPU**: the upscale peaks ~5 GB; confirm the GPU is free first (`nvidia-smi`). It runs as an
  in-session background command (no LLM-evict dance needed for upscale-only). If something else holds
  the GPU, free it first.
- Run with `run_in_background` and poll the upscale log + reassembled mp4s; surface the 4K clips.

## Flags / knobs

- `art.py --upscale-batch N` — N frames per batched forward (default 1). **Use 2.** Higher N fits
  (VRAM scales with N) but 2 is the locked optimum; raise only if you measure a need.
- `--out-res WxH` on `art.py` resizes the x4 result to an exact size, but for clips it's cleaner to
  let ffmpeg cover-crop to 3840×2160 at reassembly (handles the aspect, no distortion).

See `docs/ENGINE_NOTES.md` § image-gen (`--upscale-batch` details) and `docs/cover/docs/IDLE_ANIMATION.md`
(where these 4K clips get composited into the cover frame).
