---
name: create-cover-art
description: Generate the looping background image for a mix video — a plain AI still (art.py or cover_art.py), the full girl image edge-to-edge, no frame. Use for video cover art, album/box art, or a thumbnail-style background.
disable-model-invocation: false
---

# Create cover art for a mix video

Two generators, both under `D:/ai-music/.venv` (Pillow + both `art.py` engines —
FLUX.1-dev and SDXL — are already installed there — no new venv):

| script | what it makes | use when |
|---|---|---|
| `src/music_channel/art.py` | one plain still (`--engine flux\|sdxl`), no text/frame | a quick background with no series identity needed |
| `src/music_channel/cover_art.py` | the cover composer: the full girl image at 4K, contain-fit so nothing is cropped (`--crt` for a CRT-scanline pass, the vaporwave look) | any mix-video cover — she IS the brand, edge-to-edge |

Either script's still goes through the same Real-ESRGAN x4 upscale inside `art.py`
regardless of engine. Default engine is `flux` (highest quality, slower); pass
`--engine sdxl` for a faster, ungated alternative.

`Liquid_DnB_Mix_Vol1/Vol2` (the first two mixes) used plain `art.py` stills directly.
Every mix video since then uses `cover_art.py`, which used to wrap the still in a
retro box-art frame; that frame (and a vaporwave-neon and win98-media-player
variant) was **removed 2026-07-31** — the pipeline had already defaulted to the
plain full-image cover since 2026-06-29, so `cover_art.py` is now a thin wrapper:
contain-fit the still to 4K, optionally lay CRT scanlines over it.

## The cover is the full girl image — no frame

**Hard rule — never cover the cover girl.** Nothing is ever drawn ON TOP of her
picture, on any cover or thumbnail: no title text, no VOL badge, no gradient
scrim, no vignette, no tracklist (user, 2026-06-28). **She IS the brand** —
obscuring her defeats the whole strategy.

- `--art-prompt` (the scene/character) generates the still via `art.py` if you
  don't already have one rendered; `--art <path>` composites an already-rendered
  still directly (e.g. a character render from `gen_image.py --character`).
- `--crt` lays coarse CRT scanlines over the whole image (the vaporwave look;
  `_scanlines`, tuned to survive the 4K -> 720p YouTube downscale).
- `--seed`, `--engine`, `--allow-text` pass straight through to the still
  generation. `--title`/`--volume`/`--tagline`/the tracklist positional args are
  accepted for call-site compatibility (`run_full_flow.py` still passes them) but
  ignored — there's no chrome left to draw them on.

If the scene/character is only a rough idea so far, run the `craft-image-prompt`
skill first to flesh it out (subject, setting, lighting, palette, composition)
before passing it as `--art-prompt`.

Fonts live in `assets/fonts/` (Google Fonts, OFL-licensed) — `cover_art.py` no
longer draws any text itself, but still exports `FONT_DISPLAY`/`FONT_HEAVY`/
`FONT_MONO`/`_font`/`_fit_size` because `branding.py` (the channel avatar/banner)
reuses them for its own chrome. Don't remove those without checking `branding.py`.

## Run it

```bash
PY=D:/ai-music/.venv/Scripts/python.exe

# plain full-image cover (DnB or any genre)
$PY src/music_channel/cover_art.py \
    --art-prompt "a lone figure on a rain-slick rooftop, neon city below" \
    --title "Neon Reflections" --volume 2 --seed 42 --out output/<session>/videos/vol2_cover.png \
    --engine flux "output/<session>/ace15/Track A [...].wav" ...

# vaporwave: same, + CRT scanlines
$PY src/music_channel/cover_art.py --crt --art-prompt "..." --title "..." --volume 5 \
    --out output/<session>/videos/vol5_cover.png "..."

# through the pipeline (run_full_flow.py builds the cover for you)
$PY src/music_channel/run_full_flow.py --mode assemble --session output/<ts> --volume 6 --character mira
$PY src/music_channel/run_full_flow.py --mode assemble --session output/<ts> --volume 5 --cover-style crt

# already have a rendered still (e.g. a character render)? composite it directly
$PY src/music_channel/cover_art.py --art output/<session>/cover/mira_crossed_7.png \
    --title "Neon Reflections" --volume 2 --out output/<session>/videos/vol2_cover.png \
    "output/<session>/ace15/Track A [...].wav" ...

# plain still with no cover composite at all (one-off / non-series use)
$PY src/music_channel/art.py --prompt "..." --out output/<session>/videos/bg.png --seed 7 --engine sdxl
```

Then compile the video (see the `compose-video` skill) — `cover_art.py`
only produces the image.

## Notes

- `cover_art.py` writes two files when it renders the still itself: `<out>`
  (the final cover) and `<out_stem>_art.png` (the raw still, kept for
  reuse/debugging). With `--art <path>` only `<out>` is written.
- No AI-content disclaimer is baked into the cover, or anywhere else in the
  pipeline (`metadata.py` doesn't add one either — decided 2026-06-17, see
  `docs/BRAND.md`). Don't add disclaimer text here unless asked.
- Reference material and the idle-animation choreography brief for bringing the
  still alive in the video live in `docs/cover/`.
