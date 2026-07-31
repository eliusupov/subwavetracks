# Animated Covers — Findings & Approach (investigation 2026-06-21)

**Goal:** animate the cover girl into a **fluid, continuous 10/15/30s** clip to use as the
YouTube video-cover background. An animated cover is the intended *edge* over static covers.
Engine = Wan 2.2 TI2V-5B via `animate_cover.py` (see root `CLAUDE.md` + `docs/ANIMATION.md`).

**Status:** investigation complete; the experimental code (a chained-handoff QC gate in
`animate_cover.py` + a `loop_assemble.py` stitcher) was **reverted, not committed** — this doc is
the durable record so it can be rebuilt cleanly. Nothing here is wired into the live pipeline yet.

> ⚠️ **HISTORICAL — two of its recommendations are SUPERSEDED; do not follow them:**
> - **"QC-reroll until pristine"** → **no re-rolls after the initial render batch** (user policy
>   2026-07-02). A FAIL with no salvage/repurpose path is dropped and reported
>   (`.claude/agents/animation-fixer.md`, `docs/ANIMATION.md`).
> - **8-step renders / "step count is not the reliability lever"** → the production bar is
>   **50 steps** (`animate_cover.STEPS`, `docs/ANIMATION.md`).
> Everything else (seed lottery, loop mechanics, ping-pong seam) still reads true.

---

## The core problem (proven, not theoretical)

Wan I2V **chaining** — where each segment continues from the *previous segment's last frame* to
exceed the ~3–5s single-gen ceiling — **compounds drift and deforms** (melted face/hands) within
2–3 segments. Measured on a chain-4 clip (tile-sharpness-vs-cover, see metric #1 below):

| segment | starts from | sharpness ratio | verdict |
|---|---|---|---|
| seg 1 | the cover | **0.82** | clean |
| seg 2 | seg1 last frame | 0.49–0.65 | degrading |
| seg 3 | seg2 last frame | **0.09** | melted |
| seg 4 | seg3 last frame | **0.03** | destroyed |

Only the segment that starts **from the cover** stays clean. This is fundamental to I2V (errors
accumulate), **not** a tuning problem.

## What does NOT work (and why)

1. **Re-rolling a deformed seam.** A QC gate that detects a bad handoff and re-renders it with a
   fresh seed **cannot recover**: no seed produces a clean frame from an already-drifted init.
   Confirmed — every re-roll of seg2/seg3/seg4 also failed; "keep-best" just ships the least-bad
   garbage.
2. **Whole-image CLIP similarity as a deformity detector.** Deformation is *local* (a melted face)
   while the frame stays *globally* similar to the cover, so a global CLIP cosine barely moves — a
   deformed frame even scored **higher** (0.965) than a clean-but-moved one (0.932). Global
   embeddings are blind to local melt. (We installed CLIP, proved this, then removed it — don't
   re-add it for this.)
3. **`--chain-first`** (re-condition every segment on the cover so drift can't compound). It *is*
   clean, but the motion **resets to the cover each segment** → not fluid/continuous. **User
   rejected it.**
4. **Agent vision** (`Read` the frame, the strong deformity detector). Unlike a local vision LLM this
   doesn't load onto the 16 GB 4080, so it doesn't compete with Wan for VRAM — viable per-seam.
5. **turbo / fastwan distills** — **trash quality** per user. Use **base**.
6. **Step count is not the reliability lever.** base @ 25 steps was no visibly cleaner than @ 8
   steps and ~3× slower; bad takes are a **seed lottery**, not a step-count problem.

## What DOES work — the loop approach

A single segment rendered **from the cover** is reliably clean. So:

1. **Generate ONE clean short loop** (`--chain 1`, `loop=True` so first frame == last via
   `last_image=cover`), **base** model, **8 steps**, `guidance 0`, `--8bit`, ~81 frames (~3.4s).
2. **QC-reroll that single clip until pristine** (the re-roll is the reliability mechanism — it
   rejects the seed-lottery bad takes; ~2–4 attempts to land a clean one).
3. **Make the loop seamless.** `last_image=cover` pins *pose/composition* but NOT the exact
   expression (eyes), so a naive wrap has a small "eyes snap" jump. Fix with **ping-pong**
   (forward+reverse → returns to frame 0 exactly, guaranteed seamless) or a short **crossfade**.
4. **Variety + length for free:** generate several *different* clean loops (different seeds) and
   **crossfade-stitch** them in a cycle `[A,B,C,A,B,C,…]` to any duration. Each clip is an
   independent clean from-cover render → **never deforms**; crossfades make it continuous; rotating
   distinct loops avoids obvious repetition. This is the deliverable: a fluid, non-repeating,
   seam-free animated cover of any length.

> Tradeoff to be honest about: this gives *continuous fluid* motion, but not 30s of strictly
> *unique, ever-evolving* motion (that requires chaining, which deforms). For an ambient cover
> background that plays under music, looped/cycled clean motion is the right call and reads as
> continuous.

## The two CPU deformity metrics (calibrated, rebuildable)

Both run on the **CPU** (numpy/scipy + PIL), so they coexist with the GPU-resident Wan — no
eviction. Calibrated against a real good→melted clip; thresholds are **cover-dependent**, tune per
cover.

- **#1 Tile sharpness-loss vs cover** — grid the frame `GRID×GRID` (4×4), per-tile Laplacian
  variance (`scipy.ndimage.laplace(tile).var()`), score = **min over tiles** of
  `tile_sharpness / cover_tile_sharpness`. A local melt = detail collapse → that tile craters.
  Pose-robust (a moved-but-crisp face keeps edge energy). **Clean ≥ 0.65, melted ≤ 0.56 →
  floor `QC_SHARP_MIN = 0.60`.** Work at a fixed downscale width (512) so thresholds stay comparable.
- **#3 Temporal "boiling"** — `p90` of mean `|frame − prev_frame|` across the segment's frames.
  The prompt is "barely moves," so a morphing/boiling segment spikes. Reference-free (no cover →
  no fixed-grid-vs-moving-subject confound, so it's orthogonal to #1). **Clean ≤ 0.73, melted
  ≥ 1.14 (worse 3.0+) → ceiling `QC_BOIL_MAX = 1.0`.**
- Gate = **fail if `min_sharp_ratio < QC_SHARP_MIN` OR `boil_p90 > QC_BOIL_MAX`**, re-roll fresh
  seeds up to N attempts, keep-best on exhaustion. (NB: CLIP global similarity does NOT work — see
  above. These two replaced it.)

## Operational gotchas

- **`--count` batch clips vanished** — in one 3-clip `--count` run only the *last* file survived;
  the earlier two were written then disappeared (cause unconfirmed; an earlier `--count 5` run had
  persisted fine). **Use `--count 1` + unique output names + verify-after** until understood.
- Run Wan **in-session background** (GPU is free when no LM model is loaded — `lms ps`); to free the
  GPU, kill the largest `python.exe` (the multi-GB working-set process). Don't `--save-frames`
  (fills disk). Keep `D:` clean between runs (the abandoned CLIP cache was ~1.6 GB).
- The reference cover used in tests (`output/covers/wai_test/29_12.png`) is explicit anime — that's
  the channel's established cover style, not a content issue.

## Next steps when resumed

1. Re-implement on **base + QC-reroll single-loop** (metrics #1+#3 above), `--count 1`.
2. Build the **crossfade cycle assembler** (`[A,B,C,…]` → target length; every join an xfade).
3. Decide ping-pong vs crossfade for the per-clip loop seam.
4. Wire the chosen clean-loop + assembler into the cover/video flow (`cover_art.py` / compose-video)
   so a video can use the animated cover as its background.
