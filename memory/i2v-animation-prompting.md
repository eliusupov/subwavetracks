---
name: i2v-animation-prompting
description: "How to prompt Wan 2.2 TI2V-5B to animate a character STILL into a clean in-character anime clip — inputs, prompt construction, settings, movement amount, gotchas. Invaluable; full doc split across the animation-scout (prompt), animation-validator (QC), and animation-fixer (render/fix) agents."
metadata: 
  node_type: memory
  type: reference
  originSessionId: 291b8cf8-7363-4290-be56-f4975250351a
---

Animating a character still → short anime clip via `animate_cover.py` (Wan 2.2 **TI2V-5B**, I2V).
**Full knowledge lives in the `animation-scout` (prompt) + `animation-validator` (QC) + `animation-fixer`
(render/fix) agents** (`.claude/agents/animation-scout.md`, `.claude/agents/animation-validator.md`,
`.claude/agents/animation-fixer.md`)
+ CLAUDE.md "Character animation" section. Prompt-text-only helper: `craft-motion-prompt`. The
must-not-forget points:

- **Two inputs: image + PERSONALITY.** Read `characters/<name>.md` first; motion/demeanor/expression
  must fit her (Mira = calm/effortless/never-trying → gentle, understated, *her* sexy). See
  [[character-lora-pipeline]] (the girls are the brand).
- **720p vertical = 720×1280 (9:16) for Shorts** → Wan /32-grid render = **704×1280**, the 5B's
  native portrait bucket. Feed a 9:16 image. **5B is 720p-NATIVE — below ~720p the motion goes
  chaotic** (head churns). 480p file = downscale a 720p render, never generate at 480p.
- **Recipe:** `--gguf` (Q8 base) `--max-side 1280 --frames 65 --steps 30 --cfg 6 --count N`, **no
  `--interpolate`** (render raw, RIFE keepers in post). Frame ceiling **65** (73+ thrashes). `--count`
  = N seeds per model load (the real speed win). See [[cover-animation-wan]].
- **Prompt = anime-lock prefix + in-character demeanor + ONE concrete motion (body mechanics + speed
  words) + front-loaded LOCKS + breast-jiggle PHYSICS + anti-distortion/anti-realism negative.** The
  image carries the scene — prompt **only motion + locks**, don't re-describe.
- **Breast jiggle = soft-body PHYSICS:** weight + momentum + follow-through + secondary motion +
  settle under gravity ("soft full breasts bounce and jiggle with natural weight and momentum, soft
  tissue following through and settling"); natural not exaggerated; amplitude scaled to her vibe +
  the move's energy.
- **EYES MUST STAY PERFECT** (non-negotiable): "eyes stay perfect, fixed and unchanged — do not
  move/shift/cross/distort; gaze holds steady." Eyes are the #1 uncanny/identity-breaker; head motion
  warps them → also lock the head. Also lock the **mouth**. Add eye-distortion terms to the negative.
  **Always tag her identity features (hair + eye color, e.g. Mira `black hair, green eyes`) in the
  positive** — even though the init carries them, it reinforces identity and stops hair/eye-color
  drift during motion (user rule 2026-06-27).
- **Movement amount: subtle-to-moderate ONLY — AGGRESSIVE is our HARD LIMIT (verified 2026-06-27).**
  A/B'd gentle `_feat` (small glance/soft swish/easy sway) vs `_agg` (fuller turn/bold skirt lift/
  bigger sway): aggressive **distorts at the peak** (dress melts, hands/fingers degrade, face drifts
  off-model); `_feat` stayed clean. Render only `_feat`-level — a Wan TI2V-5B CEILING, not a prompt
  gap (pushing harder just breaks). Over-locking ("stay still/small/moderate/comes to rest") instead
  FREEZES the clip. Fix = **definite** motion verbs on the ONE moving part + targeted locks + an
  **in-frame destination** (not "stop"). Verify objectively (frame-diff: overall >1, head LOW vs body
  HIGH) — stills lie about motion.
- **Default motion scope (2026-06-27): ONLY what the user asked moves — everything else LOCKED.**
  No unrequested ambient motion (breathing, hair/clothing sway, weight shift, blinks) unless they ask
  "make her alive"/"move more". Breast jiggle is the EXCEPTION: it's the physical *consequence* of the
  move, so include it whenever the requested motion would logically move the chest (lean/sway/turn/
  sit/walk); omit only for chest-irrelevant moves (eyes/gaze-only, far hand gesture, legs w/ torso locked).
- **Background shimmer/"boil" fix (verified "way better" 2026-06-27):** detailed static backgrounds
  crawl/flicker during motion (busy bg = worse). Stack: (1) **pre-resize init to EXACTLY 704×1280 with
  Lanczos** before `--image` (uncontrolled internal downscale aliases fine detail → flickers; a 1080
  input fed raw shimmers more), (2) **steps 30→50**, (3) **hard environment-lock in prompt** ("street/
  buildings/ground stay frozen, sharp, no warping/rippling/shimmering"), (4) **anti-bg-motion negatives**
  (background moving/warping/boiling/shimmer/crawling textures).
- **Findings:** quant ≠ render speed at 720p (Q8 best, Q4 no faster); **TeaCache no-op at ≤20 steps**
  (skip it — tames motion ~30% when it does trigger); **seeds are a lottery** (sweep via `--count`);
  token order weighted (front-load); CFG 6 sweet spot (7–10 over-stills); FastWan distill < base.
