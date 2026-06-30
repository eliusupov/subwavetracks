---
name: cover-image-selection-loop
description: "The hand-by-hand cover-still flow — render seedless batch on her recipe, agent reads the PNGs and judges vs the rubric, steer + re-render to a new filename until it fits"
metadata: 
  node_type: memory
  type: project
  originSessionId: b0d3b848-297a-4815-b5e8-fc427716fce7
---

How the cover *still* gets picked (prototypes Component 2 of the overnight pipeline; run by hand now).
Full doc = `cover/docs/COVER_STILL_FLOW.md`; scoring guide = `cover/IMAGE_SELECTION_RUBRIC.md`.

**The loop:** invent a simple character-true theme/scenario → render a seedless batch on her locked
recipe (`art.py --engine wai --character <name> --render-res <WxH> --hidiffusion --steps 50 --no-upscale
--count 4`) → the **in-session Claude agent Reads the PNGs** and scores vs the rubric (NOT QWOPUS) →
steer + re-render to a **NEW `--out` filename** (never overwrite earlier keepers) → log the trail in
`<pool>/VERDICT.md`. Repeat until a batch fits.

**Pool size = 4 candidates per scenario** (user, 2026-06-29 — reduced from ~10). Render `--count 4`
per scenario, pick the best of the 4; re-roll a fresh 4 only if none fit. Cheaper/faster than a big
pool; applies to BOTH cover-hero scenarios and Shorts-hero scenarios.

**Render res = 1080 vertical + `--hidiffusion`, NO low-res drafts** ([[image-gen-1080-hidiffusion]],
user 2026-06-29) — `gen_image.py --engine wai --character <name> --render-res 1080x1920 --hidiffusion
--count 4` (cover = `1920x1080`); downscale the pick to **720×1280** for Wan. **ALWAYS name every
clothing color** (LoRA greens unnamed/weakly-named clothes). Keep it YouTube-safe — wai now
force-applies a SFW negative ([[wai-sfw-negative]]) — and match the current season ([[seasonal-alignment]]).

**Operational:** one GPU → queue batches **sequentially** (renders run detached/background, can't
co-reside with the Claude model in 16 GB); distinct basenames per batch (`mira_*`, `mira_crossed_*`);
show prompt + flags + get go-ahead before launching; delete cancelled/partial PNGs.

**Validated prompt levers (Mira × vaporwave Vol 1):** name EVERY color incl. accessories (LoRA greens
clothes AND headphones — say `white headphones` + negate `green headphones`); LoRA scale 1.0 default
(identity holds, more scene freedom); subtle/lived-in not bombastic (bright/busy bg shimmers when
Wan-animated); sexy-at-her-dial + YouTube-safe; never overlay on the girl. Cover pick = `mira_crossed_7`.
Related: [[shorts-images-separate-from-cover]], [[compose-heroes-subtle-animatable]], [[character-lora-pipeline]].
