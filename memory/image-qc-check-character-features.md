---
name: image-qc-check-character-features
description: "When judging/QC-ing any generated character still (cover or Short hero), ALWAYS verify it matches the girl's documented features from her sheet — a hard identity GATE, not a tie-breaker. Use whenever scoring a candidate image."
metadata: 
  node_type: memory
  type: feedback
  originSessionId: b0d3b848-297a-4815-b5e8-fc427716fce7
---

**Image QC must ALWAYS check that the render fits the character's documented features**
(user, 2026-06-29). Before scoring a candidate on scene/theme/SFW, run an explicit
**per-feature pass/fail against `characters/<name>.md`** — and treat any miss as a hard
GATE failure, equal weight to the green-leak / SFW gates, no matter how good the scene is.

**Why:** the LoRA + prompt drift off-model (recolored top/eyes, wrong hair, too-young face,
body off) and a pretty-but-off-model image still isn't *her* — the girl IS the brand, so
identity is non-negotiable. This is what catches green-nail / green-top / off-bust fails.

**How to apply (Mira example — read HER sheet each time):** short black bob + blunt bangs ·
green eyes · fair skin · slim soft-athletic build (no hard abs/muscle) · medium-large bust
(her locked `medium breasts, large breasts` blend) · mid-20s face read · nails ONE solid color
(no multicolor/green) **and a tone that fits/complements the outfit** (not clashing) · wardrobe
colors as named (not greened) · reads calm/warm = her. Call
out each feature's pass/fail in the written judgment, then proceed to scene scoring only if
identity passes. Related: [[cover-image-selection-loop]], [[character-lora-pipeline]],
[[dont-cover-the-cover-girl]].
