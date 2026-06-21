# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

> **Status:** Two generation engines (SA3 instrumental + ACE-Step 1.5 vocals) behind one
> orchestrator; naming always runs (mastering was removed 2026-06-19). See `PLAN.md` for the phased roadmap
> and **`PROGRESS.md` for current state / resume-here**.
> **YuE and ACE-Step v1 were removed entirely 2026-06-20** (models, venvs `.venv-yue`/`.venv-ace`,
> and scripts `yue.py`/`vocals.py`/`stems.py`/`align.py`/`mix.py`/`select_vocal.py` all deleted in
> a disk cleanup); the abandoned DiffRhythm2 experiment was deleted too.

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
NVIDIA RTX 4080 SUPER (16 GB)** — no paid APIs. **Two engines now run behind one
orchestrator: SA3 (instrumental) and ACE-Step 1.5 (sung vocals).** Pick one or both per
run. (YuE and ACE-Step v1 were pruned 2026-06-20 — see status note at top.)

### CRITICAL: environment layout (venvs on disk D)

Heavy data lives on **`D:\ai-music\`** (fast NVMe); source stays here on C. There are
isolated virtualenvs because the model stacks have conflicting pinned deps — never
install one into another:

| venv                      | Python interpreter                           | Purpose                                                 | Status                       |
| ------------------------- | -------------------------------------------- | ------------------------------------------------------- | ---------------------------- |
| `D:\ai-music\.venv`       | `D:\ai-music\.venv\Scripts\python.exe`       | **Stable Audio 3** (instrumental) + mastering/naming    | ✅ active                    |
| `D:\ai-music\.venv-ace15` | `D:\ai-music\.venv-ace15\Scripts\python.exe` | **ACE-Step 1.5** sung vocals (`ace15.py`, `pt` backend) | ✅ active                    |
| `D:\ai-music\.venv-baker` | `D:\ai-music\.venv-baker\Scripts\python.exe` | **Profile Baker** (CLAP scoring + synth)                | ✅ active                    |

(`.venv-yue` and `.venv-ace` were deleted 2026-06-20 along with the YuE / ACE-v1 engines.)

- **CRITICAL — torch pins differ per venv, never cross-install:** `.venv` torch 2.7.1+cu126;
  `.venv-ace15` torch 2.7.1+cu128.
- ACE-Step 1.5 needs **no vllm/nano-vllm**: use the pure-PyTorch LM backend (`backend="pt"`).
- Model caches: SA3 → `D:\ai-music\hf-cache` (`HF_HOME` in `.env`); ACE 1.5 → the repo's
  `D:\ai-music\ACE-Step-1.5\checkpoints`. FFmpeg **shared** DLLs at `D:\ai-music\ffmpeg-shared`.
- pip installs use `PIP_CACHE_DIR=D:\ai-music\pip-cache` — a **persistent user env var**
  (`setx`, 2026-06-17; not just a convention, it was previously undocumented-as-unset and
  pip was silently filling `C:\Users\...\AppData\Local\pip\Cache` instead). Open a fresh
  shell after a first-time setup for `setx` to take effect.
- **NEVER use the C: drive for this project's I/O** — C: is the Windows disk and pegs at
  100% activity while the D:/E: NVMe SSDs sit idle. All caches are pinned to NVMe:
  `HF_HOME`/`HF_HUB_CACHE`/`TORCH_HOME` → `D:`, `TORCHINDUCTOR_CACHE_DIR`/`TRITON_CACHE_DIR`
  → `E:`. These are set as **user env vars** AND hard-defaulted in code via
  `src/music_channel/cache_env.py` (imported first by `music.py`/`ace15.py`) and an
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
  (2026-06-18): the generator (flux/sdxl) and the Real-ESRGAN upscaler can't co-reside
  in 16GB — together they peak ~15.7GB and thrash, which stalled early naive batch
  attempts *indefinitely* (no crash, no log — just a frozen process). So `art.py` phase 1
  loads the generator once and renders every raw image **one-by-one** (model resident, no
  reload between images — the slow part you pay for once), **saving each raw to its final
  path as it lands** (so a real file appears per image during generation, not nothing
  until the end); phase 2 frees the generator, loads the upscaler **once**, then reloads
  each raw **from its on-disk PNG** one at a time, upscales, and overwrites in place. The
  single-image path (`generate()`, used by `cover_art.py`) likewise frees the generator
  before upscaling. **Nothing in the batch scales with image count** (fixed 2026-06-18
  after a 5-image SDXL run froze): generator/upscaler load once; per-image GPU is cleared
  each iteration (`gc.collect()`+`empty_cache()`); the upscale is **tiled** (512px tiles,
  32px overlap halo trimmed after — stitched output is bit-identical to a whole-image
  pass) so its VRAM is **capped regardless of render resolution** (a whole-image upscale
  at ≥1536×864 overran 16GB and froze — the freeze was resolution-driven, not count); and
  raws round-trip through disk instead of accumulating in RAM. So a 10,000-image batch has
  the same peak GPU+CPU memory as a 1-image one. **Render resolutions:** flux 1920×1088
  (full-HD), sdxl **1280×720** (720p, just under SDXL's 1024² native bucket → low VRAM +
  no native-bucket duplication artifacts); the tiled x4 upscale takes either well past the
  3840×2160 (4K) video target. See the `generate-image` skill, and the `craft-image-prompt`
  skill for turning a rough idea into the actual `--prompt`/`--art-prompt` text before
  calling it.
---

## Running the generation pipeline

The pipeline is **multi-engine** with **quality control**: for each profile an engine
generates → `quality.py` **scores** the take → if it fails
the gate the orchestrator **regenerates** (fresh seed) up to `--max-attempts`, keeping the
best-scoring take → `name_tracks.py` names the survivors. **Mastering was REMOVED from the
pipeline (2026-06-19)** — YouTube re-normalizes loudness on playback and the master pass was
over-processing the already-finished generator output (the user found it "killed the sound").
The orchestrators' `_master()`/`master()` helpers are now PASSTHROUGHS: they leave the raw
take untouched and only rename it to the `_master.wav` name downstream naming/scoring still
key off (the suffix is a label, not a step). `master.py` survives as a standalone manual tool
only (`--light` = rumble-cut + loudnorm + limiter, no tone EQ/glue comp). Every run writes a **timestamped
session folder `output/YYYYMMDD_HHmmss/`**, split per engine: `output/<ts>/<engine>/...`,
plus a per-session `qc_report.md` logging every take's scores.
The orchestrator (`run_full_generation.py`) is **driven with the `.venv` interpreter**
but shells out to each engine's own venv (they have conflicting deps).

| engine  | venv          | output       | sings?           |
| ------- | ------------- | ------------ | ---------------- |
| `sa3`   | `.venv`       | instrumental | no               |
| `ace15` | `.venv-ace15` | full song    | yes (incl. male) |

> **VOCALS ARE BACK — MIXED VOLUMES (user, 2026-06-19, reverses the earlier instrumental-only
> call):** at LoRA **0.4** ACE's vocals finally landed ("spot on"), but instrumentals sound best
> at **0.35**. Since one LoRA = one global scalar (can't give 0.4-vocals + 0.35-music in a single
> render), the channel now SPLITS BY TRACK: a prepare run generates **14 instrumental @ LoRA 0.35
> + 14 sung-vocal @ LoRA 0.4** (4 takes/profile × 7 profiles; the LAST 2 takes of each profile sing)
> and the user picks the volume from that mixed pool. Implemented in
> `run_full_generation.run_engine_takes` (last `VOCAL_TAKES`=2 takes per profile →
> `generate(vocal=True, lora_scale=0.4)`); the vocal takes use the
> **`ALLOW_VOCALS=1`** escape hatch, so `profiles.INSTRUMENTAL_ONLY` STAYS `True` (the instrumental
> takes + every non-prepare path are still instrumental-by-default; only the flagged vocal takes
> sing). `qc_report.md` tags each take `kind` (instr/vocal) so the vocal candidates are findable.
> (Vocal count bumped 7→14 on 2026-06-20, user: "generate 7 more vocal tracks per run".)
> The vocal voice descriptor is now **"natural relaxed female vocal, breathy and emotive, live
> studio take"** (male fork keeps its Pendulum tenor + the same natural/breathy/live cues) —
> swapped from the old "warm intimate… soft girlfriend" to fight a slightly robotic delivery; turbo
> stays at **8 steps** (12 was tested, 8 won). Generation is **ace15-only**. NOTE: vocal takes load
> the lyric LLM, so they must run **detached** (the prepare flow already does) — never foreground a
> vocal generation from a session whose own LM model would be evicted.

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

For each selected engine it makes `output/<ts>/<engine>/`, generates the profiles
(no mastering — `_master()` just renames the raw to `_master.wav`), **scores each take and regenerates failures** (best-of-N,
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
- **Sanity:** finite + audible. (Historically there was no clip gate because the master was
  TP-limited; mastering is gone now, but ACE/SA3 raw output is internally peak-normalized below
  0 dBFS so clipping still isn't a practical concern — re-add a TP check here if that changes.)
- **Thresholds** `PQ_MIN=6.5`, `CE_MIN=5.0` (constants atop `quality.py`). CALIBRATION: real pro
  DnB scores PQ ~7.0–7.9 / CE ~6.7–7.4; noise PQ 4.76 / CE 2.06; a pro-level gate would reject
  every AI take → endless regen, so the bar sits between. **Re-tune once real AI takes exist**
  (`qc_report.md` logs every take's scores for this). `MAX_ATTEMPTS` is finite so a profile that
  never passes still ships its best take.

**Scoring is SKIPPED in the pick-yourself flow (`--no-score`, 2026-06-20):** the gate only
earns its keep in best-of-N (`--max-attempts`), where scores DECIDE which take to keep. In
`--takes` keep-all mode the human picks the tracklist by ear, so the Audiobox pass gated
nothing and was wasted compute — `run_full_generation.py --no-score` (which the prepare flow
now always passes) skips it; `qc_report.md` then just lists each candidate + its `kind`
(instr/vocal) with no PQ/CE. Re-enable by dropping `--no-score` if you ever want the scores.

This is distinct from `profile_baker/score.py` (CLAP genre-fit + librosa anti-boring battery),
which needs a reference `analysis.json`; `quality.py` is reference-free so it gates any profile.

### One engine directly (same `Wrote <path>` contract for both)

```bash
# SA3 (instrumental).  Seed is positional.
D:/ai-music/.venv/Scripts/python.exe        src/music_channel/music.py  liquid_dnb [seed] [--out-dir DIR]
# ACE-Step 1.5 (vocals). One or more profiles; --seed.
D:/ai-music/.venv-ace15/Scripts/python.exe  src/music_channel/ace15.py  liquid_dnb [more...] [--seed N] [--out-dir DIR]
#    all -> DIR/<profile>_<seed>.wav

# master.py is UNWIRED from the pipeline (removed 2026-06-19) — standalone manual tool only.
# Use --light (rumble-cut + loudnorm + limiter, no tone EQ/glue comp) if you ever want to
# hand-master a single wav; the orchestrators no longer call it. Then name a folder.
D:/ai-music/.venv/Scripts/python.exe src/music_channel/master.py DIR/<profile>_<seed>.wav --light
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
- Naming: every title capped at 1-2 words (2026-06-18, was ~40% short/rest 2-4 for
  variety — the user wants titles consistently short now); the script is re-runnable
  on already-named files. **Single LLM pass for the whole folder (2026-06-20):**
  `name_tracks.py` calls `lyrics_llm.generate_names()` ONCE for every track (a numbered
  list in → a numbered list of distinct titles out) instead of one request per track —
  naming is cheap so batching is much faster; any title the model omits falls back to the
  profile name, and the `[profile_seed]` suffix keeps filenames unique even on a title clash.
- Verify audio with `ffprobe`; don't trust a piped command's exit 0 (that's the pipe's,
  not python's). Engines print noisy `Xet` / `hf_xet` / `it/s` lines — grep them out.

### Sound profiles (genre = data, not code)

Loaders support **inheritance**: a fork sets `base: <name>` and only states its delta —
`prompt_add` is appended to the base prompt (`music_prompt` for genres); any other key
overrides. Fields: `music_prompt`, `negative_prompt`, `bpm_range` (injected into prompt),
`prompt_variations` (random sample per run), `length_range_sec`, `vocal_length_range_sec`,
and any **`*_pool`** list.

**One profile drives both engines** (`profiles.py`): SA3 uses `build_prompt`; ACE-Step 1.5
uses `build_caption` (same prompt + a sung-voice descriptor). An optional additive
`vocal:` block tunes the vocal engine — `voice` (e.g. "clear soulful female vocals",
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

**Effects (`effects_pool`) — OFF by default (2026-06-19):** the user's final call is **"no
effects needed at all"**, so `profiles.ENABLE_EFFECTS = False` makes `pick_effects` return `[]`
by default. (Earlier the same day effects were tuned UP — every run, 2-3 at a time, pool
rewritten all-non-vocal — then turned off.) The `effects_pool` yaml + `pick_effects` machinery
are kept INTACT but inert; re-enable per-run with `EFFECTS=1` in the env, or globally by flipping
`ENABLE_EFFECTS=True`. `NO_EFFECTS=1` still force-disables. Default channel sound = clean, no effects.

**Length — SPLIT BY KIND (2026-06-20):** instrumental takes target **2:34–3:30**
(`length_range_sec: [154, 210]`), sung-vocal takes target **1:57–2:45**
(`vocal_length_range_sec: [117, 165]`) so the lyric line stays coherent over a shorter
render. Defined on the `liquid_dnb` base, inherited by all forks; `profiles.pick_duration(genre,
rng, instrumental=...)` picks the range by kind (vocal falls back to `length_range_sec` if a
profile sets no vocal-specific one). `ace15.py` passes the take's `inst` flag; SA3 is always
instrumental. `liquid_dnb_breakdown` keeps a tighter instrumental override
(`length_range_sec: [180, 210]` = 3:00–3:30, "lean longer for room to breathe") but inherits
the shared vocal range.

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
incl. male vocals. This is distinct from the `liquid_dnb_vocal`
SA3 profile, which only coaxes SA3 into **wordless vocal-LIKE timbres**. The earlier
blocker ("v1.5 needs nano-vllm, no Windows build") was wrong: ACE-Step 1.5's `pt` LM
backend needs neither vllm nor nano-vllm. (The old ACE-**v1** machinery —
`vocals.py`/`stems.py`/`align.py`/`mix.py`/`select_vocal.py` + the `.venv-ace` venv +
Demucs — and **YuE** (`yue.py` + `.venv-yue`) were both **deleted 2026-06-20**; ACE-Step
1.5 is the only vocal engine now.)

**Default style LoRA @ 0.35 + FREE key (2026-06-19):** `ace15.py` now defaults `--lora` to the
trained liquid-DnB adapter (`D:\ai-music\lora\liquid_dnb\final`) at `--lora-scale 0.35` (the
user-chosen sweet spot after a 0.30–0.40 sweep) — every run incl. the orchestrator/prepare phase
(they shell out with no LoRA flags) uses it; `--no-lora` disables, missing-dir warns+skips. And
**`profiles.DEFAULT_KEYSCALE = ""`** now (was `"F Minor"`): all key pinning removed, ACE
auto-detects and the LoRA nudges harmony toward the training material (user: "let the model
decide, the LoRA will nudge it"). See the `liquid-dnb-lora` memory.

**Vocal tuning (2026-06-17, mostly historical now that the channel is instrumental-only):**
vocals were too high/autotuned. `ace15.py` stays on a **turbo** DiT (8 steps, no CFG); the old
fix **pinned `keyscale`** + a warm/low `DEFAULT_VOICE` — keyscale pinning was since removed (free
key, above). **Do NOT switch to a SFT DiT** (50 steps + CFG) — the 2B `acestep-v15-sft` made output
"incomprehensible as music" (PQ~6.0/CE~3.7); the render switch was the breakage, not the LM.
(The `audio_code_35847` trailing repeat appears in good turbo takes too — harmless padding,
not a bug.) For one-off vocal experiments without lifting the instrumental-only policy, set
`ALLOW_VOCALS=1` and (to hold lyrics constant) `ace15.py --lyrics-file <path>`.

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
`run_full_generation.py`. Synthesis LLM = **qwopus** (the `QWOPUS` constant in
`lyrics_llm.py`/`profile_baker/llm.py`, currently `qwen3.6-35b-a3b-uncensored-hauhaucs-aggressive@iq4_xs`,
swapped 2026-06-18 — see below), load→synthesize→unload, `--llm gemma` fallback. **See
`profile_baker/CLAUDE.md` for the full process, commands, scoring and resume-here state.**

### Adding a NEW genre — `genre-initiator/` (2026-06-21)

The channel was single-genre (liquid DnB) by construction. To add another genre **with its
own trained LoRA** (the part that made DnB land), use **`genre-initiator/`** + the
**`new-genre` skill** + the **`genre-initiator` agent**. Decisions locked: **per-profile
LoRA** (each `config/genres/<genre>.yaml` carries a `lora: {path, scale}` block, resolved by
`profiles.lora_for` → `ace15.py`, falling back to the old hardcoded `DEFAULT_LORA`; liquid_dnb
now has an explicit block so behavior is unchanged) and **same channel, new series** (reuse
SUB WAVE TRACKS brand/frame/upload; only music+profile+LoRA+cover *illustration* change).
Process = stages in `genre-initiator/NEW_GENRE_PLAYBOOK.md`: **0 RESEARCH the genre (mandatory,
user rule — WebSearch sound/vocals/visual; NEVER assume from the name)** → intake spec → author
profile **+ 2–3 forks** (via `craft-music-prompt`) → build LoRA dataset
(`genre-initiator/tuner/build_dataset.py`, spec-driven, generic) → annotate (`annotate.py`) → ACE
preprocess (`fixed --preprocess`, needs `--output-dir`, EXITS after; `rm -rf tensors_xl` before
re-preprocessing or it skips existing tensors) → train (`fixed`, xl_turbo, ~1 hr) → wire → validate
(scale sweep + quality gate + **chroma-check for originality**). Run ace15 under **`.venv-ace15`**
(not `.venv`). The top-level `tuner/` stays liquid-DnB-hardcoded and untouched; generic versions
live in `genre-initiator/tuner/` (incl. `vocal_tracks` explicit override — list the vocal slice
numbers when known by ear, beats Whisper auto-detect).
**Lyrics/naming/blurb are now GENRE-AWARE** (was DnB-hardcoded): `lyrics_llm` takes a `style`
(=`display_name`) + the profile's `vocal.voice`/`vocal.lyric_style`, threaded via
`ace15.write_lyrics`, `name_tracks.style_for`, `metadata` blurb (defaults = DnB, unchanged).
**Orchestrator caveat:** the default profile glob is "every `config/genres/*.yaml`", so always
generate a non-DnB genre with explicit `--profile <genre>` (one LoRA per ACE call — never mix
genres in one call). **First genre built this way: `vaporwave`** — TRAINED + VALIDATED (adapter
`D:\ai-music\lora\vaporwave\final`, 400ep loss 0.69; validation PQ 8.03/CE 7.56, chroma 0.69 =
original). Research-corrected mid-build: vaporwave is mostly instrumental, vocals are
chopped/slowed smooth-jazz/city-pop *samples*. Ships **3 profiles (user): `vaporwave` +
`vaporwave_mallsoft` = instrumental-only, `vaporwave_citypop` = vocal-capable** (`vocal.voice` +
`lyric_style`). `bpm_floor: 0` (slow genre); covers girl-centric + vaporwave-themed via the spec
`cover_prompt`. See the `genre-initiator` memory.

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

**Render resolutions:** flux renders at **1920×1088** (full-HD), sdxl at **1280×720**
(720p — just under SDXL's 1024² native bucket, so low generation VRAM and no
native-bucket duplication artifacts). Both are 16:9; `video.py` crop/scales to 3840×2160 (4K)
at compile. **`--square`** (2026-06-18) renders `SQUARE_SIZE=1024` instead, to fit
`cover_art.py`'s square art window directly with no cropping; `gen_image.py` always
passes it for generation jobs (not upscale-only jobs) since every still it produces is
destined for a video cover. `cover_art.py`'s fallback crop for any non-square art that
slips through takes the **right side** of the image (not center) — the renders in
practice frame their subject toward the right. **`--render-res WxH`** (2026-06-19) overrides
all of the above with an explicit render resolution (e.g. `--render-res 1920x1080`); dims must
be divisible by 8 (FLUX needs 16), it takes precedence over `--square`/`--cover`, and it's
rejected with `--init-image` (img2img uses the init's own dims). Threaded into both the
single-image (`generate(width=, height=)`) and batch paths; `gen_image.py` does NOT expose
it (its generation jobs are always `--square` covers). **`--out-res WxH`** sets the FINAL
output resolution AFTER the x4 upscale (Lanczos-resize the x4 result to exactly that) — so
`--render-res 1920x1080 --out-res 3840x2160` renders 1080p then lands exact 4K in ONE call;
needs the upscale pass (errors with `--no-upscale`). `--render-res` and `--out-res` are
deliberately split because a bare `--render-res 1920x1080` outputs 7680×4320 (render×4), NOT
4K — the generation upscale is always a fixed x4, and `--out-res` is the only knob for the
final size.

Both engines' output then goes through a **Real-ESRGAN x4 upscale** (`spandrel` +
`Comfy-Org/Real-ESRGAN_repackaged` weights, ungated, ~67MB) as a deterministic
sharpening pass, not a second generative denoise — adds clarity without hallucinating
new content. The upscale is **tiled** (512px tiles, 32px overlap halo trimmed after
stitching — output bit-identical to a whole-image pass) so its VRAM is **capped
regardless of input resolution**: a whole-image upscale at ≥1536×864 overran 16GB and
*froze the process* (Windows spills VRAM to system RAM → ~100× slower, no crash), so
never reintroduce a whole-image upscale. **Measured tiled-pass VRAM (2026-06-19, 1024²→4096²):
peak ~3.5GB allocated / ~5.4GB reserved, model weights only 128MiB, ~6s/image** — bounded by
the 512² tile, NOT the input size, so a 1920×1088 render peaks the same; the ~5.4GB reserved
is why the generator must be freed first (13GB FLUX + 5.4GB > 16GB). Output is saved at the upscaled (4x) resolution;
`video.py`'s ffmpeg scale and `cover_art.py`'s PIL resize already handle arbitrary input
resolution, so no downstream changes were needed. `cover_art.py`'s `generate_art()` and
`gen_image.py` both forward `engine` through to `art.py` unchanged. **`--no-upscale`**
(on both `art.py` and `gen_image.py`; `generate(..., upscale=False)`) skips this pass
entirely — quick drafts saved at the raw generation resolution; works for single, batch
and `--count` runs. **Upscale-only — `--input <path>` / `gen_image.py --upscale-input
<path>` (2026-06-18):** Real-ESRGAN x4 an already-rendered still with no generation step
(repeatable 1:1 with `--out`), for sharpening a candidate still that was already picked by
eye instead of re-rolling the seed; dispatched through the same detached unload/reload
cycle as generation. **`--out-res WxH` in upscale-only mode** (2026-06-19) Lanczos-resizes
each 4x result to an exact target afterward (the x4 still runs first, so the resize works from
sharpened pixels) — `gen_image.py --upscale-input` does NOT forward it, direct `art.py` only.
**img2img — `--init-image <path>` + `--strength` (flux-only;
`art.enhance()`):** refine/improve an *existing* image instead of generating
from scratch — `strength` 0=identical, 1=ignore it (=pure text2img, drops the init),
default 0.35 keeps the composition and just cleans/sharpens (effective steps =
`FLUX_STEPS×strength`). MUST pass the init's own dims as width/height (done in
`_run_flux_img2img`) — FLUX img2img otherwise defaults to a square 1024² and squishes the
aspect. **img2img is BATCHED like text2img** (2026-06-18): one init image, several
variations of it in a single model-load via `--count N` (or repeated `--prompt`/`--out`) —
`_img2img_batch` preps the init once, loads the FLUX img2img pipe once, renders every
variation with the model resident (saving each raw to disk), then frees it and upscales all
from disk, the same two-phase count-independent-memory design as the text2img batch. Then
the same Real-ESRGAN upscale (unless `--no-upscale`). (A masked-inpaint / target-fix mode
was prototyped on top of this and then removed at the user's request — img2img reworks the
whole frame; it can't fix one region without drift, and low strength just re-renders the
bad area unchanged. Don't re-add inpaint without a concrete need.) See the
`image-gen-model-upgrade` memory for the install/VRAM-fit details, the tiled-upscale +
count-independent-memory fixes, and a torch-pin incident to avoid repeating.

### Automated QC'd cover images — `auto_cover.py` (2026-06-18, updated 2026-06-19)

`src/music_channel/auto_cover.py` (runs under `D:\ai-music\.venv`) produces ONE publishable
cover still — **always a fit sexy anime girl in heels + a named Japanese sports car** —
with an automatic **vision QC loop**. QWOPUS both *writes* the prompt (text mode) and
*screens* renders (vision mode). Six stages, all logged:

1. **Prompt** — manual `--prompt` verbatim, else QWOPUS writes one. `PROMPT_SYSTEM` enforces:
   fit/athletic figure (toned abs — NEVER soft/chubby), high heels ALWAYS (stilettos/platform/
   strappy — NEVER flats/sneakers/bare feet), correct proportions (car ~1.3–1.5× person's
   height), full-body in frame, dynamic sexy pose.
2. **Base engine ×10** — `art.py --engine <engine> --no-upscale --square --count 10` → 10 raw
   1024² cands. Engine defaults to `sdxl`; `--engine wai` picks the anime SDXL fine-tune.
   **Retried up to `MAX_SDXL_ROUNDS=3`** if best score < `SDXL_SCORE_FLOOR=5.0`; global best
   tracked across rounds; images land in `sdxl/r1/`, `sdxl/r2/`, `sdxl/r3/`.
3. **Vision QC** — each cand returns strict JSON `{anatomy_ok,car_ok,pose_ok,defects,sexy_score,score}`.
   **Prompt-aware car check**: expected car model extracted from prompt and injected into the
   instruction — `car_ok=false` + `wrong_car_model` defect if body style doesn't match.
   **Proportion check**: `wrong_proportions` defect if girl/car scale is unrealistic.
   **Score post-processing**: `anatomy_ok=false`/`car_ok=false` → cap score ≤ 4.0;
   `pose_ok=false` → cap ≤ 6.0; each defect −0.5. Ranking: `(anatomy_ok AND car_ok AND
   pose_ok, sexy_score, score)` — defect-free always beats defective.
4. **FLUX img2img ×3** — `--strength 0.3 --no-upscale` on the SDXL winner (RAW). Skipped
   if score < `SDXL_SCORE_FLOOR` (FLUX can't rescue a bad base).
5. **Vision pick** — 3 FLUX raws QC'd; best chosen.
6. **Upscale ONLY the winner** — `art.py --input <best>` (Real-ESRGAN x4) → `candidate.png`.

**`--images-only`**: stop after stages 1–2 (prompt + base-engine x10, no QC/FLUX/upscale/retry).
Images land in `sdxl/cand_*.png` flat. For quick visual iteration.

**`--engine sdxl|wai|flux-anime`** (2026-06-19; NoobAI removed 2026-06-20): selects the
base-engine for stage 2. `sdxl` = DreamShaper XL (default); `wai` = WAI-NSFW-Illustrious
(anime SDXL fine-tune, NF4-quantized UNet). (NoobAI XL v1.1 was deleted in the 2026-06-20
cleanup — per the user's keep-rule of "wai or flux-anime" only.)

**Detached** (same reason as `gen_image.py`): unloading the LM model kills the calling Claude
session; whole pipeline runs in one `AutoCover_<ts>` Task Scheduler task →
`output/cover_logs/<task>.log`, self-deletes; dispatcher returns immediately; models
snapshotted at dispatch and restored in `finally`. **QC retry-hardened**
(`inspect_image(attempts=3)`): QWOPUS intermittently returns empty content (~40% of vision
calls). Output `output/covers/<ts>/`: `prompt.txt`, `sdxl/r1/cand_*.png` (+ r2/r3 if retried),
`qc_sdxl_r1.json` etc., `flux/refined_*.png`, `qc_flux.json`, `candidate.png`.
**Wired into `run_full_flow.py`** via `build_cover(out_dir, prompt, seed, emit)` +
`restore_models(restore, emit)`. See the `auto-cover-qc-pipeline` memory.

### Full-flow orchestrator — `run_full_flow.py` (2026-06-18; prepare/assemble 2026-06-19)

**DEFAULT MODE = `prepare`/`assemble` (pick-your-own-volume, 2026-06-19).** `--mode
{prepare,assemble,remix}`, default `prepare`. The user hand-picks the tracklist from a generated
pool instead of letting the flow auto-keep:
- **`--mode prepare --volume N`** shells `run_full_generation.py --engine ace15 --takes 4
  --no-score --out-dir <session>/candidates` (7 profiles × 4 = **28 candidates: 14 instrumental @
  LoRA 0.35 + 14 sung-vocal @ LoRA 0.4** — the LAST 2 takes of each profile sing via `ALLOW_VOCALS=1`
  (`VOCAL_TAKES=2`); no effects, ALL kept; **scoring is SKIPPED (`--no-score`, 2026-06-20)** since you
  pick the tracklist by ear so the Audiobox PQ/CE pass gated nothing — `qc_report.md` still lists every
  candidate tagged `kind` instr/vocal, just without scores) → builds the cover image inline →
  creates an EMPTY `<session>/tracklist/` dir + `prepare.json` → STOPS, printing the next command.
  "Prepare everything apart from the tracklist."
- you manually COPY the keepers into `<session>/tracklist/`.
- **`--mode assemble --session <session> --volume N`** reads `tracklist/*.wav` (**running order =
  filename sort**) + the prepared cover → `_finish()` = frame → video → metadata → upload.
  **Custom (non-alphabetical) order (2026-06-20):** prefix the tracklist files with a 2-digit number
  (`01 sunbeam [...].wav`, `02 cascade [...].wav`, …) — `sorted()` plays them in that order, and
  `video.py._title` (shared by `cover_art.py`/`metadata.py`) strips the leading `NN ` so the
  displayed/spoken titles stay clean. No prefixes → alphabetical fallback. (User: "dont sort the
  songs by letter, mix the positions" — DJ-set running order, not A→Z.)
  ```bash
  PY=D:/ai-music/.venv/Scripts/python.exe
  $PY src/music_channel/run_full_flow.py --mode prepare --volume 5
  # ...copy chosen tracks into output/<ts>/tracklist/, then:
  $PY src/music_channel/run_full_flow.py --mode assemble --session output/<ts> --volume 5 --privacy private
  ```
  Both modes dispatch as the SAME detached task (GPU unmount/remount below). `run_full_generation.py`
  gained **`--takes N`** (keep-ALL: N takes/profile, don't prune — vs `--max-attempts` best-of-N),
  **`--no-score`** (skip the Audiobox pass in `--takes` mode — only meaningful there, since best-of-N
  needs scores to pick; the report then just lists candidates + `kind`) and **`--out-dir`**; stages
  4-7 are a shared `_finish()`.

**`--mode remix`** (the original one-URL flow): `run_full_flow.py` chains the WHOLE pipeline from ONE
input song to a (private) YouTube upload, as one detached command:
remix-inspiration generate+score (no mastering; the `_master.wav` name is now just a
passthrough label) → keep best `--tracks` → stage as
`liquid_dnb_<seed>_master.wav` + `name_tracks.py` → `auto_cover.build_cover` (inline) →
`cover_art.py --art` (retro frame, adaptive palette) → `video.py` → `metadata.py` →
`youtube_upload.py --privacy private`. The inspired tracks are tagged **`liquid_dnb` only as a
metadata source** (it carries the title template / moods / themes / hashtags the baked remix
profile lacks; the audio is the original inspired output). **Detached like `auto_cover.py`** —
snapshots the loaded LM model(s) at dispatch, logs to `output/full_flow_logs/<task>.log`,
self-deletes. **GPU lifecycle (load-bearing):** `unload_model(QWOPUS)` frees only QWOPUS, NOT
the local Claude Code model (`qwen3.6-35b-a3b-mtp`, a different id), so the worker **explicitly
unloads the dispatch-time snapshot model(s) up front** (before stage 1) to free the full 16 GB;
each later stage loads+unloads its own model and runs sequentially; `restore_models` remounts
the snapshot in the `finally`. Upload is skipped-with-instructions (never blocks on a browser)
if `token.json` is missing/expired; `--no-upload` stops after metadata.
```bash
D:/ai-music/.venv/Scripts/python.exe src/music_channel/run_full_flow.py \
    --url "https://www.youtube.com/watch?v=XXXX" --tracks 2 --volume 0 --privacy private
```
The retro frame's blue/red/yellow ACCENTS are now **derived from the chosen candidate image's
own pixels** at render time (`cover_art.palette_from_image`: quantize → vivid, hue-separated,
contrast-clamped so white panel text + the hazard stripe stay legible). Card/ink stay fixed so
the tracklist is always readable — this is the DEFAULT; `--static-frame` forces the old fixed
colors. See the `full-flow-orchestrator` memory.

**Multi-source volume (each track inspired by a DIFFERENT song)** — `run_full_flow.py` only
takes ONE `--url` (N variations of ONE style). For a volume where every track is inspired by a
different source (e.g. "first 14 songs of a mix, one new track each"): (1) generate with
`remix.py --input <wav> … --tracks K` (one batch per source); (2) collapse to one ordered
reuse-report with `profile_baker/build_combined_report.py --out x.md --src <wav> …` (sources in
final order → best take per source, `rank_score` rewritten descending so the orchestrator's sort
preserves that order); (3) assemble with `run_full_flow.py --reuse-report x.md --tracks N`.
**Always launch these with `PYTHONUTF8=1`** (Windows cp1252 stdout otherwise crashes when
re-printing a non-cp1252 char an engine emits — `remix.py` now also self-reconfigures stdout to
UTF-8). `run_full_flow` preserves the report's track order (it used to alphabetize by AI title).
`--cover-strength` ~halves track length (the source-slice cover reference constrains ACE's
output length) and is copyright-unsafe (~0.85 chroma-sim) → keep private. Verified 2026-06-19 on
the `7j4WQ5qOBZY` mix's first 14 slices: Vol 2 (inspiration) `zXuGHb3x8ko`, Vol 3
(`--cover-strength 0.1`) `dLN8qBs3Jio`, both private. See the `multi-source-volume-workflow` memory.

### Status / not yet built

Done: env, **two engines (SA3 instrumental + ACE-Step 1.5 vocals) behind one
orchestrator** (YuE + ACE-v1 removed 2026-06-20), sound profiles (7 genres + variation pools + `vocal:` block), **mastering
REMOVED from the pipeline (2026-06-19)** — was over-processing the generator output and
YouTube re-normalizes anyway; `master.py` survives standalone-only with a `--light` mode,
**quality-control gate + regenerate-until-pass** (`quality.py` + orchestrator), **ACE SFT
vocal fix**, LLM lyrics + naming, **profile baker (built + validated end-to-end; first full
multi-round bake not yet run)**, **input-based "inspiration" generation
(`profile_baker/remix.py`, 2026-06-18, verified): analyze a song/YouTube URL's style →
generate an ORIGINAL DnB track in that style with new lyrics (no source audio in the output
→ copyright-safe, measured 0.56 chroma-sim vs source; a literal `cover` reproduces the
composition ~0.88-0.93 and is takedown-bait, so it's owned-material-only — see
`profile_baker/CLAUDE.md` + the `remix-inspiration-mode` memory + the `remix-songs` skill)**,
**video stage: AI background art (`art.py`, dual-engine via diffusers in `.venv` —
FLUX.1-dev default / SDXL DreamShaper+refiner alternative, both + a Real-ESRGAN upscale
pass, see "Image generation" above) + FFmpeg mix
compile (`video.py`, looping still + 0.25s equal-power crossfade → **3840×2160 4K/UHD**
**H.265/AAC** MP4 + tracklist sidecar — DEFAULT bumped 1440p→4K 2026-06-21 because **YouTube
tiers AUDIO quality by video resolution** (4K → high-bitrate Opus tier, ≤1440p → crushed
~126k AAC); `--res {1440,2160,4k}` flag, orchestrator passes none so all videos are 4K;
codec default also switched H.264→**H.265** the same day (`--codec {h264,h265}`, ~half the
4K file size, zero audio impact — audio is a separate AAC stream); `cover_art.py` also
renders the frame natively at 4K now via `RENDER_SCALE=2`) — first 2 mixes built**.
**ANIMATED COVER — `video.py` now defaults to a soft zoom + reactive EQ (2026-06-21, the
channel's "alive cover" differentiator):** every compile renders (1) a SOFT zoom-in/out of the
still that **converges on the girl** — her face is auto-located per cover with an anime-face
cascade (`assets/lbpcascade_animeface.xml`, MIT; real-photo detectors fail on anime), largest
detection wins, aim a touch below it; fallback center-right `(0.60,0.40)`; `--zoom-focus fx,fy`
overrides. The zoom is **ZERO-distortion** (flat scale of the high-res still, NOT depth parallax —
parallax smears occluded edges, rejected by the user), pre-rendered ONCE as a 16s SEAMLESS
(`1-cos`) loop, **supersampled `ZOOM_SS=1.5` → downscale** to kill zoompan integer jitter, then
`-stream_loop`ed so the long encode stays cheap; `ZOOM_AMP=0.05` (~+10% peak). And (2) a
full-width bottom **reactive EQ** (ffmpeg `showfreqs` driven by the FINAL mixed audio) carved into
thin lines (a `geq` comb: **3px line / 2px gap**), translucent white (**opacity 0.35**), 130px tall
@1080p — all resolution-scaled. `--no-zoom`/`--no-eq` disable; both ON by default so the whole flow
(`run_full_flow.py` shells `video.py`) gets it automatically. DepthFlow parallax (`cover_depth.py`)
was explored first but parallax distortion was unacceptable — see the `animated-cover-zoom-eq`
memory and `improver/DEPTHFLOW_ANIMATED_COVERS.md`),
**retro box-art cover frame (`cover_art.py`,
redesigned 2026-06-17) for videos after Vol1/Vol2** — white/blue/red/yellow chamfered-panel
template with mobile-suit-HUD-influenced details (corner viewfinder brackets, colored
data-plate labels, hazard stripe, rivets — its own distinct palette, separate from the
cream/cyan look `branding.py`'s avatar/banner still use), numbered (not roman-numeral)
**flex-start tracklist** (2026-06-20: row height is anchored to a full 14-track list —
`REF_TRACKS=14` — so a shorter list packs top-to-bottom at a fixed spacing and leaves the
bottom empty, instead of stretching the gaps to fill the column; the divider + runtime total
are PINNED to the column bottom at `win[3]-80`, so only the tracklist is top-anchored) + runtime, in Google-Fonts retro faces under `assets/fonts/`. The outer margin around the card
is **pure black** (`BG=(0,0,0)`, was near-black `(20,19,23)`; 2026-06-20). Wraps a per-video
square AI illustration; see the `create-cover-art` skill and the `retro-cover-art-frame`
memory. `BRAND_NAME="SUB WAVE TRACKS"` (handle `@subwavetracks`) is
finalized; matching channel-identity assets (avatar + banner) are `branding.py`, output to
`assets/branding/` (house-style avatar, sunset-style banner — see the `channel-brand-identity`
memory). **YouTube title/description/tags metadata (`metadata.py`,
2026-06-17)** — Jinja2 title + tracklist/timestamps (reused from `video.py`, can't drift) +
hashtags + Tags-box keywords (no AI-content disclaimer — decided unnecessary for this content,
see `channel-brand-identity` memory); the one LLM call (intro blurb) now defaults to
**qwopus** like the rest of the pipeline, see the `youtube-metadata` skill. **`--volume N`
is now required** (2026-06-18) — `liquid_dnb.yaml`'s `title_template` renders `"... | Vol
{{ volume }}"` (not "Volume", and not the old theme-name suffix) since every video is part
of a numbered volume series. **YouTube upload
(`youtube_upload.py`, 2026-06-18)** — OAuth2 (Desktop-app client, `google-auth-oauthlib` +
`google-api-python-client` in `.venv`) `videos.insert` via the Data API v3, resumable upload;
parses title/description/tags straight back out of `metadata.py`'s `<video>.youtube.md`
sidecar so they can't drift apart. One-time setup needs a Google Cloud project + OAuth client
(walked the user through it; `client_secret.json`/`token.json` at repo root, both gitignored)
— see the `youtube-upload-pipeline` memory for the full walkthrough and the "Testing" mode
gotchas. Defaults `--privacy private` per the user's standing instruction to review before
anything goes public. First real upload attempt was rejected post-upload (channel not yet
phone-verified, >15min limit) — after verifying, re-upload succeeded 2026-06-18 (Volume 1,
video id `iJSY4hHJEvs`). Re-uploaded again the same day after a cover-art/resolution rework
(`CTlh_dCV59g`). **Vol 1 was REMADE 2026-06-20** via the pick-your-own-tracklist flow (12
hand-picked tracks, sunbeam-led custom order, reused cover, flex-start frame), then re-cut
(nocturne -12s, rebuilt GPU-free via metadata `--llm none` + blurb restore) — was
`NvWhiKOvEOI` (private, 34:07). **Vol 1 RE-UPLOADED at 4K 2026-06-21** to fix the user's
"crushed audio" report (YouTube tiers audio quality by resolution — 4K gets the better Opus
tier): rebuilt GPU-free at 3840×2160 (native-4K frame + 4K video), nocturne padded +2s
(`apad=pad_dur=2`) → 34:12, frame/metadata regenerated to match — **current/live Vol 1 =
`B8rLP5-55r4`** (private, 3840×2160, 34:12). Several stale private uploads need a MANUAL Studio
delete (the `youtube.upload` scope can't): `NvWhiKOvEOI` (old 1440p crushed-audio Vol 1),
`I5coDMkqJb0` (pre-trim), `ZgKWu_2P1Ds` (accidental duplicate — see the upload memory's "don't
relaunch off a wmic check" lesson), `Pme0S8T7fwU` (botched old-layout build), plus the
superseded `CTlh_dCV59g`/`iJSY4hHJEvs`.
Per guideline #2, only handle in-scope failure modes: generation timeouts, invalid audio
formats at compile, YouTube rate limits.
