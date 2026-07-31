# `docs/cover/` — the cover-making home

One place to find everything about making a volume's cover image (the still that becomes the
looping video background + the YouTube thumbnail — the full girl image, no frame; she IS the
brand).

- **[`docs/`](docs)** — cover specs.
  [`COVER_STILL_FLOW.md`](docs/COVER_STILL_FLOW.md) = how we render + pick the cover *still*
  (the render→judge→steer loop, operational rules, validated prompt levers).
  [`IDLE_ANIMATION.md`](docs/IDLE_ANIMATION.md) = the near-idle choreography brief for the video
  (analyze the still → derive 2–3 fitting micro-motions + a blink; near-static but always alive).

The retro box-art / vaporwave-neon-console / win98-media-player framed cover looks (and their
`reference/` renders) were removed 2026-07-31 — the pipeline had already defaulted to the plain
full-image cover since 2026-06-29.

## Scripts (live in `src/music_channel/` — see note below)

Cover-specific:
| script | what it does |
|---|---|
| `cover_art.py` | the full girl image at 4K, no frame (`--crt` for a CRT-scanline pass) |
| `loopify.py` | boomerang loop for the alive-cover idle animation |
| `cover_depth.py` | DepthFlow parallax (explored, rejected — kept for reference) |
| `branding.py` | channel avatar/banner (reuses `cover_art.py`'s font/palette constants) |

Shared image-gen infra (NOT cover-only — also drive character renders + Shorts, so they stay in the package):
| script | what it does |
|---|---|
| `art.py` | the image engine (FLUX / SDXL + Real-ESRGAN upscale) |
| `gen_image.py` | detached image-gen dispatcher (unloads the LLM, renders, reloads) |

## Skills (live in `.claude/skills/`)

`create-cover-art`, `create-cover-animation`, `craft-image-prompt`, `character-scenarios`,
`generate-image`, `upscale-frames`.

## Why the scripts/skills aren't inside `docs/cover/`

- **Skills** must live in `.claude/skills/` or Claude Code can't discover them (the Skill tool
  reads that directory).
- **Scripts** are modules of the `music_channel` package under `src/music_channel/`: `cover_art.py`
  imports `cache_env` (load-bearing — pins caches to NVMe, must import before torch) and `art`;
  the pipeline calls them by path (`src/music_channel/cover_art.py`) across many files. `docs/cover/`
  is a documentation home, not a code location — the code's permanent home is `src/music_channel/`,
  not a staging point for a future move.
</content>
