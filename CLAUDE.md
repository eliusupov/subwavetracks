# CLAUDE.md

Lean map — depth lives in the linked docs/skills. Follow the link, don't guess.

Fully-local pipeline: generate music → AI cover art → compile MP4 → upload YouTube. ACE-Step 1.5
drives both instrumentals and vocals, behind one orchestrator. **RTX 4080 SUPER 16 GB**, no paid
APIs, audio is **FLAC** end to end.

**The brand is the cover girls + the music.** Each volume is fronted by a recurring, named girl: the
music is the product, she's how people find and return to it — optimize every decision for *both*.
Her sheet `docs/characters/<name>.md` is the single source of truth for tags, voice, flirtiness, hashtags
and her **locked render recipe** — **read it before rendering, animating, or writing copy.**

**Anything end-to-end starts at `docs/FULL_PROCESS.md`** (+ `docs/genres/<genre>.md` addons,
`docs/SHORTS_PROCESS.md` for Shorts, `docs/PROCESS_GAPS.md` for gaps already fixed).

## Behavioral Guidelines

- **Response style:** be extremely concise; sacrifice grammar for concision.
- **Think first:** state assumptions, surface tradeoffs, ask when unclear.
- **Simplicity + surgical:** minimum code, no unasked-for abstractions, touch only what the task needs.
- **Verifiable:** define success criteria before starting; loop until met.
- **Ask before big/long moves** (rebuild, reversing a decision, discarding done work, ~1 hr+ GPU run)
  and clarify ambiguous spec points FIRST. "Be autonomous" ≠ don't clarify.
- **Sync docs on verified work:** update every context file describing the change, same turn, no asking.
- **Closing checkpoint:** once done, ask — document it? automate it?

## Environment (venvs on D:)

| venv | Interpreter | Purpose |
|------|-------------|---------|
| `D:\ai-music\.venv` | `…\.venv\Scripts\python.exe` | Orchestrator + naming + image gen |
| `D:\ai-music\.venv-ace15` | `…\.venv-ace15\Scripts\python.exe` | ACE-Step 1.5 — the music engine (`pt` backend) |
| `D:\ai-music\.venv-baker` | `…\.venv-baker\Scripts\python.exe` | CLAP/librosa (remix, CLAP, annotation) |

Also `.venv-matchering` (per-song Ozone/RX mastering), `.venv-demucs` (stem rebalance).

- **CRITICAL — never cross-install:** `.venv` torch 2.7.1+cu126; `.venv-ace15` torch 2.7.1+cu128.
- Caches: HF / image models → `D:\ai-music\hf-cache`; ACE 1.5 → `D:\ai-music\ACE-Step-1.5\checkpoints`.
- `.env` (gitignored): `HF_TOKEN`, `HF_HOME`, `PIP_CACHE_DIR=D:\ai-music\pip-cache`.

## Pipeline map

Scripts live in `src/music_channel/`, venv is `.venv` unless noted. **Use the skill** as the entry
point where one exists — it owns the detail. The table below is the common path; **`.claude/README.md`
is the full index** of all 30 skills, 8 agents and 2 hooks and how work routes between them.

| Stage | Script | Skill / agent |
|---|---|---|
| Generation | `run_full_generation.py`, `ace15.py` (`.venv-ace15`), `name_tracks.py` | **`generate-tracks`**, **`write-lyrics`**, **`craft-music-prompt`** |
| Quality gate | `quality.py`, `quality_gate.py` — per-genre `pq_floor`, `--target N` loop; **the CODE is authoritative** | **`generate-tracks`** |
| Remix / inspiration | `remix.py` (`.venv-baker`) | **`remix-songs`** |
| New genre | `training/` — dataset build + LoRA train | **`new-genre`**, `genre-initiator` agent |
| Image / cover | `gen_image.py` → `art.py`, `cover_art.py` | **`generate-image`**, **`create-cover-art`**, **`character-scenarios`**, **`craft-image-prompt`** |
| Characters | — | **`create-character`**, `scenario-scout` + `image-validator` agents |
| Mastering | `master_tracklist.py`, `mastering/` — grader + auto loop | **`master-tracklist`**, `auto-master` agent |
| Animation | `animate_cover.py`, `clip_to_short.py`, `interpolate.py` | `animation-scout`/`-validator`/`-fixer` agents, **`inspect-video`**, **`salvage-clip`**, **`animate-dance-short`** |
| Video compile | `build_idle_video.py`, `brand_intro.py` | **`compose-video`**, **`compile-video`**, **`pick-short-music`**, `video-compositor` agent |
| Metadata + upload | `metadata.py`, `youtube_upload.py` | **`youtube-metadata`**, **`youtube-upload`**, **`caption-character-short`** |
| Full flow | `run_full_flow.py` (`--mode prepare` / `--mode assemble`) | **`full-flow`** |

Depth: engines/profiles/duration/quality → `docs/ENGINE_NOTES.md` · mastering →
`docs/MASTERING_PLAYBOOK.md`, `docs/mastering/STUDIO_MASTER_PLAN.md` · animation → `docs/ANIMATION.md`,
`docs/ANIMATION_PRINCIPLES.md`, `docs/SHORTS_ANIMATION_PLAYBOOK.md` · brand identity → `docs/BRAND.md`
· characters → `docs/characters/CHARACTER_PLAYBOOK.md` · genres → `docs/NEW_GENRE_PLAYBOOK.md`
· metadata/growth → `docs/improver/`.

## Hard rules

- **NEVER use C: for project I/O — EVERYTHING lives on D:, temp/scratch included.** Caches are pinned
  to D:/E: NVMe by `src/music_channel/cache_env.py` (**import BEFORE any torch/transformers — import
  order is load-bearing**) + the inline guard atop `src/music_channel/clap_util.py`.
  `TEMP`/`TMP`/`TMPDIR` → `D:\ai-music\tmp` in `.claude/settings.json`; agents write intermediates to
  a **D: `$OUT`** dir, never the C: task scratchpad; throwaway scripts go under `D:\ai-music\tmp`.
  `output/` is a junction to `D:\ai-music\yt-workspace\*` — never `rm` it and recreate a real dir on C:.
- **Always CHECK the GPU before any GPU job** (`nvidia-smi --query-gpu=memory.used,memory.total,utilization.gpu --format=csv,noheader`)
  — **don't ASSUME it's occupied**: this session often runs in the cloud, leaving the 16 GB free, and
  if free you run the job foreground. Image gen always dispatches through **`gen_image.py`** (unload →
  generate → reload). Busy → re-check after ~5 min rather than forcing it; never overlap two model
  loads. Long jobs run in the background — never block on a sleep/poll loop.
  → `docs/ENGINE_NOTES.md` § GPU serialization + running long jobs
- **Text is written by the agent (Claude Code) — no local text LLM.** Lyrics, track names and the
  YouTube blurb come from the driving agent: lyrics via `ace15.py --lyrics-file`, blurb via
  `metadata.py --blurb-file`, names from the agent's lyric titles — put a `=== TITLES ===` block
  above `=== LYRICS ===` in the lyrics file and they flow to `name_tracks.py` (else its fallback).
- **Pre-video mastering is MANDATORY** — master every tracklist track in place before compiling ANY
  video (`master_tracklist.py`, wired into `--mode assemble`). **Mastering is polish, not repair:**
  a harsh/"off" take is a GENERATION problem — regenerate, don't master.
- **YouTube uploads default to `--privacy private`**, synthetic-media disclosure defaults **ON**, and
  nothing publishes before the user reviews it.
- **Mix video = `compose-video` §A** (plain full-frame cover — the current standard, driven by the
  `video-compositor` agent); **`compile-video`/`build_idle_video.py` is ONLY the windowed-frame
  variant**. Either way **NEVER `video.py`** for a shipping mix — it's the plain-still experiment
  path, and `run_full_flow.py` reaches it ONLY behind an explicit `--still-video` (its `_finish`
  otherwise stops at the cover and hands off). **Full mix videos are
  STATIC** — no zoom/EQ/overlays; the ONE exception is the `SUB WAVE TRACKS` brand intro over the
  first ~12 s (mix videos only, NEVER Shorts). **The cover is the full girl image, clean by default**
  — layered effects opt-in, never baked unprompted. **Every video folder MUST have a `BUILD_LOG.md`.**
- **Song length is PER-GENRE**, from measured reference tracks. **The live ranges are in
  `config/genres/*.yaml`** (`length_range_sec` / `vocal_length_range_sec`) — that YAML is the only
  source, don't copy the numbers into docs. Enforced by `ace15.py --bound-length`; vocal length is
  COUNTED from the agent's lyrics; a genre's `structure:` block drives the instrumental arc.
  → `docs/ENGINE_NOTES.md` § Duration for the constants and the arc rules.
- **Housekeeping:** delete intermediates at every stage (frames, segment clips, window-tracks, unused
  pool renders, logs) — the 4K/video stages make GBs; keep only deliverables. **Clear only what THIS
  run created** — never sweep pre-existing files from another session without checking.
- **No duplicate scripts.** Before writing ANY new script or skill, check whether `ace15.py`,
  `run_full_generation.py`, `run_full_flow.py` or an existing skill already covers it, or would with a
  small flag. **Prefer a flag on the existing script over a parallel one** (user has corrected this
  twice; `generate_all.py` was the mistake — the right move was `ace15.py --count N`).
