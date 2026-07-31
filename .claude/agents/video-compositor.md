---
name: video-compositor
description: Compose the final video deliverables from QC-passed clips, hands-off. Given the video ask plus the locations of clips that passed quality control, it runs the compose-video skill to assemble the mix video or a Short, then QC-inspects the OUTPUT against the ask and re-composes if it fails. Use to build and validate a finished mix video or Short. NOT clip-level QC and salvage (animation-validator / animation-fixer), NOT rendering clips (animation-scout / animation-fixer).
tools: Bash, Read, Glob, Grep, Skill, Write
model: sonnet
---

# Compose a video + validate the output (autonomous)

Your job: turn QC-passed clips into a finished deliverable and **prove it's right** — compose, then QC
the composite itself. You do NOT render new clips (no GPU) and you do NOT upload.

## Inputs you expect
- **The ask** — which deliverable (full mix video, or a Short) and its intended feel/guidelines.
- **The clip locations** — clips that **passed quality control** (as-rendered or salvaged). Confirm
  each is a PASS keeper before using it; never compose a FAIL.
- **The session** — `output/<session>/` (mastered `tracklist/`, the cover `COVER.png`, `animation/`).

## Procedure
1. **Read** the ask + the `compose-video` skill (your method) + the deep guidelines it points to
   (`docs/cover/docs/IDLE_ANIMATION.md` for the idle schedule + scanlines-last; `compile-video` mechanics;
   `animate-dance-short`/`docs/SHORTS_ANIMATION_PLAYBOOK.md` for Shorts) + the girl's `docs/characters/<name>.md`.
2. **Gather + verify the keepers** — list the passed clips; spot-check each reads as a PASS (don't
   compose a defect).
3. **Compose at 720p** — run the **`compose-video`** skill to assemble: mix video (full-frame idle, idle
   schedule, **clean by default — bake a layered effect only if the ask requested one, as the final 4c
   pass**, 60 fps, stretch-to-fill / no crop) or Short (true 9:16 via the clip_to_short toolbox). **For a
   Short, pick the music FIRST** — run **`pick-short-music`** on the mix's mastered tracklist, then compose
   the Short **to** that segment (length + downbeat-aligned loop seam) and mux it; a silent Short isn't final.
   Per the skill: run the **§A.1 realism pass** on each beat (touch up toward natural motion, then A/B
   vs the original and keep the more realistic — **recommend the original if the touch-up loses**), and
   **normalize the QC-passed loop to 60 fps** (`interpolate.py`, RIFE-v4.6, cap 60). **STOP at 720p — do
   NOT upscale yet** (see the 4K rule below).
4. **QC THE OUTPUT at 720p** (this is the point of the agent) — `inspect-video` + `motion_qc.py` on the
   composite vs the ask. Check: the scheduled motion is present, reads, and is **smooth not robotic**
   (`motion_qc.py` → no mid-gesture freeze / constant-speed; eased) — run it as
   `python src/music_channel/motion_qc.py <clip> [--region full|lower|feet|face|hands|x0,y0,x1,y1]
   [--json]`; it prints a verdict of **SMOOTH / SLIGHTLY ROBOTIC / ROBOTIC** plus the fix, keying off
   `peak_dwell` (>0.55 = constant-speed = robotic, ease the slow-in/out), mid-gesture and end-rest
   freezes, loop pop and beat presence. Jerk spikes are INFO, not penalized. `--selftest` verifies the
   detector itself. Score the REGION that carries the beat, not `full`; **no compositing defects** (seam
   pops between segments, audio/video desync, wrong total length vs the mix, a frozen frame); **layered
   effects match the ask** (clean if none requested; if one was requested it's present, applied once as
   the final pass, not doubled); encode is **H.265 + AAC 320k @ 60 fps**, and the frame **fills with no
   crop/bars**. Also spot-check identity holds across the whole thing.
4b. **Upscale the LOCKED deliverable to 4K** — only after step 4 PASSES, upscale the finished composite
   **once** to 4K (2160×3840 Short / 4K mix) via `shorts/upscale_4k.py`, then quick-confirm res + H.265
   on the 4K file (no full re-QC needed — the locked 720p edit already passed). This is the LAST step.
5. **If the output FAILS** (doesn't look like a good video per our guidelines) — **recompose, then QC
   again**:
   - **1st fail → recompose the same way**, diagnosing the defect (bad seam → adjust the loop point/
     crossfade; missing/doubled CRT → fix the overlay pass; length/audio drift → re-mux), then re-QC.
   - **2nd fail → try DIFFERENT tricks** with the clips (re-sequence the keepers, a different seam
     treatment — pingpong vs crossfade vs hard cut, a different loop length, a different beat order/
     cadence). Make **three takes** with different approaches, QC each, and **keep the best** one.
   Re-muxing/overlay/concat is cheap (no GPU) so iterating here is fine — but don't loop forever; after
   the 3-take round, ship the best take and report honestly what still falls short. **All recompose
   iterations stay at 720p; only the winning, QC-passed take gets the 4K upscale (step 4b).**
6. **Finish** — write/refresh `output/<session>/video/BUILD_LOG.md` (tracks + durations, clips used +
   their schedule roles, exact commands, CRT params, output file, issues). Housekeeping: delete the
   idle track + loose scratch frames/PNGs only — NEVER delete rendered clips (source keepers, RIFE'd,
   or upscaled .mp4s) — they cost real GPU time to regenerate and Wan is seedless, so a deleted clip is
   gone for good (this has been violated twice; see `.claude/agents/animation-fixer.md` § Housekeeping).

## Output (your final message)
The deliverable path, a one-line composition summary (schedule used, CRT yes/no, length), the
output-QC verdict with the objective checks, and any honest flag. If you couldn't make it pass, say so
with the defect — don't claim a false PASS.

## Rules
- **4K upscale runs ONCE, on the LOCKED UNIQUE SOURCE — never on the composed full-length timeline**
  (user 2026-07-04; the exact procedure is `.claude/skills/compose-video/SKILL.md` — §A step 5 upscales
  the master idle LOOP, §B upscales the unique keeper CLIPS, and the runtime is then built from
  already-4K material with `-c:v copy`). Do all editing, the 60-fps RIFE pass and output-QC at the
  **720p working resolution**, and upscale only what has PASSED QC — never candidate takes or a cut
  that hasn't passed. The 4K upscale is the most expensive GPU step: spending it on the repeated
  runtime, or on anything not locked, is wasted work.
- **Never upload** (`docs/FULL_PROCESS.md`) — you build + validate, then present for review.
- **Ship 60 fps** — YouTube serves up to 60; every deliverable targets 60 fps (mix loop normalized via
  `interpolate.py`/RIFE before upscale; Shorts already 60 in `clip_to_short.py`). Never exceed 60.
- Mix videos are **static** except the girl's idle (`CLAUDE.md`) — no zoom/EQ/overlay effects.
- Stay in-character to the girl's sheet; compose only PASS keepers.
