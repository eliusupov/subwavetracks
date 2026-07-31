# win98 "SubWave Player" cover — spec

> **The flow no longer frames covers (2026-06-29).** `run_full_flow.py` defaults to `--cover-style
> plain` (full girl image, no chrome) / `crt` (full image + CRT scanlines) — the cover IS the girl,
> edge-to-edge. This win98 player frame still exists in `cover_art.py` (`--style win98`) and is fully
> spec'd here for **manual use**, but the pipeline doesn't reach for it. The CRT scanline mechanics
> below (`_scanlines`) are reused by the `plain --crt` cover.

The vaporwave (and optional DnB) cover frame styled as a **Windows-98 media-player window**.
Built by `cover_art.py --style win98` (`compose_frame_win98`). Reference renders live in
[`../reference/`](../reference): `win98_1_fixed.png` (light) and `win98_3_thumb.png` (dark).

## Presets

| preset | flags | look |
|---|---|---|
| **fixed** | `--win98-theme classic --flair clean` | authentic light-grey Win98, teal desktop |
| **thumb** | `--win98-theme bios --flair thumb` | dark BIOS / PS1 memory-card, neon-on-near-black, VOL badge + big title, color punch |

`--flair auto` picks fixed for bright/soft art, thumb for dark/vivid art (mean luma < 138 or
sat ≥ 0.42 → thumb).

## Layout + CRT (locked defaults, 2026-06-29)

- **Picture box is exactly 16:9** (`compose_frame_win98`, derived from its height → inner
  `2884×1622`). A 16:9 render (our stills are `1920×1080`) fills it **edge-to-edge with no black
  bars**. The box always aims for **maximum image fit**.
- **Contain-fit, never crop.** `_fit_image(..., fill=th["dk"])` scales the whole image in; a non-16:9
  art gets thin letterbox bars rather than a crop (so a foot/edge is never cut). Crop-fit is the
  default only for the other styles; win98 always passes `fill`.
- **Playlist takes the remainder** right of the box (`gx0 = pic[2] + 40`, ~704 px). It auto-shrinks
  the row font to fit; scrollbar + runtime panel stay intact.
- **Selected (now-playing) row = black text, bold** on the accent bar (was white/regular).
- **CRT scanlines:** global fine pass `_scanlines(gap=3, alpha=clean 52 / flashy 70 / thumb 92)`,
  plus a **coarse pass over the picture only** (`box=`image rect, `gap=10, width=2, alpha=0.75×base`).
  The picture pass is **coarse + 2px-thick on purpose** — a 1px/3px pattern aliases away when the 4K
  cover is downscaled to 720p for the video, so fine lines must NOT be relied on for the CRT look
  (tuned by eye to subtle, user 2026-06-29). `_scanlines` takes `width` + `box` for this.

**Vaporwave default = the dark `bios`+`thumb` (PS1-like) preset.** Force it — do **not** use
`--flair auto` for vaporwave: auto picks the light "fixed" look for bright girl art (e.g. a
sunny-beach render), but vaporwave wants the dark player regardless of how bright the girl is.

## Now-playing highlight + scrolling playlist (BOTH cover frames)

Both playlist covers — **win98** (`compose_frame_win98`) and **vaporwave neon**
(`compose_frame_vaporwave`) — highlight the **currently-playing** track and, for long mixes,
**scroll** the list to keep it in view. They share one helper, `_scroll_window(n, now_playing,
visible)` (`src/music_channel/cover_art.py`), so both behave identically (user, 2026-06-28).

- **`now_playing` (0-based)** is the selected track. Default **0** = track 1 selected — the cover
  still / thumbnail "just pressed play" state. CLI: `--now-playing N` (win98 + vaporwave styles).
- **Fixed visible window + scroll (not cram):** row height is now **locked to a full page** (12
  rows win98 / 14 vaporwave); a longer playlist **scrolls** so `now_playing` stays centered (a few
  rows of lead-in context above it), clamped at both ends. **No track cap** — a 30+ track mix just
  scrolls, rows stay identical and readable. Replaces the old `// max(len, 12)` shrink-to-cram that
  capped at ~14 and resized rows per track count.
- **Scroll indicator:** win98 = the real **scrollbar thumb** (height = fraction visible, position =
  scroll offset, fills the groove when all fit). vaporwave (no scrollbar) = a small **`NN/total`**
  cue top-right of the console.
- **Selection look:** win98 = navy/accent selection **bar** hugging the text (`bar_h = min(size+28,
  row_h)`, centred — even padding at any count). vaporwave = the row **recolored to the neon accent
  + a ▸ marker**. Only that one row differs between an N and N+1 frame.

### Per-track frames for the video (the 30-track question — yes, but…)

Render **one cover frame per track** (`now_playing = 0, 1, 2, …`); the video cuts between them at
each track's **start time** (cumulative per-track duration − `CROSSFADE_SEC`). 30 tracks → 30
frames. **But the girl is rendered ONCE** — only the cheap PIL **frame/chrome** re-renders per
track (no GPU, her art is not re-generated). In the animated idle cover the art window stays the
*same loop*; only the playlist frame swaps at each boundary. So it's **30 cheap composites + 1 girl
render**, never 30 girl renders. Every other pixel is identical between frames, so **only the
selection (and scroll) moves** — a discrete, diegetic *player-state* change, the one highlight
motion allowed on an otherwise static full-mix video (see `video-static-only`); not a zoom/EQ/
overlay effect. `build_idle_video.py` (**compile-video** skill) owns the cut timeline — wiring that
per-track switch into the video build is the remaining step. The transport ▶ and `19:98` clock stay
decorative; only the playlist selection advances.

**Video-build wiring (remaining, recipe):** today `build_idle_video.py` loops a single static
`framed_cover.png` (`-loop 1 -i COVER`). For per-track frames, swap that for a **cover-background
track** — concat the N per-track PNGs, each held for its song's duration (same boundaries as the
audio crossfades, `dur(song_i) − CROSSFADE_SEC`) — then overlay the animated girl-window clip on top
exactly as now (the girl loop is continuous, independent of which row is lit). Caveat: the script's
art-window rect (`WX,WY,WW,WH = 160,160,2496,1840`) and session path are hardcoded to the boxart
`mira_vol1` build — a win98/vaporwave build must point those at the win98 girl picture box + the
volume session.

**Scanlines come LAST, after the animation (user, 2026-06-29).** The CRT scanlines that
`cover_art.py` bakes into the still's picture are for the **static thumbnail only**. In the VIDEO the
animated girl-window clip is overlaid ON the picture region, so baked-in scanlines would (a) be hidden
under the moving girl and (b) a fixed line grid under a moving image shimmers/moirés. Correct order:
1. **Animate from the SOURCE art** (the clean `mira_crossed_7.png`, NOT the framed/scanlined cover) —
   `animate_cover.py --image <source>`.
2. **Composite** the animated window into a frame whose **picture is un-scanlined** (needs a
   `cover_art.py` toggle to skip the picture scanline pass for the video-bg frame; chrome scanlines
   can stay baked or also move to the video step).
3. **Apply the scanline pass over the composited video as the FINAL step** (PIL/ffmpeg overlay, same
   `gap=10 width=2` coarse pass on the picture rect) so the moving girl sits *under* consistent CRT
   lines instead of over a frozen grid.
This wiring is part of the remaining `build_idle_video.py` work — do it when we build the idle video.

## Song length (min/max)

Long multi-track playlist videos want **bounded** song lengths. Set the pair in the genre profile
(`config/genres/vaporwave.yaml → length_range_sec: [min, max]`, currently `[120, 210]` = 2:00–3:30)
and generate with **`ace15.py --bound-length`**, which samples a length within that range **per
track** (varies per track, seedless-safe). Without the flag, duration stays **model-inferred**
(`-1.0`, the turbo quality default). So: tighten `length_range_sec`, pass `--bound-length`, and every
track lands in `[min, max]` — a 30-track mix at `[120, 210]` runs ~75–105 min.

## Hard rule

Nothing is ever drawn ON TOP of the girl's picture — no title/badge/scrim/vignette over her art
(see `.claude/skills/create-cover-art/SKILL.md`). The frame glow sits outside the picture box;
eye-catch comes from chrome glows + color punch, never from covering her.
</content>
