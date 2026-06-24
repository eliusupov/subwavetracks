# shorts/ — character motion shorts (dance + virtual camera)

Turn tiny Wan clips of a recurring girl into full-length, *alive*, **filmed-looking** YouTube Shorts.
Built + tuned 2026-06-24 on Mira Vol 1 (shorts 1–3). Two layers: the **dance** (manufactured motion)
and the **virtual camera** (simulated operator). The camera and the dance are ONE system — the camera
must fit the composition.

## Read these
- **`SHORTS_ANIMATION_PLAYBOOK.md`** (repo root) — making the dance: interpolate-before-speed, the
  ease→thrust move model, off-beat humanity, phrasing/density, 9:16 render rule, crop→ESRGAN-4K finish.
- **`SHORTS_CAMERA_SCENARIOS.md`** (repo root) — the virtual camera engine + per-shot profiles
  (selfie / model shoot / performance / candid / beauty). The generic, reusable model.
- **`SESSION_KNOWLEDGE.md`** (this folder) — the full decision log / journey (every insight, in order).
- Memory: `clip-to-short-dance-pipeline`. Skill: `animate-dance-short`. CLAUDE.md → "Shorts".

## Scripts (this folder)
- **`build_dance.py`** — builds the camera-free dance: interpolate each clip to 96 fps (blend for slow
  clips, **mci for fast**), cut "moves" (ease-in → slow bloom OUT → accelerating SHARP thrust IN →
  hit), sequence them (phrased, off-beat), extract the hottest audio section. Outputs `*_seq.mp4` +
  `*_au.wav` per short. Configs (clips, depths, sequence, song) are inline — edit per short.
- **`camera.py`** — the **content-aware virtual camera** (final = the "snap-mask" engine). Per-frame
  OpenCV affine (dolly/pan/roll) + handheld tremor on an oversampled frame → crop 9:16. Decisions:
  reframe on **pose-ends**, **likelihood/restlessness** frequency (+ start/end padding, min-hold),
  framing **by pose depth** (deep→full, shallow→tight), **loop-aware** (zoom in on forward / out on
  reverse), **snap-masking** (camera moves across jarring boomerang reversals; island-fill bare ones).
  Knobs at top: `LIKELIHOOD`, `MIN_HOLD`, `PAD_BOOST`, zoom targets, tremor, transition window.
- **`upscale_4k.py`** — **PIPED / in-memory** 4K finish: decode the mp4 in-process (cv2) → Real-ESRGAN
  x4 (anime6b, loaded once) → resize to 2160×3840 → pipe raw frames straight to one ffmpeg **NVENC** H.265 +
  source-audio process. **No PNG round-trip, no temp frames** (the GPU was idle waiting on 4K PNG
  encode in the old frame-file flow). NVENC (hardware HEVC) encodes 4K in real-time so the pipe stays
  drained and ffmpeg RAM stays **bounded** (≈0.8 GB on short clips; a longer one plateaus at a steady few GB, ~8 GB on the 33 s short) — software libx265 couldn't keep up and buffered raw 4K
  frames in **system RAM** (~9 GB RSS); that was the spill, NOT VRAM. `BATCH=2` mandatory (3 = more
  in-flight frames = more system RAM). No-args = the 3 Mira finals (3→1→2); or `python upscale_4k.py IN.mp4 OUT.mp4`.
- **`_evolution/`** — the camera as it was built up (keyframed handheld → content-aware → loop-aware),
  kept for reference. `camera.py` supersedes them.

## Pipeline
```
build_dance.py   →  *_seq.mp4 (dance, no camera) + *_au.wav (hot section)
camera.py        →  mira_short_NN.mp4  (720×1280, content-aware camera baked in)
upscale_4k.py    →  mira_short_NN_4k.mp4 @ 2160×3840 (final master)  [piped; run on the winners]
```
All CPU + ffmpeg (`D:/ai-music/.venv` for librosa/cv2); ESRGAN uses the GPU (no LLM conflict).

## Status / known-good
Mira shorts 1–3 built at 720×1280, several camera variants per short (`_mytake`, `_ca`, `_loop`,
`_mask`) in `output/mira_vol1/shorts/`. `_mask` (this `camera.py`) is the latest/best. Short 1 also has
a 4K ESRGAN master. The configs in these scripts are the Mira selfie set; for a new shot, set the
scenario knobs (see `SHORTS_CAMERA_SCENARIOS.md`) and the clip/depth/sequence configs.
