---
name: shorts-images-separate-from-cover
description: "Shorts and covers are separate image generations — Short images are made fresh (invent theme+scenarios), not reused from the cover pool; random but character-coherent"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: b0d3b848-297a-4815-b5e8-fc427716fce7
---

Shorts and covers happen in **different places** — the Short's hero image is **generated new**, not
picked from the cover pool. For a Short: invent a theme + scenarios and render fresh (vertical
1080×1920), the same way the cover pool is made.

The Short's theme **can match the cover's or not** — it should be **random but make sense for the
character** (Mira → cozy/dreamy/introspective; pick scenarios true to her personality + the genre).

**Why:** covers (1920×1080 landscape) and Shorts (1080×1920 vertical) are different deliverables in
different aspect ratios and crops; reusing a cover still for a Short forces a bad crop and makes every
Short look like the cover. Fresh scenarios keep the channel varied while staying on-character.

**How to apply:** don't reuse `cover/pool/` images for Shorts. At the Shorts stage, generate a new
vertical pool from a freshly-invented (character-coherent, randomized) theme/scenario, judge by the
rubric, animate the hero. Refines Component 2/4 of [[cover-idle-composite]]'s pipeline plan.
Cover pick for Mira vaporwave Vol 1 = `mira_crossed_7`. Related: [[compose-heroes-subtle-animatable]],
[[character-lora-pipeline]].
