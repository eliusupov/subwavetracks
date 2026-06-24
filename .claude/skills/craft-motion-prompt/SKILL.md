---
name: craft-motion-prompt
description: Turn a short motion idea (e.g. "make her come alive", "slow turn", "hair sway") into a full Wan 2.2 I2V motion prompt for animate_cover.py, encoding the project's hard-won motion learnings (subtle > big, hands down, loop-aware, anti-distortion). Use BEFORE animate_cover.py whenever the motion ask is brief or vague. NOT for image stills (craft-image-prompt) or music (craft-music-prompt).
---

# Craft a motion prompt before animating

`animate_cover.py` (Wan 2.2 TI2V-5B I2V) animates the cover **girl** into a short 3–5 s
loop. The `--image` already locks character/outfit/car/scene via the VAE-latent path, so
the prompt's job is to steer **motion**, not re-describe the picture. Same idea as
`craft-image-prompt`: elaborate the right thing BEFORE rendering — a render is ~15 min on
the base 5B, so don't burn seeds fixing a thin prompt after the fact. This skill only
produces the prompt text (and a matching `--negative` when relevant); it doesn't call
`animate_cover.py`. Read `ANIMATION.md` at repo root for the full background.

## The single most important rule: MOTION-FIRST

The init image conditions content already. **Re-describing the static scene wastes prompt
budget and fights the image.** Lead with the motion; add only a few identity-preservation
cues. Drop "blonde / navy bodysuit / white car / garage" unless you're doing a turn (see
below). A trimmed motion-first prompt beat the full-description one in A/B tests.

**Exception — turns/spins:** when the clip shows the character's **back** (a 180° turn,
a spin), the model must invent the unseen back, so DO describe it there
("from behind: same long blonde hair, the back of the navy/white bodysuit"). Front-facing
subtle motion: motion-first, no back description.

## Method — build the prompt in this order

1. **The motion, concretely + subtly.** ONE clear action per clip (Wan blends
   "first X then Y then Z" into a single averaged sway — multi-beat sequences need
   separate chained segments, not one prompt). **Subtle ≫ big**: breathing, gentle weight
   shift, slow head tilt, slight smile, slow look to the side, hair drifting in a breeze.
   Big gestures distort. Name the body part and keep the amplitude small.
2. **Speed/smoothness words.** "slowly, smoothly, gradually, gentle, subtle" — these tune
   both the amount and the cleanliness of motion. Always include at least one.
3. **Loop behavior (describe the RETURN).** The default loop pins first==last, but it
   does NOT choreograph the path back — say it: "...then settles back to the starting
   pose", "turns her head and slowly returns to center". For a one-way gesture that can't
   return naturally, don't fake a return — flag that `--pingpong` is the right mode instead.
4. **Lock the frame.** Append: "she stays in the exact same spot, does not move from her
   position; camera and background stay perfectly still and locked." Stops drift/walk and
   keeps the bg static.
5. **Identity-preservation cues.** "same face and same outfit throughout, consistent
   character design, exact same hairstyle." Fights drift across the clip. Keep it short.
6. **Anti-distortion (fold into the POSITIVE).** "clean well-formed hands, undistorted
   face, anatomically correct." Especially needed if any hand is in frame.

## Hard constraints (from what actually broke)

- **Hands are the #1 distortion source. Keep hands DOWN or out of frame.** Never write
  hand-to-face motion (hair-play, ear-tuck, touching face) — it broke the hands every
  time. If the idea requires hands near the face, push back and suggest a hands-down
  alternative.
- **Left/right is unreliable** — the model ignores "left side of frame" / picks the wrong
  side. Don't promise a specific side in the prompt or to the user.
- **Subtle beats big** for quality, always. If the user asks for something energetic
  (dancing, spinning, big gestures), warn that the 5B will likely distort it and offer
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
  expression, fixed locked camera, no other movement."*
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

**Example** (idea: "make her feel alive"):
> "She breathes softly and shifts her weight with a gentle, slow sway, tilting her head
> slightly and giving a faint smile, then settles smoothly back to the starting pose. Hands
> stay relaxed at her sides. She stays in the exact same spot and does not move from her
> position; camera and background stay perfectly still and locked. Same face and same outfit
> throughout, consistent character design, clean well-formed hands, undistorted face."
