# Shorts Animation — Playbook

> Everything we learned turning a tiny Wan clip into a full-length, *alive* YouTube Short.
> Validated by eye and locked 2026-06-24 on Mira (`selfie8_07_0`) — the "my-call @30%" grade at
> 60 fps. Tool: `src/music_channel/clip_to_short.py`. Skill: `animate-dance-short`.
>
> **These techniques are NOT dance-only.** The toolbox — interpolate-before-speed, the
> ease→sharp-finish motion model, off-beat humanization, sub-pixel handheld camera, music-section
> analysis, density tuning — applies to *any* character-motion short (sway, idle, gesture, walk).
> Read this before changing the locked defaults.
>
> **Render-time budget (autonomous runs, user 2026-06-29):** **3 Shorts = 2h TOTAL** of Wan render
> (~40 min/Short) across ALL takes incl. QC fails — i.e. ~12 clip renders total, ~4/Short at
> ~9–10 min each. Size takes/steps to fit (frames are the speed lever; **steps stay at the 50-step
> production bar** — the old "draft on a FastWan distill, finalize at full steps" plan is RETIRED:
> the distills render worse than base and nothing in the code path uses them). The idle/cover video is a separate **1h** budget —
> `docs/ANIMATION.md`.

---

## The core problem & the strategy

Rendering Wan video is **expensive**, and our source clips are **tiny** (~2.7 s, ~65 frames at
24 fps). So the entire strategy is: **manufacture length and life out of clips we already have**,
by editing — not by generating more. One 2.7 s clip becomes a 15–60 s Short.

Two facts about raw Wan output drive every decision:

1. **The motion is extremely slow** — measured **~8.9 px/s** average optical flow (a gentle
   lean). Wan renders it slow *on purpose*: fast motion is where Wan produces temporal artifacts
   (warping, smear). Slow + clean is the trade it makes.
2. **The clip does not loop** — first frame ≠ last frame, so a naive repeat snaps at the seam.

Everything below is how we get believable, fast-enough, *seamless*, *human* motion out of that.

---

## Constructing a short: intake → analyze → blend → build

A short is made to an **ask**, not assembled generically. This is the canonical process (added
2026-06-24 after the Mira beach shorts).

### 1. Intake — ASK the user first (then write it down)
Every downstream choice serves the ask. Ask (and re-ask as polish notes arrive):

- **The ask / goal** — what is this short, in one line? ("she dances", "she idles seductively").
- **What the girl DOES** — the motion vibe + any beats it must hit.
- **Priority clip** — which clip leads; others become accents.
- **Motion amount** — more/less, roughly what % (the density knob).
- **Per-clip knobs** (the vocabulary the user actually uses):

  | Knob | Means | How it's set |
  |------|-------|--------------|
  | **count** | use a clip more/less (~%) | how many times it appears in the sequence |
  | **depth** | deeper/shallower (~%) | peak frame as a fraction of that clip's measured extreme |
  | **speed** | quicker/slower | wind-up divisor `BM` (bigger = quicker) |
  | **emphasis** | explosive-outward vs sharp-inward | which half is the accent (see below) |
  | **holds** | snappy vs held pose | anticipation + hit durations (long hit = pose accent) |

- **Length**, and **single-clip or blended**.

> **Emphasis — two move flavors:** the default is **sharp-inward** (slow bloom OUT → sharp accelerating
> thrust IN → hit). Some clips want **explosive-outward** instead (fast/explosive bloom OUT → gentle
> soft return IN) — e.g. a "there-and-back" clip whose energy is the burst outward. Pick per clip.

### 2. Analyze the clips — rigorously, never by eye (MANDATORY)
Eyeballing keyframes **mis-ranks clips** — we proved it: the clip that looked "subtle" (`_1`) was the
most dynamic (biggest range), and the one that looked "big" (`_0`) had the smallest range and just
*settled*. Always measure first:

```python
# per clip: displacement-from-rest (range + natural extreme) and per-frame speed (activity/shape)
import cv2, numpy as np
cap = cv2.VideoCapture(path); F=[]
while True:
    r,f=cap.read()
    if not r: break
    F.append(cv2.cvtColor(cv2.resize(f,(216,320)),cv2.COLOR_BGR2GRAY).astype(float))
disp = np.array([np.abs(f-F[0]).mean() for f in F])          # vs rest pose
speed= np.array([0]+[np.abs(F[i]-F[i-1]).mean() for i in range(1,len(F))])
print("range", disp.max(), "extreme frame", int(disp.argmax()), "activity", speed.sum())
```

Read out: **RANGE** (max displacement), **extreme frame** (argmax = the biggest pose), and **shape**:
- **monotonic** — extreme at the very end (steady lean) → build/peak deeps.
- **there-and-back** — peaks mid-clip then returns → short explosive accents.
- **plateau** — hits the extreme then holds → calm establish + held poses.

Then **cut each clip's moves at ITS OWN extreme** (orig frame × 4 = 96 fps frame), *not* a shared
number, and assign roles by shape. (Mira beach: `_0` plateau@f48 → lead+poses; `_2` monotonic@f64 →
build deeps; `_1` there-and-back@f26 → explosive accent.)

### 3. Decide blending — one clip or several?
**Blending is NOT automatically better.** The single-clip `short_mycall_30_60fps` (`_0` alone) was
excellent. Decide deliberately, *driven by the ask*:

- **Default to the priority clip alone** if it carries the ask. Add a clip only if it **earns its
  place** — supplies motion the lead lacks AND fits the ask.
- **Lead dominates; others are accents** (Mira best: `_0` lead ~14, `_2` quick ×3, `_1` explosive ×1).
- **Match clip character to role** via the analysis.
- **Punchy/dynamic clips only in high-energy sections** — never drop a punch into a calm passage
  (the "sharp at 0:05" bug: a dynamic `_1` jab landed mid-establish and broke the flow). Each move
  must **flow from the previous one** — that flow is what reads as *dancing* vs a glitch.
- **All clips share frame 0** (same base image) → cuts at a move's home/hit point are **seamless
  match-cuts**; intercut freely on those boundaries.
- **Judge each clip individually AND as part of the whole.**

### 4. Build → loop → show → iterate
Single-clip = `clip_to_short.py`. Multi-clip = per-clip moves (own extreme + knobs) → phrased
sequence (establish → build → peak → resolve home) → one continuous camera → loop-safe → mux. Show,
take polish notes in the knob vocabulary, re-tune the specific move(s). Then upscale to 1080×1920.

---

## THE key trick: interpolate BEFORE you speed up

If you speed up a 65-frame clip 3×, each segment has too few unique frames → **choppy**. You can't
get smooth fast motion from a sparse source. So:

> **Interpolate the raw clip to a dense frame bank FIRST (24 → 96 fps via `minterpolate`), THEN
> cut and speed it up.** The synthesized in-between frames are what keep fast motion smooth.

- **Pick the mode by the clip's MOTION speed (learned 2026-06-24):**
  - `mi_mode=blend` (averages adjacent frames) — good for **slow** clips; cheap, never warps. But
    it **ghosts on fast clips**: when a clip moves a lot, blend averages frames that are far apart
    → a visible double-image. You especially see it when a fast move is then played back *slowly*
    or *lingered on* (a slow inward return on a blended fast clip looks blurry/smeared at the end).
  - `mi_mode=mci:mc_mode=aobmc:vsbmc=1` (motion-compensated) — synthesizes real in-between
    positions, **sharp** on fast motion. Use it for **high-motion clips**. Its failure mode is
    edge-warping, but for a fast clip mci beats blend clearly.
  - **Rule:** slow clip → blend; fast/dynamic clip → mci. (Mira: `_0` slow → blend; `_1`/`_2`
    dynamic → mci.) If you see blur at the end of a lingering move, it's blend ghosting → switch
    that clip to mci.
- Frame mapping after interpolation: **96 fps frame = original frame × 4**. All the move cut points
  below are in 96-fps space.

**When is interpolation actually needed?** Only when you push motion faster than the source frame
count supports. At 1× the raw clip is already smooth; the interpolation matters the moment you
speed segments up (which every move does). It is also what lets the **output fps** go to 60 (below).

---

## The motion model: ease in, bloom out, THRUST in, hit

A "move" is one beat of the dance. The naïve boomerang (forward fast → reverse, symmetric, constant
speed) reads as **robotic**. Three corrections, learned in order, fix that:

### 1. Ease, don't run at constant speed
Constant velocity is the #1 robotic tell. Motion must accelerate and decelerate.

### 2. SHARP finish, not a soft settle (the "thrust")
The instinct is to *decelerate into* the pose (ease-out). That feels **floaty and weak**. Real
bodies do the opposite when they accent a beat: **the motion accelerates to a sharp finish, then
stops hard.** "If you thrust your body, the motion is powerful." So the velocity peaks *right
before* the end, then a crisp stop ("the hit"). This is the single biggest "looks alive" win.

### 3. Asymmetry — forward ≠ reverse
A perfect mirror (reverse = forward backwards) is robotic. Make the two directions *different*:
slow expansion out, sharp snap in.

**The locked move shape** (per move, all from the 96 fps source):

```
 ease-in  ──►  wind-up OUT  ──►  [anticipation]  ──►  thrust IN  ──►  thrust IN  ──►  [HIT]
 (gentle)      (slow bloom)       (tiny hold)         (fast, t1)     (faster, t2)    (hard stop)
   ▲ smooths the seam from                            ▲ accelerating ───────────►  ▲ the accent
     the previous move's hit                            = the powerful sharp finish
```

- **Direction meaning for `selfie8_07_0`:** frame 0 = closest to camera / most expressive; higher
  frame = pulled back. So "wind-up OUT" pulls away (the anticipation), and the **thrust IN
  (reverse, peak→0) leans toward camera** — that's the money accent. *Verify this per clip*; the
  expressive direction is content-specific.
- **`ease-in`** (first `EASE_FRAMES=10` of the wind-up, slow): this is what **smooths the
  transition** between moves. The previous move ends on a hard stop; starting the next one gently
  bridges that velocity discontinuity.
- Speed is `setpts=(PTS-STARTPTS)/divisor` — **bigger divisor = faster**.
- **The peak frame is traversed TWICE** — once on the windup OUT and again on the thrust IN
  (reverse). So **trimming N frames off a move's peak removes 2N frames of motion** (N out + N
  back). Useful when dialing depth: "cut 3 frames off the end" shortens the move by ~6 frames of
  travel. (Verified 2026-06-24 trimming Mira's `_1` peak.)
- **Thrust is fixed sharp:** `t1` divisor **5**, `t2` divisor **8** (accelerates into the stop).
- **Holds** (via `tpad=stop_mode=clone:stop_duration=…`): anticipation ~0.06 s, hit ~0.10 s.

### Bigger, fuller motions beat many small ones
A human's instinct is to make **big** movements; lots of tiny ones are tiring and read as fidgety.
So we use **deep moves only** — three depths, no shallow twitch:

| Move | Peak (fraction of frames) | Role |
|------|---------------------------|------|
| `B`  | 0.46 | shallow-ish, for variety |
| `C`  | 0.62 | mid (the workhorse) |
| `D`  | 0.73 | deep / full motion |
| `Dp` | 0.73 + long 0.27 s hold | a **held pose** accent (see phrasing) |

(Peaks are content-picked poses; the fractions are the `selfie8_07_0` defaults. Mid/thrust
hand-off = 0.40 × peak.)

---

## Off-beat humanity — she shouldn't be a metronome

Humans *try* to hit the beat and miss — slightly early, slightly late, drifting and recovering.
Two mechanisms together produce that:

1. **Durations deliberately off the beat grid.** Move lengths are not exact beat fractions, so the
   dance **phase-drifts** against the music instead of locking to it.
2. **Per-instance timing variation.** Each move type has a **"lazy" variant** (`Bl`, `Cl`, …) with
   a slower wind-up and slightly longer holds. Sprinkling these (curated, or ~33 % chance under a
   seed) makes the drift **wander** — sometimes catching the beat, sometimes lagging.

> A constant, perfectly-periodic drift is itself a pattern. The randomness is what sells "human."

---

## Phrasing — choreograph, don't just loop

Two sequencing modes, both biased to big motions:

- **`mycall` (curated, locked):** `C B Cl D Dp C D Bl D Cl Dp` — opens medium, **grows** into big
  motions to ride the song's energy, lands **deep pose holds (`Dp`) on phrase boundaries**
  (~every 4–5 moves, like hitting an accent), with a couple of lazy moves for human drift, and
  ends on a pose. This phrasing is *why it reads as a routine* and not a loop.
- **`random` (seeded):** a big-motion backbone `C D C B D C D B` with ~33 % lazy substitution.
  Reproducible via `--seed`. Good for batch variety across many clips.

The phrase is repeated/looped to cover the target duration; `-stream_loop` fills any remainder.

---

## Camera — a hand holding a phone, not a tripod

> **The camera grew into a full content-aware engine — see `docs/SHORTS_CAMERA_SCENARIOS.md` for the
> complete model + per-shot profiles (selfie/model/performance/candid), and
> `src/music_channel/shorts/camera.py` for the code.** This section keeps the *foundational* technique
> (sub-pixel drift + push-in) that the engine is built on; the engine adds: content-aware reframing on
> pose-ends, a likelihood/restlessness frequency model, loop-aware zoom direction (in on forward, out
> on reverse), and snap-masking of boomerang reversals. The single biggest rule: **the camera must FIT
> the composition** — never hang a still camera over a frozen subject (time stops); keep the subject
> moving and let only the camera hold.

Two foundational camera moves, both crucial to "alive":

### Sub-pixel handheld drift (the important one)
A slow XY sine pan. **But a plain `crop` pan rounds to whole pixels each frame → it stair-steps and
looks robotic.** The fix:

> **Do the camera move on a 2× oversampled canvas, then downscale.** Integer steps in 2× space
> become **sub-pixel** in the output, and the downscale smooths them into a glide.

- Slow periods: **8 s (x), 11 s (y)** — coprime-ish so the path never obviously repeats; gentle
  amplitude (~6 px effective x, ~4.5 px y). Fast/large = a wobble; slow/small = a held hand.

### Slow push-in (energy + anti-repetition)
A gentle zoom **1.00 → 1.05 over the whole clip**. It lifts energy as the song builds and, because
the framing constantly changes, it **hides the loop repetition** — each pass reads slightly
different. Implemented with `zoompan` (supports float zoom + sub-pixel pan in one filter).

- `zoompan` uses **`on`** (output frame index), so its constants are **fps-dependent**: push-in
  over `duration×fps` frames; drift periods `8×fps` and `11×fps` frames. (At 30 fps × 15 s = 450;
  at 60 fps = 900. The script computes these — don't hardcode.)
- With `ZOOM_BASE = 1.0` there's no pan room at the very first frame (drift ramps in over ~1 s as
  the zoom opens). Set `ZOOM_BASE = 1.01` if you want drift present from frame 0.

---

## Speed lives INSIDE the moves — don't globally speed the design

You can change how fast the dance feels two ways, and only one is right for the *design*:

- ❌ **Global `setpts` speed-up on the whole timeline** flattens the accel/decel **contrast** (it
  speeds the slow settles too) and **shortens the pose holds**. The dance loses the deliberate
  "bloom then hit." Don't design with it.
- ✅ **Per-segment ramps** — speed is baked into each move (slow wind-up, sharp thrust). To make the
  dance faster/slower or busier/sparser, change the **wind-up divisor (`BM`)**, not the timeline.

**Global speed is fine as an optional post effect** (`--speed`), e.g. a high-energy variant. We
tested 1×→100×: it stays **artifact-free** because every frame is still a clean rendered frame —
it just loops faster and eventually becomes a shimmer/strobe (past ~3–4× the deliberate dancing
character is gone; past ~10× the 30 fps output, not the speed, is the limiter). Locked grade = **1.0×**.

### Motion density tuning (the `BM` knob)
Slower wind-up → longer move → **fewer moves** fit → calmer, fuller dance. Measured ladder
(% = fewer moves than the busy baseline):

| Density | wind-up `BM` | feel |
|---------|--------------|------|
| 0 % (baseline) | 3.5 | busy / fidgety |
| 20 % | 2.3 | slightly busy |
| 25 % | 1.9 | close |
| **30 %** | **1.75** | **locked sweet spot** |
| 40 % | 1.2 | too sparse / drags |

(Lazy variant winds up at `BM × 0.857`; ease-in divisor `BE = BM × 0.74`.)

---

## Music — cut the Short to the hottest section, on the beat math

- **BPM:** librosa often **halves** DnB (it reported 86 → real tempo ~**172**). At 172 BPM one beat
  ≈ **0.349 s ≈ 13 frames @ 24 fps** (≈ 50 frames @ 96 fps). Cut points were *aware* of the grid
  but deliberately placed **off** it (see off-beat humanity).
- **Best section:** score 5 s windows by **RMS energy + onset density** (both normalized, 50/50),
  pick the highest window that leaves room for the clip length. For track 10 ("current") the hot
  section was **10–15 s** (we used 10–25 s for a 15 s Short). `--audio-start auto` does this;
  override with a number.

---

## Output specs (YouTube Shorts)

- **60 fps** — Shorts support up to 60. Because our base is 96 fps interpolated, 60 fps output is
  *real* extra smoothness (more unique frames), not duplicated frames — **but only if the moves are
  built at `-r 60`** (building at 30 then outputting 60 just duplicates). The script builds at the
  target fps throughout.
- H.264 CRF 16 for the working/edit file; AAC 192k audio; `-shortest` to the audio. Final upload
  master is H.265 (see finishing).

### ⚠️ RENDER THE SOURCE AT TRUE 9:16 (the big lesson, 2026-06-24)

A YouTube Short is **9:16 = 0.5625** → **720×1280** or **1080×1920**. The Mira clips were rendered
**864×1280 = 27:40 = 0.675** — **144 px too wide**, i.e. NOT 9:16. That one mistake forced an ugly
post-hoc choice (crop / blur-fill / black-bars) on every short.

> **Render Wan clips at a true 9:16 resolution (720×1280, or 1080×1920 if VRAM allows). Then no
> cropping is ever needed — the clip drops straight into a Short, full-screen, nothing lost.**
> Check the render resolution BEFORE generating a batch; 0.675 ≠ 0.5625.

### Finishing an existing (wrong-aspect) clip → 9:16 4K master

For clips already rendered at 27:40 you must fit them to 9:16. Options, by quality:

- **Crop to 9:16 (chosen):** `crop=720:1280:(iw-720)/2:0` — full-screen, most immersive, on-brand
  (girl fills the frame). Cost: ~17 % of width gone → can clip a raised hand/arm on wide poses.
  Check the widest-pose frame first. (Content-aware crop via the anime-face cascade was tried but
  the detector got **0 hits** on this footage → fell back to center; not worth it here.)
- **Blur-fill:** content centered over a blurred zoomed copy — keeps everything, soft margins.
- **Black bars:** keeps everything, dead space — weakest, skip.

**Upscale to 4K vertical (2160×3840).** YouTube **tiers encode quality (bitrate/codec) by
resolution** — a 4K upload is compressed far less, so it plays back cleaner *even from an upscaled
low-res source* (same reason this channel masters videos at 4K). Detail isn't added, but banding/
blocking on skin+gradients drops. **Real-ESRGAN x4 beats Lanczos** here (visibly crisper linework;
worth it).

**Use `src/music_channel/shorts/upscale_4k.py` — PIPED / in-memory (2026-06-24).** It decodes the
source mp4 in-process (cv2), upscales each frame group with the Real-ESRGAN model from `art.py`
(**anime6b** by default, loaded ONCE), and **pipes raw frames straight to a single ffmpeg H.265 +
source-audio process** (`hevc_nvenc -preset p6 -cq 19 -tag:v hvc1 -shortest` — NVENC, see below). No PNG round-trip, **no temp frames
ever written**. This replaced the old extract→PNG→`art.py --upscale-batch`→reassemble→delete-frames
flow because **the GPU was sitting idle waiting on 4K PNG encode/read-back** — the disk I/O, not the
upscale, was the bottleneck. Run it with no args to do the 3 Mira finals (order 3→1→2), or
`python upscale_4k.py IN.mp4 OUT.mp4` for one clip. Masters land at `output/mira_vol1/shorts/
mira_short_NN_4k.mp4`.

- **⭐ CLIP-FIRST — feed it the UNIQUE SOURCE CLIPS, never the composed/extended runtime** (user
  2026-07-04). Upscale each ~65-frame keeper clip individually, RIFE each to 60 fps, THEN compose the
  Short from the already-4K clips (stretch/cut/tile + mux music, no re-upscale). Two reasons it must be
  clips, not the finished timeline: (1) a 16 s/960-frame timeline re-runs ESRGAN over frames that are
  mostly repeats/stretches of a handful of sources — wasteful; (2) **the in-process `cv2.VideoCapture`
  decode reads HEVC unreliably and silently TRUNCATES a long timeline mid-stream** (observed stopping at
  ~456/960 frames, no error — you ship a partial 4K). A ~65-frame native clip decodes fully and never
  truncates. If you ever must upscale something HEVC-encoded, transcode it to H.264 8-bit first
  (`ffmpeg -c:v libx264 -pix_fmt yuv420p -crf 12`) and **verify the output frame count** (`ffprobe
  -count_frames`) before shipping. Holds for a single looped clip AND a multi-clip cut — see the
  `compose-video` skill §B.

- **Encode with NVENC (`hevc_nvenc`), not software libx265 — this is load-bearing.** libx265 can't
  encode 4K as fast as the upscaler produces frames, so ffmpeg **buffers the raw 4K frames in SYSTEM
  RAM** (ffmpeg RSS hit ~9 GB) — *that* was the spill (**system memory, not VRAM**; an early
  `nvidia-smi` misread blamed VRAM). NVENC runs on the GPU's dedicated encoder block in real-time,
  drains the pipe, and keeps ffmpeg RAM **bounded** (≈0.8 GB on short clips; a longer one plateaus at a steady few GB — ~8 GB on the 33 s short — vs libx265's unbounded climb past 9 GB).
- **`BATCH=2` is mandatory** (constant at top) — `BATCH=3` keeps more frames in flight = more system
  RAM (the original "leaking into system mem" finding). Don't raise it even with the lighter anime6b. (Frame-by-frame `art.py --upscale-batch 2 --out-res
  2160x3840 --input … --out …` in ~100-frame chunks is the older fallback — see the `upscale-frames`
  skill — but it's slower and leaves PNGs to clean.)

- **Output location:** finished masters go in `output/mira_vol1/shorts/` as `mira_short_NN.mp4`.

---

## Full pipeline (what `clip_to_short.py` does)

```
1. interpolate   raw clip ──► 96 fps (minterpolate=blend)            # the frame bank
2. build moves   B/C/D + lazy + Dp, at output fps, density via BM    # ease→bloom→thrust→hit
3. sequence      concat per phrasing (mycall | seeded random)        # choreograph
4. camera        2× oversample → zoompan push-in + sub-pixel drift   # held-hand feel
5. (speed)       OPTIONAL global setpts post-effect (default 1.0×)
6. audio + mux   best 5 s-windowed section → extract → AAC mux
```

```bash
PY=D:/ai-music/.venv/Scripts/python.exe
$PY src/music_channel/clip_to_short.py \
    --clip output/.../selfie8_07_0.mp4 \
    --track "output/.../10 current [...].wav" \
    --out  output/.../mira_dance_short.mp4
# defaults reproduce the locked file: 15 s, 60 fps, density 30, mycall, 1.0×, pushin, 864×1280.
# knobs: --duration --fps --density {0,20,25,30,40} --sequence {mycall,random} --seed
#        --speed --camera {pushin,drift,none} --drift-px --push-in --audio-start {auto,SEC}
```

The script cleans its `*_work/` intermediates automatically (`--keep-work` to inspect). **Clean
intermediates at every stage** is a standing user rule — frames/segment clips/logs can run to GBs.

---

## Working method (how we got here — and how to iterate)

- **The user picks by eye.** Optical-flow px/s targets (raw ~9; "human dance" ~150–200; "anime"
  ~300–500) were a *guide*, but for this gentle lean-sway they were far too aggressive — eye-judging
  won every time. Render the ladder (densities, speeds), let the user choose.
- **Tune one variable at a time** and show a comparison set (e.g. density 20/25/30/40 side by side).
- **Measure when useful:** optical flow (Farneback, `cv2.calcOpticalFlowFarneback`) to quantify
  motion speed; librosa for BPM/energy. But measurements inform, they don't decide.
- **Lock the recipe, then capture it** (this doc + the script + the skill) so the next clip is one
  command, not a re-derivation.

---

## Next / TODO

- **Intercut the other raw clips:** there are 2 more Wan animations of the *same picture* with
  different motion — cut between them across the dancing parts for variety (less repetition).
- **Full-length build:** extend from the 15 s test to 30–60 s with more phrasing.
- **Upscale pass:** 864×1280 → 1080×1920 on the final, before upload.
