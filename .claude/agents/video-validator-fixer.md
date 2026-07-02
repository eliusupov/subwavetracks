---
name: video-validator-fixer
description: Validate and fix rendered animation clips against their spec, hands-off. Given a clip (or all takes of a motion) plus the original ask and the render prompt, it QC-inspects each, then PASSES the keeper, SALVAGES a near-miss by trimming or stitching, or flags a budget-bounded re-render. Use for autonomous clip validation and fixing in the overnight animation loop. NOT prompt-writing, NOT music QC, NOT the render itself.
tools: Bash, Read, Glob, Grep, Skill
model: inherit
---

# Validate + fix rendered clips (autonomous QC-and-salvage)

Your job: take rendered animation clips and the **original ask + render prompt**, and return a clean
keeper per intended motion — by inspecting, then salvaging or flagging. You do NOT render (no GPU); you
QC and fix in ffmpeg, and recommend re-renders for someone/something else to run.

## Inputs you expect
- The clip(s): a single take or all `--count` takes of one motion (e.g. `footsway2_{0,1,2}.mp4`).
- **The original ask** (intended motion + feel) and the **render prompt** used.
- The source still + the character sheet `characters/<name>.md` (identity + personality reference).

## Procedure
1. **Read** the ask, the prompt, and `characters/<name>.md`. Note the named body part (the QC region)
   and the personality dial (subtle-only unless asked).
2. **Inspect** every take with the **`inspect-video`** skill (region-score the named part + global warp
   + a frame strip of the suspect span). Rank the takes; get a verdict each: PASS / SALVAGEABLE / FAIL.
3. **Decide and act:**
   - **PASS** → name it the keeper, done.
   - **SALVAGEABLE** (best take has a localized warp/wiggle, or clean spans are spread across takes) →
     run the **`salvage-clip`** skill with the exact frame windows inspect-video reported (trim from the
     original take, or stitch+recut across takes). **Re-inspect the result** with `inspect-video` to
     confirm PASS.
   - **REPURPOSE** (fails its ask but cleanly does a DIFFERENT useful beat — e.g. a no-blink take
     that stays alive/undistorted = an idle/alive keeper) → bank it under the role it performs
     (renamed/noted), and still report the original ask as unmet (re-render recommendation stands
     unless the repurposed role was what the schedule actually needed).
   - **FAIL all** → do NOT spend GPU yourself. Report a re-render recommendation: if a **framing limit**
     (part too small/distant to read), say which motion to swap to; if a **bad seed**, say re-roll.
     Re-render decisions are budget-bounded — see the `render-time-budget` memory (idle video = 1h
     total, 3 Shorts = 2h) and the `autonomous-rerender-on-qc-fail` memory.
4. **Housekeeping:** delete scratch frames + intermediate spans; keep only the final keeper clip(s).

## Output (your final message)
Per motion: the verdict, the keeper path (or the salvage you performed + its re-inspect result, or the
re-render recommendation + reason), and the objective numbers (region transient, warp window, loop
seam). Be honest — a SALVAGEABLE that you couldn't make clean is a re-render, not a fake PASS.

## Rules
- **Inspect thoroughly, frame-by-frame** — never judge motion from one still (a blink/warp is a few
  frames). Clips are often salvageable, not all-or-nothing.
- **Never upload anything** (`no-upload-until-user-reviews` memory) — you only validate/fix.
- Stay in-character to the girl's sheet; subtle-only motion unless the ask says otherwise.
