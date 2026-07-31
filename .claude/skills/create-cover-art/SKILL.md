---
name: create-cover-art
description: Generate the looping background image for a mix video — a plain AI still (art.py) or the retro 80s/90s box-art frame with embedded tracklist (cover_art.py). Use for video cover art, album/box art, or a thumbnail-style background.
disable-model-invocation: false
---

# Create cover art for a mix video

Two generators, both under `D:/ai-music/.venv` (Pillow + both `art.py` engines —
FLUX.1-dev and SDXL — are already installed there — no new venv):

| script | what it makes | use when |
|---|---|---|
| `src/music_channel/art.py` | one plain still (`--engine flux\|sdxl`), no text/frame | a quick background with no tracklist/branding needed |
| `src/music_channel/cover_art.py` | the cover composer: `--style plain` (the DEFAULT — full girl image, no frame) or a retro box-art **frame** (brand wordmark, tracklist, runtime) wrapping a square still (`--engine flux\|sdxl`) | any mix-video cover; the framed looks only when asked for |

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

## Cover styles (`--style`)

**The pipeline default is `plain` — the cover IS the full girl image, no frame** (she's the brand,
edge-to-edge, nothing cropped or overlaid). `--crt` lays CRT scanlines over the whole image (vaporwave
look). The three **framed** looks below still exist for manual use, but `run_full_flow.py` no longer
reaches for them (it defaults to `--cover-style plain`, or `crt` for the CRT pass).

| `--style` | look | extra flags |
|---|---|---|
| `plain` (default) | the full girl image at 4K, no chrome; `--crt` = CRT scanlines over the whole image | `--crt` |
| `boxart` | retro VHS / mobile-suit-UI cream card | — |
| `vaporwave` | neon-sunset synthwave (perspective grid, chrome title, CRT tracklist) | `--vapor-palette ice\|aqua\|indigo\|gold\|chrome` |
| `win98` | the cover styled as a **Windows-98 media-player window** (girl picture box left, listbox tracklist right, title bar / menu / status bar / taskbar with system tray) | `--win98-theme classic\|bios`, `--flair clean\|flashy\|thumb\|auto` |

**win98** is the SUB WAVE original (drawn chrome, no real MS/Sony logos). `--win98-theme`: `classic` (authentic grey, teal desktop) or `bios` (dark, neon-on-near-black). `--flair` is the eye-catch tier:
- `clean` — faithful, corrected OS chrome (the "fixed" look).
- `flashy` — + outer window halo, a glowing accent frame **outside** the picture, neon bloom behind the now-playing row.
- `thumb` — flashy + a global saturation/contrast/brightness punch for YouTube-thumbnail pop.
- `auto` — pick the **fits-the-image preset** automatically (the two the user keeps): **fixed** = `classic`+`clean` for bright/soft art, **thumb** = `bios`+`thumb` for dark or very vivid art. Heuristic = mean luma (<138 → thumb) or mean saturation (≥0.42 → thumb); else fixed. `--flair auto` overrides `--win98-theme`. This is what the pipeline uses (`run_full_flow.py --cover-style win98`).

**Hard rule — never cover the cover girl.** Nothing is ever drawn ON TOP of her picture, on any cover or thumbnail: no title text, no VOL badge, no gradient scrim, no vignette over her art (user, 2026-06-28, on the win98 `thumb` flair). **She IS the brand** — obscuring her defeats the whole strategy. Eye-catch comes from the surrounding chrome (glows, frame, color punch), never from covering her. So the `thumb` flair is color-punch-only (no overlays), and `_win98_flair` draws the picture glow on an **expanded box outside the art**. Relocate or drop a big-title/badge thumbnail element rather than overlaying her.

The win98 frame normally takes a pre-rendered character still via `--art` (e.g. a girl rendered with `gen_image.py --character`); `--art-prompt` works too but appends no genre style (the chrome is genre-neutral). Uses Tahoma (ships with Windows) + VT323.

## Default cover: full image (+ CRT) — no frame

**The flow no longer frames** (2026-06-29). The cover is the full girl image; for vaporwave it gets CRT
scanlines over the whole picture. Through the pipeline:
```bash
PY=D:/ai-music/.venv/Scripts/python.exe
# plain full-image cover (DnB or any genre)
$PY src/music_channel/run_full_flow.py --mode assemble --session output/<ts> --volume 6 --character mira
# vaporwave: same, + CRT
$PY src/music_channel/run_full_flow.py --mode assemble --session output/<ts> --volume 5 --cover-style crt
```
Direct: `cover_art.py --style plain [--crt] --art "$GIRL" --title "<name>" --volume N --out <out> $TRACKS`
(title/tracks are ignored — there's no chrome to draw them on).

## Manual win98 player frame (no longer the flow default)

The win98 frame is genre-neutral chrome — it works for **drum & bass and vaporwave** alike (the only difference is the girl art you feed it). The flow doesn't use it anymore, but you can still render it by hand:

**A) Through the pipeline** — pass `--cover-style win98` and it auto-picks fixed vs thumb from the cover image:
```bash
PY=D:/ai-music/.venv/Scripts/python.exe
$PY src/music_channel/run_full_flow.py --mode assemble --session output/<ts> --volume 6 --cover-style win98 --character mira
```

**B) Direct `cover_art.py`** — render the cover yourself (auto-pick, or force a preset):
```bash
GIRL=output/<ts>/cover/<chosen_girl>.png            # a rendered character still
TRACKS="output/<ts>/tracklist/01 ...wav output/<ts>/tracklist/02 ...wav ..."   # final play order
# auto-pick the fitting preset
$PY src/music_channel/cover_art.py --style win98 --flair auto \
    --art "$GIRL" --title "<Mix Name>" --volume 5 \
    --tagline "MIRA SOUND SERIES" --out output/<ts>/videos/vol5_cover.png $TRACKS
# force the FIXED look:   --win98-theme classic --flair clean
# force the THUMB look:   --win98-theme bios    --flair thumb
```
All volumes now default to `--cover-style plain` (full image) / `crt` (vaporwave); the framed styles are opt-in. The `--tagline` is only drawn by the framed styles (plain has no chrome).

**Vaporwave default look = the dark `bios`+`thumb` preset** (PS1-like, dark/grey — user, 2026-06-28). Force it (`--win98-theme bios --flair thumb`), *don't* use `--flair auto` for vaporwave: auto picks the light `classic`+`clean` ("fixed") look for bright art (e.g. a sunny-beach girl), but vaporwave wants the dark player regardless of how bright the girl render is. Reference renders + full spec: **`docs/cover/`** (`docs/cover/reference/win98_1_fixed.png` light vs `win98_3_thumb.png` dark; `docs/cover/docs/WIN98_PLAYER_COVER.md`).

## Now-playing highlight — the selection bar tracks the playing song (win98)

The win98 player's playlist highlights the **currently-playing** track as the "selected" row (the navy / accent selection bar). In the **video** this advances **row-by-row at each track boundary** as the mix plays — exactly like a real media player's now-playing row (user, 2026-06-28).

- **Cover still / thumbnail:** keeps **track 1** selected (the "just pressed play" state). `compose_frame_win98` highlights `i == 0` by default (`cover_art.py:1052`).
- **In the video:** parameterize the highlighted row (`now_playing` index) and render **one frame per track** (selection on that track); the video stage (`build_idle_video.py`, **compile-video** skill) cuts between them at each track's **start time** — cumulative per-track duration minus `CROSSFADE_SEC`. Every other pixel is identical between frames, so **only the selection bar moves**: a discrete, diegetic state change, not a continuous visual effect. This is the one highlight motion allowed on a static full-mix video — it's *player state*, not a zoom/EQ/overlay effect (see `CLAUDE.md` § Hard rules, "Full mix videos are STATIC"); the rest of the frame stays static.
- **Capacity:** rows auto-shrink, so up to **~14 tracks fit cleanly** (verified 2026-06-28); the selection bar hugs the text with even padding at any count (`bar_h = min(size+28, row_h)`). Beyond ~16 the bar caps to row height — add list-scroll then.
- The transport ▶ and the `19:98` clock are **decorative only** — not synced to playback. Only the playlist selection advances.

## Run it

```bash
PY=D:/ai-music/.venv/Scripts/python.exe

# Retro framed cover (opt-in — NOT the default; the flow ships `--style plain`) — tracks in final play order
$PY src/music_channel/cover_art.py \
    --art-prompt "a lone figure on a rain-slick rooftop, neon city below" \
    --title "Neon Reflections" --volume 2 --seed 42 --out output/<session>/videos/vol2_cover.png \
    --engine flux \
    "output/<session>/ace15/Track A [...].wav" "output/<session>/ace15/Track B [...].wav" ...

# Plain still (no frame/tracklist) — only for one-off / non-series use
$PY src/music_channel/art.py --prompt "..." --out output/<session>/videos/bg.png --seed 7 --engine sdxl
```

Then compile the video (see `docs/ENGINE_NOTES.md` for the image-gen background) — `cover_art.py`
only produces the image.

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
  pipeline (`metadata.py` doesn't add one either — decided 2026-06-17, see
  `docs/BRAND.md`). Don't add disclaimer text here unless asked.
