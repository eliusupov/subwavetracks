---
name: sixty-fps-and-motion-qc-tools
description: "video flow ships 60 fps via interpolate.py (RIFE-v4.6, torch-free, cap 60) inserted after loop-QC before 4K upscale; motion_qc.py = fast GPU-free robotic/smoothness QC"
metadata: 
  node_type: memory
  type: reference
  originSessionId: ab22e76c-d799-4e58-93b6-734542f7ca40
---

Two tools added 2026-06-29 for the video-composition flow (both fast, no torch):

**`src/music_channel/interpolate.py`** — RIFE-v4.6 (the installed `rife-ncnn-vulkan`, Vulkan/4080,
torch-free) interpolates any clip to a target fps, **capped at 60** (YouTube's max), hitting non-integer
factors like 24→60 (×2.5) exactly; no-ops if already ≥target. `animate_cover.rife_interpolate` now
delegates here (one RIFE impl). **Placement in the flow:** ONE pass on the QC-passed native master idle
loop — *after* loop-QC (never interpolate a reject), *before* the 4K upscale (interpolate the few-second
loop once; looping it to mix length keeps 60 fps for free with `-c:v copy`; never RIFE the 74-min video).
Shorts are already 60 fps inside `clip_to_short.py`. Every shipped video targets 60 fps. CLI:
`python src/music_channel/interpolate.py CLIP --fps 60 [--intermediate]`.

**`src/music_channel/motion_qc.py`** — fast GPU-free motion-FEEL QC (ffmpeg frame-diff + numpy): flags
the reliable robotic tells — **mid-gesture freezes**, **constant-speed** (via peak_dwell), **loop pops** —
plus beat-presence + jerk_rms; verdict SMOOTH/SLIGHTLY ROBOTIC/ROBOTIC. Jerk spikes are INFO (a
bounce/impact SHOULD spike), not penalized. Has `--selftest`. Use it in `inspect-video` / the realism
pass. `python src/music_channel/motion_qc.py CLIP --region feet|face|full|x0,y0,x1,y1`.

Both wired into `compose-video` + the `video-compositor` agent. Relate to [[animation-principles-reference]],
[[realism-pass-on-every-animation]].
