# Animation Principles — reference for motion realism

Why this exists: our clips come from an **I2V model (Wan)** that renders *technically smooth but
motionally naive* motion — uniform speed, dead freezes, no weight, no follow-through. The fix is
almost never a re-render; it's **retiming the clip's own frames** to obey how humans and physical
objects actually move. This file is the craft reference for that retime (the `compose-video` §A.1
humanization pass) and for writing better motion prompts (`animation-scout`).

**The one-sentence core:** real motion is **never constant speed** — everything **accelerates and
decelerates**, **arcs**, **lags and follows through**, and **never fully freezes**. Encode that and
the eye reads "alive"; skip it and it reads "CGI puppet."

---

## 1. Timing & spacing — the two levers that ARE motion

Of the 12 principles, only these two actually *create* the sense of movement; the rest shape it.

- **Timing** = how many frames an action takes (its duration/speed). More frames = slower/heavier;
  fewer = faster/snappier.
- **Spacing** = how far the subject moves *between* consecutive frames.
  - **Wide spacing = fast**; **tight spacing = slow.** This is the whole game.
  - **Even spacing = constant speed = the dead, robotic look** the I2V model gives us by default.
  - **Spacing that tightens → loosens → tightens = ease-out → fast → ease-in = lifelike.**
- **For our retime:** we don't redraw frames, we **resample them in time** — hold the same frame
  longer (tight spacing → slow) or skip frames (wide spacing → fast). The *velocity curve we impose
  on the existing frames* is the entire deliverable.

**Weight reads through timing:** heavier things take more frames to start, stop, and change
direction (momentum); light things snap. A languid Mira foot-stretch wants *generous* frames on the
slow parts.

---

## 2. Slow in & slow out (easing) — the default law of motion

Real motion starts and ends slowly; it never begins or stops at full speed instantly. Add frames
near the start and end of an action; let the middle move fast.

- **Ease-in (slow-out)**: starts slow, accelerates — a falling object, a sprinter leaving the
  blocks, a released/dropping limb under gravity.
- **Ease-out (slow-in)**: decelerates to a gentle stop — braking, sitting down, settling into a pose.
- **Ease-in-out**: both — a controlled, muscle-driven move (reaching, a deliberate stretch).
- **Pick the curve from the cause**: muscle/controlled = ease-in-out; **gravity = ease-in
  (accelerate)**; impact/landing = a quick ease-out cushion at the very end.

### Easing toolbox (paste-ready, t ∈ [0,1])
```python
def lerp(a,b,t):        return a+(b-a)*t
def ease_in_quad(t):    return t*t                      # accelerate (gravity-ish)
def ease_out_quad(t):   return 1-(1-t)**2               # decelerate (settle/brake)
def ease_in_cubic(t):   return t**3                     # stronger accelerate
def ease_out_cubic(t):  return 1-(1-t)**3
def ease_in_out(t):     return t*t*(3-2*t)              # smoothstep (gentle both ends)
def smoother(t):        return t*t*t*(t*(t*6-15)+10)    # smootherstep — v=0 AND a=0 at ends (no pop)
def ease_out_back(t,s=1.7): return 1+(s+1)*(t-1)**3+s*(t-1)**2   # slight overshoot then settle
```
- **`smoother` (smootherstep)** is the safe default at a phase join: velocity *and* acceleration
  reach 0 at both ends, so concatenated phases don't pop.
- **Overshoot** (`ease_out_back`) = the foot/limb passes the target then settles — the single
  biggest "weight" tell (see §4).
- **Gravity drop** = `ease_in_quad`/`cubic` for the fall, then a short `ease_out` cushion on the last
  ~20–25% for the landing. NOT symmetric.

> **Gotcha we learned (2026-06-29):** if you *also* arc-length reparameterize (§7) the WHOLE clip,
> you flatten everything to constant perceived speed — which **kills** the gravity accel you wanted on
> the drop. Arc-length the **controlled** parts (the rise), but let the **gravity** parts keep their
> natural acceleration (raw-frame ease-in).

---

## 3. Arcs — nothing biological moves in a straight line

Limbs pivot around joints, so hands/feet/heads travel **curved paths**. Straight-line motion reads
mechanical. In a retime this is mostly *preserved for free* (the source frames already contain the
rendered arc) — the job is not to *break* it (e.g. don't linear-blend across a fast arc so hard it
shortcuts the curve into a smear). When writing prompts, name the arc ("her foot slides *down and
across*").

---

## 4. Follow-through, overlapping action, drag & secondary motion — the "weight" cluster

This cluster is what separates "alive" from "rigid." All four say: **a body is not one rigid block;
its parts move on offset timing.**

- **Follow-through:** loose parts (hair, soft tissue, a relaxed foot, clothing) keep moving *after*
  the main mass stops, then get pulled back and settle. A leg that drops and stops dead is fake; a
  leg that drops, slightly overshoots, and settles has weight.
- **Overlapping action:** different parts move on *different timing* — the torso leads, the head and
  limbs catch up a few frames later. Nothing starts and stops all at once.
- **Drag:** when the lead mass starts moving, trailing parts lag a few frames before catching up.
- **Secondary motion:** motion *caused by* the primary motion (a drop makes soft tissue jiggle, a
  step makes hair bounce). **Scale to the move and the character** — Mira = soft, understated, never
  cartoonish.
- **Environment interaction — motion ends *against* the world, it doesn't just stop.** A limb that
  falls onto a surface is *decelerated by that surface*: it **bounces** (the cushion rebounds it) and
  **settles**, it doesn't vanish into a soft stop. Model the contact — for a foot/leg landing on a
  couch, a couple of **damped bounces** (decaying gravity parabolas, e.g. heights 0.10 → 0.035 → rest).
  Hitting a hard surface = a sharper, smaller bounce; a soft one = a deeper, slower give. Always ask
  "what does this motion touch, and how would that surface push back?"
- **Retime limit:** follow-through/overshoot/bounce can be *timed* from existing frames, but genuinely
  new secondary motion (jiggle that isn't in the source) needs a **re-render** — note it, don't fake it
  with warps.

---

## 5. Moving holds — never freeze (this is the big one for us)

A held pose must **keep micro-moving** or it reads dead — and for us a frozen run of identical frames
*also* makes motion-interpolation invent ghost wobble between them. **Never hold on a dead frozen
frame.**

- A **moving hold** keeps the line-of-action/pose but adds continuing tiny motion — a slow drift, a
  breath, a settle — so the character stays alive.
- Two flavors: **overshoot hold** (zip just past the pose, recover back into it) and **long
  ease-in hold** (a long, slow subtle ease *into* the pose that never fully stops).
- **Ambient life** = tiny chest rise (breath), small head/weight readjust, blinks. Opt-in per our
  prompt rules, but a *hold* specifically should always keep a whisper of motion.
- **Our application:** at the top of a stretch, don't repeat the apex frame N times — **drift**
  through the 2–3 frames around the apex (a micro tremor / settle-deeper). Kills both the robotic
  freeze and the interpolation ghost.

---

## 6. The rest of the 12 (briefly, as they apply)

- **Anticipation** — a small opposite-direction wind-up before a move (crouch before a jump). For
  subtle idles, keep it tiny or omit; for a stretch, a faint settle before the extension.
- **Squash & stretch** — volume-preserving deform that shows flexibility/impact. **Out of bounds for
  us via prompt** (Wan distorts when pushed) and not addable by retime; relevant only conceptually.
- **Exaggeration** — push the key poses past literal reality for read. Our hard ceiling is the
  opposite problem (Wan distorts when exaggerated), so we stay subtle-to-moderate.
- **Staging, solid drawing, appeal, straight-ahead vs pose-to-pose** — composition/draftsmanship
  principles; mostly the image-gen's job, not the retime's.

---

## 7. The retime method (how the principles become a deliverable)

**Use the tool, not the prose: `python src/music_channel/shorts/retime_turn.py IN.mp4 OUT.mp4`**
(proven 2026-07-04, studio shoulder-turn). For a one-way/reversible gesture (turn, lean, head glance)
that needs a pingpong return, run it **by default** instead of a plain `ffmpeg -vf reverse` concat — it
already implements the whole method below (arc-length map + accelerating `p=t²` return + damped
bounce/settle) as a single call, so there is no excuse to skip it for time. Still A/B the result against
the naive reverse before shipping — keep whichever reads more real for the ask.

The steps below are what the script automates (and what to do by hand for a beat it doesn't cover). Our
proven, controllable pipeline for humanizing an I2V clip **without re-rendering** (no fragile `setpts`
expressions):

1. **Measure first.** Region-crop the moving part (e.g. the feet) and compute per-frame difference to
   find the **rest pose, the apex, and where the source's own speed peaks**. Don't eyeball motion —
   it's temporal.
2. **Identify the physical phases** and assign each a duration + an easing pulled from the *cause*
   (§2): e.g. stretch = `rest → (ease-in-out, languid) → apex`; brief hold; `apex → (gravity ease-in,
   accelerating, FULL speed into impact) → rest` for the drop — **don't fake a cushion before contact;
   let the surface stop it** via a damped **bounce-and-settle** (§4 environment interaction). Asymmetric
   — controlled rise slow, gravity drop ~2–4× faster. **Prefer a brief clean hold over a twitchy
   micro-oscillation "moving hold"** — a mechanical back-and-forth drift reads robotic; for a short
   beat, a still hold (the gesture carries the life) reads cleaner. Reserve true moving holds for
   genuinely *long* held poses.
3. **Build ONE continuous source-time schedule** `u(t)` over the output frames (arc-fraction or
   source-frame index per output frame). Continuity at phase joins (match velocity, or use
   `smoother` so v=0 at joins) — no pops.
4. **Arc-length reparameterize the *controlled* phases** so the source's own uneven speed doesn't
   spike through your ease (invert the cumulative motion to get equal-motion steps). **Leave gravity
   phases on raw frames** so they keep real acceleration (§2 gotcha).
5. **Synthesize** each output frame by sampling the schedule into the source frames — blend the two
   bracketing frames (fast phases downsample → near-crisp; slow phases upsample → tiny clean blend).
   This *is* the interpolation; it avoids ghosting in held/slow zones that a blind `minterpolate`
   pass creates.
6. **Loop seam:** exploit pingpong symmetry (`frame i == frame N−i`) — start and end on the *same*
   rest frame, velocity ≈ 0 both sides. QC first-vs-last-frame diff + the region motion profile.
7. **Finish:** 60 fps, H.265 (`libx265 -tag:v hvc1`). Verify identity/face held with a frame strip
   (reusing real frames adds no new distortion, but confirm).

**Frame-rate note (anime is forgiving):** 2D/anime is often **on twos** (~12 unique fps) and uses
**holds** heavily — so our resampling/holding of frames is *idiomatic*, not a defect. **Smears**
(stretched/duplicated frames on ones) sell very fast motion; we don't draw them, but it's why a fast
drop reading slightly blurred is acceptable.

---

## 8. Quick checklist before a clip is "natural"

- [ ] No constant-speed motion anywhere — everything eases (§1, §2).
- [ ] The cause picks the curve — gravity accelerates, muscle eases-both, landings cushion (§2).
- [ ] No dead freeze — holds keep micro-moving (§5).
- [ ] Weight shows — follow-through / a small overshoot-and-settle on stops (§4).
- [ ] Motion arcs, not straight lines (§3).
- [ ] Secondary motion present *or* noted as needing a re-render (§4).
- [ ] Seamless loop, identity held, 60 fps H.265 (§7).

---

## Sources

12 principles / timing / spacing / easing:
- [Animation Mentor — Slow In & Slow Out](https://www.animationmentor.com/blog/slow-in-and-slow-out-the-12-basic-principles-of-animation/)
- [CG Spectrum — 12 Principles](https://www.cgspectrum.com/blog/12-principles-of-animation)
- [Lollypop — Timing & Spacing](https://lollypop.design/blog/2019/march/the-forgotten-art-of-spacing/)
- [Animator Island — Physics in Animation](https://www.animatorisland.com/physics-in-animation-how-important-is-it/)
- [Easing Functions Cheat Sheet (easings.net)](https://easings.net/)
- [Febucci — Easing Functions](https://blog.febucci.com/2018/08/easing-functions/)

Body mechanics / physics / weight:
- [Animation Mentor — Animate Weight & Force](https://www.animationmentor.com/blog/how-to-animate-weight-and-force-lifting-heavy-object/)
- [CG-Wire — Physics & Mechanics in Animation](https://blog.cg-wire.com/physics-and-mechanics-principles-in-animation/)
- [Cascadeur — Physics in Animation](https://cascadeur.com/blog/general/physics-in-animation)
- [Fiveable — Mass & Flexibility in Animation](https://fiveable.me/2d-animation/unit-4/understanding-mass-flexibility-animation/study-guide/zYBLFv8FZkdqFb2s)

Moving holds:
- [Animation Mentor — Master the Moving Hold](https://www.animationmentor.com/blog/why-all-animators-need-to-master-the-moving-hold/)
- [Twelve Basic Principles of Animation — Wikipedia](https://en.wikipedia.org/wiki/Twelve_basic_principles_of_animation)

Anime / limited animation:
- [Limited Animation — Wikipedia](https://en.wikipedia.org/wiki/Limited_animation)
- [GarageFarm — Smear Frames](https://garagefarm.net/blog/smear-frames-enhancing-motion-in-animation)
- [idTech — Ones, Twos & Threes](https://www.idtech.com/blog/what-does-animating-on-ones-twos-and-threes-mean)
