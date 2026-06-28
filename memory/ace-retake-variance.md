---
name: ace-retake-variance
description: "retake_variance in GenerationParams regenerates a close structural variation of a keeper track (same blueprint, different sample) — the 'nudge this one' lever before full re-roll"
metadata: 
  node_type: memory
  type: project
  originSessionId: 696400c7-1f11-4dfa-b804-3fc7051a1db5
---

`GenerationParams.retake_variance` (float 0.0–1.0, added in ACE-Step v0.1.8, confirmed in our
`D:\ai-music\ACE-Step-1.5\acestep\inference.py`) lets you regenerate a close variation of a
specific track rather than fully re-rolling:

- **`retake_variance=0.0`** — re-runs with the same latent anchor (near-identical output)
- **`retake_variance=0.2–0.4`** — nudge zone: same structural blueprint, different sample detail
- **`retake_variance=1.0`** — full random (equivalent to a new seed)

Also set `retake_seed` to the original track's seed as the anchor point (the field takes an
`int` or a stringified int).

**When to use:** track is ~85% right but one section is slightly off or the vibe is close but
not quite there. Cheaper than a full re-roll and preserves what's working.

**Not yet a CLI flag on `ace15.py`.** Pass directly when calling `generate_one` for one-off
retakes, or wire `--retake-variance` / `--retake-seed` flags when needed.

**Why:** `retake_variance` > 0 seeds the initial latent with a blend of the reference audio
latent (anchor) and fresh noise at the specified ratio — so structure (arrangement, rhythm,
overall vibe) is preserved while micro-detail re-samples.

**How to apply:** after a batch run, if you have a keeper that's almost right, call `generate_one`
directly with the same profile/seed params + `retake_variance=0.3, retake_seed=<original_seed>`.
Generates in the same time as a normal render.

Related: [[ace-turbo-shift-dcw-clean]], [[music-quality-gate]].
