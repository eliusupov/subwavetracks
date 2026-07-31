# Cover-still flow — how we render + pick the cover image (hand-by-hand)

The practical loop for producing a volume's cover *still* (before it goes into `cover_art.py`,
which composites it at 4K, no frame). Prototypes Component 2 of the overnight pipeline; today
it's run by hand. Companion to
[`../IMAGE_SELECTION_RUBRIC.md`](../IMAGE_SELECTION_RUBRIC.md) (the scoring guide).

## The loop

1. **Invent a theme + scenario** from the girl's sheet × the genre — a *simple* situation true to
   her ("chilling at home reading", "at her desk"). Not generic genre iconography. **READ her sheet
   first** (recipe + personality + wardrobe + flirtiness).
2. **Render a batch** — **4 candidates per scenario** (user 2026-06-29, reduced from ~10; pick the
   best of the 4, re-roll a fresh 4 only if none fit — applies to cover AND Shorts heroes),
   **seedless**, on her locked recipe:
   `gen_image.py --engine wai --character <name> --render-res 1920x1080 --hidiffusion --no-upscale --count 4 --prompt "..." --negative "..." --out <pool>/s1/<name>.png`
   (**always via `gen_image.py`**, never bare `art.py` — CLAUDE.md's unload/generate/reload rule;
   steps/CFG come from her sheet)
   (cover = landscape 1920×1080; downscaled to 720 for video. `--hidiffusion --no-upscale` because
   we render above 720 native.)
   **Why 1080 + HiDiffusion → downscale, never a native-720 render or a low-res draft:** HiDiffusion
   (RAU-Net, single-pass, no duplication) at 1080 packs in more detail, and downscaling condenses it
   → a sharper 720 frame than 720 native, with no upscaler guessing. Cover 1920×1080 → 1280×720;
   Short hero 1080×1920 → 720×1280. Downscale the pick with `Image.LANCZOS` to *exactly* the Wan
   render size (also kills downscale-aliasing shimmer).
3. **Judge** — the in-session Claude agent **Reads the PNGs** and scores them against the rubric
   (gates first, then `3·theme + 3·personality + 2·sexy + 2·composition`). **Not QWOPUS.**
4. **Steer + re-render** to a **NEW `--out` filename** (don't overwrite the prior keepers — each
   accepted batch stays on disk for comparison). Repeat until a batch fits.
5. **Log the trail** in `<pool>/VERDICT.md` (every iteration + why rejected + the final pick), so the
   next volume reuses the reasoning instead of re-deriving it.

## Operational rules

- **One GPU** — queue batches **sequentially** (the Claude model + a render can't co-reside in 16 GB;
  renders run detached/background). Launch the next batch only after the prior finishes.
- **Distinct output basenames per batch** (`mira_*`, `mira_crossed_*`, …) so a re-render never deletes
  an earlier keeper.
- **Seedless always** — hold other vars constant to A/B, never pin `--seed`.
- **Show the prompt + non-default flags and get go-ahead before launching.**
- **Clean up** cancelled/partial batches (delete orphan PNGs).

## Prompt levers that proved load-bearing (Mira × vaporwave Vol 1)

- **Name EVERY color, including accessories.** The `bwtgirl` LoRA defaults clothes *and accessories*
  to green/teal — say `white headphones` / `white sweater` AND put `green headphones` in negatives,
  or they come back green.
- **Green leak — naming the color is NOT always enough** (2026-06-29). The LoRA greens even an
  explicit `black ribbed top`, and flat light tees get a green/iridescent chest blob. Two fixes,
  use both:
  1. Negatives: `--negative "green shirt, green top, green clothes, green sweater, green tint, green nails"`
     (prepends to the engine default).
  2. Pick strong saturated **anti-green** colors — warm/burnt orange, navy, burgundy (they double as
     Mira's accent palette). **Avoid** cream/beige/sage (all green out) and flat light tees (chest
     blob); ribbed/textured darker fabric resists it.
  Also: a crop top with no named bottom renders pantless — **always name bottoms**.
- **Her sheet's LoRA scale is the default** (Mira = 1.5, `docs/characters/mira.md`) — lowering it buys
  scene/pose freedom at some identity cost; `--lora-scale` overrides per-render for A/B without
  touching her sheet.
- **Subtle, lived-in, not bombastic** — the still gets Wan-animated, so busy/bright backgrounds
  shimmer (a wall of CRTs, multiple bright screens = animation traps). Prefer one focal area + DoF +
  warm lamp over clutter. (A cluttered "real apartment" still can win *as a still* if the user wants
  it — just crop tighter for the eventual idle clip.)
- **Sexy at her dial, YouTube-safe** — cozy/covered (off-shoulder sweater, knee-socks, soft smile,
  inviting-but-not-posed gaze); keep the exposure/lingerie/butt negatives. No exposed
  underwear/thong/buttocks.
- **Never overlay anything on the girl** — she's the brand; the cover IS her image, no frame/text/badge.

## Cover vs Shorts

Cover and Short images are **separate generations**. Short heroes are rendered **fresh** at vertical
1080×1920 from their own invented (random-but-character-coherent) theme — never cropped from the
cover pool. See [`.claude/skills/character-scenarios/SKILL.md`](../../.claude/skills/character-scenarios/SKILL.md)
+ Component 4 of the pipeline plan.
