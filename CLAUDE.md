# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

> **Status:** Three generation engines (instrumental + two vocal) behind one
> orchestrator; mastering + naming always run. See `PLAN.md` for the phased roadmap
> and **`PROGRESS.md` for current state / resume-here**.

---

## Behavioral Guidelines

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

### 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:

- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

### 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

### 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:

- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:

- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

### 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:

- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan, each step with a verify check.

---

## Project: YouTube Music Video Generation

Local, fully-offline pipeline that generates music, pairs it with AI background art,
compiles to MP4, and (later) uploads to YouTube. All generation runs **locally on an
NVIDIA RTX 4080 SUPER (16 GB)** — no paid APIs. **Three engines now run behind one
orchestrator: SA3 (instrumental), ACE-Step 1.5 (sung vocals) and YuE (sung vocals).**
Pick one or all per run; the worse-sounding engines get pruned later.

### CRITICAL: environment layout (venvs on disk D)

Heavy data lives on **`D:\ai-music\`** (fast NVMe); source stays here on C. There are
isolated virtualenvs because the model stacks have conflicting pinned deps — never
install one into another:

| venv                      | Python interpreter                           | Purpose                                                 | Status                       |
| ------------------------- | -------------------------------------------- | ------------------------------------------------------- | ---------------------------- |
| `D:\ai-music\.venv`       | `D:\ai-music\.venv\Scripts\python.exe`       | **Stable Audio 3** (instrumental) + mastering/naming    | ✅ active                    |
| `D:\ai-music\.venv-ace15` | `D:\ai-music\.venv-ace15\Scripts\python.exe` | **ACE-Step 1.5** sung vocals (`ace15.py`, `pt` backend) | ✅ active                    |
| `D:\ai-music\.venv-yue`   | `D:\ai-music\.venv-yue\Scripts\python.exe`   | **YuE** (exllamav2) sung vocals (`yue.py`)              | ✅ active                    |
| `D:\ai-music\.venv-ace`   | `D:\ai-music\.venv-ace\Scripts\python.exe`   | **ACE-Step v1** vocals + **Demucs**                     | ⏸ parked (superseded by 1.5) |

- **CRITICAL — torch pins differ per venv, never cross-install:** `.venv` torch 2.7.1+cu126;
  `.venv-ace15` torch 2.7.1+cu128; `.venv-yue` torch 2.6.0+cu124 (and `torchaudio` MUST be
  pinned `2.6.0+cu124` to match — an unpinned torchaudio pulls 2.11 → `WinError 127`).
- ACE-Step 1.5 needs **no vllm/nano-vllm**: use the pure-PyTorch LM backend (`backend="pt"`).
- Model caches: SA3 → `D:\ai-music\hf-cache` (`HF_HOME` in `.env`); ACE 1.5 → the repo's
  `D:\ai-music\ACE-Step-1.5\checkpoints`; YuE exl2 models → `D:\ai-music\yue-models`
  (stage1 6.0bpw + stage2 8.0bpw). FFmpeg **shared** DLLs at `D:\ai-music\ffmpeg-shared`.
- pip installs use `PIP_CACHE_DIR=D:\ai-music\pip-cache` — a **persistent user env var**
  (`setx`, 2026-06-17; not just a convention, it was previously undocumented-as-unset and
  pip was silently filling `C:\Users\...\AppData\Local\pip\Cache` instead). Open a fresh
  shell after a first-time setup for `setx` to take effect.
- **NEVER use the C: drive for this project's I/O** — C: is the Windows disk and pegs at
  100% activity while the D:/E: NVMe SSDs sit idle. All caches are pinned to NVMe:
  `HF_HOME`/`HF_HUB_CACHE`/`TORCH_HOME` → `D:`, `TORCHINDUCTOR_CACHE_DIR`/`TRITON_CACHE_DIR`
  → `E:`. These are set as **user env vars** AND hard-defaulted in code via
  `src/music_channel/cache_env.py` (imported first by `music.py`/`ace15.py`/`yue.py`) and an
  inline block atop `profile_baker/clap_util.py` — because the engine venvs don't load `.env`
  and CLAP's roberta text branch was leaking to `C:\Users\...\.cache`. Import `cache_env`
  (or the inline guard) BEFORE any torch/transformers/laion_clap import — `quality.py` had
  this backwards (`import torch`/`torchaudio` before `cache_env`) until fixed 2026-06-17;
  double-check this ordering in any new script that imports a model library.
- **Workspace data lives on D:, junctioned back into the repo** (transparent to all code):
  `profile_baker/{refs,candidates,reports}` and `output/` are NTFS junctions →
  `D:\ai-music\yt-workspace\*`. Don't `rm` and recreate these as real dirs on C:.
- `.env` (gitignored) holds `HF_TOKEN` (SA3 is gated) and `HF_HOME`.
- FFmpeg via winget; on a fresh shell it's on PATH, else at
  `C:\Users\elius\AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe`.
- **LLM (track names / lyrics):** your local **LM Studio** serves `google/gemma-4-e4b`
  on `http://localhost:1234`. Scripts call it over HTTP and unload it when done.
- **LLM serving Claude Code itself (`qwen3.6-35b-a3b-mtp`, 15.86 GB) contends with
  `art.py`'s image model for the 4080's 16 GB** — unloading it kills the current Claude
  Code session mid-turn, so any image gen needs unload → generate → reload to run
  **detached** from the calling session. `art.py` has two selectable engines (`--engine
  flux|sdxl`, default `flux`), both finished with a Real-ESRGAN x4 upscale pass — see
  "Image generation — dual engine + upscale" below.
  `src/music_channel/gen_image.py --prompt "..." --out path.png [--seed N] [--engine flux|sdxl]`
  handles the unload/reload: it registers + fires a one-shot Windows Task Scheduler task
  (the only mechanism that survives both the job-object sandboxing Claude Code's tool
  subprocesses AND the session dying) and returns immediately — the session loses its
  model ~1s later, the detached task finishes the unload/`art.py`/reload on its own in
  the background (~30-45s, longer for `flux`), logging to `output/gen_image_logs/<task>.log`,
  self-deleting when done. See the `lmstudio-gpu-management` memory for why naive
  `start /min`/`&` backgrounding failed. Repeat `--prompt`/`--out` (1:1, optionally
  `--seed`) to batch several images through one LM Studio unload/reload cycle; `art.py`
  itself also accepts repeated `--prompt`/`--out` and loads its diffusion model only
  ONCE for the whole batch (loading the transformer/T5 or base+refiner from disk
  dominates per-image cost far more than the actual denoising steps), so `gen_image.py`
  now forwards a batch as a single `art.py` call instead of one per image; `--engine`
  applies to the whole batch. **Multi-image batches are TWO-PHASE on purpose**
  (2026-06-18): the generator (flux/sdxl) and the Real-ESRGAN x4 upscaler can't co-reside
  in 16GB — together they peak ~15.7GB and thrash, which stalled early naive batch
  attempts *indefinitely* (no crash, no log — just a frozen process). So `art.py` phase 1
  loads the generator once and renders every raw image **one-by-one** (model resident, no
  reload between images — the slow part you pay for once); phase 2 frees the generator,
  then upscales + saves each (raw PILs wait in CPU RAM between phases). The single-image
  path (`generate()`, used by `cover_art.py`) likewise frees the generator before
  upscaling. See the `generate-image` skill, and the `craft-image-prompt` skill for
  turning a rough idea into the actual `--prompt`/`--art-prompt` text before calling it.
- **`gen_image.py`/`art.py` apply no content judgment — they render whatever prompt string
  they're given.** That judgment normally happens in the Claude Code turn that decides to
  call them; invoking the scripts directly (own terminal, another tool, a "local model")
  skips it entirely.

---

## Running the generation pipeline

The pipeline is **multi-engine** with **quality control**: for each profile an engine
generates → `master.py` masters (always) → `quality.py` **scores** the take → if it fails
the gate the orchestrator **regenerates** (fresh seed) up to `--max-attempts`, keeping the
best-scoring take → `name_tracks.py` names the survivors. Every run writes a **timestamped
session folder `output/YYYYMMDD_HHmmss/`**, split per engine: `output/<ts>/<engine>/...`,
plus a per-session `qc_report.md` logging every take's scores.
The orchestrator (`run_full_generation.py`) is **driven with the `.venv` interpreter**
but shells out to each engine's own venv (they have conflicting deps).

| engine  | venv          | output       | sings?           |
| ------- | ------------- | ------------ | ---------------- |
| `sa3`   | `.venv`       | instrumental | no               |
| `ace15` | `.venv-ace15` | full song    | yes (incl. male) |
| `yue`   | `.venv-yue`   | full song    | yes              |

### Orchestrator (recommended)

```bash
PY=D:/ai-music/.venv/Scripts/python.exe

# everything — all engines × all profiles
$PY src/music_channel/run_full_generation.py
# one engine
$PY src/music_channel/run_full_generation.py --engine ace15
# pick engines (comma list) and profiles (repeatable); pin a seed
$PY src/music_channel/run_full_generation.py --engine sa3,ace15 \
    --profile liquid_dnb --profile more_melody --seed 12345
```

For each selected engine it makes `output/<ts>/<engine>/`, generates the profiles,
masters each (deleting the raw), **scores each take and regenerates failures** (best-of-N,
`--max-attempts N`, default 3; `--min-pq`/`--min-ce` tighten the gate), then names the
kept tracks (`track_names.md` per engine) and writes `qc_report.md`.
Self-contained: auto-starts LM Studio and loads/unloads Gemma for lyrics + naming.
Vocal engines load their model **once per call** for all profiles; SA3 is per-profile.
`baked_*` profiles live in `profile_baker/baked_profiles/`, not `config/genres/`, so this
default profile glob never picks them up — they stay out of the orchestrator until a
human listens and promotes a winner by copying it into `config/genres/` (see Profile
Baker below).

### Quality control — "listen" and score, then regenerate (2026-06-17)

AI music sounds "off" at the **generation** stage (smeared transients, watery highs,
incoherent structure, unstable vocals) — **mastering can't fix that**. So the fix is
generate-many → score → keep the best / regenerate the failures. `src/music_channel/quality.py`
(runs under `.venv`) is the scorer:

- **Perceptual:** **Meta Audiobox Aesthetics** (`pip install audiobox_aesthetics`, no-reference,
  MOS-correlated). Gates on **PQ** (Production Quality — catches the "off"/artifact sound) and
  **CE** (Content Enjoyment); PC/CU logged only. CLI: `python quality.py <wav> [--json]`.
- **Sanity:** finite + audible (no clip gate — the mastered take is already TP-limited).
- **Thresholds** `PQ_MIN=6.5`, `CE_MIN=5.0` (constants atop `quality.py`). CALIBRATION: real pro
  DnB scores PQ ~7.0–7.9 / CE ~6.7–7.4; noise PQ 4.76 / CE 2.06; a pro-level gate would reject
  every AI take → endless regen, so the bar sits between. **Re-tune once real AI takes exist**
  (`qc_report.md` logs every take's scores for this). `MAX_ATTEMPTS` is finite so a profile that
  never passes still ships its best take.

This is distinct from `profile_baker/score.py` (CLAP genre-fit + librosa anti-boring battery),
which needs a reference `analysis.json`; `quality.py` is reference-free so it gates any profile.

### One engine directly (same `Wrote <path>` contract for all three)

```bash
# SA3 (instrumental).  Seed is positional.
D:/ai-music/.venv/Scripts/python.exe        src/music_channel/music.py  liquid_dnb [seed] [--out-dir DIR]
# ACE-Step 1.5 (vocals). One or more profiles; --seed.
D:/ai-music/.venv-ace15/Scripts/python.exe  src/music_channel/ace15.py  liquid_dnb [more...] [--seed N] [--out-dir DIR]
# YuE (vocals). One or more profiles; --seed.  Slowest engine.
D:/ai-music/.venv-yue/Scripts/python.exe    src/music_channel/yue.py    liquid_dnb [more...] [--seed N] [--out-dir DIR]
#    all -> DIR/<profile>_<seed>.wav

# Master any wav (engine-agnostic; runs fine under .venv). Then name a folder.
D:/ai-music/.venv/Scripts/python.exe src/music_channel/master.py DIR/<profile>_<seed>.wav
# Names non-baked tracks (skips baked_*); add --baked for baker mode (names ONLY baked_*,
# with a baker_ filename prefix -> baker_track_names.md). The baker calls it with --baked.
D:/ai-music/.venv/Scripts/python.exe src/music_channel/name_tracks.py [output/<session>/<engine>] [--baked]
```

Notes:

- Vocal engines build their prompt from the SAME profile via `profiles.py`
  (`build_caption` = SA3 prompt + sung-voice descriptor); lyrics come from the local
  LLM (`lyrics_llm`), themed from the profile's moods/themes, unless `vocal.lyrics`
  is set. Lyrics are all written first (LLM loaded then unloaded) so they don't fight
  the audio model for the 16 GB.
- Naming: ~40% of titles are 1-2 words, the rest 2-4 (per-seed deterministic); the
  script is re-runnable on already-named files.
- Verify audio with `ffprobe`; don't trust a piped command's exit 0 (that's the pipe's,
  not python's). Engines print noisy `Xet` / `hf_xet` / `it/s` lines — grep them out.

### Sound profiles (genre = data, not code)

Loaders support **inheritance**: a fork sets `base: <name>` and only states its delta —
`prompt_add` is appended to the base prompt (`music_prompt` for genres); any other key
overrides. Fields: `music_prompt`, `negative_prompt`, `bpm_range` (injected into prompt),
`prompt_variations` (random sample per run), `length_range_sec`, and any **`*_pool`** list.

**One profile drives all three engines** (`profiles.py`): SA3 uses `build_prompt`; vocal
engines use `build_caption` (same prompt + a sung-voice descriptor). An optional additive
`vocal:` block tunes the vocal engines — `voice` (e.g. "clear soulful female vocals",
appended to the caption; say "male" for male vocals), `language`, and an optional fixed
`lyrics` string (else lyrics are auto-written per run). SA3 ignores the `vocal:` block.

**Variation pools (the fix for "everything sounds the same"):** for every list-valued key
named `*_pool`, `build_prompt` samples **one** entry per run. The liquid base defines
`key_pool` (tonality/mode — minor, Dorian, Lydian, maj7/9, minor→major lifts), `lead_pool`
(melody instrument — Rhodes, piano, sax, guitar, bells, plucks, strings, vocal-like) and
`mood_pool` (atmosphere/energy — calm → driving). So each run gets a different key, lead
and mood on top of 2 sampled `prompt_variations`. Forks inherit the pools. The base prompt
is intentionally NOT prescriptive about energy (driving is just one `mood_pool` option) so
tracks span calm-to-driving instead of all rolling the same way.

**Length:** all profiles target **2:00–3:30** (`length_range_sec: [120, 210]`).

- `liquid_dnb.yaml` = north-star sound (the loved `2000427540` feel: ~170–175 BPM), now
  reframed **atmospheric / soulful / melodic** with jazzy modal harmony and varying leads.
- 5 liquid forks: `more_melody`, `less_melody`,
  `vocal` (simulated wordless female-vocal-like leads — SA3 can't sing lyrics,
  so airy "ooh/aah" + chopped vocal-style textures), `breakdown` (half-time breakdowns →
  double-time drops), `psychedelic` (Infected-Mushroom + psytrance influence, abrupt tempo
  switch-ups, hypnotic psytrance basslines/arpeggios, wider 165–180 BPM, its own trippy
  variation pool).
- 1 MALE-vocal fork (2026-06-17, for ACE-Step 1.5 — it sings male; SA3 ignores the vocal
  block and just renders the inherited liquid instrumental): `liquid_dnb_male_pendulum`
  (Pendulum/Rob Swire DnB tenor). Overrides only the `vocal:` block (male `voice` +
  `keyscale`); ported from the old `config/vocals/vocal_male_*` ACE-v1 personas. (Three
  sibling male forks — `liquid_dnb_male` baritone, `_soaring`, `_gritty` — and the
  `metallic`/`spacier` instrumental forks were pruned 2026-06-17 to cut redundancy.)
  Both generators randomize a seed (printed + embedded in the filename) so runs differ;
  pin a good one by passing the seed.

### Vocals — UN-PARKED (2026-06-17)

Real sung vocals now work via **ACE-Step 1.5** (`ace15.py`) — full songs, lyrics-driven,
incl. male vocals — and **YuE** (`yue.py`). This is distinct from the `liquid_dnb_vocal`
SA3 profile, which only coaxes SA3 into **wordless vocal-LIKE timbres**. The earlier
blocker ("v1.5 needs nano-vllm, no Windows build") was wrong: ACE-Step 1.5's `pt` LM
backend needs neither vllm nor nano-vllm. The old ACE-**v1** machinery (`vocals.py`,
`stems.py`, `align.py`, `mix.py` + the `.venv-ace` venv) stays in the repo but is
**superseded** — don't extend it; use `ace15.py`.

**Vocal tuning (2026-06-17):** vocals were too high/autotuned. The fix is in the LM INPUT,
not the render: `ace15.py` stays on a **turbo** DiT (8 steps, no CFG) and instead **pins
`keyscale`** (profile `vocal.keyscale`, default `"F Minor"` = `profiles.DEFAULT_KEYSCALE`,
was `""` → auto-detected key drifted high) and uses a **warm/low `DEFAULT_VOICE`** (the old
breathy/airy descriptor pushed ACE shrill/high; `liquid_dnb.yaml`'s `vocal.voice` was updated
too). **Do NOT switch to a SFT DiT** (50 steps + CFG) — the 2B `acestep-v15-sft` made output
"incomprehensible as music" (PQ~6.0/CE~3.7); the render switch was the breakage, not the LM.
(The `audio_code_35847` trailing repeat appears in good turbo takes too — harmless padding,
not a bug.)

**XL turbo upgrade (2026-06-17):** swapped `DIT_CONFIG` from the 2B `acestep-v15-turbo` to the
4B `acestep-v15-xl-turbo` (released 2026-04-02, same 8-step/no-CFG turbo render, just a bigger
DiT — `STEPS`/`GUIDANCE` unchanged). Confirmed via the vendored ACE-Step-1.5 repo's own
`acestep/gpu_config.py` tier6a calibration (16-20GB GPUs) that this fits the 16GB 4080 Super
with `offload_to_cpu=True` (VAE/text-encoder offloaded, DiT stays on GPU): observed peak
13.04GB allocated, ~5GB free headroom. Test take scored **PQ 7.62 / CE 6.73** — a clean pass,
in the same range as the real pro-DnB calibration (PQ ~7.0–7.9/CE ~6.7–7.4). The 2B turbo
checkpoint (`acestep-v15-turbo`) is kept on disk as a fallback; the unused 2B SFT checkpoint
(`acestep-v15-sft`, 4.5 GB) was deleted.

### Profile Baker (2026-06-17) — reference-driven, auto-evaluated profiles

`profile_baker/` is a self-contained subsystem that **derives**
`profile_baker/baked_profiles/*.yaml` profiles from a reference mix the user likes,
instead of hand-guessing them. **Core is model-agnostic, output is per-engine:** the
source is fingerprinted ONCE (download → segment → analyze), then synthesis + baking
branch per engine into a **separate `baked_<name>_<engine>.yaml` per engine**, each tuned
to the fields that engine consumes (`engine_specs.py` is the boundary): SA3 → rich
`music_prompt` + pools (`build_prompt`); ACE 1.5 → `display_name` style + `vocal:` +
`effects_pool` (`build_caption`, which ignores `music_prompt`). Flow: download (yt-dlp) →
segment (chapters/tracklist, audio fallback) → analyze (librosa + **LAION-CLAP**
tags/embeddings → `refs/analysis.json`) → `profile_synth.py --engine sa3,ace15` → **bake
loop** (`bake.py --name <name> --engine sa3,ace15`): per engine, generate → master →
**name** (baker mode: `baker_` filename prefix → `baker_track_names.md`) → **auto-score**
→ tweak THAT engine's field → repeat until enough takes pass. Baked tracks are titled
**only here** — the orchestrator's naming pass skips `baked_*` profiles. **Baked profiles
live in `profile_baker/baked_profiles/`, NOT `config/genres/`**, so they're excluded from
the orchestrator's default run entirely (not just unnamed) until a human listens and
decides one is fit to ship — promote it by copying the yaml into `config/genres/`.
`profiles.load_genre` resolves a profile name from `config/genres/` first, falling back
to `profile_baker/baked_profiles/`, so the baker and an explicit `--profile baked_x` still
work without promotion. Scoring is a fully-automated **battery** (CLAP genre-fit to the
reference centroid + BPM/key/quality + an anti-boring variety battery). Its own venv
**`D:\ai-music\.venv-baker`**; shells out to the engine venvs like
`run_full_generation.py`. Synthesis LLM = **`qwopus3.6-35b-a3b-v1-mtp`**
(load→synthesize→unload), `--llm gemma` fallback. **See `profile_baker/CLAUDE.md` for the
full process, commands, scoring and resume-here state.**

### Image generation — dual engine + Real-ESRGAN upscale (2026-06-18)

`art.py` (runs under `D:\ai-music\.venv`) renders the single still per video — 16:9 for
the video background, square for `cover_art.py`'s frame. Two selectable engines, chosen
per generation via `--engine` (CLI) / `engine=` (`art.generate()`) — there's no single
"best" default to hardcode, since flux is meaningfully slower:

- **`flux`** (default) — FLUX.1-dev (Black Forest Labs, 12B rectified-flow transformer),
  the highest-quality locally-runnable open-weight model that fits the 16GB 4080 Super.
  **4-bit NF4 quantized (`bitsandbytes`), both the transformer AND the T5 text encoder**,
  fully GPU-resident — no `enable_model_cpu_offload`. An earlier fp8-cast +
  CPU-offload version of this engine was pathologically slow (a single image ran past
  30 minutes without finishing); the NF4 version does the same job, 28 steps included,
  in under two minutes — the offload's CPU<->GPU shuttling was the real bottleneck, not
  step count. Runs `FLUX_STEPS=28`, `true_cfg_scale=4.0` (real negative-prompt CFG, ~2x
  the per-step cost but confirmed necessary by test, not just theory — at
  `true_cfg_scale=1.0` a neon-cityscape prompt rendered garbled pseudo-text on every
  sign). ~90-100s per image total (load + 28 steps + upscale). Gated HF repo: the
  `HF_TOKEN` account must accept the license once at
  https://huggingface.co/black-forest-labs/FLUX.1-dev. Its license permits commercial
  use of Outputs (generated images) — only model redistribution/distillation is
  restricted, not what you do with what it generates.
- **`sdxl`** — the original DreamShaper XL base + official SDXL refiner two-stage
  ensemble (upgraded 2026-06-17 from plain SDXL base 1.0). Faster, smaller download,
  ungated — the fallback when flux's extra latency/VRAM isn't worth it.

Both engines' output then goes through a **Real-ESRGAN x4 upscale** (`spandrel` +
`Comfy-Org/Real-ESRGAN_repackaged` weights, ungated, ~67MB) as a deterministic
sharpening pass, not a second generative denoise — adds clarity without hallucinating
new content. Output is saved at the upscaled (4x) resolution; `video.py`'s ffmpeg scale
and `cover_art.py`'s PIL resize already handle arbitrary input resolution, so no
downstream changes were needed. `cover_art.py`'s `generate_art()` and `gen_image.py`
both forward `engine` through to `art.py` unchanged. See the `image-gen-model-upgrade`
memory for the install/VRAM-fit details and a torch-pin incident to avoid repeating.

### Status / not yet built

Done: env, **three engines (SA3 instrumental + ACE-Step 1.5 & YuE vocals) behind one
orchestrator**, sound profiles (7 genres + variation pools + `vocal:` block), **enhanced
mastering** (tone-shaping EQ + glue comp before loudnorm/limiter, see `master.py`),
**quality-control gate + regenerate-until-pass** (`quality.py` + orchestrator), **ACE SFT
vocal fix**, LLM lyrics + naming, **profile baker (built + validated end-to-end; first full
multi-round bake not yet run)**, **video stage: AI background art (`art.py`, dual-engine via diffusers in `.venv` —
FLUX.1-dev default / SDXL DreamShaper+refiner alternative, both + a Real-ESRGAN upscale
pass, see "Image generation" above) + FFmpeg mix
compile (`video.py`, looping still + 0.25s equal-power crossfade → 1080p H.264/AAC MP4 +
tracklist sidecar) — first 2 mixes built**, **retro box-art cover frame (`cover_art.py`,
redesigned 2026-06-17) for videos after Vol1/Vol2** — white/blue/red/yellow chamfered-panel
template with mobile-suit-HUD-influenced details (corner viewfinder brackets, colored
data-plate labels, hazard stripe, rivets — its own distinct palette, separate from the
cream/cyan look `branding.py`'s avatar/banner still use), numbered (not roman-numeral)
tracklist + runtime, in Google-Fonts retro faces under `assets/fonts/`, wraps a per-video
square AI illustration; see the `create-cover-art` skill and the `retro-cover-art-frame`
memory. `BRAND_NAME="SUB WAVE TRACKS"` (handle `@subwavetracks`) is
finalized; matching channel-identity assets (avatar + banner) are `branding.py`, output to
`assets/branding/` (house-style avatar, sunset-style banner — see the `channel-brand-identity`
memory). **YouTube title/description/tags metadata (`metadata.py`,
2026-06-17)** — Jinja2 title + tracklist/timestamps (reused from `video.py`, can't drift) +
hashtags + Tags-box keywords (no AI-content disclaimer — decided unnecessary for this content,
see `channel-brand-identity` memory); the one LLM call (intro blurb) now defaults to
**qwopus** like the rest of the pipeline, see the `youtube-metadata` skill. Pending: YouTube
upload.
Per guideline #2, only handle in-scope failure modes: generation timeouts, invalid audio
formats at compile, YouTube rate limits.
