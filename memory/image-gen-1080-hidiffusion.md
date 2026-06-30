---
name: image-gen-1080-hidiffusion
description: "Character stills generated ONLY at 1080 + --hidiffusion for max detail, then downscaled to 720 for animation: cover=1080 horizontal (1920x1080)→720p, Short hero=1080 vertical (1080x1920)→720x1280. gen_image.py passes --hidiffusion through. No low-res drafts."
metadata: 
  node_type: memory
  type: feedback
  originSessionId: b0d3b848-297a-4815-b5e8-fc427716fce7
---

**Generate character stills ONLY at 1080 + `--hidiffusion`, then downscale to 720 for animation**
(user, 2026-06-29). Orientation by deliverable:
- **Main music-video cover = 1080 HORIZONTAL (`1920x1080`)** → downscale to **720p (`1280x720`)** for the idle animation.
- **Short hero = 1080 VERTICAL (`1080x1920`)** → downscale to **720 vertical (`720x1280`)** for the Wan Short.

**Why: more DETAILED images.** Rendering at full 1080 with HiDiffusion (RAU-Net, single-pass, no
duplication) packs in far more detail than rendering at 720 directly; **downscaling that 1080 to 720
for the animation condenses the detail → a sharper, denser 720 frame** than a native-720 render. So
generate high, animate from the downscale. No low-res draft pool, no upscaler guessing.

**Command (mutex-safe, detached):**
```
gen_image.py --engine wai --character <name> --render-res 1080x1920 --hidiffusion --count 4 \
  --prompt "..." --out <pool>/<name>.png
```
`gen_image.py` now has a **`--hidiffusion`** flag that threads through to `art.py --hidiffusion`
(added 2026-06-29; before, gen_image only passed `--render-res`). For a cover it's `1920x1080`
(landscape) + `--hidiffusion`; for a Short hero it's `1080x1920` (vertical).

**Then for Wan animation:** downscale the picked 1080 hero to **720×1280** (`Image.LANCZOS`) and feed
that as `animate_cover.py --image` — Wan's native 9:16 bucket is 704×1280 (~720p), and pre-resizing
to the exact render size also kills downscale-aliasing shimmer ([[i2v-animation-prompting]]).

**ALWAYS name every clothing color in the prompt** — the `bwtgirl` LoRA defaults clothes to GREEN, and
at scale 1.0 it can even override a weakly-named color (a "cream"/"white" sweater still came back green).
Name the color explicitly every time, pick one that contrasts the scene ([[cover-image-selection-loop]],
[[character-lora-pipeline]]). Related: [[wai-sfw-negative]], [[seasonal-alignment]].

**Naming alone is NOT always enough — negate green too** (2026-06-29). The green pull is strong enough
that even an explicit **`black ribbed top` rendered forest-green**, and flat white/light tees get a
green/iridescent **blob smeared across the chest**. Two extra levers that fixed it:
1. **`gen_image.py --negative "green shirt, green top, green clothes, green sweater, green tint, green nails"`**
   — a NEW passthrough on `gen_image.py` (added 2026-06-29) that forwards to `art.py --negative`
   (prepends to the engine default negative). Bans green on garments/nails directly.
2. **Pick strong, saturated, anti-green colors** — warm orange / burnt orange / navy blue / burgundy
   (warm tones double as Mira's on-sheet accent palette). Avoid cream/beige/sage (all greened) and
   **flat light tees** (chest blob); **ribbed/textured + darker fabric resists the blob** (why S3's
   ribbed tank held). Also: a crop top with **no named bottom** renders pantless — always name bottoms.
