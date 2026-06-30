---
name: wai-sfw-negative
description: "WAI is NSFW-trained and renders explicit/topless from tame prompts unless 'nsfw' + nudity terms are in the negative — art.py now force-applies a SFW block on every wai render; brand stills must be YouTube-safe"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: b0d3b848-297a-4815-b5e8-fc427716fce7
---

**Every brand/character still must be YouTube-safe — WAI (`wai-nsfw-illustrious-sdxl`) is an
NSFW-trained checkpoint and will render explicit/topless/open-shirt even from a TAME prompt** unless
the negative kills it (user, 2026-06-29: "WAY too sexy for youtube, did you add nsfw to the negative?
we have to do that"). The Shorts coffee-morning pool came back near-topless because the wai negative
had **no `nsfw` term**.

**Fixed in code (not just the prompt):** `art.py` now defines `NEGATIVE_SFW` (`nsfw, nude, nudity,
naked, topless, exposed breasts, nipples, areola, open shirt, unbuttoned shirt, no bra, underwear,
lingerie, bra, panties, see-through, sheer, wet clothes, explicit, suggestive`) and **front-loads it
into the wai negative on EVERY wai render** (`_run_anime` + `_run_anime_hires`). It keeps her
effortless dial (bare midriff / shoulders / a fitted tank are fine) while killing nudity / open-shirt /
exposed chest. So `gen_image.py --engine wai` is YouTube-safe by default now — no per-prompt nsfw tag
needed. NB: the per-character negative scaffold written in `characters/<name>.md` is **documentation
only — code does NOT read it**; the real wai negative is `NEGATIVE_SFW + NEGATIVE_SDXL` (+ any
`--negative`). Wardrobe still matters: "open button-down / off-shoulder shirt" reads as undress on
this model even with the SFW negative — prefer a closed cozy layer (knit sweater / cropped tee, color
named). Related: [[character-lora-pipeline]], [[compose-heroes-subtle-animatable]], [[cover-image-selection-loop]].
