---
name: clean-intermediate-cache
description: "Always delete the intermediate/cache files we create at each pipeline stage (extracted frames, per-segment clips, window-tracks, working dirs, stage logs) — keep only deliverables. Video/4K stages generate GBs."
metadata:
  node_type: memory
  type: feedback
  originSessionId: 58c5c7c0-6373-4bad-b43f-a2e008a98cdb
---

**At every stage that writes intermediate/cache files, delete them when the stage is done** —
keep only the actual deliverables. (User rule, 2026-06-22.)

**Why:** the 4K/video stages generate **gigabytes** of scratch that pile up silently. One session's
cover-animation tests left **2.8 GB** in `output/anim_test/` (per-segment window clips, `window_track.mp4`,
extracted/upscaled frame PNGs — a 60-frame clip ≈ 2.5 GB of PNGs alone — `rest.png`, `list.txt`, stage
logs, superseded test renders). Clearing the cache dropped it to 378 MB.

**How to apply:**
- **Frame upscaling** (`upscale-frames` skill): after reassembling the 4K clip, `rm -rf` the
  extract/upscale frame dirs. Keep only the `*_4k.mp4`.
- **Cover-animation composite** (`create-cover-animation`): after the composite, delete the
  window-track working dir (segment clips, `window_track.mp4`, `rest.png`, `list.txt`) + stage logs.
- **Character/cover pools** (`character-scenarios`): after the user picks, delete the unused pool
  renders; keep only the chosen image + its upscale.
- General: delete `.log` files and throwaway builder scripts once their output is captured (keep a
  builder only if a skill explicitly references it as the canonical example).
- Don't delete pre-existing files from OTHER sessions without checking — clear what THIS run created.

This is the cleanup side of the [[never-use-c-drive-nvme-only]] disk discipline. Relevant to
[[cover-idle-composite]], `upscale-frames` / `create-cover-animation` / `character-scenarios` skills.
