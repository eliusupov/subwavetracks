# `cover/` — the cover-making home

One place to find everything about making a volume's cover image (the framed still that becomes
the looping video background + the YouTube thumbnail).

- **[`docs/`](docs)** — cover specs.
  [`COVER_STILL_FLOW.md`](docs/COVER_STILL_FLOW.md) = how we render + pick the cover *still*
  (the render→judge→steer loop, operational rules, validated prompt levers).
  [`IDLE_ANIMATION.md`](docs/IDLE_ANIMATION.md) = the near-idle choreography brief for the video
  (analyze the still → derive 2–3 fitting micro-motions + a blink; near-static but always alive).
  [`WIN98_PLAYER_COVER.md`](docs/WIN98_PLAYER_COVER.md) = the win98 "SubWave Player" frame +
  now-playing-highlight spec + vaporwave dark default.
- **[`reference/`](reference)** — canonical reference renders (`win98_1_fixed.png` light /
  `win98_3_thumb.png` dark). Copied out of `output/` so they survive cache cleanup.

## Scripts (live in `src/music_channel/` — see note below)

Cover-specific:
| script | what it does |
|---|---|
| `cover_art.py` | composites the FRAME (boxart / vaporwave / win98 player) around a still + tracklist |
| `auto_cover.py` | the QC'd cover-STILL pipeline (LLM writes prompt + vision-screens renders) |
| `loopify.py` | boomerang loop for the alive-cover idle animation |
| `cover_depth.py` | DepthFlow parallax (explored, rejected — kept for reference) |
| `branding.py` | channel avatar/banner (reuses `cover_art.py`'s palette/fonts) |

Shared image-gen infra (NOT cover-only — also drive character renders + Shorts, so they stay in the package):
| script | what it does |
|---|---|
| `art.py` | the image engine (FLUX / SDXL + Real-ESRGAN upscale) |
| `gen_image.py` | detached image-gen dispatcher (unloads the LLM, renders, reloads) |

## Skills (live in `.claude/skills/`)

`create-cover-art`, `create-cover-animation`, `craft-image-prompt`, `character-scenarios`,
`generate-image`, `upscale-frames`.

## Why scripts/skills aren't physically inside `cover/`

- **Skills** must live in `.claude/skills/` or Claude Code can't discover them (the Skill tool
  reads that directory).
- **Scripts** are modules of the `music_channel` package: `cover_art.py` imports `cache_env`
  (load-bearing — pins caches to NVMe, must import before torch), `art`, and `video` helpers; the
  pipeline calls them by path (`src/music_channel/cover_art.py`) in ~39 places across 10 files.
  Relocating them is a real refactor, not a `mv` — tracked separately from this docs home.

**Planned (user-approved, deferred):** physically move the cover-specific scripts into `cover/scripts/`
(make it importable, preserve the `cache_env`-before-torch order, update all ~39 refs, junction skills,
verify a test render) — do it **after the current volume ships**, not mid-flow.
</content>
