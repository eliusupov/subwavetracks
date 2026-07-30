---
name: inspect-video
description: QC-inspect a rendered animation/video clip against the ORIGINAL ask + prompt — does it perform the intended motion AT THE RIGHT AMOUNT (not frozen, not over-driven), stay in-character (identity), avoid distortion/warp/SHIMMER, and loop clean? Two-sided motion gate (frozen fails as hard as distorted) + shimmer check, region-scored + frame-strip, not a single glance. Use to validate/QC a Wan idle/Short clip (or any short) before it's used. NOT prompt-writing (craft-motion-prompt); NOT the fix (salvage-clip); NOT music QC (quality.py).
disable-model-invocation: false
---

# Inspect a clip against its spec

Decide PASS / SALVAGEABLE / FAIL for ONE clip vs. **the original ask + the render prompt** (both are
inputs — you are checking *did it do what was asked*, not "is it a nice video"). Stills alone can't
judge motion (a blink is 2–3 frames); **always region-score + inspect a frame strip of the suspect
span.** Background, not user-facing: report the verdict + the defect window.

## Inputs
- The clip path(s) (a single take, or all `--count` takes of one motion).
- **The original ask** (what motion/feel was intended — e.g. "subtle blink", "foot sway") and the
  **render prompt** used. The named body part in the ask = the region to score.
- The source still (for identity reference).

## Procedure

### 1. Specs + frames
```bash
ffprobe -v error -select_streams v:0 -show_entries stream=width,height,nb_frames,r_frame_rate,duration -of csv=p=0 CLIP.mp4
SCR="<scratchpad>/vqc"; mkdir -p "$SCR"
ffmpeg -i CLIP.mp4 -vf "scale=480:-1" "$SCR/%03d.png" -loglevel error   # downscaled frames
```

### 2. Objective scores — global motion + the NAMED region (`.venv`, PIL+numpy, `PYTHONUTF8=1`)
A global mean frame-diff CANNOT tell a blink from generic breathing (the three subtle Mira idles all
measured ~identical globally until region-scored). So crop the region the ask names — **face/eye box
for a blink, foot box for a foot beat, hands, etc.** — and look for a transient diff spike *there*.
```python
import sys, glob, os; from PIL import Image; import numpy as np
fs=sorted(glob.glob(os.path.join(scr,"*.png")))
arr=[np.asarray(Image.open(p).convert("RGB"),dtype=np.float32) for p in fs]
H,W,_=arr[0].shape
# MOVE region — the part the ask says should move (face upper-center, foot lower, etc.)
mx0,mx1=int(0.22*W),int(0.50*W); my0,my1=int(0.04*H),int(0.42*H)   # example: face box
# STATIC region — a part the ask says STAYS STILL (background corner / wall / planted prop) → shimmer probe
sx0,sx1=int(0.00*W),int(0.20*W); sy0,sy1=int(0.55*H),int(0.95*H)   # example: lower-left background
diffs=[]
for i in range(1,len(arr)):
    full=np.abs(arr[i]-arr[i-1]).mean()
    mov =np.abs(arr[i][my0:my1,mx0:mx1]-arr[i-1][my0:my1,mx0:mx1]).mean()
    sta =np.abs(arr[i][sy0:sy1,sx0:sx1]-arr[i-1][sy0:sy1,sx0:sx1]).mean()
    diffs.append((full,mov,sta)); print(f"{i:>3} full={full:5.2f} move={mov:5.2f} static={sta:5.2f}")
import statistics as st
print("loop_seam(last-first):", float(np.abs(arr[-1]-arr[0]).mean()))
```
> **NEVER blanket-discard the first frames as "settle."** A generic I2V lurch shows up in **every**
> region at once (move AND static both spike together) — that's settle. A **real requested action
> timed to happen immediately** (we're told to front-load the motion in the prompt — see
> `animation-scout`) shows up as a spike **confined to the named region while `static` stays flat**
> — that's the beat itself, not settle, even at frame 1–3. **Score and eyeball ALL frames, start to
> finish, every time** — don't pre-drop any window before looking. (2026-07-02 miss: an early-frame
> spike was auto-discarded as "settle," so a genuine blink at frames 2–4 was scored as if it never
> happened, while two other takes with no visible blink anywhere in the clip were misread as passes
> from noise in the discarded window. Judge each frame on the move-vs-static split, never on its
> position in the clip.)
> A clip whose spikes appear in BOTH move and static, then goes flat everywhere = **FROZEN after the
> settle**, not "subtle" — that pattern (not "any early frame") is what disqualifies a take.

**TWO-SIDED MOTION GATE — measure `move` vs `static` across the WHOLE clip, frame by frame. Frozen
FAILS as hard as distorted.** The ask says what should move and roughly how much; score the region
that's *supposed* to move, over every frame (no window pre-excluded):
- **Frozen / under the ask → FAIL.** `move` never rises meaningfully above `static`'s floor anywhere
  in the clip = the requested motion didn't happen (regardless of whether the raw numbers look
  "busy" — that busyness might just be settle noise shared by both regions). A "calm/subtle" ask still
  has to *visibly move* at some point. Don't rank a take with no isolated move-only spike as the
  keeper, even if its overall `full` number looks higher than a real keeper's — check the strip, the
  number alone lies here. (If the region genuinely can't read at this shot scale, that's a framing
  limit → change the motion.)
- **On the ask → PASS-range.** An isolated `move` spike (static stays low at the same frames), shaped
  like the requested beat, staying subtle (no peak blow-up) — **wherever in the clip it lands**,
  including frame 1–3 if the prompt front-loaded the action.
- **Over the ask / distortion → FAIL.** Abnormal **global** (`full`) spikes or a `move` ramp far past
  the ask = warp/wiggle/over-motion. Note the FRAME WINDOW (for salvage).
- **Loop-breaking timing → FAIL or SALVAGEABLE.** A real, clean beat that lands **on the last frame(s)**
  (e.g. a blink caught mid-close at frame 64/65) breaks the loop seam — the clip cuts back to an
  open-eyed frame 0 mid-blink. Check where the spike falls relative to the seam, not just whether it
  exists; a late-landing beat may be salvageable by trimming the tail back before the seam
  (the `salvage-clip` skill), otherwise it's a FAIL for loop use even though the beat itself was genuine.

**SHIMMER / CRAWL — the `static` probe → FAIL.** Wan often leaves backgrounds/static areas *boiling*
(high-frequency texture crawl) even when the subject is fine. The ask says the background holds still, so
the STATIC region's per-frame diff should fall to near-zero after the settle. A **sustained** body `static`
diff (it never settles — most frames show motion in a region that should be dead) = **shimmer**. Confirm on
the strip (textures crawling/boiling frame-to-frame, edges fizzing). Shimmer runs through the whole clip →
**not salvageable by trimming; re-render** with a stronger anti-shimmer negative (`shimmer, shimmering,
boiling, rippling, crawling textures, flickering background`) + an explicit "background stays still" lock.
- **Loop seam:** `last-first` — low = loops clean (one-shot beats like blink/wink needn't loop).

### 3. Visual confirm — strip the suspect span
```python
idx=list(range(0,30,2))   # the lead-in, or the spike window from step 2
ims=[Image.open(fs[i]).convert("RGB") for i in idx]
w,h=ims[0].size; strip=Image.new("RGB",(w*len(ims),h))
for k,im in enumerate(ims): strip.paste(im,(k*w,0))
strip.save(os.path.join(scr,"strip.png"))   # then Read it and look
```
Read the strip. Judge: **identity** (still reads as the character per `characters/<name>.md` — face,
hair, wardrobe, props intact, no morph), **distortion** (no melting/warping/extra limbs), **subtlety**
(motion fits the ask — subtle-only unless asked otherwise; no peak blow-up).

## Verdict (return this)
- **PASS** — does the beat, in-character, no distortion, acceptable loop. Name the keeper.
- **SALVAGEABLE** — right beat but a *localized* defect (warp/wiggle in a trimmable span, or the clean
  parts are spread across takes). **Give the exact frame window(s)** so the `salvage-clip` skill can trim/stitch.
- **REPURPOSE** — the clip FAILS its stated ask but cleanly performs a DIFFERENT useful beat
  (user rule 2026-07-02): e.g. a "blink" take that never blinks but keeps the whole image gently
  alive, undistorted, in-character → it's a keeper for the **idle/alive role**, not waste. Before
  declaring FAIL, ask "what beat DOES this clip do well?" — judge it against the standard keeper
  bar for THAT role (identity, no distortion/shimmer, subtle, loopable). Return
  `REPURPOSE as <role>` with the honest note that the asked beat is still missing (the re-render
  recommendation for the original ask stands unless the role it fills was also needed).
- **FAIL** — **frozen / under the ask** (no isolated move-only spike anywhere in the clip — fails as
  hard as too-much) AND nothing repurposable, wrong beat, distortion through the body, a genuine beat
  that lands on the loop seam with no salvageable trim, OR **shimmer/crawl** in the static regions. Say
  WHY (framing limit → change the motion; frozen or shimmer → re-roll with more definite motion /
  stronger anti-shimmer negative; bad seed → re-roll). **Standing policy since 2026-07-02: no
  re-rolls** — a FAIL with no salvage or repurpose path is simply dropped and reported
  (`.claude/agents/animation-fixer.md`).

When `--count` takes are given, score them all and rank; the best may still be only SALVAGEABLE.
Detail on motion limits + region behavior → `animation-scout` / `animation-validator` agents,
`docs/ANIMATION.md`, `docs/ANIMATION_PRINCIPLES.md`.

## Realism pass (standing rule, user 2026-06-29)
**Every time you look at / analyze an animation, also judge it against the motion principles**
(`docs/ANIMATION_PRINCIPLES.md`): constant-speed? dead freezes? a fall with no weight/bounce? no
environment interaction? If so, it wants a **realism touch-up** — the no-re-render retime in
`compose-video` §A.1 (ease the speed, gravity the drops, bounce/settle off surfaces, kill robotic
holds). **Then A/B the touched-up clip vs the original and recommend the more realistic one** — if the
touch-up doesn't beat the original, **say so and keep the original** (`docs/ANIMATION_PRINCIPLES.md`).
