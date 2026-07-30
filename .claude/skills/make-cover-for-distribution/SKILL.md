---
name: make-cover-for-distribution
description: Produce the square 3000×3000 album-cover photo for a mix's music distribution (Bandcamp / Spotify / distributor) — a fresh, on-character girl render per mix, picked from a pool and upscaled. Renders a pool of candidate scenarios/takes at 1080² (art.py --character --hidiffusion --no-upscale), judges them (the image-validator agent, or by eye off a contact sheet), then upscales ONLY the winner to 3000². Use when a mix needs its cover art for release. NOT the looping VIDEO cover / retro frame (create-cover-art), NOT Shorts hero stills (character-scenarios), NOT clip/video QC (animation-validator).
disable-model-invocation: false
---

# Make a square album cover for distribution

The deliverable is **one clean 3000×3000 PNG** — the girl's photo that fronts the release on
Bandcamp / the distributor / streaming stores. She is the brand, so the cover is the **full girl
image** (no frame, no overlay — same rule as `create-cover-art`'s `plain`). This skill is the
**fresh-square-render** path: render a pool → pick the best → upscale the winner.

**READ `characters/<name>.md` FIRST** — her locked recipe (LoRA path/scale, CFG, steps, trigger),
her wardrobe-by-occasion, her flirt level, and her habitats are all load-bearing. Everything below
assumes you've read her sheet.

## Flashiness ceiling — HIGHER than the video cover

This square is a glam storefront shot (Bandcamp/Spotify/distributor), not the YouTube video cover —
it can and should push flashier/sexier than the video cover's ceiling. Favor golden-hour/glam
scenes, flowing or fitted fabric, bare shoulders, a more overt alluring pose/gaze than you'd use for
the video cover — still bounded by SFW and her sheet's absolute negatives, but don't cap it at the
video-cover's cozier register. (Reference: a golden-hour rooftop scene in a flowing sundress reads as
the right register for this deliverable; a cozy at-home sweater-and-mug scene is the video-cover
register, not this one.)

## The three steps

1. **Render a pool** — several scenario ideas × several takes each, at **1080², no upscale**.
2. **Pick the winner** — the `image-validator` agent (autonomous), or by eye off a contact sheet.
3. **Upscale the winner only** — to 3000² (`--input` mode). Never render native 3000.

---

## 1. Render the pool (1080², cheap, crash-proof)

```bash
PY=D:/ai-music/.venv/Scripts/python.exe
$PY src/music_channel/art.py --engine wai --character <name> \
    --prompt "<scene prompt — see prompt rules below>" \
    --out output/<session>/cover_v2/<idea>.png \
    --count 10 --render-res 1080x1080 --hidiffusion --no-upscale \
    --negative "<lean negative — see below>"
```

- `--character <name>` loads HER LoRA at HER locked scale and auto-appends her `image_tags`
  scaffold (identity). **Do NOT override `--lora-scale`** — her sheet's scale is the lock. If a
  scene pulls her off-identity, **fix it with the SCENE, not the scale** (see drift rule).
- **`--hidiffusion --no-upscale`** = single-pass high-res 1080 with no Real-ESRGAN. Low-VRAM,
  fast (~13 s/take after load), crash-proof. This is the pool stage — quality comes at upscale.
- **`--count N`** = N takes in one model load, each its own random seed. Do a **few takes per
  idea** (6–10) so you have a real pool.
- **Multiple ideas:** chain the `art.py` calls **serially in ONE bash command** (`callA; callB;
  callC`) so the single GPU never runs two loads at once (see the `gpu-job-serialization` memory).
- **GPU:** always `nvidia-smi` first. This session often runs in the cloud with the 16 GB free —
  then run `art.py` **foreground** (background task) as above. If a local LM Studio model shares
  the GPU, go through `gen_image.py` instead (unload→render→reload) — see the `generate-image` skill.

### Prompt rules (learned the hard way)

- **Front-load identity.** WAI's CLIP caps at **77 tokens**; her scaffold is appended AFTER your
  prompt, so a long prompt truncates the scaffold's tail. Put her drift-prone identity tokens
  **first in your `--prompt`** — `auburn hair, russian braid` (Nadia) — plus **`medium breasts`**,
  so truncation drops the disposable build-tail (`173cm, toned belly`) and never her identity or
  bust. (Skip `medium breasts` up front and she drifts busty when the tail truncates.)
- **Keep the negative LEAN (< 77).** `art.py` force-appends `NEGATIVE_SFW`, so a long `--negative`
  pushes the SFW guards off the tail. Negate only what **actually drifted** in this pool:
  - wrong hair colors that appeared: `silver hair, white hair, orange hair, ginger`
  - clothes-color bleed: `blue clothes, teal clothes` — her `teal green eyes` tag bleeds teal into
    unnamed clothing; negate it (and always NAME the clothing color in the prompt).
  - `neon` to bias daytime/away from club drift; `text, watermark`.
- **Fabric words control modesty — pick them deliberately:**
  - `silk / satin / lace + bare shoulders` → **drifts to lingerie / deep cleavage**. Use only when
    you want glam-revealing.
  - `ribbed crop top`, `tailored blazer`, `structured column gown`, `fine-knit sweater` → reads as
    an **expensive, covered outfit**. Use for "elevated but not lingerie."
- **Sexy = silhouette, not cleavage.** Allure comes from `fitted` + `toned midriff` + `bare
  shoulders` + `alluring gaze` / restrained `sultry` — YouTube/store-SFW. Fit it to HER personality:
  not too much (a leather bustier / lingerie reads wrong for a reserved character), not too covered
  (a closed sweater can read too subtle). Her sheets allow **tasteful cleavage** — feature it or not
  per the look, don't force it. `NEGATIVE_SFW` is code-enforced regardless.
- **Identity drifts in strong dark context.** Heavy black leather, neon, club-strobe scenes pull her
  LoRA off-identity (hair goes silver/black, braid drops) — the documented failure. Prefer **moody
  but lit** interiors, **golden-hour**, resort/festival **daytime**. Hold identity by the scene +
  front-loaded tokens, not by cranking the LoRA.
- **Put the current SEASON in the prompt.** Summer → `golden hour`, `summer evening`, rooftop /
  resort / festival, warm tones (see the `seasonal-alignment` memory).

---

## 2. Pick the winner

### Option A — the `image-validator` agent (recommended, autonomous)

Hand the **image-validator** agent the pool dir + `characters/<name>.md` + the **exact `--prompt`
text you used** + `cover/IMAGE_SELECTION_RUBRIC.md`. It gates each take on request-fidelity /
identity / technical / SFW / scene-coherence, scores survivors, returns the **winner + a
`VERDICT.md`**, and if an idea comes up empty it re-renders autonomously (corrected reroll, then a
different scenario) within budget. It's a **non-blocker** — run it while other stages proceed.

### Option B — by eye, off a contact sheet

For a quick human pick, montage the whole pool into one labeled sheet and read it:

```python
# scratchpad script — thumbnails + filename labels, grouped by idea
import os, glob
from PIL import Image, ImageDraw, ImageFont
base = "output/<session>/cover_v2"
groups = ["ideaA", "ideaB", "ideaC"]          # your --out stems
files = []
for g in groups:
    files += sorted(glob.glob(f"{base}/{g}_*.png"),
                    key=lambda p: int(p.split('_')[-1].split('.')[0]))
cols, thumb, pad, lbl = 6, 360, 8, 24
rows = (len(files) + cols - 1) // cols
sheet = Image.new("RGB", (cols*thumb+(cols+1)*pad, rows*(thumb+lbl)+(rows+1)*pad), (20,20,22))
d = ImageDraw.Draw(sheet)
try:    font = ImageFont.truetype("arial.ttf", 18)
except: font = ImageFont.load_default()
for i, f in enumerate(files):
    r, c = divmod(i, cols)
    x, y = pad + c*(thumb+pad), pad + r*(thumb+lbl+pad)
    sheet.paste(Image.open(f).convert("RGB").resize((thumb, thumb)), (x, y))
    d.text((x+4, y+thumb+3), os.path.basename(f).replace('.png',''), fill=(235,235,235), font=font)
sheet.save(f"{base}/CONTACT_SHEET.png")
```

Then `Read` the `CONTACT_SHEET.png` and pick by filename.

---

## 3. Upscale the winner to 3000×3000

`art.py` has an **upscale-only mode** — it upscales an EXISTING file (no re-render, so the picked
image doesn't change): Real-ESRGAN **x4** (anime model) → Lanczos down to the target.

```bash
PY=D:/ai-music/.venv/Scripts/python.exe
$PY src/music_channel/art.py \
    --input output/<session>/cover_v2/<winner>.png \
    --out   output/<session>/cover_v2/<winner>_3000.png \
    --out-res 3000x3000
```

- `--input` and `--prompt` are mutually exclusive (upscale-only mode).
- **Never render native 3000** — WAI is trained ~1024px; a native 3000 render duplicates
  faces/limbs. Always render 1080 → upscale.
- Verify: `python -c "from PIL import Image; print(Image.open('<out>').size)"` → `(3000, 3000)`.

That `_3000.png` is the distribution cover. Hand it to `release_meta.py` / the distributor upload.

## Housekeeping

Keep the 3000² winner (and its 1080 source if you want a re-upscale). Delete the rest of the pool
and the contact sheet once the pick is locked — the pool is intermediate (see the
`clean-intermediate-cache` memory).
