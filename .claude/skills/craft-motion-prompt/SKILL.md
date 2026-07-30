---
name: craft-motion-prompt
description: Turn a short motion idea ("make her come alive", "slow turn", "hair sway") into a full Wan 2.2 I2V motion prompt for animate_cover.py, encoding the motion learnings (subtle > big, hands down, loop-aware, anti-distortion). Use BEFORE animate_cover.py when the motion ask is brief or vague. NOT image stills (craft-image-prompt) or music (craft-music-prompt).
disable-model-invocation: false
---

# Craft a motion prompt before animating

`animate_cover.py` (Wan 2.2 TI2V-5B I2V) animates the cover **girl** into a short 3–5 s
loop. The `--image` already locks character/outfit/car/scene via the VAE-latent path, so
the prompt's job is to steer **motion**, not re-describe the picture. Same idea as
`craft-image-prompt`: elaborate the right thing BEFORE rendering — a render is ~15 min on
the base 5B, so don't burn seeds fixing a thin prompt after the fact. This skill only
produces the prompt text (and a matching `--negative` when relevant); it doesn't call
`animate_cover.py`. Read `docs/ANIMATION.md` for the full background.

## The single most important rule: MOTION-FIRST

The init image conditions content already. **Re-describing the static scene wastes prompt
budget and fights the image.** Lead with the motion; add only a few identity-preservation
cues. Drop "blonde / navy bodysuit / white car / garage" unless you're doing a turn (see
below). A trimmed motion-first prompt beat the full-description one in A/B tests.

**Exception — turns/spins:** when the clip shows the character's **back** (a 180° turn,
a spin), the model must invent the unseen back, so DO describe it there
("from behind: same long blonde hair, the back of the navy/white bodysuit"). Front-facing
subtle motion: motion-first, no back description.

## The #1 failure: FROZEN clips — and how the prompt causes it

The most common Wan failure isn't distortion, it's a clip that **doesn't move at all**. Cause is
almost always the *prompt*, not the seed: soft/hedged verbs on the beat ("performs one slow blink",
"gaze lifts gently") **plus** heavy "stay still / motionless / planted / barely moves" language
stacked *ahead of and onto the very part that's supposed to move*. Wan averages that into "hold the
pose." Confirmed repeatedly (2026-07-02: a blink/gaze brief worded this way never blinked in any
frame). The moved-vs-frozen diff is concrete:

- **Frozen:** "she performs one slow, soft blink, then her gaze lifts gently… her head, face, eyes
  stay still and motionless."  ← soft verb + the moving part locked.
- **Moves:** "she **clearly and visibly** closes her eyelids fully then opens them, once, and her
  gaze **noticeably drifts** to the window and holds there."  ← definite verb, lock only the parts
  that genuinely *don't* move (shoulders/hands/hips — **never** "face/eyes" when the beat is facial).

So: **definite verbs on the one beat; "slow" describes SPEED, not whether it happens; lock only the
still parts, front-loaded.** (This mirrors the binding rules in the `animation-scout` agent — keep
the two in sync.)

### Amplitude floor — definite verbs are necessary but NOT sufficient; give every beat a visible CARRIER

Measured on a 12-clip fresh batch (2026-07-04, Nadia Short heroes), **verb strength alone does not
un-freeze a beat** — amplitude does. Every *small facial/head/secondary* beat rendered effectively
frozen **despite already using definite verbs** ("clearly and visibly tilts", "clearly swinging"),
while every *whole-body/prop* beat moved. Post-settle frame-diff (frozen < 0.6, moves > 1.2):

| beat class | example | motion |
|---|---|---|
| ≤20° head-tilt / chin-dip / breath / single-braid-sway | studio head-tilt, chin-dip, breath+braid | **0.18–0.43 FROZEN** |
| hand travels to a prop | mug lift→sip→lower | 0.9–1.2 moves |
| torso/whole-body weight-shift, lean | contrapposto, settle onto braced arm | **2.5–3.9 MOVES** |

Steps made no difference (frozen at both 30 and 50). A commanded "about 20 degrees" head cant rendered
as ~0°. **Wan 2.2 TI2V-5B systematically under-drives small-amplitude beats.** Rules:

- **Every Short motion must have a visible-amplitude CARRIER with NET DISPLACEMENT** — a whole-body/
  torso/limb move that ENDS somewhere different: a torso/shoulder turn that settles to a new angle
  (measured 3.0–4.6, the most reliable), a weight-shift/lean (2.5–3.9), a hand traveling to a prop
  (mug lift, ~1.2), an arm settling to the hip (~0.75, weak). Command MORE amplitude than you want.
  ⚠️ **HEAD-ONLY beats under-drive worst of all** — a head-tilt froze, and a bigger "turn ~30° and
  back to camera" head-glance ALSO froze (0.2–0.6, twice), because a there-and-back nets ~zero
  displacement and Wan averages it out. **Don't use a returning head-turn as the carrier.** If you
  want a head beat, make it one-way (`--no-loop`, turn and HOLD the new angle, don't return) and ride
  it on a torso turn — never a head move that comes back to start.
- **Micro-beats (blink, breath, braid/hair sway, small tilt, chin-dip, smile-easing-in) are
  UNRELIABLE as a standalone motion** — plan them only as *follow-through riding on a carrier*
  (breath + braid sway happen *because* she shifts her weight), never as the sole beat of a clip.
- **When the Stage-5 rule asks for "3 slow + 1 medium," the 3 "slow" ones still need carriers** — do
  NOT make them pure facial micro-beats, or you ship 1 mover + 3 frozen (exactly what happened here:
  6 of 8 motions froze). "Slow" = unhurried speed of a *real, visible* movement, not a tiny one.
- Ceiling still holds (`.claude/agents/animation-scout.md`): subtle-to-moderate, no aggressive/distorting
  amplitude. Aim for the **visible middle** — above the frozen floor, below the distortion ceiling.

## Method — build the prompt in this order

1. **The motion, concretely + DEFINITELY.** ONE clear action per clip (Wan blends
   "first X then Y then Z" into a single averaged sway — multi-beat sequences need
   separate chained segments, not one prompt). Pick a beat with a **visible-amplitude carrier**
   (whole-body/torso/limb/prop — see the amplitude-floor section; a pure facial micro-beat freezes),
   keep it **below the distortion ceiling** (no aggressive gestures), and write it with **strong,
   definite verbs** — "clearly and visibly tilts / closes / shifts the whole time" — not hedged ones.
   Name the body part. To commit an end pose without
   freezing, name the **destination inside the frame** ("…to the lower-center, staying well inside
   frame"), never a "stops / comes to rest / holds still" verb.
2. **Speed/smoothness words.** "slowly, smoothly, gradually, continuous from first frame to last" —
   these tune *cleanliness and speed*, and always pair them WITH a definite verb, never instead of
   one. ("slow" alone, with no definite verb, is a frozen-clip risk.)
3. **Loop behavior (describe the RETURN).** The default loop pins first==last, but it
   does NOT choreograph the path back — say it: "...then settles back to the starting
   pose", "turns her head and slowly returns to center". For a one-way gesture that can't
   return naturally, don't fake a return — flag that `--pingpong` is the right mode instead.
4. **Lock the frame — the STILL parts only, and FRONT-LOAD them.** Lock everything that must not
   move ("camera and background stay perfectly still and locked; she stays in the exact same spot")
   **plus the specific body parts that aren't the beat** ("her hands, hips and feet stay planted").
   Two rules from what broke: (a) **never lock the part that IS the motion** — if the beat is a
   blink, don't say "face/eyes stay still"; (b) **token order matters — put the locks EARLY**, right
   after the motion clause; locks placed at the very end get under-weighted (we watched a mouth open
   when its lock was last).
5. **Identity-preservation cues.** "same face and same outfit throughout, consistent
   character design, exact same hairstyle." Fights drift across the clip. Keep it short.
6. **Anti-distortion (fold into the POSITIVE).** "clean well-formed hands, undistorted
   face, anatomically correct." Especially needed if any hand is in frame.
7. **Busy background → anti-shimmer.** A detailed/high-frequency background (window mullions,
   foliage, market shelves, cabinets, neon) will *crawl and shimmer* while the subject moves. Two
   levers: (a) a hard **positive** freeze — "the window/cabinets/wall behind her stay completely
   still and frozen, perfectly sharp and stable, no warping or shimmering"; (b) the **negative**
   block — `background moving, background warping, morphing background, wobbling background,
   rippling, boiling, shimmer, shimmering, flickering background, crawling textures`. Recommend
   **steps 50** (vs 30) for a busy background. **Note:** the old "manually pre-resize the init to
   704×1280 Lanczos" step is **no longer needed** — `animate_cover.py` now Lanczos-downscales the
   init internally (the bicubic default was itself a major shimmer source). Big/torso motion over a
   busy background still shimmers more than a calm beat does — if it's severe, prefer a calmer beat
   or a still with a softer-focus background.

## Hard constraints (from what actually broke)

- **Hands are the #1 distortion source. Keep hands DOWN or out of frame.** Never write
  hand-to-face motion (hair-play, ear-tuck, touching face) — it broke the hands every
  time. If the idea requires hands near the face, push back and suggest a hands-down
  alternative.
- **Left/right is unreliable** — the model ignores "left side of frame" / picks the wrong
  side. Don't promise a specific side in the prompt or to the user.
- **Subtle beats big** for quality, always — but subtle has a **floor**: too-small (pure facial
  micro-beat, ≤20° tilt, breath-only) renders frozen (see the amplitude-floor section). Aim for the
  visible middle with a carrier, not the smallest possible motion. If the user asks for something
  energetic (dancing, spinning, big gestures), warn that the 5B will likely distort it and offer
  the subtle version; reserve big motion for a deliberate one-off, not the default loop.

## Cover-idle presets (VALIDATED 2026-06-22 — use these for the alive-cover loops)

The channel's alive cover (see the `create-cover-animation` skill) is built from THREE short
idle clips of the cover girl. Use these exact prompt shapes:

- **Wind / "alive"** — *"A gentle breeze drifts through the scene: her hair and the fabric of her
  clothing sway slightly and slowly, and **her chest jiggles gently with the wind**. She stays
  completely still and does not move from her position; her pose and body do not change; **her eyes
  do NOT move and her face does not change** — only her hair, clothes and chest move. Fixed locked
  camera, stable composition, no camera motion."* (chest jiggle replaced the old "breathes slowly";
  eyes/face MUST be locked out — they drifted otherwise.)
- **Blink (both eyes)** — *"She blinks slowly and naturally with both eyes, then her eyes stay open.
  She stays completely still; body, head and pose do not change; only her eyelids move. Soft natural
  expression, fixed locked camera, no other movement."* — validated for the **1 s / 25f cover-idle**;
  on a longer Short beat (65f) this soft wording renders frozen — strengthen to a definite verb
  ("her eyelids **clearly and visibly** close fully then open, once") per the anti-frozen rule above.
- **Flirty wink (one eye)** — *"She gives a single slow, flirty wink: one eye closes slowly and
  playfully, holds a beat, then opens, with a soft flirty smile. Only her eyelid moves; body, head
  and pose do not change. Alluring, playful, fixed locked camera, no other movement."*
- **Eye-movement / gaze glance (boomeranged)** — *"She slowly shifts her gaze to the side, her eyes
  drifting gently and naturally as if glancing at something nearby, while her head, body, pose and
  expression stay completely still. Only her eyes move — her face, head, hair and shoulders do not
  change. Slow, subtle, smooth eye movement, fixed locked camera, no other movement."* This is the
  one facial beat that is ALSO boomerang-looped: the raw Wan clip drifts the eyes to one side, and
  `loopify.py` reverses it so the gaze eases back to center (a there-and-back glance, no snap) — same
  trick as wind, **not** a re-generation to close the loop. **Don't promise a specific side** (Wan
  ignores left/right reliably — let it pick). Renders well at **~1.5 s (37f)**.

Winks/blinks render best at **1.0 s (25f)**, wind and the gaze glance at **~1.5–2.5 s**. **Wind and
the gaze glance are boomerang-looped** (`loopify.py`) so they ease back to rest; **winks/blinks stay
one-shot** (a reversed wink/blink reads wrong). All are **upscaled in post** (`upscale-frames` skill)
— don't try to make Wan close the loop. Generate **4–6 variants** so the user can pick (see
`create-cover-animation`).

## Flirtiness in motion — scaled to her personality

Animating a recurring girl? Match the motion's flirtiness to her `characters/<name>.md`
**`### Flirtiness` level** — every girl is a little flirty (the brand), but *how much* is hers. The
flirty wink and soft gaze glance presets above are the **subtle** end (right for a calm "comfort"
girl like Mira); a bolder girl could justify a more playful look-back or a teasing over-the-shoulder
beat. Never push a flirty motion past her documented level, and keep all the hard motion
constraints (hands down, subtle ≫ big, locked frame) regardless — flirtiness is in the *gaze/smile*,
not in big gestures. (Mira = subtle: wink + gaze glance, nothing more aggressive.)

## Base 5B (CFG) vs the negative prompt

The production engine is the **base 5B @ 50 steps**, which uses CFG + a negative prompt
(unlike the retired turbo, which had none). So you can split duties:
- **Positive** = the motion + speed + return + lock + identity (above).
- **Negative** (`--negative`, overrides `DEFAULT_NEG`) = anti-distortion ONLY. `DEFAULT_NEG`
  already covers raised arms / hands near face / broken fingers / mangled hands. **Do NOT
  put motion-suppressing words** ("turning, big movement, static") in the negative when you
  WANT motion — that fights the positive. Only override `--negative` when you need to add a
  distortion term the default misses; otherwise leave it default.

## Optional: auto-derive the character sheet

For turns/spins (where the back must be described) you can run a QWOPUS vision call on the
cover (the same `inspect_image` path `auto_cover.py` uses) to read hair/eyes/outfit/car,
then inject that into the back-description. Skip for subtle front-facing motion — the image
already carries it.

## Output format

Hand back **one dense paragraph** of motion-first text (2–3 sentences), plus — only if you
diverged from the default — a one-line `--negative` and a note on `--pingpong` vs the
default loop. Show the user the crafted prompt before/as you call `animate_cover.py` so
they can redirect before paying render time.

**Example** (idea: "make her feel alive") — carrier-led, definite, micro-beats as follow-through:
> "She clearly and visibly shifts her weight onto one leg in an easy, unhurried sway, her torso
> leaning gently to follow, moving continuously the whole clip to a relaxed new stance well inside
> the frame; her dress hem and her braid sway and settle as follow-through of that movement, and her
> chest rises softly with the shift. Her hands, feet and gaze stay planted; camera and background
> stay perfectly still and locked. Same face and same outfit throughout, consistent character design,
> clean well-formed hands, undistorted face."
>
> (Contrast the OLD frozen version — "breathes softly and shifts her weight with a gentle slow sway,
> tilting her head slightly, faint smile, settles back" — measured 0.2–0.4/frozen: all micro-beats,
> no carrier amplitude, hedged "gentle/slightly/faint.")
