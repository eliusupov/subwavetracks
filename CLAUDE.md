# CLAUDE.md

## Behavioral Guidelines

- **Response style:** when reporting information to me, be extremely concise and sacrifice grammar for the sake of concision.
- **Think first:** state assumptions, surface tradeoffs, ask when unclear.
- **Simplicity:** minimum code, no speculative features, no unasked-for abstractions.
- **Surgical:** touch only what the task requires; remove only orphans YOUR changes create.
- **Verifiable:** define success criteria before starting; loop until met.
- **Ask before big/long moves:** pause for the user before a rebuild, a reversal of a prior decision,
  throwing away done work, or a ~1 hr+ GPU run — and clarify the ambiguous spec points FIRST (sweep
  bounds, stop condition, which targets, fixed vs random seed). "Be autonomous" ≠ don't clarify.
- **Sync docs on verified work:** when a change is verified, update every context file that already
  describes it (CLAUDE.md, skills, docs) in the same turn — mandatory, no asking.
- **Closing checkpoint:** once work is confirmed done, ask two questions — document it? automate it?

---

## Project: YouTube Music Video Generation

Fully-local pipeline: generate music → AI cover art → compile MP4 → upload YouTube.
SA3 drives instrumentals, ACE-Step 1.5 drives vocals, behind one orchestrator.
Hardware: **RTX 4080 SUPER 16 GB**. No paid APIs.

**Detailed references** (CLAUDE.md is the lean map — depth lives in these):
- Autonomous end-to-end runbook (genre→girl→gen→fork→master→video→shorts→review), genre-agnostic + per-genre addons → **`docs/FULL_PROCESS.md`**, **`docs/genres/<genre>.md`**
- Engine params, sound profiles, image-gen → **`docs/ENGINE_NOTES.md`**
- Pre-video + per-song mastering → **`docs/MASTERING_PLAYBOOK.md`**, **`Mastering/README.md`**; STUDIO-QUALITY/release system (shape-match to commercial curve, density chain for clean loud, soft-score optimizer + warm live-tuning session) → **`Mastering/STUDIO_MASTER_PLAN.md`**, **`docs/improver/MASTERING_TODO.md`**
- Character animation → **`animation-scout`** (motion plan + prompt) + **`animation-validator`** (QC verdict) + **`animation-fixer`** (salvage/re-roll → keeper) agents, **`docs/ANIMATION.md`**
- Motion realism / humanizing a clip (the craft: easing, weight, moving holds, gravity) → **`docs/ANIMATION_PRINCIPLES.md`**
- Dance Shorts → **`docs/SHORTS_ANIMATION_PLAYBOOK.md`**, **`docs/SHORTS_CAMERA_SCENARIOS.md`**
- New genres → **`genre-initiator/NEW_GENRE_PLAYBOOK.md`**; characters → **`characters/CHARACTER_PLAYBOOK.md`**
- Process gaps we found & fixed (QC motion/shimmer gates, 4K-last, pick-short-music, Shorts metadata voice) → **`docs/PROCESS_GAPS.md`**
- City Pop volume flow (genre = **city pop + mallsoft**, base vaporwave dropped; LoRA 0.3, temp 0.4; cover = girl image only) → **`docs/genres/citypop.md`** (addon)

### ⭐ Brand focus — the girls + the music

**The brand is the cover girls and the music — that's the whole strategy.** Anyone can post AI
DnB; this channel is different because each volume is *fronted by a recurring, named character
girl* with her own look, personality, and voice. **Great music is the product; the girls are how
people find, remember, and return to it.** Optimize every decision (covers, titles, thumbnails,
metadata, animation, naming) for *both*.

- Each girl lives in `characters/<name>.md` — single source of truth for `image_tags`, `dj_voice`,
  `name`, `hashtags`, **and her locked render recipe** (LoRA path/scale, CFG, steps/sampler,
  trigger, UNet-only load). **READ her sheet BEFORE rendering, animating, or writing copy** — her
  recipe is per-character and load-bearing (Mira = `bwtgirl` LoRA UNet-only @ 1.5, CFG 7, 50 steps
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
- **NEVER use C: for project I/O — EVERYTHING lives on D: (incl. temp/scratch)** — all caches pinned to D:/E: NVMe,
  enforced via `src/music_channel/cache_env.py` (import BEFORE any torch/transformers) + inline guard atop
  `src/music_channel/clap_util.py`. **Import order is load-bearing.** This includes **temporary/working files**:
  `TEMP`/`TMP`/`TMPDIR` are set to `D:\ai-music\tmp` in `.claude/settings.json` (so subprocess/tempfile scratch is on
  D:), agents write intermediates to a **D: `$OUT`** dir (never the C: task scratchpad — see `auto-master.md`), and
  the driving agent's own throwaway scripts/data go under `D:\ai-music\tmp`, NOT `C:\...\AppData\Local\Temp` (user
  2026-07-03: "everything in this project uses DISC D for everything").
- Model caches: SA3 → `D:\ai-music\hf-cache`; ACE 1.5 → `D:\ai-music\ACE-Step-1.5\checkpoints`.
- Workspace data lives on D:, junctioned into the repo: `output/` → `D:\ai-music\yt-workspace\*`.
  Don't `rm` and recreate as real dirs on C:.
- `.env` (gitignored): `HF_TOKEN`, `HF_HOME`, `PIP_CACHE_DIR=D:\ai-music\pip-cache`.
- **Text is written by the agent (Claude Code) — no local text LLM.** Lyrics, track names, and the
  YouTube description blurb are written by the driving agent and fed to the scripts: vocal lyrics via
  `ace15.py --lyrics-file`, the blurb via `metadata.py --blurb-file`, names from the agent's lyric
  titles (else a deterministic vibe+seed fallback in `name_tracks.py`).
- **GPU contention:** **always CHECK the GPU before any GPU job** (`nvidia-smi
  --query-gpu=memory.used,memory.total,utilization.gpu --format=csv,noheader`) — **don't ASSUME it's
  occupied** (this Claude session often runs in the cloud, leaving the 16 GB free; if free, run the
  GPU job foreground). If another model (e.g. a chat model) is resident and can't co-fit `art.py` on
  16 GB, image gen runs detached via **`gen_image.py`** (frees whatever's loaded → generate → reload).
  If the GPU is busy, **re-check after ~5 min** rather than forcing it. Logs: `output/gen_image_logs/`.
  See the **gpu-job-serialization** memory.
- **Background runs:** launch long jobs in the background and keep chatting — never block on a
  sleep/poll loop. Per status check post an ASCII bar `[████░░░░] 53%` + step/seg counts + ETA, and
  call the trailing VAE-decode/stitch tail out separately (100 % denoise ≠ mp4 written).

---

## Pipeline map

Each stage names its script, venv, and the skill that owns the detail. **Use the skill** as the
entry point where one exists.

### Generation — orchestrator + engines
```bash
PY=D:/ai-music/.venv/Scripts/python.exe
$PY src/music_channel/run_full_generation.py [--engine sa3,ace15] [--profile liquid_dnb] [--seed N]
```
`--seed` for controlled A/B only — production runs are seedless.
Generates → scores → renames raw to `_master.flac` (passthrough) → names tracks. **Audio is FLAC**
(lossless, lighter/faster than WAV) everywhere now; readers still accept legacy `.wav`. Output:
`output/YYYYMMDD_HHmmss/<engine>/` + `qc_report.md`. `baked_*` profiles (remix's inspiration
profiles) are excluded until promoted to `config/genres/`. Direct engines: `music.py` (SA3, `.venv`),
`ace15.py` (ACE, `.venv-ace15`), `name_tracks.py`. **Engine params + profiles → `docs/ENGINE_NOTES.md`.**

- **Quality** (`quality.py`): Audiobox Aesthetics — gates **PQ ≥ 6.5**, **CE ≥ 5.0** (the *"not
  broken"* floor). Skipped with `--no-score` (`--takes` prepare flow, human picks by ear);
  `--max-attempts N` for best-of-N. **"Off"/harsh output is a GENERATION problem — regenerate, don't master.**
- **Autonomous quality gate — the good/bad selector** (`quality_gate.py`, `run_full_generation.py
  --target N`): **Audiobox PQ is the ONE metric that matches the user's ear** (validated on techno; PMI/
  CE/CLAP/PAM/FAD all failed, PMI even inverted). `quality_gate.py` = per-genre **`pq_floor`**
  (most genres **7.95**, citypop 8.15, by ear; default 7.5 — the CODE is authoritative, not this
  line) + artifact veto + best-of-N leeway. `--target N` runs the
  **autonomous loop** (`run_engine_gated`, no human): PROFILE-SERIAL, regenerates until N pass/profile,
  **unlimited by default** (runs until N pass or you stop it; `--max-rounds M` is an optional cap). Two
  shapes: **instrumental/count** (`--batch B` distinct songs/cycle, count passers to N) and
  **vocal-slot** (`--vocal --lyrics-files l1,…,lN`: one DISTINCT agent-written lyric per song — the
  lyric fixes its own duration since vocal length is counted from it — each a slot re-rolled with a
  fresh seed until it clears the floor → N unique lyrics/lengths). Gates the **RAW** take (pre-master).
  **Rejects are DELETED by default** (a failed take isn't a deliverable — only the good ones survive;
  its score is logged to `qc_report.md` first); **`--keep-rejects`** preserves them for RE-CALIBRATING
  a floor by ear. **CALIBRATE the floor DOWN only for a track the user calls GOOD that was rejected —
  never to admit "decent."** See `docs/ENGINE_NOTES.md` § Autonomous quality gate.
- **ACE PMI score gate** (`ace15.py --score-min`, `pmi_score.py`): reuses ACE-Step's native "Global
  Quality Score" (PMI reward: caption 50 / lyrics 30 / metadata 20, renormalized) as a per-slot
  best-of-N gate — **default 0.4 across all profiles/genres** (user 2026-07-01), `--max-attempts 6`.
  **Instrument-aware:** instrumentals grade on caption+metadata only (lyrics+language dropped, reward
  renormalizes → caption 0.71 / metadata 0.29); vocals use the full blend. `--score-min 0` = log-only
  (keep every take). ACE-only (needs the LM audio_codes); SA3 has none. **DEAD as a quality gate for
  techno** (caption-PMI ran near-zero, globals clustered ~0.22, and it *inverted* on the user's ear —
  superseded by the PQ gate above); the `--target` loop passes `--score-min 0` to turn it off.
- **Vocals — mixed volumes:** a prepare run = **12 instrumental + 12 vocal takes** (6 ENABLED
  profiles × 4 takes/profile — pendulum is `disabled: true`, benched; last 2 sing via
  `ALLOW_VOCALS=1`, `VOCAL_TAKES=2`). **LoRA scale = each profile's own `lora.scale`**
  (default 1.0; `liquid_dnb` 0.7) — `run_engine_takes` no longer forces a per-kind scale; pass
  `--lora-scale` to override all takes. Effects **off**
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
- **The cover IS the full girl image — clean by default** (she's the brand). `run_full_flow.py` uses
  `--cover-style plain` (full image, edge-to-edge, nothing cropped/overlaid). **Don't garnish the brand
  unprompted** — no CRT/scanlines/vignette/grain/overlay/text baked by default. **Layered effects are
  opt-in, not banned:** when the user asks for one, apply it at the documented stage (compose-video
  step 4c = final overlay on the 4K loop; covers via `--cover-style crt` / framed `cover_art.py`).
- **Framed styles still exist for manual use** (`cover_art.py --style boxart|vaporwave|win98`), the flow
  just no longer reaches for them. `win98` = retro-OS media-player window (`--flair auto` picks
  classic+clean vs bios+thumb). See **`create-cover-art`** skill + **`cover/`**.

### Full-flow — `run_full_flow.py`, skill **`full-flow`**
```bash
$PY src/music_channel/run_full_flow.py --mode prepare --volume 5
# copy chosen tracks into output/<ts>/tracklist/, prefix 01/02/... for custom DJ order
$PY src/music_channel/run_full_flow.py --mode assemble --session output/<ts> --volume 5 --privacy private
```
- **prepare:** 24 candidates (12 instr + 12 vocal, 6 enabled profiles) + cover → empty `tracklist/` → stops.
- **assemble:** masters tracklist in place (mandatory, below) → frame → video → metadata → upload.
  Custom order: prefix files `NN ` (`01 sunbeam.flac`); display strips the prefix.
- **remix --url:** one-URL inspiration flow (analyze → generate → upload). Keep private.
- All modes dispatch detached. Logs: `output/full_flow_logs/`.

---

## Hard rules

- **Song length is PER-GENRE, from measured reference tracks** (user 2026-07-01 — dropped the flat
  ~4:45/3:15 coherence cap tried 2026-06-30, reverted to genre-authentic streaming/release lengths;
  judge coherence by ear per take instead). Per-profile ranges live in `config/genres/*.yaml`
  (`length_range_sec` / `vocal_length_range_sec`, falls back to `length_range_sec` when a profile sets
  none), enforced with `ace15.py --bound-length`: liquid_dnb 3:15–5:00 / vocal 3:00–4:30,
  liquid_dnb_male_pendulum (album length) 4:40–7:30 / vocal 4:30–7:00, progressive_techno 3:30–7:30,
  citypop 3:15–4:30, citypop_mallsoft 4:00–6:30. **Duration — NO structure *pools*
  (removed 2026-06-30):** instrumental takes get a **uniformly-random length** across the range
  (`profiles.duration_for`; long-bias dropped 2026-07-01). Instrumental takes render the bare
  `[Instrumental]` token **unless the genre carries a `structure:` block** — then
  `profiles.instrumental_structure` replaces it with a **canonical section skeleton**. The arc is
  **data-driven per genre** from the block's `sections:` (defaulting to the techno arc when unset);
  both share ONE big breakdown / TWO drops / NO `[Rebuild]` (the post-breakdown re-tension is just
  another `[Build]`). **Techno** = **Build→Drop→Breakdown→Build→Drop→Outro** (NO cold `[Intro]` — user
  2026-07-01: the sparse DJ mix-in is dead air for a listening channel, so open on the `[Build]`).
  **DnB** (all 3 `liquid_dnb*` profiles, research 2026-07-01) = **Intro→Build→Drop→Breakdown→Build→
  Drop→Outro** — it KEEPS a `[Intro]` because for liquid the intro is a MUSICAL signpost (the piano/
  pad/emotional theme that is the appeal), not techno's dead-air DJ mix-in. **Length does NOT add
  stages** (that was the old macro-cycle bug, over-generated breakdowns) — the duration PARAM stretches
  the arc; only a long track (> `long_track_sec`: techno/base-DnB 6 min, Pendulum album 5:30) gets ONE
  extra Breakdown→Build→Drop, capped at 2 breakdowns. ACE reads the tags as hints, so ACE arranges to a
  crafted arc instead of self-arranging blind. Techno + DnB have one (opt-in per genre; author via the
  **`structure-creator-for-genre`** skill). **Vocal length is COUNTED from the agent's lyrics** (~7 s/sung line + ~18 s/empty
  `[Intro]`/`[Instrumental]`/`[Outro]` section, clamped to range). When writing vocal lyrics the agent
  is **handed a target duration** so the count lands in range — see the **`write-lyrics`** skill.
  (Retires the earlier structure-driven duration + the "240 s is a myth" experiment.) See
  `docs/ENGINE_NOTES.md` § Duration (the constants + the shallow-yaml-merge gotcha).
- **Pre-video mastering is MANDATORY** before compiling ANY video — master every tracklist track in
  place. `src/music_channel/master_tracklist.py` (`.venv`), wired into `--mode assemble`. Fixes the
  ACE/SA3 harsh-highs resonance, applies tone, levels to −12 LUFS. **Mastering is polish, not
  repair** — a take that stays harsh needs regeneration. Skill: **`master-tracklist`**; per-song
  autonomous path: **`auto-master` agent**. Detail → `docs/MASTERING_PLAYBOOK.md`.
- **Video = `build_idle_video.py`** via the **`compile-video`** skill (animated idle cover; 4K H.265
  + AAC 320k). NOT `video.py` (plain still, experiments only). **Every video folder MUST have a
  `BUILD_LOG.md`** (tracks, animation clips, command, output file, YouTube IDs, issues) — it's how
  we re-render without confusion.
- **Full mix videos are STATIC** — no zoom, no EQ, no overlays, EXCEPT the standard **brand intro**:
  a semi-transparent, beat-synced `SUB WAVE TRACKS` wordmark over the first ~12 s (fades in, dances to
  the beat, fades out), built by `src/music_channel/brand_intro.py` (default style **`chroma_glitch`**,
  user pick 2026-07-07), applied LAST after the 4K encode — **mix videos only, NEVER Shorts**. Prebuilt
  alpha overlays at both resolutions: `assets/branding/intro/chroma_glitch_{1080p,4k}.mov`. All other
  effects remain Shorts-only. See the `compose-video` skill step 6.
- **YouTube uploads default to `--privacy private`.** `youtube_upload.py` (OAuth2 full `youtube`
  scope, `client_secret.json`/`token.json` gitignored). **Synthetic-media disclosure defaults ON**
  (2026-07-08: YouTube's policy lists AI-generated music as requiring disclosure; `--no-synthetic-media`
  to opt out). `--playlists "<n1>,<n2>"` auto-adds the upload to (find-or-create) playlists; citypop
  gets JP localized metadata via `--localize-ja-file` (agent writes the JP text). Skills:
  **`youtube-upload`**, **`youtube-metadata`**.
- **Metadata** (`metadata.py`): title + tracklist/timestamps + hashtags + tags; intro blurb inferred
  from the finished mix's song titles (genre name woven into its first 2 lines, still her voice).
  **Titles are keyword-first** (user 2026-07-08): `<Genre> Mix — <usecase> | <Girl>'s Mix Vol <N>`,
  use-case sampled from each genre's `usecase_pool` (seasonal-aware; brand-first fallback for profiles
  without one). `--character <name>` prepends her (genre-neutral) hashtags; `--genre <name>` forces the
  genre source when filenames lack a resolvable `[profile_seed]` (curated/renamed tracklists). Tags are
  genre-aware + use-case phrases. Full plan/results: `docs/improver/PLAN_2026-07_MUSIC_VARIETY_YT_GROWTH/`.
- **Housekeeping:** delete intermediate/cache files at every stage (frames, segment clips,
  window-tracks, logs) — the 4K/video stages generate GBs; keep only deliverables.

## Character motion (Shorts)

- **Animate a still → clip:** `animate_cover.py` (Wan 2.2 TI2V-5B I2V). **`animation-scout` agent**
  reads her sheet + the still and builds the motion brief + binding Wan prompt; the driver renders it;
  **`animation-validator` agent** QCs the pool → per-take verdict; **`animation-fixer` agent** acts on
  the verdict — salvages/re-rolls autonomously and interpolates the keeper.
  720p vertical 9:16 (720p-native; 480p chaotic). Movement = **subtle-to-moderate ONLY — aggressive
  is a HARD LIMIT** (distorts at the peak). Read her sheet first (motion fits personality).
- **Clip → dancing Short:** `clip_to_short.py` (`.venv`, edit not re-render). Skill
  **`animate-dance-short`**. Render Wan at TRUE 9:16; finish 4K via `shorts/upscale_4k.py` (NVENC).
- **QC + fix a rendered clip:** **`animation-validator` agent** QCs vs the ask (skill **`inspect-video`**,
  region-scored) → verdict; **`animation-fixer` agent** salvages a near-miss (skill **`salvage-clip`** =
  trim/stitch, no re-render) or budget-bounded re-rolls. Every clip is QC'd before use; near-misses are
  salvaged before a re-roll.
- **Composite the videos:** skill **`compose-video`** does the actual composition (BOTH the mix video —
  full-frame idle cover from the QC-passed/salvaged keepers, idle schedule, **realism-touched-up motion**,
  **clean by default (layered effects opt-in, applied last)**, **stretch-to-fill / no crop**, **60 fps**
  (RIFE via `interpolate.py`), 4K H.265 — AND the
  Shorts, true 9:16 via `clip_to_short.py`/`animate-dance-short`, also 60 fps). **A Short's music is picked
  FIRST and drives the comp** — skill **`pick-short-music`** analyzes the mix's mastered tracklist for the
  ad-worthy track + beat-aligned hook (the Short = a teaser for the mix); a silent Short isn't final. The **`video-compositor`
  agent** drives it: takes the ask + the passed clip locations, **realism-touches-up + A/Bs each beat vs
  the original** (keeps the more realistic), composes, then **QCs the OUTPUT** (`inspect-video` +
  `motion_qc.py`) vs the ask and re-composes if it fails. The windowed boxart build stays
  **`compile-video`**/`build_idle_video.py`.
- Detail → `docs/ANIMATION.md`, `docs/SHORTS_ANIMATION_PLAYBOOK.md`, `docs/SHORTS_CAMERA_SCENARIOS.md`.
