# Project Plan — YouTube Music Video Generation (historical)

> **Superseded.** This was the original pre-build design (2026-06-17). The project shipped and
> evolved well past it — **current truth lives in `CLAUDE.md` (pipeline map + hard rules) and
> `memory/MEMORY.md` (recalled facts), with depth in `docs/` and the skills.** Kept for the phase
> references a few docstrings/memories still cite, plus two decisions that are still in force.

## Build phases (all shipped) — what the "Phase N" breadcrumbs in code refer to
| Phase | What | Where it lives now |
|---|---|---|
| 0 | Environment (FFmpeg, venv, CUDA on D:) | `CLAUDE.md` → Environment |
| 1 | Music generation | SA3 + ACE-Step 1.5 (not SAO-only) → `docs/ENGINE_NOTES.md` |
| 2 | Arrange / loop to length | `build_idle_video.py` |
| 3 | Visuals | `art.py` / `cover_art.py` (animated cover, not a still) |
| 4 | Compile MP4 | `build_idle_video.py` (`compile-video` skill) |
| 5 | Metadata | `metadata.py` (`youtube-metadata` skill) |
| 6 | Orchestrate end-to-end | `run_full_flow.py` (`full-flow` skill) |
| 7 | YouTube upload | `youtube_upload.py` (`youtube-upload` skill) |

**YouTube quota (Phase 7):** upload ≈ 1600 units; default 10,000/day → ~6 uploads/day. Fine for one channel.

**AI-content disclosure (decided 2026-06-17):** none used — YouTube's synthetic-content rule targets
deceptive/realistic media (deepfakes, fabricated real people), not stylized AI music/art. The Studio
toggle remains a manual option if ever needed. (Also recorded in the channel-brand memory.)
