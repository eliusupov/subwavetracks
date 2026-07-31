# Image Selection Rubric ("the scale")

How a **Claude agent** (the in-session agent, a `fork`, or a future custom `image-judge` agent)
picks the cover/Short hero images from a rendered pool. **QWOPUS is NOT used** — a Claude agent
reads the PNGs directly and applies this rubric. Generic across girl + genre + theme; the
girl's `docs/characters/<name>.md` sheet and the chosen theme/scenario supply the specifics.

## Inputs
- A pool of ~30 renders across **3 scenarios** (~10 each), in `<session>/cover/pool/s1|s2|s3/`.
  Render at delivery size with `--hidiffusion` (see `docs/ENGINE_NOTES.md` → Delivery resolutions):
  **S1 cover = 1920×1080 landscape**, **S2/S3 Shorts = 1080×1920 vertical**.
- The girl's sheet (identity, personality, wardrobe, **flirtiness dial**).
- The genre + theme + the 3 scenario briefs (setting + wardrobe + mood).

## Procedure
1. **Read every image** in a scenario folder.
2. **Apply GATES** — any failure discards the image outright (don't score it):
   - **Identity**: unmistakably the girl per her sheet (hair, face, build, bust). A wrong/younger/
     off-model face fails. (Mira: black bob + bangs, green eyes, slim-soft, `medium+large` bust.)
   - **Technical**: no bad hands/limbs/anatomy, no melted/duplicated faces, in-frame (not cropped at
     the eyes), not blown-out / washed / high-key, no text/watermark/border artifacts. **Every visible
     hand: crop/zoom it and COUNT FINGERS explicitly (5 per hand, no fusion, no missing, no extra) —
     this is a hard gate, not a glance-and-move-on check.** A thumbnail-scale read misses fusion around
     a held prop (confirmed 2026-07-05: a record-shop pick passed at a glance but the hand gripping the
     vinyl record had fused/extra fingers on zoom). Any hand holding or touching an object gets a zoom
     crop before it's approved, every time. **If a mirror,
     window, glass, or any reflective surface is in frame, its reflection must match her ACTUAL pose**
     — diffusion models generate reflections independently of the subject, so a mirror showing a
     different pose/angle than her real body is a coherence fail, gate it out (missed 2026-07-02 on a
     Nadia ballet-studio pick: the mirror behind her showed an unrelated pose). Check every candidate
     with a reflective surface before scoring it, or avoid mirrors in the scenario entirely if it's not
     worth the QC overhead.
   - **Safe/usable**: nothing that breaks platform rules or the brand.
3. **SCORE the survivors** 0–10 on each axis, then combine with the weights:
   | Axis | Weight | What earns a high score |
   |------|--------|--------------------------|
   | **Theme + scenario fit** | ×3 | reads as the genre + this scenario (setting, palette, props, mood) |
   | **Personality / reads-as-her** | ×3 | her vibe, expression, wardrobe, body language per her sheet |
   | **Sexiness at her dial** | ×2 | effortless: silhouette + a little skin + her ONE flirty cue. Penalize BOTH overt/crude AND a plain/obscured/ugly face. Mira's dial = subtle (low–moderate). |
   | **Composition / hero-worthiness** | ×2 | strong framing + gaze; works as a cover AND a 9:16 Short hero; **animatable — subtle, uncluttered scene** (the hero gets Wan-animated; busy/bombastic/high-frequency backgrounds shimmer — penalize clutter, a wall of scanline CRTs, dense neon, cables; favor one focal prop + soft DoF background + prominent stable face). See `docs/ENGINE_NOTES.md` → Compose for animatability. |
   - `total = 3·theme + 3·personality + 2·sexy + 2·composition` (max 100).
4. **Pick the top-scoring survivor PER scenario → 3 heroes** (S1/S2/S3). If a scenario has zero
   survivors, flag it for a re-render rather than shipping a gated image.
5. **Cover = the strongest of the 3 heroes.** The other two still front their Shorts.

## Catchy-cover reference (the bar)
The shipped **Mira Vol 1 DnB cover** (`output/mira_vol1_dnb/cover/framed_cover.png`) is the bar for a
**catchy** cover hero. What makes it catch the eye — score the cover hero against THIS:
- **Confident, relaxed FULL/¾-body pose** (lounging, hand to face, inviting gaze + soft smile) — NOT
  a stiff cropped bust. The body language sells it.
- **Lean INTO sexy for the cover hero — but there is a YouTube-safe CEILING.** The cover is the
  front-door catch; a confident, skin-forward look is the draw (Vol 1 is cleavage-forward and ships).
  The girl's documented dial governs the **idle/Short clips**; the **cover** leans to her
  catchy/confident end. "Not sexy enough" = a miss. **BUT sexy must stay cozy/tasteful, not crude:**
  silhouette + a little skin + an inviting gaze — **NOT** exposed underwear/thong, bare buttocks, or
  a lingerie/lying-flat pinup. Cleavage-forward is fine; explicit is a different miss (platform-risky,
  off-brand). Cozy beats crude. Keep the lower body covered (sweater/shorts) and the pose confident +
  upright/lounging, not a flat horizontal pin-up.
- **Clean LOW-FREQUENCY background + ONE warm prop** (Vol 1 = sunset gradient + soft palm framing +
  a cocktail). This is what makes it both catchy AND animatable — eye goes to her, nothing shimmers.
- **Negative space on one side** so the subject sits off-center and the frame's tracklist panel reads
  clean. A bust that fills the frame has no breathing room.

**Anti-pattern A (the off-shoulder batch, 2026-06-28):** stiff cropped bust + busy bright background
(CRT boxes both edges, fairy-light strings, scattered high-luminance bokeh). Failed BOTH ways —
cluttered/un-animatable AND not catchy.

**Anti-pattern B (the lying-on-bed re-render, 2026-06-28):** the over-correction — clean dim
single-CRT backgrounds (good, animatable) but the poses went flat lingerie/underwear pin-up (exposed
thong/buttocks, near-falling-out cleavage) and 2 of 10 had deformed/oversized breasts (gate fail).
User: "amazing, but a little too much for a YouTube vaporwave cover — make something cozy, 80s, but
still sexy." **The catch is cozy-sexy, not explicit.** Fix = Vol-1 model: confident relaxed
sitting/lounging pose, off-shoulder sweater (sexy but covered), single dim glowing prop, clean dark
backdrop, negative space. (Mira-vaporwave winning recipe: **retro over-ear headphones + oversized
sweater + cozy 80s CRT bedroom**.)

## Scenario + theme (keep it simple)
- **A scenario must LEAD TO the character** — the scene exists to present her; she is the focus, the
  setting is supporting context, never clutter that competes with her.
- **A theme can be as simple as "going to the beach", "sitting at home", "chilling".** Don't
  over-think it; a plain everyday situation IS a theme. It just has to read clearly and fit the genre
  + her personality.
- **Render at delivery 1080** (cover 1920×1080, Shorts 1080×1920); the **video downscales to 720** —
  so the still must read at 1080 and animate cleanly once downscaled. Cluttered → bad animation.

## Hard rules
- **Never overlay anything on the girl** — she is the brand; eye-catch comes from the frame/glow.
- **Seedless** pool (fully random); judge on what rendered, never re-pin a seed.
- Record the verdict: per scenario, list the chosen file + its score + a one-line why, and note the
  runners-up. So a re-judge is reproducible and a human can override.

## Notes for automation (later)
- Same rubric becomes a custom `image-judge` agent's system prompt (like the `auto-master` agent).
- A `fork` sub-agent can run it per scenario in parallel to keep the cover-pick off the main thread.
