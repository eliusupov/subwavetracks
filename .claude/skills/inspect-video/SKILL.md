---
name: inspect-video
description: QC-inspect a rendered animation/video clip against the ORIGINAL ask + prompt — does it perform the intended motion AT THE RIGHT AMOUNT (not frozen, not over-driven), stay in-character (identity), avoid distortion/warp/SHIMMER, and loop clean? Two-sided motion gate (frozen fails as hard as distorted) + shimmer check, region-scored + frame-strip, not a single glance. Use to validate/QC a Wan idle/Short clip (or any short) before it's used. NOT prompt-writing (craft-motion-prompt); NOT the fix (salvage-clip); NOT music QC (quality.py).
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
body=diffs[2:]                                   # DROP frames 0→2: the settle transient, NOT motion
print("BODY means  full=%.2f move=%.2f static=%.2f"%tuple(st.mean(x) for x in zip(*body)))
print("loop_seam(last-first):", float(np.abs(arr[-1]-arr[0]).mean()))
```
> **Frame-0→1 ALWAYS spikes** — every I2V clip lurches once as it leaves the still. That is NOT motion.
> Judge the **BODY** (frames ~3→end), never frame 1. A clip that spikes on frame 1 then goes flat is
> **FROZEN**, not "subtle." This is the exact miss that shipped a dead keeper — guard against it.

**TWO-SIDED MOTION GATE — measure the BODY's `move`/`full` against the ask. Frozen FAILS as hard as
distorted.** The ask says what should move and roughly how much; score the region that's *supposed* to move:
- **Frozen / under the ask → FAIL.** Body `full` at baseline (≈0.2–0.6) and `move` barely above its own
  floor = the requested motion didn't happen. A "calm/subtle" ask still has to *visibly move* — clearly
  alive needs body `full` **> ~1.0** with a sustained `move` ramp **shaped like the ask** (a gaze-down-up
  = a smooth down-then-up in `move`, not one spike). Don't rank near-static takes as the keeper. (If the
  region genuinely can't read at this shot scale, that's a framing limit → change the motion, see
  [[autonomous-rerender-on-qc-fail]].)
- **On the ask → PASS-range.** Sustained body motion above baseline, shaped like the requested beat,
  staying subtle (no peak blow-up).
- **Over the ask / distortion → FAIL.** Abnormal **global** (`full`) spikes or a `move` ramp far past the
  ask (esp. in the lead-in) = warp/wiggle/over-motion. Note the FRAME WINDOW (for salvage).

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
  parts are spread across takes). **Give the exact frame window(s)** so [[salvage-clip]] can trim/stitch.
- **REPURPOSE** — the clip FAILS its stated ask but cleanly performs a DIFFERENT useful beat
  (user rule 2026-07-02): e.g. a "blink" take that never blinks but keeps the whole image gently
  alive, undistorted, in-character → it's a keeper for the **idle/alive role**, not waste. Before
  declaring FAIL, ask "what beat DOES this clip do well?" — judge it against the standard keeper
  bar for THAT role (identity, no distortion/shimmer, subtle, loopable). Return
  `REPURPOSE as <role>` with the honest note that the asked beat is still missing (the re-render
  recommendation for the original ask stands unless the role it fills was also needed).
- **FAIL** — **frozen / under the ask** (only the frame-1 settle then flat — fails as hard as too-much)
  AND nothing repurposable, wrong beat, distortion through the body, OR **shimmer/crawl** in the static regions. Say WHY (framing
  limit → change the motion; frozen or shimmer → re-roll with more definite motion / stronger anti-shimmer
  negative; bad seed → re-roll). Re-render decisions follow [[render-time-budget]] +
  [[autonomous-rerender-on-qc-fail]].

When `--count` takes are given, score them all and rank; the best may still be only SALVAGEABLE.
Detail on motion limits + region behavior → `animate-character` skill / [[i2v-animation-prompting]].

## Realism pass (standing rule, user 2026-06-29)
**Every time you look at / analyze an animation, also judge it against the motion principles**
(`docs/ANIMATION_PRINCIPLES.md`): constant-speed? dead freezes? a fall with no weight/bounce? no
environment interaction? If so, it wants a **realism touch-up** — the no-re-render retime in
`compose-video` §A.1 (ease the speed, gravity the drops, bounce/settle off surfaces, kill robotic
holds). **Then A/B the touched-up clip vs the original and recommend the more realistic one** — if the
touch-up doesn't beat the original, **say so and keep the original** ([[animation-principles-reference]]).
