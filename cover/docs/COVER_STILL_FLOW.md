# Cover-still flow — how we render + pick the cover image (hand-by-hand)

The practical loop for producing a volume's cover *still* (before it goes into `cover_art.py`'s
frame). Prototypes Component 2 of the overnight pipeline; today it's run by hand. Companion to
[`../IMAGE_SELECTION_RUBRIC.md`](../IMAGE_SELECTION_RUBRIC.md) (the scoring guide).

## The loop

1. **Invent a theme + scenario** from the girl's sheet × the genre — a *simple* situation true to
   her ("chilling at home reading", "at her desk"). Not generic genre iconography. **READ her sheet
   first** (recipe + personality + wardrobe + flirtiness).
2. **Render a batch** — ~10 images, **seedless**, on her locked recipe:
   `art.py --engine wai --character <name> --render-res 1920x1080 --hidiffusion --steps 50 --no-upscale --count 10 --prompt "..." --negative "..." --out <pool>/s1/<name>.png`
   (cover = landscape 1920×1080; downscaled to 720 for video. `--hidiffusion --no-upscale` because
   we render above 720 native.)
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
- **LoRA scale 1.0 is Mira's default** — identity still reads, with more scene/pose freedom than 1.5
  (`--lora-scale` overrides per-render for A/B without touching her sheet).
- **Subtle, lived-in, not bombastic** — the still gets Wan-animated, so busy/bright backgrounds
  shimmer (a wall of CRTs, multiple bright screens = animation traps). Prefer one focal area + DoF +
  warm lamp over clutter. (A cluttered "real apartment" still can win *as a still* if the user wants
  it — just crop tighter for the eventual idle clip.)
- **Sexy at her dial, YouTube-safe** — cozy/covered (off-shoulder sweater, knee-socks, soft smile,
  inviting-but-not-posed gaze); keep the exposure/lingerie/butt negatives. No exposed
  underwear/thong/buttocks.
- **Never overlay anything on the girl** — she's the brand; eye-catch comes from the frame/glow only.

## Cover vs Shorts

Cover and Short images are **separate generations**. Short heroes are rendered **fresh** at vertical
1080×1920 from their own invented (random-but-character-coherent) theme — never cropped from the
cover pool. See the `shorts-images-separate-from-cover` memory + Component 4 of the pipeline plan.
