---
name: craft-motion-prompt
description: Turn a short motion idea ("hair sway") into a full Wan 2.2 I2V motion prompt (subtle > big, loop-aware, anti-distortion). Use BEFORE animate_cover.py when the ask is brief/vague. NOT stills (craft-image-prompt) or music (craft-music-prompt).
disable-model-invocation: false
---

# Craft a motion prompt before animating

`animate_cover.py` (Wan 2.2 TI2V-5B I2V) animates the cover **girl** into a short 3–5 s loop. The
`--image` already locks character/outfit/car/scene via the VAE-latent path, so the prompt's job is to
steer **motion**, not re-describe the picture. A render is ~15 min on the base 5B — don't burn seeds
fixing a thin prompt after the fact. This skill produces the prompt text (and a matching `--negative`
when relevant); it doesn't call `animate_cover.py`.

## The two rules everything else hangs off

1. **MOTION-FIRST.** The init image conditions content already — re-describing the static scene wastes
   prompt budget and fights the image. Lead with the motion; add only a few identity-preservation cues.
   Drop "blonde / navy bodysuit / white car / garage". A trimmed motion-first prompt beat the
   full-description one in A/B tests.
   **Exception — turns/spins:** when the clip shows the character's **back**, the model must invent the
   unseen back, so DO describe it there ("from behind: same long blonde hair, the back of the
   navy/white bodysuit"). Front-facing subtle motion: motion-first, no back description.
2. **DEFINITE VERBS + a visible-amplitude CARRIER.** The #1 Wan failure is a clip that doesn't move at
   all, and the prompt causes it: hedged verbs ("performs one slow blink") plus "stay still/motionless"
   language stacked onto the part that's meant to move. Write "**clearly and visibly** closes her
   eyelids fully then opens them, once", and lock only the parts that genuinely *don't* move — **never**
   "face/eyes" when the beat is facial. Verb strength alone is NOT enough: a pure facial/head micro-beat
   renders frozen even with definite verbs, so every motion needs a whole-body/torso/limb/prop carrier
   with **net displacement**; micro-beats (blink, breath, braid sway) ride on it as follow-through.
   Never use a there-and-back head-turn as the carrier — it nets ~zero and freezes.
   **Measurements, the frozen/moves frame-diff table, and the full rule set →
   `docs/ANIMATION.md` § The FROZEN clip — the #1 failure, and the amplitude floor.** (Same rules bind
   `.claude/agents/animation-scout.md`.)

## Method — build the prompt in this order

1. **The motion, concretely + DEFINITELY.** ONE clear action per clip (Wan blends "first X then Y then
   Z" into a single averaged sway — multi-beat sequences need separate chained segments). Pick a beat
   with a visible-amplitude carrier, keep it below the distortion ceiling, write it with strong definite
   verbs, name the body part. To commit an end pose without freezing, name the **destination inside the
   frame** ("…to the lower-center, staying well inside frame"), never a "stops / comes to rest / holds
   still" verb.
2. **Speed/smoothness words.** "slowly, smoothly, gradually, continuous from first frame to last" —
   these tune *cleanliness and speed*, and always pair them WITH a definite verb, never instead of one.
3. **Loop behavior (describe the RETURN).** The default loop pins first==last but does NOT choreograph
   the path back — say it: "...then settles back to the starting pose". For a one-way gesture that can't
   return naturally, don't fake a return — flag `--pingpong` as the right mode instead.
4. **Lock the frame — the STILL parts only, and FRONT-LOAD them.** "camera and background stay perfectly
   still and locked; she stays in the exact same spot" **plus** the specific non-beat body parts ("her
   hands, hips and feet stay planted"). Two rules from what broke: (a) **never lock the part that IS the
   motion**; (b) **token order matters — put the locks EARLY**, right after the motion clause; locks at
   the very end get under-weighted (we watched a mouth open when its lock was last).
5. **Identity-preservation cues.** "same face and same outfit throughout, consistent character design,
   exact same hairstyle." Keep it short.
6. **Anti-distortion (fold into the POSITIVE).** "clean well-formed hands, undistorted face,
   anatomically correct." Especially if any hand is in frame.
7. **Busy background → anti-shimmer.** A high-frequency background (window mullions, foliage, shelves,
   neon) will crawl while the subject moves. Two levers: a hard **positive** freeze ("the window/wall
   behind her stays completely still and frozen, perfectly sharp and stable, no warping or shimmering")
   and the **negative** block (`background moving, background warping, morphing background, rippling,
   boiling, shimmer, flickering background, crawling textures`). Recommend **steps 50** (vs 30) for a
   busy background. The old "pre-resize the init to 704×1280 Lanczos" step is **no longer needed** —
   `animate_cover.py` Lanczos-downscales internally now. If shimmer is severe, prefer a calmer beat or a
   still with a softer-focus background.

## Hard constraints (from what actually broke)

- **Hands are the #1 distortion source. Keep hands DOWN or out of frame.** Never write hand-to-face
  motion (hair-play, ear-tuck, touching face) — it broke the hands every time. If the idea requires
  hands near the face, push back and suggest a hands-down alternative. (A hand traveling to a *prop* is
  fine — that's a carrier.)
- **Left/right is unreliable** — the model ignores "left side of frame". Don't promise a specific side
  in the prompt or to the user.
- **Subtle beats big** for quality, always — but subtle has a **floor** (rule 2). Aim for the visible
  middle. If the user asks for something energetic (dancing, spinning, big gestures), warn that the 5B
  will likely distort it and offer the subtle version.
- **Flirtiness scales to her `### Flirtiness` level** in `characters/<name>.md` — every girl is a little
  flirty (the brand), but *how much* is hers, and it lives in the gaze/smile, never in bigger gestures.

## Cover-idle presets

For the alive-cover loops (`.claude/skills/create-cover-animation/SKILL.md`), don't write a new prompt —
use the four VALIDATED preset texts (wind / blink / flirty wink / gaze glance) with their frame counts,
loop modes and flirtiness scaling: **`cover/docs/IDLE_ANIMATION.md` § Validated idle motion prompts.**

## Base 5B (CFG) vs the negative prompt

The production engine is the **base 5B @ 50 steps**, which uses CFG + a negative prompt, so duties split:
- **Positive** = the motion + speed + return + lock + identity (above).
- **Negative** (`--negative`, overrides `DEFAULT_NEG`) = anti-distortion ONLY. `DEFAULT_NEG` already
  covers raised arms / hands near face / broken fingers / mangled hands. **Do NOT put motion-suppressing
  words** ("turning, big movement, static") in the negative when you WANT motion. Only override
  `--negative` to add a distortion term the default misses; otherwise leave it default.

## Optional: auto-derive the character sheet

For turns/spins (where the back must be described) you can run a QWOPUS vision call on the cover (the
same `inspect_image` path `auto_cover.py` uses) to read hair/eyes/outfit/car, then inject that into the
back-description. Skip for subtle front-facing motion — the image already carries it.

## Output format

Hand back **one dense paragraph** of motion-first text (2–3 sentences), plus — only if you diverged from
the default — a one-line `--negative` and a note on `--pingpong` vs the default loop. Show the user the
crafted prompt before/as you call `animate_cover.py` so they can redirect before paying render time.

**Example** (idea: "make her feel alive") — carrier-led, definite, micro-beats as follow-through:
> "She clearly and visibly shifts her weight onto one leg in an easy, unhurried sway, her torso leaning
> gently to follow, moving continuously the whole clip to a relaxed new stance well inside the frame;
> her dress hem and her braid sway and settle as follow-through of that movement, and her chest rises
> softly with the shift. Her hands, feet and gaze stay planted; camera and background stay perfectly
> still and locked. Same face and same outfit throughout, consistent character design, clean well-formed
> hands, undistorted face."
>
> (Contrast the OLD frozen version — "breathes softly and shifts her weight with a gentle slow sway,
> tilting her head slightly, faint smile, settles back" — measured 0.2–0.4/frozen: all micro-beats, no
> carrier amplitude, hedged "gentle/slightly/faint.")

Background: `docs/ANIMATION.md` (model, motion learnings, prompting history).
