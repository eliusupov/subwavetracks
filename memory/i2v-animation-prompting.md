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
- **AMPLITUDE FLOOR — definite verbs are necessary but NOT sufficient (measured 2026-07-04, 12-clip
  fresh Nadia Short batch):** every small **facial/head/secondary** beat rendered **frozen** (post-
  settle frame-diff 0.18–0.43) *despite* already using definite verbs — ≤20° head-tilt, chin-dip,
  soft-smile-easing, breath-only, single-braid-sway. Every **whole-body/prop** beat moved (2.5–3.9):
  torso weight-shift, contrapposto lean, a hand traveling to a prop (mug lift). Steps 30 vs 50 made no
  difference; a briefed "~20°" cant rendered ~0°. **Wan 2.2 5B systematically under-drives small beats.**
  So: **every clip's motion needs a visible-amplitude CARRIER** (whole-body/torso/limb/prop — weight-
  shift, lean, a clear head *turn*-and-back, arm-to-hip, hand-to-prop); command MORE amplitude than you
  want. Micro-beats (blink/breath/braid/small-tilt/smile) ride ON TOP of a carrier as follow-through,
  **never as the sole beat**. Don't plan "3 tiny slow + 1 medium" (→ 3 frozen + 1 mover) — the 3 "slow"
  ones still need carriers, just gentler ones. Fixed in [[craft-motion-prompt]] skill + animation-scout agent.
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
- **Shimmer STILL persists on busy backgrounds despite the above — the prompt alone can't stop it
  (user 2026-07-05: "a lot of our animations shimmer"). TWO measured fixes that DO work:**
  1. **LEAD the prompt with an absolute background-freeze lock FIRST, before any motion words**, and
     drop CFG to ~5 (high cfg amplifies bg regeneration): *"Static locked-off camera. The entire
     background is a single frozen still photograph that never changes, moves, ripples, shimmers, or
     flickers — completely still, sharp and stable the whole clip."* Then the eye/identity locks, then
     the ONE motion. Simpler/darker init backgrounds shimmer far less than busy ones (pick calm bg
     scenes at render time).
  2. **RIFE 24→60fps already halves temporal shimmer** (measured: raw 24fps clip bg-diff 1.73 → 4K
     60fps loop 1.14), and a **temporal-denoise FINISH kills the rest** — run it on the rendered clip
     (or the 4K loop) before compositing: `ffmpeg -i clip.mp4 -vf "hqdn3d=1.5:1.5:8:8" ...` (strong
     temporal 8:8, light spatial 1.5:1.5 → smooths frame-to-frame background boil, preserves subject
     sharpness + the subtle motion; measured 1.73→1.16, loop 1.14→1.02). No re-render, no ghosting on
     subtle motion. Cheap to re-mux: denoise the short 4K loop, then stream-loop `-c:v copy` to length.
- **Shimmer QC GATE (quantitative, run on every clip — the "qc for that" the user asked for):** sample
  ~16 frames, compute mean abs frame-to-frame diff over a BACKGROUND mask (exclude the central subject
  column ~30–80% width). **PASS if background-diff < ~1.2** on a 320×568 gray scale; above = SHIMMER,
  denoise (or re-render calmer bg). Script pattern in `D:\ai-music\tmp\shimmer_qc.py` (ffmpeg extract +
  PIL/numpy) — saved as `src/music_channel/shimmer_qc.py` (`.venv`). Catches boil a full-frame visual
  glance misses — add it to `animation-validator`.
- **Findings:** quant ≠ render speed at 720p (Q8 best, Q4 no faster); **TeaCache no-op at ≤20 steps**
  (skip it — tames motion ~30% when it does trigger); **seeds are a lottery** (sweep via `--count`);
  token order weighted (front-load); CFG 6 sweet spot (7–10 over-stills); FastWan distill < base.
