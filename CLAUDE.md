# CLAUDE.md

> **Status:** SA3 (instrumental) + ACE-Step 1.5 (vocals) behind one orchestrator; mastering removed 2026-06-19. YuE + ACE-v1 removed 2026-06-20 (venvs, scripts all deleted).

---

## Behavioral Guidelines

- **Think first:** state assumptions, surface tradeoffs, ask when unclear.
- **Simplicity:** minimum code, no speculative features, no unasked-for abstractions.
- **Surgical:** touch only what the task requires; remove only orphans YOUR changes create.
- **Verifiable:** define success criteria before starting; loop until met.

---

## Project: YouTube Music Video Generation

Fully-local pipeline: generate music → AI cover art → compile MP4 → upload YouTube.
Hardware: **RTX 4080 SUPER 16 GB**. No paid APIs.

### ⭐ Brand focus — the girls + the music

**Our brand is the cover girls and the music. That's the whole strategy.** Anyone can post AI
DnB; what makes this channel different is that each volume is *fronted by a recurring, named
character girl* with her own look, personality, and voice — she is the face, the mascot, and the
vehicle for the channel's growth. **Great music is the product; the girls are how people find,
remember, and come back to it.** When weighing any decision (covers, titles, thumbnails, metadata,
animation, naming), optimize for *both*: the music has to be genuinely good, and the girl has to be
front-and-center and consistently *herself*.

- Each girl lives in `characters/<name>.md` (single source of truth: `image_tags`, `dj_voice`,
  `name`, `hashtags`, **+ her locked render recipe** — LoRA path/scale, CFG, steps/sampler,
  trigger, UNet-only load). See `characters/CHARACTER_PLAYBOOK.md`.
- **Before rendering, animating, or writing copy for a girl, READ her `characters/<name>.md`
  first** — her render recipe is per-character and load-bearing (Mira = `bwtgirl` LoRA
  **UNet-only @ 1.5**, **CFG 7**, 50 steps DPM++ Karras). ⚠️ `art.py --engine wai` is
  **off-recipe**: it hardcodes CFG 8 and loads **no** character LoRA (`--character` only appends
  her *text* tags). Render a girl via her sheet's recipe through the standalone UNet-only pattern
  (`src/music_channel/render_mira_pool.py`, or `characters/_test/`), **not** bare `--engine wai`.
- **Per-girl hashtags brand each video to her.** Every girl carries `hashtags: <slug>, <slug>smix`
  (e.g. Mira → `#mira #mirasmix`). `metadata.py --character <name>` prepends them *ahead* of the
  genre tags so the girl leads the tag list; `run_full_flow.py --character <name>` plumbs it
  through. New girls get the same `<slug>, <slug>smix` pair (slug = lowercase, alphanumeric only —
  no apostrophes; YouTube truncates a hashtag at the first non-alphanumeric char).

### Environment (venvs on D:)

| venv | Interpreter | Purpose |
|------|-------------|---------|
| `D:\ai-music\.venv` | `D:\ai-music\.venv\Scripts\python.exe` | SA3 instrumental + naming |
| `D:\ai-music\.venv-ace15` | `D:\ai-music\.venv-ace15\Scripts\python.exe` | ACE-Step 1.5 vocals (`pt` backend) |
| `D:\ai-music\.venv-baker` | `D:\ai-music\.venv-baker\Scripts\python.exe` | Profile Baker (CLAP scoring) |

**CRITICAL — never cross-install:** `.venv` torch 2.7.1+cu126; `.venv-ace15` torch 2.7.1+cu128.

- ACE-Step 1.5: `backend="pt"` — no vllm/nano-vllm needed.
- Model caches: SA3 → `D:\ai-music\hf-cache`; ACE 1.5 → `D:\ai-music\ACE-Step-1.5\checkpoints`.
- **NEVER use C: for project I/O** — all caches pinned to D:/E: NVMe. Enforced via `src/music_channel/cache_env.py` (import BEFORE any torch/transformers) + inline guard atop `profile_baker/clap_util.py`. Import order is load-bearing.
- Workspace data on D:, junctioned into repo: `profile_baker/{refs,candidates,reports}` and `output/` → `D:\ai-music\yt-workspace\*`. Don't `rm` and recreate as real dirs on C:.
- `.env` (gitignored): `HF_TOKEN`, `HF_HOME`. `PIP_CACHE_DIR=D:\ai-music\pip-cache` (setx).
- LLM: LM Studio serves `qwen3.6-35b-a3b-uncensored-hauhaucs-aggressive` (the `QWOPUS`/`DEFAULT_MODEL`, text generation, lyrics, naming, metadata; ~19.6 GB, GUI "Remember settings" w/ MoE-CPU-offload so it fits 16 GB); fallback `google/gemma-4-e4b` on `http://localhost:1234`. See `lmstudio-models-and-baker-llm` memory (load is fragile — verify it loaded).
- **Claude Code model (qwen3.6-35b-a3b-mtp, 15.86 GB) contends with `art.py` for 16 GB** — image gen must run detached via `gen_image.py` (unload → generate → reload via Task Scheduler). Logs: `output/gen_image_logs/`.

### Generation Pipeline

**Orchestrator** (driven with `.venv`):
```bash
PY=D:/ai-music/.venv/Scripts/python.exe
$PY src/music_channel/run_full_generation.py                    # all engines × profiles
$PY src/music_channel/run_full_generation.py --engine ace15
$PY src/music_channel/run_full_generation.py --engine sa3,ace15 --profile liquid_dnb --seed 12345
```
Generates → scores → renames raw to `_master.wav` (passthrough, no processing) → names tracks.
Output: `output/YYYYMMDD_HHmmss/<engine>/` + `qc_report.md`. `baked_*` profiles excluded until promoted to `config/genres/`.

**Direct engine:**
```bash
D:/ai-music/.venv/Scripts/python.exe        src/music_channel/music.py  liquid_dnb [seed] [--out-dir DIR]
D:/ai-music/.venv-ace15/Scripts/python.exe  src/music_channel/ace15.py  liquid_dnb [--seed N] [--out-dir DIR]
D:/ai-music/.venv/Scripts/python.exe        src/music_channel/name_tracks.py [output/<session>/<engine>] [--baked]
# master.py standalone-only (unwired from pipeline): --light = rumble-cut + loudnorm + limiter
```

**Quality control** (`quality.py`, `.venv`): Meta Audiobox Aesthetics — gates **PQ ≥ 6.5** and **CE ≥ 5.0**.
- Skipped with `--no-score` (used in `--takes` prepare flow — human picks by ear).
- Re-enable for best-of-N (`--max-attempts N`, default 3).

**Vocals — mixed volumes:** prepare run = **14 instrumental @ LoRA 0.35 + 14 vocal @ LoRA 0.4**
(4 takes/profile × 7 profiles; last 2 takes sing via `ALLOW_VOCALS=1`, `VOCAL_TAKES=2`).
`INSTRUMENTAL_ONLY` stays True. `qc_report.md` tags `kind` (instr/vocal).
Voice: "natural relaxed female vocal, breathy and emotive, live studio take"; turbo 8 steps.
**DO NOT switch to SFT DiT** — PQ~6.0/CE~3.7 when tested; turbo XL is correct.

**ACE-Step 1.5 defaults:** XL turbo (4B `acestep-v15-xl-turbo`); LoRA `D:\ai-music\lora\liquid_dnb\final` @ 0.35 (vocals @ 0.4); free key (`DEFAULT_KEYSCALE=""`). `--no-lora` to disable.

### Sound Profiles

`config/genres/*.yaml`. Inheritance: `base: <name>` + delta (`prompt_add` appended, other keys override).
Fields: `music_prompt`, `negative_prompt`, `bpm_range`, `prompt_variations`, `length_range_sec`, `vocal_length_range_sec`, `*_pool` lists.

One profile drives both engines: SA3 → `build_prompt`; ACE-Step 1.5 → `build_caption` (same + voice descriptor). Optional `vocal:` block: `voice`, `language`, `lyrics`. SA3 ignores `vocal:`.

**Pools:** `key_pool`, `lead_pool`, `mood_pool` — one sampled per run (fixes "everything sounds the same"). Effects: **off** (`ENABLE_EFFECTS=False`); re-enable with `EFFECTS=1` or flip global.

**Length by kind:** instrumental 2:34–4:02 (`[154,243]`), vocal 1:50–3:41 (`[110,221]`). Bounds snapped to clean 16-bar phrase boundaries @174 BPM (2026-06-22).

**Lyric structure by length:** vocal lyrics are written in TWO arcs and the right one is picked per track by its chosen duration. Short arc = 1 verse + 1 repeated-hook chorus; long arc = +1 verse +1 chorus-repeat. Threshold `lyrics_llm.LONG_STRUCTURE_MIN_SEC` = 154s (2:34 = 112 bars): ≥ uses long, < uses short. `write_lyrics` generates BOTH; `generate_one._select_lyrics` picks by `pick_duration`. ACE only (vocals).

**Vocal track names are inferred from the lyrics:** the same `generate_lyrics_variants` call that writes both arcs also returns FOUR title candidates *inferred from* the lyrics' theme/mood (evocative, not verbatim phrases; best-first; several because the name registry rejects already-used names). `ace15.generate_one` drops them in `<profile>_<seed>.lyrictitle` beside the wav; `name_tracks._resolve_names` takes the first candidate still free in the registry+batch, falling back to vibe-based `generate_names` only if all collide (and for instrumentals, which have no lyrics). Same `sanitize` + "mostly one word, lowercase" guideline as before; sidecars deleted after naming.

**Per-profile LoRA:** each `config/genres/<genre>.yaml` carries a `lora: {path, scale}` block → `profiles.lora_for` → `ace15.py`. Never mix genres in one ACE call.

**Active profiles:**
- `liquid_dnb` — north-star ~170–175 BPM, atmospheric/soulful/melodic
- Forks: `more_melody`, `less_melody`, `vocal` (wordless SA3), `breakdown`, `psychedelic`
- `liquid_dnb_male_pendulum` — Pendulum tenor (ACE-Step 1.5 only)
- Vaporwave: `vaporwave` + `vaporwave_mallsoft` (instr-only), `vaporwave_citypop` (vocal-capable)

### Profile Baker

`profile_baker/`: derives profiles from a reference mix. Flow: download → segment → analyze (librosa + LAION-CLAP → `refs/analysis.json`) → `profile_synth.py` → bake loop (generate → score → tweak per engine). Output: `profile_baker/baked_profiles/*.yaml` — excluded from orchestrator until promoted to `config/genres/`. Venv: `.venv-baker`. LLM: mythos-nano (fallback: gemma). **See `profile_baker/CLAUDE.md` for full commands + resume-here state.**

### New Genre

Use `genre-initiator/` + `new-genre` skill + `genre-initiator` agent.
Process: **RESEARCH first (WebSearch — mandatory, never assume from name)** → intake spec → author profile + 2–3 forks (via `craft-music-prompt`) → build dataset (`genre-initiator/tuner/build_dataset.py`) → annotate → ACE preprocess (exits after; `rm -rf tensors_xl` before re-run) → train (~1hr) → wire LoRA block → validate (scale sweep + quality gate + chroma-check for originality). Run ace15 under `.venv-ace15`. See `genre-initiator/NEW_GENRE_PLAYBOOK.md`.

First genre: **vaporwave** — trained + validated (LoRA `D:\ai-music\lora\vaporwave\final`, PQ 8.03/CE 7.56, chroma 0.69).

### Image Generation

`art.py` (`.venv`). Two engines:
- **`flux`** (default): FLUX.1-dev NF4-quantized, GPU-resident, 28 steps, `true_cfg_scale=4.0`, ~90-100s/image. Render: 1920×1088. Gated HF repo (accept license once).
- **`sdxl`**: DreamShaper XL + refiner. Faster, ungated. Render: 1280×720.

Both pass through Real-ESRGAN x4 upscale (tiled 512px — VRAM-capped, ~3.5GB peak). Generator must be freed before upscaler loads — they can't co-reside in 16GB.

Key flags: `--square` (1024² for covers), `--render-res WxH`, `--out-res WxH` (post-upscale Lanczos resize), `--no-upscale`, `--input <path>` (upscale-only mode), `--upscale-batch N` (N=2 optimum for frame sequences, ~2× faster), `--init-image <path> --strength 0.35` (FLUX img2img, flux-only).

Always call via `gen_image.py` from Claude Code (handles LM Studio detach). `cover_art.py` internally calls `art.py --square`.

### Auto Cover (`auto_cover.py`, `.venv`)

Produces one cover still: fit anime girl in heels + named Japanese sports car. Six-stage QC loop:
1. QWOPUS writes prompt (or use `--prompt`)
2. Base engine ×10 (default `sdxl`; `--engine wai` for WAI-NSFW-Illustrious anime fine-tune) — retried up to 3 rounds
3. Vision QC — scores each cand; anatomy/car/pose failures cap score
4. FLUX img2img ×3 (`--strength 0.3`) on best SDXL raw
5. Vision pick best FLUX raw
6. Upscale winner → `output/covers/<ts>/candidate.png`

Detached (Task Scheduler). Wired into `run_full_flow.py` via `build_cover()`. See `auto-cover-qc-pipeline` memory.

### Full-Flow Orchestrator (`run_full_flow.py`)

Default: `prepare` → `assemble`.

```bash
PY=D:/ai-music/.venv/Scripts/python.exe
$PY src/music_channel/run_full_flow.py --mode prepare --volume 5
# copy chosen tracks into output/<ts>/tracklist/, prefix 01/02/... for custom DJ order
$PY src/music_channel/run_full_flow.py --mode assemble --session output/<ts> --volume 5 --privacy private
```

- **`prepare`**: generates 28 candidates (14 instr + 14 vocal) + cover → empty `tracklist/` dir → stops.
- **`assemble`**: **master the tracklist first** (see "Pre-video mastering" below — mandatory), then reads `tracklist/*.wav` (filename sort = running order) → frame → video → metadata → upload. Custom order: prefix files with `NN ` (`01 sunbeam.wav`, …); `video.py._title` strips prefix for display.
- **`remix --url`**: one-URL end-to-end inspiration flow (analyze style → generate original → upload). Copyright-safe (chroma-sim ~0.56); `--cover-strength` ≈0.85 chroma-sim → keep private.

Multi-source: `remix.py --input xN` → `build_combined_report.py --out x.md --src <wav>…` → `run_full_flow --reuse-report x.md`. Use `PYTHONUTF8=1`.

All modes dispatch detached (Task Scheduler). Logs: `output/full_flow_logs/`.

### Pre-video mastering (MANDATORY before ANY video)

**Before compiling a video from a set of songs, master every track in the tracklist, replacing the
originals in place** (standing user rule). This is a *per-volume, pre-video* gate, not a
generation-time step. Use **`src/music_channel/master_tracklist.py`** (`.venv`) — it fixes the
harsh/piercing upper-mid+high resonance defect of ACE-Step/SA3 output, applies a measured tone
correction, and levels every track identically. See **`MASTERING_PLAYBOOK.md`** + the
**`master-tracklist`** skill for the full reasoning; **`master.py`** is now standalone-only legacy.

```bash
PY=D:/ai-music/.venv/Scripts/python.exe
$PY src/music_channel/master_tracklist.py --src output/<ts>/tracklist --out output/<ts>/tracklist
$PY ... --trim "02 resonance:8:3"   # one-off: cut 8s from END + 3s fade
$PY ... --no-tone                   # de-resonance + leveling only;  --lufs -14 for project std
```

The chain (per track, 48 kHz/24-bit): **HPF 30 → measured tone (`+2@45, -2@70, -2.5@300,
+2@2.5k`) → multiband DYNAMIC de-resonance 2.2–12k → `treble -2.5@10k` → limiter (−1 dBFS) →
loudnorm I=−12:TP=−1:LRA=11 (two-pass)**.

- **The de-resonance is the key fix:** narrow independent bands (`acrossover` 2200…12000, 8th
  order) each `acompressor`- duck *only when a resonance spikes through them*, so steady air
  survives (a static notch can't catch the **sweep**; a treble cut goes **dark**). **Only ≥2.2 kHz
  is treated** — below that, prominent peaks are the *music* (melody/vocal), not artifacts.
- **Tone is ON by default** (it beat the `--no-tone` clean version in an A/B). **−12 LUFS** by user
  preference (denser; YT still normalizes to ~−14); `--lufs -14` for the conservative standard.
- Keep `-ar 48000` explicit (loudnorm's 192 kHz analysis rate else leaks out). Tool prints
  `harshIN/harshOUT/dAir` per track to verify; harshOUT target ≤ ~3.5 dB. Mastering is **polish,
  not repair** — a take that stays harsh needs **regeneration** (higher steps), not more EQ.
- **Wired into `run_full_flow.py --mode assemble`** (`master_tracklist_inplace`, `.mastered`
  sentinel = no double-process). `build_idle_video.py` / `video.py` read `tracklist/*.wav`
  directly, so the master runs in place *first*, then the video builds.

### Video + Cover

**`video.py`**: looping still + 0.25s equal-power crossfade → **3840×2160 4K H.265/AAC** (YouTube tiers audio quality by resolution — 4K gets the better Opus tier). Default features:
- Soft zoom converged on girl (anime-face cascade `assets/lbpcascade_animeface.xml`; fallback `(0.60,0.40)`; `--zoom-focus fx,fy`; `ZOOM_AMP=0.05`, 16s seamless loop)
- Reactive bottom EQ (3px/2px comb, opacity 0.35, 130px@1080p, resolution-scaled)
- `--no-zoom` / `--no-eq` to disable

**`cover_art.py`**: retro HUD frame (white/blue/red/yellow, chamfered, Gundam-influenced). Renders 4K natively (`RENDER_SCALE=2`). Accents from cover pixels (`palette_from_image`; `--static-frame` for fixed). Flex-start tracklist: row spacing anchored to `REF_TRACKS=14`; divider+runtime pinned to column bottom. Outer BG: pure black `(0,0,0)`.

**`metadata.py`**: Jinja2 title (`… | Vol {{ volume }}`), tracklist + timestamps, hashtags, tags. One qwopus LLM call (intro blurb). `--character <name>` prepends the featured girl's personal hashtags (`#mira #mirasmix` + her personality-fit tags) ahead of the genre tags — the girls are the brand. See `youtube-metadata` skill.

**`youtube_upload.py`**: OAuth2 (`client_secret.json`/`token.json`, gitignored). Always `--privacy private` by default. Vol 1 current: **`B8rLP5-55r4`** (private, 3840×2160, 34:12). Stale dupes to delete in Studio: `NvWhiKOvEOI`, `I5coDMkqJb0`, `ZgKWu_2P1Ds`, `Pme0S8T7fwU`, `CTlh_dCV59g`, `iJSY4hHJEvs`.
