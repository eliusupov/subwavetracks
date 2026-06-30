---
name: win98-now-playing-highlight
description: "win98/vaporwave cover playlist must highlight the CURRENTLY-PLAYING track, advancing per track in the video; vaporwave default look = dark bios+thumb preset"
metadata: 
  node_type: memory
  type: project
  originSessionId: b0d3b848-297a-4815-b5e8-fc427716fce7
---

**Superseded as the flow default (2026-06-29):** `run_full_flow.py` no longer frames covers — it
defaults to `--cover-style plain` (full girl image, no chrome) / `crt` (full image + CRT scanlines).
Everything below is the **manual-only** win98 player frame (`cover_art.py --style win98`), kept for
when a framed playlist cover is wanted. See [[vaporwave-volume-flow-locked]].

The win98 "SubWave Player" cover (the vaporwave default frame) has a playlist whose
**selected/blue row must track the currently-playing song** and advance row-by-row at each track
boundary as the mix plays — like a real media player's now-playing row (user, 2026-06-28). Reference
renders + full spec live in the repo's `cover/` home (`cover/reference/win98_{1_fixed,3_thumb}.png`,
`cover/docs/WIN98_PLAYER_COVER.md`).

**Why:** the cover is a media-player window; a static highlight stuck on track 1 looks dead. The
moving selection makes the long static mix feel like something is actually playing.

**How to apply:**
- `compose_frame_win98` currently hardcodes the highlight to track 1 (`cover_art.py:1052`, `if i == 0`).
  Parameterize it (`now_playing` index); the cover STILL/thumbnail keeps track 1 (start state).
- For the video: render one frame per track (selection on that track) and cut between them at each
  track's start time (cumulative duration − `CROSSFADE_SEC`) in `build_idle_video.py`. Only the
  selection bar differs between frames — a discrete diegetic state change, NOT a visual effect, so it
  does NOT violate [[video-static-only]] (which bans zoom/EQ/overlay motion). Transport ▶ + `19:98`
  clock stay decorative. Capacity: rows auto-shrink, so up to ~14 tracks fit cleanly (verified
  2026-06-28); selection bar hugs the text with even padding at any count (`bar_h=min(size+28,row_h)`,
  padding fixed 2026-06-28); beyond ~16 needs list-scroll.
- **Vaporwave default cover look = dark `bios`+`thumb` (PS1-like) preset.** Force
  `--win98-theme bios --flair thumb`, do NOT use `--flair auto` for vaporwave (auto picks the light
  "fixed" look for bright girl art, but vaporwave wants the dark player regardless).

**Locked layout/CRT defaults (2026-06-29, user):** picture box is **exactly 16:9** (derived from its
height, inner `2884×1622`) so a 16:9 render fills it **edge-to-edge, no black bars** — always aim for
max image fit. **Contain-fit never crops** (`_fit_image(fill=th["dk"])`: non-16:9 art gets thin bars,
a foot/edge is never cut). Playlist takes the remainder right of the box (`gx0=pic[2]+40`, ~704 px,
auto-shrink font). **Selected row = black + bold** (was white/regular). **CRT scanlines**
= global fine pass (`_scanlines gap=3, alpha clean 52 / flashy 70 / thumb 92`) **+ a coarse pass over
the picture only** (`box=`image rect, `gap=10 width=2 alpha=0.75×base`). Coarse+2px-thick on purpose:
a 1px/3px pattern aliases away on the 4K→720p downscale, so fine lines can't carry the CRT look
(`_scanlines` takes `width`+`box`; level tuned by eye to subtle).

Spec home = `cover/` (README maps all cover scripts/skills; scripts stay in `src/music_channel/` —
load-bearing `cache_env` order — and skills stay in `.claude/skills/` for discovery). Skill: [[create-cover-art]].
