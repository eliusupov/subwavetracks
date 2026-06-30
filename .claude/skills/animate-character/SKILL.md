---
name: animate-character
description: Animate a still of a character girl (e.g. Mira) into a short in-character anime clip (animate_cover.py, Wan 2.2 TI2V-5B). Use to animate a character photo/selfie/pose into a Short/loop. NOT the cover-frame "alive cover" (create-cover-animation); NOT just the prompt text (craft-motion-prompt).
---

# Animate a character from a still image

Goal: take **one still image of a character girl** + **her personality** and produce a short
(~2–3 s) **anime** clip where she comes alive *as herself*, with motion that fits who she is —
clean, undistorted, the right amount of movement, ready to become a Short. This skill is the
end-to-end method (inputs → prompt → settings → render → review). For just the prompt *text*,
see `craft-motion-prompt`; for the retro cover-frame "alive cover", see `create-cover-animation`. For
the *motion craft itself* (easing, weight, follow-through, moving holds, gravity — and how to humanize a
rendered clip by retiming it), see **`docs/ANIMATION_PRINCIPLES.md`**.

Tool: `src/music_channel/animate_cover.py` (Wan 2.2 **TI2V-5B**, image-to-video). The `--image`
locks identity/outfit/scene via the VAE latent; the **prompt steers motion**.

---

## The two required inputs

1. **An image** — a character still (selfie, pose, beach shot…). Its content (who, outfit, scene)
   is already locked by the model; you do **not** re-describe it in the prompt.
2. **A personality** — **READ `characters/<name>.md` FIRST** (project rule). The motion, demeanor,
   and expression you write MUST match her character. This is the single biggest quality lever and
   the thing people get wrong. Example — **Mira** is *calm, warm, grounded, soft-spoken, quietly
   confident, "effortlessly sexy, never trying."* So her motion = **gentle, unhurried, soft,
   genuine** — NOT playful peace-signs, NOT performative "look-at-me" bounces. A character's sexy
   must be *her* kind of sexy (for Mira: effortless and understated, the allure is in the silhouette
   and the natural movement, never flashy).

> If there's no character sheet, ask for the personality before writing the prompt. A
> personality-blind prompt produces generic, off-character motion.

---

## Building the prompt (in this order)

> **Default scope of motion: ONLY what the user asked for moves — everything else is locked.**
> Don't add unrequested ambient motion. No breathing, hair/clothing sway, weight shifts, blinks, or
> breast jiggle unless the user asks for it (e.g. "make her alive", "add some life", "let her move
> more", or a motion that *physically* drives it). One requested action; everything else explicitly
> held still. Ambient life is **opt-in, not a default garnish** — when in doubt, lock it.

1. **Anime-lock prefix** (keeps it 2D, kills realism bleed):
   `Anime style, 2D cel-shaded anime illustration, clean anime lineart.`
2. **Subject + demeanor + identity features, in-character.** One short clause anchoring her vibe
   AND her core identity features — e.g. for Mira: "…a calm, quietly confident anime girl with
   **black hair and green eyes**, a soft inviting expression." **Always tag her hair + eye color**
   (from her sheet) even though the init image carries them — it reinforces identity and stops
   hair/eye-color **drift during motion** (eyes especially, the #1 identity-breaker). Pull demeanor +
   features from her sheet (Mira → `black hair, green eyes`).
3. **The motion — ONE clear action, concrete, with body mechanics + speed words.** Name *what
   moves* and *how* ("her left knee rolls open and her foot slides down across the sand"; "she
   slowly lowers her raised hand with a soft sensual sway"). Always include speed/smoothness words:
   **slowly, smoothly, gently, gradually, continuous from the first frame to the last.** One action
   per clip — Wan averages multi-beat sequences into mush.
4. **Locks — say explicitly what must NOT move, and front-load them.** "Her head, face and upper
   body stay still and upright; her hips stay planted." Token order matters: **locks placed late
   get under-weighted** (we watched the mouth open when the lock was at the end). Put the critical
   locks early.
   - **EYES MUST STAY PERFECT — this is non-negotiable.** Eyes are the #1 uncanny/identity-breaking
     zone in I2V (drift, cross, melt, change color/shape, or go lazy in a single frame and the whole
     clip is ruined). Always lock them explicitly and early: **"her eyes stay perfect, fixed and
     unchanged — they do not move, shift, cross, or distort; her gaze holds steady; perfectly drawn
     consistent eyes the entire clip."** Eyes are also why head movement is dangerous — the more the
     head turns, the more the eyes warp, so keep the head still (another reason to lock it).
5. **The body life — breast jiggle PHYSICS (whenever the requested motion would logically move the
   chest).** This is **not** unrequested ambient motion — it's the physically-correct *consequence*
   of the move the user asked for. So **always include it** when the requested motion is one where
   the breasts would naturally move: any motion of the torso / upper body / whole body — lean, sway,
   turn, sit, stand, walk, bounce, a deep breath. Leaving it out of such a motion looks rigid and
   fake. **Omit it only** when the requested motion physically can't move the chest (eyes/gaze only,
   a small hand gesture far from the body, legs alone with the torso fully locked) and no "alive"
   life was asked for. When it's in scope: her chest moves with believable soft-body physics, not a
   rigid attachment. Prompt it with **weight + momentum + follow-through + settle**, e.g.:
   `her soft full breasts bounce and jiggle with natural weight and momentum, the soft tissue
   swaying and following through with each movement and breath, a gentle secondary motion that lags
   slightly behind her body and settles under gravity`.
   Useful physics cues: **weight, momentum, follow-through, secondary motion, lag/delay behind the
   body, bounce, sway, settle, soft jiggle, under gravity, natural softness.** Scale the amplitude
   to (a) her vibe and (b) the motion's energy — Mira = soft and understated; a bigger body move
   (lean, sway, sit-down) drives more visible jiggle than quiet breathing. Keep it **natural, not
   rigid and not cartoonishly exaggerated** (over-the-top reads fake and triggers distortion — that's
   why `exaggerated` stays in the negative; the goal is *realistic* soft-tissue motion).
6. **Quality tail.** `undistorted face, clean correct anatomy, sharp and stable. Static shot, fixed
   locked-off camera, background still.`

### Negative prompt (always)
Anti-realism + anti-distortion + anti-freeze, e.g.:
`realistic, photorealistic, 3d render, photograph, real person, realistic skin, distorted anatomy,
bad anatomy, deformed feet, fused legs, extra limbs, head turning, leaning forward, exaggerated,
flashy, static, no motion, frozen, blurry, low quality, flickering, jitter, fast motion, camera
shake, zoom` (+ scene-specific blocks like `water on legs, cropped feet`).
**Always include eye blocks:** `deformed eyes, distorted eyes, shifting eyes, crossed eyes, lazy
eye, asymmetric eyes, wandering gaze, melting eyes, extra pupils, changing eye color, googly eyes`.

---

## How I2V models actually read a prompt (the principles behind the method)

These are general image-to-video prompting truths (researched + confirmed on Wan 2.2) — they're
*why* the method above is shaped the way it is. They apply to any I2V model, not just our girls.

- **Token order is load-bearing.** I2V models are trained on captions that go
  **subject → motion → camera → scene**, and they weight the **front of the prompt most**. Lead
  with the subject + the motion (and the critical locks); trailing words get partially ignored.
  We *watched* this: a lock placed at the end of the prompt failed (the mouth opened) and worked
  once moved to the front.
- **Describe motion as body mechanics, not adjectives.** "her left foot slides and drags across
  the sand, the knee rolling open" beats "she opens her legs." Give the model a concrete verb +
  direction + what physically moves — that's what it can execute. Vague adjectives ("sexy",
  "graceful") don't drive motion.
- **The input image already carries the scene** — re-describing it (outfit, background, lighting)
  **wastes prompt budget and fights the image**. The prompt's real job is **motion + locks**. (We
  proved this: a bare "she opens her legs" with no scenery still produced the full beach scene from
  the image.) Exception: if the motion reveals something unseen (a turn showing her back), you
  *do* describe the unseen part.
- **Sweet spot ≈ 25–80 words.** Under ~25 = too little direction; over ~80–100 = the tail gets
  ignored. Be dense and specific, not long.
- **"Lock some, animate others" is the core control technique.** Explicitly freeze the parts that
  must hold ("head and shoulders stay still") and explicitly drive the one part that moves. This
  is how you get "only her legs move" instead of the whole body drifting.
- **State the camera** ("static, fixed locked-off camera") or the model invents drift/zoom/shake.
- **Negative prompts materially reduce** morphing, warping, face/limb deformation, and flicker —
  this is the single biggest under-used lever. Always include one; weight it toward the failure
  modes of *your* motion (legs/feet for a leg move, hands for a hand gesture).
- **Keep clips ≤ 5 s** (≤ ~120 frames) — quality degrades on longer single generations; chain
  segments for longer.
- **Pacing words tune the motion** ("slowly, steadily, continuous from first to last frame" =
  even/linear; "only in the final moment" = end-loaded). But beware: stacking *stop/settle/small*
  language onto a locked subject collapses it to static — pace it without freezing it.

Sources (Wan/I2V prompting): wan27.org Wan 2.2 prompt guide; VEED Wan 2.2 prompting guide; ViewComfy
Wan 2.2 guide; MimicPC Wan2.2 examples; Stable-Diffusion-Art / SECourses TeaCache notes.

---

## How much movement (the calibration)

> **HARD CEILING (verified 2026-06-27): AGGRESSIVE motion does NOT work — it's our limit.** We A/B'd
> a gentle `_feat` set (small glance, soft skirt-swish, easy weight-shift) against an `_agg` set
> (fuller head turn, bold skirt lift, bigger hip sway). The aggressive ones **distort at the motion
> peak**: the dress melts, hands/fingers degrade, and the face drifts off-model. The gentle `_feat`
> ones stayed clean. **Only render `_feat`-level (subtle-to-moderate) motion.** Don't write "bold,
> lively, clearly lifts higher, swishes boldly" — that IS the aggressive band and it breaks. This is
> a model ceiling (Wan TI2V-5B), not a prompt-tuning gap; pushing harder just distorts.

The hard part is **amount**. There's a real tension:
- **Too much motion language / big gestures →** drift, the subject leaves frame, hands/legs distort,
  the dress melts, the face drifts (the aggressive band above — **out of bounds**).
- **Too much locking ("stay still", "small", "moderate", "comes to rest") →** the WHOLE clip
  freezes (near-static). "Moderate" in particular reads to the model as "barely move."

**Sweet spot = subtle-to-moderate (`_feat` level), definite motion + targeted locks.** Use **strong, *definite*
motion verbs** ("clearly and visibly slides the whole time") on the ONE thing that should move, and
**lock everything else**. To commit an end pose without freezing, name the **destination inside the
frame** ("…to the lower-center of the frame, staying well inside frame"), not a "stop/rest" verb.

**Verify objectively, don't trust still frames** (motion is temporal — eyeballing strips misled us
repeatedly). Use the frame-difference motion score (`output/mira_shorts_pool/cache_test/verify_clip.py`):
- **overall motion** should be clearly > ~1.0 (≈0.2–0.6 = basically frozen).
- **head region** should be LOW and **legs/body region** HIGH — proves "she moves, her head stays"
  (a head:body ratio < ~0.35 is good).
- For a one-way reveal, check the END frame: the moving part landed **in-frame**, not drifted off.

---

## Chaining clips to complete a motion that won't render in one pass

> **Use only when render-time budget remains** ([[render-time-budget]]) — chaining costs an extra
> render per stage. It's the recovery move for a **problematic motion that won't complete in a single
> clip** (the model averages a multi-beat sequence into mush, or a big move distorts at its peak), and
> an alternative to dropping a doomed beat.

**Split the motion into single-beat stages and chain them, each new clip starting from the previous
clip's LAST FRAME.** Wan can only do one clean beat per clip — so render the beats separately and hand
the end of one to the start of the next, so the action continues seamlessly across clips. Example:
**raise a leg** (clip 1, init = the still) → **lower the leg** (clip 2, init = clip 1's last frame).
The full raise-and-lower reads as one continuous motion that no single clip could hold.

1. Render stage 1 normally (`--no-loop`, it ends in the new pose).
2. **Extract its last frame** as the next init image:
   `ffmpeg -y -sseof -0.05 -i stage1.mp4 -frames:v 1 stage1_end.png` (or `select='eq(n\,<last>)'`).
3. Render stage 2 with `--image stage1_end.png` and the *next* beat's prompt (the return/continuation).
4. Repeat for more stages; **concat** the stages (`-c copy` if same codec, else a short crossfade at
   each seam). QC the whole chain — identity must hold across the handoff (each stage re-locks her
   hair/eye color in the prompt; a drift compounds down the chain).

This is the same principle as "**keep clips ≤ 5 s — chain segments for longer**" (gotchas), applied to
*completing a single hard motion* rather than just extending duration. Each stage is still subtle-level
(the hard ceiling still holds per stage); chaining buys a longer *arc*, not bigger per-clip motion.

## Proven render settings (the recipe)

```bash
PY=D:/ai-music/.venv/Scripts/python.exe
$PY src/music_channel/animate_cover.py \
  --image "<still>.png" --out "<name>.mp4" \
  --prompt "<built above>" --negative "<built above>" \
  --gguf --max-side 1280 --frames 65 --steps 30 --cfg 6 --count 5
```

| Flag | Value | Why |
|------|-------|-----|
| `--gguf` | Q8_0 GGUF base 5B | lean (~5.4 GB), near-lossless; the standard base |
| `--max-side` | **1280** | render at **720p vertical = 720×1280 (9:16), the YouTube Shorts spec.** Wan rounds to the /32 grid so the true render is **704×1280** — the 5B's *native portrait bucket*. **Feed a 9:16 image** (or crop to 9:16) so `--max-side 1280` yields 704×1280; a wider crop (e.g. 832×1216) gives 864×1280 — fine to render but **scale/crop the output to 720×1280 for the actual Short**. Never go below 720p (see gotchas). |
| `--frames` | **65** — the STANDARD for ALL video animations (idle/cover AND Shorts; user 2026-06-29) and now the **code default**, so you can omit `--frames` | VRAM-safe; **73+ spills to system RAM and thrashes** (one 73f took 36 min). 49 also fine for a shorter loop |
| `--steps` | **30** | base wants ~30–50; 20 also works. Steps are *not* the reliability lever |
| `--cfg` | **6** | sweet spot for base. 7–10 = tighter adherence but can over-cook/over-still; FastWan distill = cfg 1 |
| `--count N` | 5–12 | **render N seeds in ONE model load** — the real speed win (amortizes the ~50 s load) |
| `--interpolate` | **omit (off)** | render RAW at 24 fps; **RIFE in POST after picking keepers** (don't burn it on rejects) |
| loop | default = seamless loop; `--no-loop` | use `--no-loop` for one-way reveals that end in a new pose; default loop for motion that returns |

Output of a `--count N` run is `<name>_0.mp4 … <name>_(N-1).mp4`, fresh random seed each.

---

## The result we're looking for

A clip is a **keeper** when ALL of these hold:
- **Anime style** — clean 2D/cel-shaded, no realism bleed.
- **Identity = her** — the character renders as *herself* (the input image carries this; verify it
  didn't drift).
- **In-character motion** — the movement and expression fit her personality (Mira: gentle,
  effortless, soft genuine smile — not performative).
- **Right amount of movement** — clearly alive, not frozen; not so much it distorts or drifts.
- **Locks held** — head/upper-body (and any anchored limb) stay put while the intended part moves.
- **No distortion** — clean hands/feet/legs/face, no melting, no extra limbs.
- **Subtle natural breast jiggle** consistent with the motion.

---

## Workflow

> **Render-time budget (autonomous runs):** the whole idle/cover video animation = **1h total**
> across ALL renders incl. QC fails; **3 Shorts = 2h**. At ~9–10 min per 720p/81f/50-step clip that's
> only **~6 idle renders** total — so compute `budget ÷ per-clip-time` FIRST and size the motion count
> × takes × steps to fit (fewer motions, or fewer steps/frames, or draft cheap on FastWan distill and
> finalize only the keeper at full steps). Quant is NOT a speed lever; steps/frames are. See the
> `render-time-budget` memory.

1. **Read** `characters/<name>.md` for personality.
2. **Look at the image** — note pose and what can plausibly move; pick ONE motion.
3. **Build** the prompt + negative (sections above), personality-aligned.
4. **Render a seed sweep**: `--count 3` minimum per motion (one load) at the recipe settings,
   **no RIFE** — within the render-time budget above (cut takes/steps or draft on distill to fit).
   (Seeds are a lottery — a single take often draws a dud.)
5. **QC + pick the best ONE** per motion: objective motion score + **playback** (motion is temporal —
   the score/strips only catch frozen/broken ones; you/the user judge the feel). **Score the NAMED
   region** — for a blink, crop the face/eye area and look for a transient diff spike; for a foot/toe
   beat, crop the foot area — a global mean diff can't tell a blink from generic breathing (the three
   subtle Mira idles all measured ~identical until region-scored). **If none of the 3 pass, render
   another `--count 3` and repeat until a keeper exists** — never ship a single failing take.
   **DEFAULT to re-rendering autonomously on a fail** (the pipeline runs overnight unattended); only
   pause for a human if the user is present or attempts are exhausted ([[autonomous-rerender-on-qc-fail]]).
   If the failure is a **framing limit** (a beat too small/distant to read at the shot scale, e.g. toes
   in a wide reclining shot), **change the motion to one that reads** (toe-wiggle → foot/ankle sway),
   don't re-roll a doomed prompt. (Standing rule, user 2026-06-29; QC lives here, no standalone qc skill.)
5b. **SALVAGE before re-rolling.** Inspect every clip frame-by-frame (a warp/wiggle is a few frames a
   glance misses). A near-miss is often rescuable without a GPU pass: **trim** the bad span (re-cut from
   the original take, not a prior cut), or **stitch + recut across takes** (clean settle from one + the
   blink from another + clean tail from a third). See [[autonomous-rerender-on-qc-fail]].
6. **Interpolate the keeper in post** (`--interpolate 2` → 48 fps, or RIFE-v4.6 to 60 fps; YouTube
   caps at 60). Then it's Short-ready.

---

## Hard-won technical gotchas (do not relearn these)

- **720p ONLY, and 720p vertical = 720×1280 (9:16) for Shorts.** TI2V-5B is trained at
  704×1280 / 1280×704; the on-/32-grid render for a 9:16 image is **704×1280** (≈720×1280). That's
  both the Shorts spec AND the model's native bucket — use a 9:16 input. Rendering **below ~720p
  makes motion chaotic** (the head churns; head-region motion blows up). For a 480p *file*, render
  720p and **downscale the output** — never generate at 480p.
- **Frame ceiling 65** (49 fine). 73+ spills to system RAM → severe thrash. Use 4n+1 counts.
- **Quant ≠ speed.** At 720p the step time is attention-bound, so int8/nf4/Q8/Q4 all render at ~the
  same s/it — quant only changes VRAM/fidelity. So **iterate on Q8, not Q4** (no speed gain from Q4).
- **TeaCache (`--teacache`) is a no-op at ≤20 steps** and at strict thresholds; it only triggers
  around threshold ~0.2 + 30+ steps, and *then it tames motion ~30%*. Since motion is the goal,
  leave it OFF. The real speed lever is **`--count`** (amortize the model load) and fewer steps.
- **Seeds are a lottery.** Same prompt + different seeds → very different motion/quality. Always
  sweep seeds (`--count`); a bad take is usually the seed, not the prompt.
- **Token order matters** — front-load the subject + the critical locks.
- **Don't trust still-frame QC for motion.** Use playback + the objective motion score
  (`cache_test/verify_clip.py`: overall / head-region / body-region / end-stillness).
- **FastWan distill** (`D:\ai-music\fastwan`, run via `output/mira_shorts_pool/cache_test/fastwan_gen.py`
  `--model fastwan`) renders in 4–6 steps @ cfg 1 (UniPC, flow_shift 5) — fast, but the project's
  earlier verdict was distill quality < base; use base (`--gguf`) for final quality.
- **Background shimmer / "boil" (verified fix, 2026-06-27).** During motion, a detailed static
  background can crawl/shimmer/flicker — Wan resynthesizes every pixel each frame and can't hold
  fine texture perfectly still; **worse the busier the background** (cobblestones, market shelves,
  foliage). Two causes, stack the fixes:
  1. **Downscale aliasing — pre-resize the init to EXACTLY the render size (704×1280) with Lanczos
     before feeding `--image`.** Feeding a big image (e.g. 1080×1920) lets the pipeline downscale it
     internally with a basic filter, which aliases fine detail → that aliasing flickers frame-to-frame.
     A clean pre-resize removed a big chunk of the shimmer. (`Image.open(p).convert("RGB").resize(
     (704,1280), Image.LANCZOS)`.)
  2. **I2V temporal boil — raise steps to 50** (from 30; less per-frame noise) **+ hard environment
     lock in the prompt** ("the street/buildings/ground behind her stay completely still and frozen,
     perfectly sharp and stable, no warping/rippling/shimmering/flickering") **+ anti-background-motion
     negatives** (`background moving, background warping, morphing background, wobbling background,
     rippling, boiling, shimmer, shimmering, flickering background, crawling textures`).
  This combo was confirmed "way better" by the user.

---

## Example (Mira, sitting → slow leg-open, this session's recipe)

Prompt (anime-locked, Mira-aligned, effortless-sexy, definite motion + locks + jiggle):
> Anime style, 2D cel-shaded anime illustration, clean anime lineart. An anime girl sits upright on
> dry beach sand, knees raised and drawn together, calm and quietly confident with a soft inviting
> expression. Slowly and sensually she lets her knees relax and part open into a comfortable spread,
> an unhurried alluring continuous movement from the first frame to the last, her bare feet sliding a
> short way apart and settling flat. Effortlessly sexy without trying. Her head, face and upper body
> stay calm and still, her hips planted; her eyes stay perfect, fixed and unchanged — they do not
> move, shift, cross or distort, her gaze holds steady. Only her legs move, slow and graceful. Her
> soft full breasts bounce and jiggle with natural weight and momentum, the soft tissue swaying and
> following through with each movement and breath and settling under gravity. Warm
> grounded sensual mood, undistorted face, clean correct anatomy, sharp and stable. Static shot,
> fixed locked-off camera, background still.

Settings: `--gguf --max-side 1280 --frames 65 --steps 30 --cfg 6 --count 5` (no `--interpolate`).
