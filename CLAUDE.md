# CLAUDE.md

## Behavioral Guidelines

- **Think first:** state assumptions, surface tradeoffs, ask when unclear.
- **Simplicity:** minimum code, no speculative features, no unasked-for abstractions.
- **Surgical:** touch only what the task requires; remove only orphans YOUR changes create.
- **Verifiable:** define success criteria before starting; loop until met.

---

## Project: YouTube Music Video Generation

Fully-local pipeline: generate music → AI cover art → compile MP4 → upload YouTube.
SA3 drives instrumentals, ACE-Step 1.5 drives vocals, behind one orchestrator.
Hardware: **RTX 4080 SUPER 16 GB**. No paid APIs.

**Detailed references** (CLAUDE.md is the lean map — depth lives in these):
- Engine params, sound profiles, image-gen → **`docs/ENGINE_NOTES.md`**
- Pre-video + per-song mastering → **`MASTERING_PLAYBOOK.md`**, **`Mastering/README.md`**
- Character animation → **`animate-character` skill**, **`ANIMATION.md`**
- Dance Shorts → **`SHORTS_ANIMATION_PLAYBOOK.md`**, **`SHORTS_CAMERA_SCENARIOS.md`**
- New genres → **`genre-initiator/NEW_GENRE_PLAYBOOK.md`**; characters → **`characters/CHARACTER_PLAYBOOK.md`**
- Vaporwave volume flow (locked: LoRA 0.7, temp 0.2, 20 vocal + 20 instr/profile) → **`docs/VAPORWAVE_FLOW.md`**

### ⭐ Brand focus — the girls + the music

**The brand is the cover girls and the music — that's the whole strategy.** Anyone can post AI
DnB; this channel is different because each volume is *fronted by a recurring, named character
girl* with her own look, personality, and voice. **Great music is the product; the girls are how
people find, remember, and return to it.** Optimize every decision (covers, titles, thumbnails,
metadata, animation, naming) for *both*.

- Each girl lives in `characters/<name>.md` — single source of truth for `image_tags`, `dj_voice`,
  `name`, `hashtags`, **and her locked render recipe** (LoRA path/scale, CFG, steps/sampler,
  trigger, UNet-only load). **READ her sheet BEFORE rendering, animating, or writing copy** — her
  recipe is per-character and load-bearing (Mira = `bwtgirl` LoRA UNet-only @ 1.0, CFG 7, 50 steps
  DPM++ Karras).
- Render a girl on-recipe with **`gen_image.py --engine wai --character <name>`** (reads her sheet,
  loads HER LoRA UNet-only at her scale + CFG/steps). ⚠️ Bare `art.py --engine wai` *without*
  `--character` is **off-recipe** (hardcodes CFG 8, loads no character LoRA).
- **Per-girl hashtags** brand each video to her: `hashtags: <slug>, <slug>smix` (Mira → `#mira
  #mirasmix`). `metadata.py --character <name>` prepends them ahead of genre tags; `run_full_flow.py
  --character <name>` plumbs it through. Slug = lowercase alphanumeric only.
- **Every girl is a little flirty, SCALED to her personality** — each sheet documents a
  `### Flirtiness` level (subtle/moderate/overt); it flows into every render/animation/caption at
  her level, never bolted on uniformly. Mira = subtle/low–moderate.

### Environment (venvs on D:)

| venv | Interpreter | Purpose |
|------|-------------|---------|
| `D:\ai-music\.venv` | `…\.venv\Scripts\python.exe` | SA3 instrumental + naming + image gen |
| `D:\ai-music\.venv-ace15` | `…\.venv-ace15\Scripts\python.exe` | ACE-Step 1.5 vocals (`pt` backend) |
| `D:\ai-music\.venv-baker` | `…\.venv-baker\Scripts\python.exe` | CLAP/librosa (remix, CLAP scores, annotation) |

Other venvs: `.venv-matchering` (per-song Ozone/RX mastering), `.venv-demucs` (stem rebalance).

- **CRITICAL — never cross-install:** `.venv` torch 2.7.1+cu126; `.venv-ace15` torch 2.7.1+cu128.
- **NEVER use C: for project I/O** — all caches pinned to D:/E: NVMe, enforced via
  `src/music_channel/cache_env.py` (import BEFORE any torch/transformers) + inline guard atop
  `src/music_channel/clap_util.py`. **Import order is load-bearing.**
- Model caches: SA3 → `D:\ai-music\hf-cache`; ACE 1.5 → `D:\ai-music\ACE-Step-1.5\checkpoints`.
- Workspace data lives on D:, junctioned into the repo: `output/` → `D:\ai-music\yt-workspace\*`.
  Don't `rm` and recreate as real dirs on C:.
- `.env` (gitignored): `HF_TOKEN`, `HF_HOME`, `PIP_CACHE_DIR=D:\ai-music\pip-cache`.
- **Text LLM:** LM Studio serves `qwen3.6-35b-a3b-uncensored-hauhaucs-aggressive` (`QWOPUS` /
  `DEFAULT_MODEL` — lyrics, naming, metadata; ~19.6 GB, MoE-CPU-offload to fit 16 GB; load is
  fragile, **verify it loaded**); fallback `google/gemma-4-e4b` on `http://localhost:1234`.
- **GPU contention:** the Claude Code model (~15.9 GB) and `art.py` can't both fit 16 GB, so image
  gen runs detached via **`gen_image.py`** (unload LLM → generate → reload). Logs:
  `output/gen_image_logs/`.

---

## Pipeline map

Each stage names its script, venv, and the skill that owns the detail. **Use the skill** as the
entry point where one exists.

### Generation — orchestrator + engines
```bash
PY=D:/ai-music/.venv/Scripts/python.exe
$PY src/music_channel/run_full_generation.py [--engine sa3,ace15] [--profile liquid_dnb] [--seed N]
```
Generates → scores → renames raw to `_master.wav` (passthrough) → names tracks. Output:
`output/YYYYMMDD_HHmmss/<engine>/` + `qc_report.md`. `baked_*` profiles (remix's inspiration
profiles) are excluded until promoted to `config/genres/`. Direct engines: `music.py` (SA3, `.venv`),
`ace15.py` (ACE, `.venv-ace15`), `name_tracks.py`. **Engine params + profiles → `docs/ENGINE_NOTES.md`.**

- **Quality** (`quality.py`): Audiobox Aesthetics — gates **PQ ≥ 6.5**, **CE ≥ 5.0**. Skipped with
  `--no-score` (`--takes` prepare flow, human picks by ear); `--max-attempts N` for best-of-N.
  **"Off"/harsh output is a GENERATION problem — regenerate, don't master.**
- **Vocals — mixed volumes:** a prepare run = **14 instrumental @ LoRA 0.35 + 14 vocal @ LoRA 0.4**
  (4 takes/profile; last 2 sing via `ALLOW_VOCALS=1`, `VOCAL_TAKES=2`). Effects **off**
  (`ENABLE_EFFECTS=False`; `EFFECTS=1` to re-enable). Skills: **`generate-tracks`**, **`write-lyrics`**.

### Remix / inspiration — `remix.py` (`.venv-baker`), skill **`remix-songs`**
Makes NEW original DnB from a profile or INSPIRED BY an input song/URL (analyze style → derived
`baked_*` profile → generate with fresh lyrics; **no source audio in output → copyright-safe**).
Workspace under `output/remix/`. Multi-source: `remix.py --input xN` → `build_combined_report.py`
→ `run_full_flow --reuse-report` (use `PYTHONUTF8=1`).

### New genre — `genre-initiator/`, skill **`new-genre`** / `genre-initiator` agent
RESEARCH first (WebSearch, mandatory) → intake → profile + 2–3 forks → dataset → annotate → ACE
preprocess → train (~1 hr) → wire LoRA → validate. First genre: **vaporwave** (validated).

### Image / cover — `art.py`, `cover_art.py`, `auto_cover.py` (`.venv`)
Skills: **`generate-image`**, **`create-cover-art`**, **`character-scenarios`**, **`craft-image-prompt`**.
Always dispatch through `gen_image.py`. **Detail → `docs/ENGINE_NOTES.md`.**
- **Cover frame styles** (`cover_art.py --style`): `boxart` (default), `vaporwave`, `win98` (retro-OS
  media-player window). `run_full_flow.py --cover-style win98` auto-picks the fits-the-image preset
  (fixed = classic+clean / thumb = bios+thumb); works for DnB + vaporwave. **NEVER overlay anything on
  the cover girl's image** (she's the brand). See **`create-cover-art`** skill + **`cover/`**.

### Full-flow — `run_full_flow.py`, skill **`full-flow`**
```bash
$PY src/music_channel/run_full_flow.py --mode prepare --volume 5
# copy chosen tracks into output/<ts>/tracklist/, prefix 01/02/... for custom DJ order
$PY src/music_channel/run_full_flow.py --mode assemble --session output/<ts> --volume 5 --privacy private
```
- **prepare:** 28 candidates (14 instr + 14 vocal) + cover → empty `tracklist/` → stops.
- **assemble:** masters tracklist in place (mandatory, below) → frame → video → metadata → upload.
  Custom order: prefix files `NN ` (`01 sunbeam.wav`); display strips the prefix.
- **remix --url:** one-URL inspiration flow (analyze → generate → upload). Keep private.
- All modes dispatch detached. Logs: `output/full_flow_logs/`.

---

## Hard rules

- **Pre-video mastering is MANDATORY** before compiling ANY video — master every tracklist track in
  place. `src/music_channel/master_tracklist.py` (`.venv`), wired into `--mode assemble`. Fixes the
  ACE/SA3 harsh-highs resonance, applies tone, levels to −12 LUFS. **Mastering is polish, not
  repair** — a take that stays harsh needs regeneration. Skill: **`master-tracklist`**; per-song
  by-ear/autonomous path: **`master-music`** / **`auto-master` agent**. Detail → `MASTERING_PLAYBOOK.md`.
- **Video = `build_idle_video.py`** via the **`compile-video`** skill (animated idle cover; 4K H.265
  + AAC 320k). NOT `video.py` (plain still, experiments only). **Every video folder MUST have a
  `BUILD_LOG.md`** (tracks, animation clips, command, output file, YouTube IDs, issues) — it's how
  we re-render without confusion.
- **Full mix videos are STATIC** — no zoom, no EQ, no overlays. Effects are Shorts-only.
- **YouTube uploads default to `--privacy private`.** `youtube_upload.py` (OAuth2,
  `client_secret.json`/`token.json` gitignored). Skills: **`youtube-upload`**, **`youtube-metadata`**.
- **Metadata** (`metadata.py`): title + tracklist/timestamps + hashtags + tags; intro blurb inferred
  from the finished mix's song titles. `--character <name>` prepends her hashtags.
- **Housekeeping:** delete intermediate/cache files at every stage (frames, segment clips,
  window-tracks, logs) — the 4K/video stages generate GBs; keep only deliverables.

## Character motion (Shorts)

- **Animate a still → clip:** `animate_cover.py` (Wan 2.2 TI2V-5B I2V). Skill **`animate-character`**.
  720p vertical 9:16 (720p-native; 480p chaotic). Movement = **subtle-to-moderate ONLY — aggressive
  is a HARD LIMIT** (distorts at the peak). Read her sheet first (motion fits personality).
- **Clip → dancing Short:** `clip_to_short.py` (`.venv`, edit not re-render). Skill
  **`animate-dance-short`**. Render Wan at TRUE 9:16; finish 4K via `shorts/upscale_4k.py` (NVENC).
- Detail → `ANIMATION.md`, `SHORTS_ANIMATION_PLAYBOOK.md`, `SHORTS_CAMERA_SCENARIOS.md`.
