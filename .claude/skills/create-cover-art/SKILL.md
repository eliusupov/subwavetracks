---
name: create-cover-art
description: Generate the looping background image for a mix video — either a plain AI still (art.py) or the retro 90s/80s box-art frame with embedded tracklist (cover_art.py). Use when the user asks for video cover art, album/box art, a thumbnail-style background, or to compile a new mix video and needs an image first.
---

# Create cover art for a mix video

Two generators, both under `D:/ai-music/.venv` (Pillow + both `art.py` engines —
FLUX.1-dev and SDXL — are already installed there — no new venv):

| script | what it makes | use when |
|---|---|---|
| `src/music_channel/art.py` | one plain still (`--engine flux\|sdxl`), no text/frame | a quick background with no tracklist/branding needed |
| `src/music_channel/cover_art.py` | retro box-art **frame** (brand wordmark, tracklist, runtime) wrapping a square still (`--engine flux\|sdxl`) | the default for a new mix video — this is the current house style |

Either script's still goes through the same Real-ESRGAN x4 upscale inside `art.py`
regardless of engine. Default engine is `flux` (highest quality, slower); pass
`--engine sdxl` for a faster, ungated alternative.

`Liquid_DnB_Mix_Vol1/Vol2` (the first two mixes) used plain `art.py` stills and
intentionally were **not** retrofitted to the new frame — they predate it. Every
mix video since then should use `cover_art.py`.

## The frame is a template — only the art and tracklist change

`cover_art.py` separates two things on purpose:

- **Fixed identity** (edit the constants at the top of the file, not per-call flags,
  so every future video inherits the change automatically): `BRAND_NAME` (big
  rotated title + top-right wordmark), `TAGLINE` (vertical left-edge strip),
  the cream/ink/red/cyan color palette, the fonts, the layout (card, art window,
  tracklist column). `BRAND_NAME="SUB WAVE TRACKS"` — the channel's finalized
  name (handle `@subwavetracks`); the matching avatar/banner live in
  `src/music_channel/branding.py`, which reuses this file's palette/fonts.
- **Per-video data** (CLI flags): `--art-prompt` (the scene/character — retro
  illustration styling is appended automatically, don't add it yourself),
  `--title` (the mix's own name, rendered as the big rotated title on the
  card's right edge — distinct from `BRAND_NAME`, which stays in the small
  top-right wordmark panel, like a game's title vs. its publisher's logo),
  `--volume` (int → "VOL. 01"), `--seed`, and the **mastered WAV paths in play
  order** (same files/order you'll hand to `video.py`) — track titles and total
  runtime are derived from them via `video.py`'s own helpers, so the cover
  always matches the actual video.

Retro styling is baked into `RETRO_STYLE`/`RETRO_NEGATIVE_ADD` constants
(1990s painted/illustrated sci-fi box-art look, muted grading, ink linework —
*not* photographic, *not* 3D render) and appended to whatever scene prompt you
give. Don't hand-write the retro style into `--art-prompt`; that's the
constants' job — just describe the scene/character.

If the scene/character is only a rough idea so far, run the `craft-image-prompt`
skill first to flesh it out (subject, setting, lighting, palette, composition) before
passing it as `--art-prompt` — that skill already knows to leave medium/style out for
`cover_art.py` so it doesn't collide with `RETRO_STYLE`.

Fonts live in `assets/fonts/` (Google Fonts, OFL-licensed, downloaded via the
public `fonts.googleapis.com/css2` API — don't substitute real console/brand
logos like PlayStation/Namco into the frame; this is an *original* design only
inspired by that retro box-art layout).

## Run it

```bash
PY=D:/ai-music/.venv/Scripts/python.exe

# Retro framed cover (recommended) — tracks in final play order
$PY src/music_channel/cover_art.py \
    --art-prompt "a lone figure on a rain-slick rooftop, neon city below" \
    --title "Neon Reflections" --volume 2 --seed 42 --out output/<session>/videos/vol2_cover.png \
    --engine flux \
    "output/<session>/sa3/Track A [...].wav" "output/<session>/ace15/Track B [...].wav" ...

# Plain still (no frame/tracklist) — only for one-off / non-series use
$PY src/music_channel/art.py --prompt "..." --out output/<session>/videos/bg.png --seed 7 --engine sdxl
```

Then compile the video the normal way (`video.py --image <cover>.png ...`,
see the video-stage memory) — `cover_art.py` only produces the image.

## Notes

- `cover_art.py` writes two files: `<out>` (the final composed frame) and
  `<out_stem>_art.png` (the raw square still, kept for reuse/debugging).
- The art window is a square (1024×1024 native bucket for both engines) — prompt
  for scenes/characters that read well square (portrait-ish framing), not wide
  landscapes.
- The on-image tracklist mirrors the displayed total runtime to the actual
  crossfaded video duration (it subtracts `video.py`'s `CROSSFADE_SEC` per
  transition) — don't recompute total runtime a different way elsewhere.
- No AI-content disclaimer is baked into this frame, or anywhere else in the
  pipeline (`metadata.py` doesn't add one either — decided 2026-06-17, see the
  `channel-brand-identity` memory). Don't add disclaimer text here unless asked.
