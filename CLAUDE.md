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

### ⭐ Brand focus — the girls + the music

**The brand is the cover girls and the music — that's the whole strategy.** Anyone can post AI
DnB; this channel is different because each volume is *fronted by a recurring, named character
girl* with her own look, personality, and voice — she is the face, the mascot, and the vehicle for
growth. **Great music is the product; the girls are how people find, remember, and return to it.**
Optimize every decision (covers, titles, thumbnails, metadata, animation, naming) for *both*: the
music has to be genuinely good, and the girl has to be front-and-center and consistently *herself*.

- Each girl lives in `characters/<name>.md` — single source of truth for `image_tags`, `dj_voice`,
  `name`, `hashtags`, **and her locked render recipe** (LoRA path/scale, CFG, steps/sampler,
  trigger, UNet-only load). See `characters/CHARACTER_PLAYBOOK.md`.
- **Before rendering, animating, or writing copy for a girl, READ her `characters/<name>.md`
  first** — her render recipe is per-character and load-bearing (Mira = `bwtgirl` LoRA **UNet-only
  @ 1.5**, **CFG 7**, 50 steps DPM++ Karras). Render a girl on-recipe with **`art.py --character
  <name> --engine wai`** — that path reads her sheet and loads HER LoRA UNet-only at her scale +
  CFG/steps (not just her text tags). From Claude Code, dispatch it through the detached LM-swap:
  **`gen_image.py --engine wai --character <name> [--render-res WxH] [--count N]`**. ⚠️ Bare
  `art.py --engine wai` *without* `--character` is still **off-recipe** (hardcodes CFG 8, loads
  **no** character LoRA).
- **Per-girl hashtags brand each video to her.** Every girl carries `hashtags: <slug>, <slug>smix`
  (Mira → `#mira #mirasmix`). `metadata.py --character <name>` prepends them *ahead* of the genre
  tags; `run_full_flow.py --character <name>` plumbs it through. Slug = lowercase, alphanumeric only
  (YouTube truncates a hashtag at the first non-alphanumeric char).
- **Every girl is a little flirty, SCALED to her personality** (the girls are an attractive draw).
  Each sheet documents a `### Flirtiness` level (subtle / moderate / overt) and how it shows in
  photos/motion/copy; it flows into every render, animation, and caption **at her level** — never
  bolted on uniformly. Mira = subtle/low–moderate (soft knowing smile, gaze held a beat, occasional
  flirty wink).

### Environment (venvs on D:)

| venv | Interpreter | Purpose |
|------|-------------|---------|
| `D:\ai-music\.venv` | `D:\ai-music\.venv\Scripts\python.exe` | SA3 instrumental + naming |
| `D:\ai-music\.venv-ace15` | `D:\ai-music\.venv-ace15\Scripts\python.exe` | ACE-Step 1.5 vocals (`pt` backend) |
| `D:\ai-music\.venv-baker` | `D:\ai-music\.venv-baker\Scripts\python.exe` | CLAP/librosa venv (remix analysis, mastering CLAP scores, dataset annotation) |

- **CRITICAL — never cross-install:** `.venv` torch 2.7.1+cu126; `.venv-ace15` torch 2.7.1+cu128.
- ACE-Step 1.5: `backend="pt"` — no vllm/nano-vllm needed.
- Model caches: SA3 → `D:\ai-music\hf-cache`; ACE 1.5 → `D:\ai-music\ACE-Step-1.5\checkpoints`.
- **NEVER use C: for project I/O** — all caches pinned to D:/E: NVMe, enforced via
  `src/music_channel/cache_env.py` (import BEFORE any torch/transformers) + inline guard atop
  `src/music_channel/clap_util.py`. **Import order is load-bearing.**
- Workspace data lives on D:, junctioned into the repo: `output/` → `D:\ai-music\yt-workspace\*`
  (the remix flow writes under `output/remix/`). Don't `rm` and recreate as real dirs on C:.
- `.env` (gitignored): `HF_TOKEN`, `HF_HOME`. `PIP_CACHE_DIR=D:\ai-music\pip-cache`.
- **Text LLM:** LM Studio serves `qwen3.6-35b-a3b-uncensored-hauhaucs-aggressive` (the `QWOPUS` /
  `DEFAULT_MODEL` — lyrics, naming, metadata; ~19.6 GB, MoE-CPU-offload to fit 16 GB; load is
  fragile, verify it loaded); fallback `google/gemma-4-e4b` on `http://localhost:1234`.
- **GPU contention:** the Claude Code model (~15.9 GB) and `art.py` can't both fit 16 GB, so image
  gen runs detached via `gen_image.py` (unload LLM → generate → reload). Logs: `output/gen_image_logs/`.

### Generation Pipeline

**Orchestrator** (driven with `.venv`):
```bash
PY=D:/ai-music/.venv/Scripts/python.exe
$PY src/music_channel/run_full_generation.py                    # all engines × profiles
$PY src/music_channel/run_full_generation.py --engine ace15
$PY src/music_channel/run_full_generation.py --engine sa3,ace15 --profile liquid_dnb --seed 12345
```
Generates → scores → renames raw to `_master.wav` (passthrough, no processing) → names tracks.
Output: `output/YYYYMMDD_HHmmss/<engine>/` + `qc_report.md`. `baked_*` profiles (e.g. remix's
runtime-derived inspiration profiles) are excluded from the orchestrator until promoted to `config/genres/`.

**Direct engine:**
```bash
D:/ai-music/.venv/Scripts/python.exe        src/music_channel/music.py  liquid_dnb [seed] [--out-dir DIR]
D:/ai-music/.venv-ace15/Scripts/python.exe  src/music_channel/ace15.py  liquid_dnb [--seed N] [--out-dir DIR]
D:/ai-music/.venv/Scripts/python.exe        src/music_channel/name_tracks.py [output/<session>/<engine>] [--baked]
```

**Quality control** (`quality.py`, `.venv`): Meta Audiobox Aesthetics — gates **PQ ≥ 6.5** and
**CE ≥ 5.0**. Skipped with `--no-score` (the `--takes` prepare flow — human picks by ear). Re-enable
for best-of-N (`--max-attempts N`, default 3). "Off"/harsh output is a **generation** problem — fix
by regenerating, not by mastering.

**Vocals — mixed volumes:** a prepare run = **14 instrumental @ LoRA 0.35 + 14 vocal @ LoRA 0.4**
(4 takes/profile; last 2 sing via `ALLOW_VOCALS=1`, `VOCAL_TAKES=2`). `qc_report.md` tags `kind`
(instr/vocal). Effects are **off** (`ENABLE_EFFECTS=False`; `EFFECTS=1` to re-enable).

**ACE-Step 1.5 (vocals):** XL turbo (4B `acestep-v15-xl-turbo`), **8 steps** (`main()` default; the
module `STEPS=20` is only the slider ceiling — every CLI/orchestrator run uses 8, matching ACE's own
UI). **Stay on turbo — do NOT switch to SFT/base** (the 50-step path degrades output to
incomprehensible music; the separate base CFG script is `ace15_base.py`). **CFG (user 2026-06-26,
mirrors ACE's UI — pending ear-validation of our LoRA output):** the DiT's `guidance_scale` is
**turbo-IGNORED** (`inference.py`: "Only support for non-turbo model"), so it stays `GUIDANCE=1.0`;
the EFFECTIVE turbo CFG is the **5Hz LM's own** `lm_cfg_scale=3.0` (`ace15.LM_CFG_SCALE`), which steers
the LM via `lm_negative_prompt` = the genre's real `negative_prompt`. The LM runs whenever
`thinking=True`, so this works on turbo where DiT CFG cannot. **`lm_temperature` is LoRA-conditional**
(vs 0.85 model default): **0.1 with any style LoRA loaded** — the channel default for every profile
(`liquid_dnb`, `liquid_dnb_male_pendulum`, `vaporwave`, …) — so the LM executes the *trained* sound
near-literally; **0.7 only on the base DiT (`--no-lora`)**. `main()` picks it off the resolved LoRA
state (`LM_TEMPERATURE_LORA=0.1` / `LM_TEMPERATURE_BASE=0.7`); `ace15_base.py` is LoRA-free and
unaffected. `infer_method="ode"` (deterministic; SDE adds variance), sampler `euler`. LoRA
`D:\ai-music\lora\liquid_dnb\final` @ 0.353 instrumental / 0.403 vocal (`--no-lora` to disable;
pendulum's own LoRA defaults to 0.5). **v2 trained 2026-06-26** (`D:\ai-music\lora\liquid_dnb_v2`,
800 ep, best loss 0.7104 @e800 — also strong: e600/0.7121, e750/0.7160); NOT yet wired — awaiting
ear-validation (scale sweep + quality gate + chroma-check) before switching the default off v1. **Key is PINNED per profile** (`vocal.keyscale`: liquid_dnb=F
minor, pendulum=A minor, atmospheric inherits F minor; vaporwave still free `""`) so a volume is
harmonically consistent and vocals stop drifting high/atonal. **Duration is MODEL-INFERRED**
(`duration=-1.0`): the thinking LM plans length from caption+lyrics, so tracks are no longer snapped
to 16-bar phrase boundaries. `pick_duration`/`length_range_sec` are no longer used — always long arc.
Musical metadata (BPM/key/timesig) goes in **PARAMS, not caption text**; lyrics use ACE's capitalized
canonical tags `[Intro] [Verse] [Chorus] [Instrumental] [Outro]`; `timesignature="4"` (ACE's canonical
numerator — valid set `[2,3,4,6]`; "4/4" is NOT valid). **Flash attention ON**
(`use_flash_attention=True` in `init_models`; flash_attn installed + 4080S is Ada → FlashAttn-2, SDPA
fallback). **16-bit (bf16) — NO quantization** (`quantization=None`, pinned explicit in `init_models`):
the handler only quantizes when explicitly asked, so we were already bf16; the auto-int8 default for
16 GB GPUs lives only in the GUI's `acestep_v15_pipeline.py` startup (the GUI is launched with
`--quantization none`). Output stays **WAV** (ACE `enable_normalization` defaults ON → −1 dBFS peak,
same as the GUI; `master_tracklist.py` is the real loudness gate).

- **Caption reaches the DiT VERBATIM (`use_cot_caption=False`, `ace15.USE_COT_CAPTION`).** ACE's
  `GenerationParams` default `use_cot_caption=True` makes the 5Hz LM *paraphrase/expand* our caption
  via CoT before the DiT sees it. We pass `use_cot_caption=False` so the DiT gets our dense, A/B-tuned,
  LoRA-matched caption unmodified (the tutorial's own rule: "want control? write more details") —
  independent of the meta bypass (which needs all four metas pinned; duration is now model-inferred,
  so it wouldn't fire anyway). `thinking=True` + `use_cot_metas` + `use_cot_language` stay ON — the LM
  still plans audio codes and the duration. `--cot-caption` re-enables the rewrite for A/B
  experiments. (Verified in installed `inference.py` + `llm_inference.py`.)
- **Available ACE capabilities we don't wire yet** (per the ACE-Step 1.5 tutorial; documented, not
  built): **Repaint** — regenerate only a 3–90 s region of a keeper (surgical fix; better than a full
  re-roll for a localized defect; also enables infinite-length + clean stitching). **DiT Lyrics
  Alignment Score** — ACE's built-in metric for how well vocals track the lyrics; a candidate add to
  vocal take-selection for intelligibility (we currently gate only on Audiobox PQ/CE). Revisit when a
  volume needs them.

**Cleaner highs at the source** — the harsh/piercing upper-mid+high "sweep" is a *generation*
artifact, not a missing EQ. `ace15.generate_one` renders turbo with two source-side correctives
(per ACE's `docs/en/INFERENCE.md` + `docs/en/DCW.md`):
- **`shift=3.0`** (`ace15.SHIFT`, `--shift` to override) — ACE's documented turbo recommendation;
  redistributes the denoise budget for cleaner high-frequency detail.
- **Think-tuned DCW** wavelet correction (`_dcw_kwargs`): text2music (`thinking=True`) →
  `dcw_scaler=0.02, dcw_high_scaler=0.06`; cover (`thinking=False`) → `0.05/0.02`.

These reduce how much the pre-video master must repair — they don't replace it.

**Keeper variations (`retake_variance`):** `GenerationParams.retake_variance=0.2–0.4` regenerates
a close structural variation of a specific track — same blueprint, different sample. Use when a
track is ~85% right but slightly off, rather than full re-roll. `0.0` = identical; `1.0` = full
random. Also set `retake_seed` to the original track's seed so ACE uses it as the anchor. Not yet
a CLI flag on `ace15.py` — pass directly when needed. (v0.1.8 feature, confirmed in `inference.py`.)

**ACE base — premium A/B render (`src/music_channel/ace15_base.py`, `.venv-ace15`).** A SEPARATE
standalone script (not a flag on `ace15.py`) for the non-distilled XL 4B base DiT
(`acestep-v15-xl-base`) — CFG path, higher quality ceiling than the 8-step turbo. Premium/final
renders only; ~2–2.5 min/track (slow), NOT a batch-prepare engine. Text2music only (remix/cover stays
on turbo `ace15.py`).
```bash
D:/ai-music/.venv-ace15/Scripts/python.exe src/music_channel/ace15_base.py liquid_dnb [--seed N] [--out-dir DIR] [--instrumental]
```
- **SAFE recipe is EMPIRICAL, not the doc's "best quality" one** (baked in as defaults):
  `inference_steps=50, guidance_scale=7.0, use_adg=False, shift=1.0, DCW OFF, thinking OFF,
  cfg_interval 0–1, infer_method="ode", wav, NO LoRA`. CFG is LIVE, so the genre's real
  `negative_prompt` works (fed as `lm_negative_prompt`; turbo ignores it).
- **The base/sft CFG path is FRAGILE — aggressive guidance/correction renders "alien noise"** (known
  upstream issue: ace-step/ACE-Step-1.5 #1220, Comfy-Org/ComfyUI #12322). A 2026-06-25 bisect
  confirmed the **turbo** quality levers do NOT transfer to base — **`shift=3`, DCW, `use_adg`, and
  cfg ≥ 8 each alien it** (the old `--base` "noise" was the doc recipe + the turbo LoRA). Base wants
  SIMPLE moderate CFG (matches the base README's "50 steps with CFG"). The `--adg/--dcw/--shift/
  --think` flags re-enable those levers for experiment ONLY (expect noise).
- **NO LoRA.** The liquid_dnb LoRA targets the TURBO DiT — riding it on base also renders noise. Base
  is LoRA-free (more generic sound); a base-targeted LoRA is the deferred follow-up. Validated by ear
  (user) + objective music-vs-alien metrics (voiced-frac / f0-jitter), 13 GB VRAM peak.

### Sound Profiles

`config/genres/*.yaml`. Inheritance: `base: <name>` + delta (`prompt_add` appended, other keys
override). Fields: `music_prompt`, `negative_prompt`, `bpm_range`, `prompt_variations`,
`length_range_sec`, `vocal_length_range_sec`, `*_pool` lists. One profile drives both engines:
SA3 → `build_prompt`; ACE-Step 1.5 → `build_caption` (same + voice descriptor). Optional `vocal:`
block (`voice`, `language`, `lyrics`) — SA3 ignores it.

- **Pools** (`key_pool`, `lead_pool`, `mood_pool`): one sampled per run so tracks don't all sound
  the same.
- **Per-profile LoRA:** each profile carries a `lora: {path, scale}` block → `profiles.lora_for` →
  `ace15.py`. **Never mix genres in one ACE call.**
- **Length:** ACE infers duration (`duration=-1.0`); `length_range_sec` / `pick_duration` are unused.
- **Lyric arc:** always long. `_select_lyrics` always picks the `"long"` key from the dict
  `write_lyrics` returns; short arc is no longer generated or used. ACE only.
- **Lyric craft is track-driven** (not mood/theme): QWOPUS writes from a craft-based guideline
  (`lyrics_llm._variants_system`) — show-don't-tell, coherence, sparse half-time phrasing, hook
  discipline, explicit cliché bans; the genre's emotional world lives in `lyric_style`. Full
  knowledge base + model-facing prompt: **`lyrics/`** (`LYRIC_CRAFT.md`, `genres/<g>.md`,
  `TRACK_TO_BRIEF.md`, `GUIDELINE_PROMPT.md`); skill: **`write-lyrics`**.
- **Vocal track names are inferred from the lyrics:** the same `generate_lyrics_variants` call
  returns FOUR evocative title candidates; `generate_one` drops them in `<profile>_<seed>.lyrictitle`
  beside the wav; `name_tracks._resolve_names` takes the first still free in the registry+batch,
  falling back to vibe-based `generate_names` (instrumentals always use the fallback). Sidecars
  deleted after naming.

**Active profiles:**
- `liquid_dnb` — north-star 174 BPM, atmospheric/soulful/melodic. Two-step breakbeats, Rhodes,
  synth arps, funky guitar licks, chopped vocal samples, soulful female vocal. Single-prompt.
- `liquid_dnb_atmospheric` — cinematic fork. Jazz piano anchor, breakbeats submerged in reverb,
  vast ambient pads, vocals as texture not lead. LTJ Bukem / Good Looking Records style.
- `liquid_dnb_male_pendulum` — Pendulum tenor, own LoRA (ACE-Step 1.5 only). Single-prompt
  (migrated 2026-06-25): Bonham drums, sine sub doubled with cutting synth, guitar walls, belted
  Rob Swire tenor. bpm_range 136–184 (LoRA trained range).
- `vaporwave` + `vaporwave_mallsoft` (instr-only), `vaporwave_citypop` (vocal-capable).

### Remix / inspiration generator (`src/music_channel/remix.py`, `.venv-baker`)

Makes NEW, ORIGINAL DnB tracks — from a saved profile, or INSPIRED BY an input song / YouTube URL
(analyze its style via librosa + LAION-CLAP → write a derived `baked_<name>_ace15.yaml` → generate
with fresh lyrics; **no source audio enters the output**, so it's copyright-safe — see the
`remix-songs` skill for the why-not-a-cover detail). Helpers `clap_util.py` / `features.py` /
`download.py` live alongside it in `src/music_channel/`. All workspace I/O is on D: under
`output/remix/` (`candidates/`, `reports/`, `inputs/`, and `profiles/` — the inspiration profiles,
which `profiles.load_genre` resolves as its `baked_*` fallback dir). Wired into `run_full_flow.py
--mode remix` and the multi-source workflow (`build_combined_report.py`).

```bash
PY=D:/ai-music/.venv-baker/Scripts/python.exe
$PY src/music_channel/remix.py --url "https://www.youtube.com/watch?v=XXXX" --tracks 3   # inspired-by
$PY src/music_channel/remix.py --input a.wav --input b.wav --tracks 3                    # one batch each
$PY src/music_channel/remix.py --profile liquid_dnb --tracks 4                           # profile-based
```

### New Genre

Use `genre-initiator/` + the `new-genre` skill / `genre-initiator` agent. Process: **RESEARCH first
(WebSearch — mandatory, never assume from the name)** → intake spec → author profile + 2–3 forks
(via `craft-music-prompt`) → build dataset (`genre-initiator/tuner/build_dataset.py`) → annotate →
ACE preprocess (`rm -rf tensors_xl` before re-run) → train (~1 hr) → wire LoRA block → validate
(scale sweep + quality gate + chroma-check for originality). Run ace15 under `.venv-ace15`. See
`genre-initiator/NEW_GENRE_PLAYBOOK.md`. First genre: **vaporwave** (LoRA
`D:\ai-music\lora\vaporwave\final`, validated).

### Image Generation

`art.py` (`.venv`). Two engines:
- **`flux`** (default): FLUX.1-dev NF4-quantized, GPU-resident, 28 steps, `true_cfg_scale=4.0`,
  ~90–100 s/image, render 1920×1088. Gated HF repo (accept license once).
- **`sdxl`**: DreamShaper XL + refiner. Faster, ungated, render 1280×720.

Both pass through Real-ESRGAN x4 upscale (tiled 512px, ~3.5 GB peak); the generator is freed before
the upscaler loads (can't co-reside in 16 GB). Upscaler default = `anime6b`
(`RealESRGAN_x4plus_anime_6B`) — purpose-built for our anime art; `--upscale-model general` for
photos. Key flags: `--square` (1024² covers), `--render-res WxH`, `--out-res WxH`, `--no-upscale`,
`--input <path>` (upscale-only), `--upscale-batch N` (N=2 for frame sequences),
`--init-image <path> --strength 0.35` (FLUX img2img). **Always call via `gen_image.py` from Claude
Code** (handles the LM Studio detach). `cover_art.py` internally calls `art.py --square`.

**WAI/SDXL CLIP token budget — 77 tokens hard limit.** CLIP ViT-L truncates the prompt silently
at 77 tokens (BOS + 75 content + EOS); anything beyond is dropped. For `--engine wai` with
`--character <name>`: `_run_anime` prepends `masterpiece, best quality, very aesthetic, absurdres,`
(~10 tokens) and `--character` appends her `image_tags` (~15 tokens for Mira) — leaving **~52
tokens** for the `--prompt` arg. `art.py` now prints `[art][wai] prompt: N/77 tokens` (or a
WARNING if over) so you can see the exact count. Budget the `--prompt` to ≤52 tokens when using
`--character mira --engine wai`.

### Auto Cover (`auto_cover.py`, `.venv`)

One cover still: anime girl in heels + named Japanese sports car. Six-stage QC loop: QWOPUS writes
prompt → base engine ×10 (default `sdxl`; `--engine wai` for the WAI anime fine-tune) → vision QC
scores each → FLUX img2img ×3 on the best raw → vision picks best → upscale winner →
`output/covers/<ts>/candidate.png`. Detached; wired into `run_full_flow.py` via `build_cover()`.

### Full-Flow Orchestrator (`run_full_flow.py`)

Default: `prepare` → `assemble`.
```bash
PY=D:/ai-music/.venv/Scripts/python.exe
$PY src/music_channel/run_full_flow.py --mode prepare --volume 5
# copy chosen tracks into output/<ts>/tracklist/, prefix 01/02/... for custom DJ order
$PY src/music_channel/run_full_flow.py --mode assemble --session output/<ts> --volume 5 --privacy private
```
- **`prepare`**: generates 28 candidates (14 instr + 14 vocal) + cover → empty `tracklist/` → stops.
- **`assemble`**: masters the tracklist in place first (mandatory, below) → reads `tracklist/*.wav`
  (filename sort = running order) → frame → video → metadata → upload. Custom order: prefix files
  `NN ` (`01 sunbeam.wav`); `video.py._title` strips the prefix for display.
- **`remix --url`**: one-URL inspiration flow (analyze style → generate original → upload).
  Copyright-safe; keep private. Multi-source: `src/music_channel/remix.py --input xN` →
  `src/music_channel/build_combined_report.py --out x.md --src <wav>…` →
  `run_full_flow --reuse-report x.md` (use `PYTHONUTF8=1`).

All modes dispatch detached. Logs: `output/full_flow_logs/`.

### Pre-video mastering (MANDATORY before ANY video)

**Before compiling a video, master every track in the tracklist, replacing the originals in place.**
This is a *per-volume, pre-video* gate (not a generation-time step). Use
**`src/music_channel/master_tracklist.py`** (`.venv`) — it fixes the harsh/piercing upper-mid+high
resonance defect of ACE/SA3 output, applies a measured tone correction, and levels every track
identically. See **`MASTERING_PLAYBOOK.md`** + the **`master-tracklist`** skill.

```bash
PY=D:/ai-music/.venv/Scripts/python.exe
$PY src/music_channel/master_tracklist.py --src output/<ts>/tracklist --out output/<ts>/tracklist
$PY ... --trim "02 resonance:8:3"   # one-off: cut 8s from END + 3s fade
$PY ... --no-tone                   # de-resonance + leveling only;  --lufs -14 for project std
```

The chain (per track, 48 kHz/24-bit): **HPF 30 → measured tone (`+2@45, -2@70, -2.5@300, +2@2.5k`)
→ multiband DYNAMIC de-resonance 2.2–12k → `treble -2.5@10k` → limiter (−1 dBFS) → loudnorm
I=−12:TP=−1:LRA=11 (two-pass)**.

- **De-resonance is the key fix:** narrow independent bands (`acrossover` 2200…12000, 8th order)
  each duck *only when a resonance spikes through them*, so steady air survives (a static notch
  can't catch the **sweep**; a flat treble cut goes **dark**). **Only ≥2.2 kHz is treated** — below
  that, prominent peaks are the *music*.
- Tone is **on by default**; **−12 LUFS** by user preference (`--lufs -14` for the conservative
  standard). Keep `-ar 48000` explicit. The tool prints `harshIN/harshOUT/dAir` per track;
  harshOUT target ≤ ~3.5 dB. **Mastering is polish, not repair** — a take that stays harsh needs
  regeneration, not more EQ.
- **Wired into `--mode assemble`** (`master_tracklist_inplace`; `.mastered` sentinel prevents
  double-processing).

### Per-song mastering — `Mastering/` (by-ear + autonomous)

Distinct from the automatic pre-video gate above: hand/agent mastering of an INDIVIDUAL chosen
track. Headless Ozone Advanced 12 + RX 11 via `pedalboard` in **`.venv-matchering`**; −14 LUFS /
−1 dBTP. Self-contained subsystem (`Mastering/scripts/` + `Mastering/knowledge/` + `README.md`).
- **By ear (interactive):** the **`master-music`** skill — measure → auto-baseline
  (`master_measure.py` vs the DnB `ref_curve.npy`) → tune band-by-band with `ozone_tune.py` (every
  band/punch/loudness + the escalation plugins, each a flag), one knob/round, teaching questions.
- **Autonomous REAL-mastering (OBJECTIVE, no ear-pick):** the **`auto-master` agent** masters to an
  **objective studio PASS** and finalizes itself. Stop condition = **`master_grade.py`**, a scorecard vs the
  statistical envelope of real commercial DnB masters (`build_reference.py` → `dnb_ref_stats.json`, learned from
  the **v2-LoRA's OWN 20 modern training tracks** `D:\ai-music\tuner-workspace\dataset` — Maduk/Hybrid Minds/
  Camo&Krooked/Grafix…, NOT the wrong-era "Essentials" comp): LEVELS, BALANCE, CLEAN (full-range resonance),
  DYNAMICS, MONO, PERCEPT (Audiobox PQ/CE + sharpness), **BALANCE/vocal** (demucs vocal-to-backing ratio),
  **PUNCH/transient**, **STEREO/width**. **`auto_master_loop.py`** closes the loop: start MINIMAL → grade →
  nudge ONLY the failing knob with the RIGHT specialist tool → until PASS. It drives the full Ozone/RX rig like
  a real engineer: dull-top→`--air` shelf then **`--exciter`** (harmonic REBUILD), soft-transient→**`--impact`**,
  loose-sub→**`--lowendfocus`**, forward-vocal→**demucs pre-seat** (`learn_vocal_balance.py` taught the corpus
  ratio), rough source→**RX `--declip`/`--denoise`** (auto-engaged on measured defects). **Air is lossless-
  anchored & mean-pulled** → the loop BRIGHTENS dull AI output toward the genre, stopping at a **per-song
  brightness ceiling** (back off when airharsh caps, or accept when the tools max out → "PASS (air at song
  ceiling)"). Data-driven truths: **DnB bass +14 over mid is CORRECT**; the woody 1–4 kHz knock to +7.5 is
  NORMAL; **punch/stereo/sub are ALREADY commercial-grade** in our output (measure-first — only the dull-top was
  a real gap), so those gates are robustness CHECKS that pass on good tracks (no over-processing). YouTube-quality
  refs are fine (8–14 kHz air survives lossy; lossless Maduk *Satellites* + Pendulum *In Silico* anchors confirm);
  the **deep** dull-top fix is **retrain-on-lossless**. Older **`auto_master.py`** (perceptual judging +
  `PLUGIN_TOOLBOX.md` escalation + demucs lift) is the escalation path when the loop can't pass. `.venv-demucs`.
  Tests: `tests/test_mastering.py`.
- **STEM mastering (studio path, opt-in — `stem_master.py`):** the highest-quality master. ACE-Step's
  **native `extract`** (base/SFT-only; turbo can't — `src/music_channel/ace15_extract.py`, `--no-normalize`
  = true-level stems) splits the track into EVERY stem, each fixed **in isolation** so a move with no
  side-effect path on the 2-buss becomes free: **de-ess/seat the vocal without dulling cymbals, MONO the
  sub at the source (`ozone_tune --mono-below`), punch the drums without pumping bass, tame the synth
  sweep alone.** Reassembly is **lossless by construction** — a `residual = source − Σ stems` stem makes
  `Σ stems + residual ≡ source` for ANY stem count (null ≈ −142 dB); silent stems auto-drop. **Same
  `master_grade.py` stop-condition**; the loop routes each failing gate to the stem that **OWNS** its
  frequency (+ vocal-ratio seated by the vocal stem gain, not a separate demucs rebalance), cached so
  only the changed stem re-renders. `ozone_tune.py --stem` = per-stem render (no Maximizer/loudnorm; the
  limiter+loudnorm run ONCE on the reassembled 2-buss). Extraction ~9 min (cached to `<src>/stems/`),
  so it's **opt-in** — the 2-buss `auto_master_loop.py` stays the fast default. Verified 23/23 on the
  pendulum track (22/23 in ONE pass: perfect mono low end, clean PQ/CE/sharp, vocal seated).
- **Polish, not repair** — a take that stays harsh/thin/buried after every tool is a *generation*
  floor → regenerate (`craft-music-prompt`). Exception: demucs can lift a buried vocal; stems can fix a
  cross-band tradeoff (the one EQ can't), but neither fixes a bad take.

### Video + Cover

**Video composition skill: `compile-video`** — the correct entry point for building a mix video.
Always use this skill; do not call `build_idle_video.py` or `video.py` directly without it.

**`build_idle_video.py`** (repo root) — the **only** builder for full mix videos. Animated idle
cover: art window animated (wind + blinks + wink), frame/tracklist static. 4K H.265 + AAC 320k.
`--songs <dir>` is relative to `output/mira_vol1/`; `--out` is absolute or relative to same.
**Every video folder must have a `BUILD_LOG.md`** documenting: tracks, animation clips, command,
output file, YouTube IDs, and any issues. This is mandatory — it's how we re-render without
confusion next time.

**`video.py`**: NOT for full mix videos. Plain looping still, no animation. Only for experiments
or volumes with no animated cover. **No EQ overlay (removed), no zoom by default** — `--zoom`
opts in if ever needed. Tracks → 4K H.265/AAC with 0.25 s equal-power crossfades.

**`cover_art.py`**: retro HUD frame (white/blue/red/yellow, chamfered, Gundam-influenced), rendered
4K natively (`RENDER_SCALE=2`). Accents pulled from cover pixels (`palette_from_image`;
`--static-frame` for fixed). Flex-start tracklist anchored to `REF_TRACKS=14`; outer BG pure black.

### Character animation (still → clip) — `animate_cover.py`

Animate a character still into a short in-character anime clip (Wan 2.2 **TI2V-5B**, I2V). **Full
method: the `animate-character` skill** (prompt-only helper: `craft-motion-prompt`). Essentials:

- **Two inputs: the image + the character's PERSONALITY.** READ `characters/<name>.md` first; make
  motion/demeanor fit her (Mira = calm/effortless → gentle, unhurried, understated). Personality-
  blind prompts come out generic and off-character.
- **Render 720p vertical 9:16** (`--max-side 1280`; Wan rounds to 704×1280, the 5B's native
  portrait bucket). The 5B is **720p-native — below ~720p motion goes chaotic**; a 480p file is a
  downscaled 720p render, never generated at 480p.
- **Proven recipe:** `--gguf --max-side 1280 --frames 65 --steps 30 --cfg 6 --count N`, **no
  `--interpolate`** (render raw, RIFE the keepers in post). `--frames` ceiling 65 (73+ thrashes to
  RAM); `--count N` = N seeds in one model load (the real speed win).
- **Prompt:** (1) anime-lock prefix `Anime style, 2D cel-shaded anime illustration`; (2) in-character
  demeanor; (3) ONE concrete motion as body mechanics + speed words; (4) **locks, front-loaded** —
  head/upper-body/hips, the mouth, and **EYES MUST STAY PERFECT** (eyes are the #1 identity-breaker;
  keep the head still so they don't warp); (5) **breast-jiggle physics** (soft-body weight, momentum,
  follow-through, settle), scaled to her vibe; (6) anti-realism / anti-distortion / anti-freeze
  negative. The init image carries the scene — **prompt only motion + locks.**
- **Movement amount = subtle-to-moderate ONLY — aggressive is OUR HARD LIMIT (verified 2026-06-27).**
  A/B'd gentle `_feat` motion vs `_agg` (fuller turns, bold skirt lift, bigger sway): the aggressive
  ones **distort at the peak** (dress melts, hands/fingers degrade, face drifts off-model); the
  `_feat` ones stayed clean. **Render only `_feat`-level motion** — a Wan TI2V-5B ceiling, not a
  prompt gap (pushing harder just breaks). Over-locking instead FREEZES the clip; fix with definite
  verbs on the ONE moving part + targeted locks + an in-frame destination. Verify with a frame-diff
  motion score (overall >1, head-region LOW vs body HIGH).

### Shorts (clip → alive dancing Short) — `clip_to_short.py`

Turn ONE tiny Wan clip (~2.7 s) into a full-length **dancing** Short by *editing* (Wan render is
expensive). `.venv`, ffmpeg/ffprobe + librosa, CPU. **Techniques reusable for any character-motion
Short.** Full doc: **`SHORTS_ANIMATION_PLAYBOOK.md`**; skill: **`animate-dance-short`**.

- **RENDER WAN AT TRUE 9:16** (720×1280 / 1080×1920) so no cropping is ever needed.
- Five locked ideas: (1) **interpolate to 96fps BEFORE speeding up** (`minterpolate=blend`; mci
  warps slow clips); (2) move = ease-in → slow bloom OUT → accelerating SHARP thrust IN → hard stop;
  (3) **off-beat humanity** (durations off the beat grid, never a metronome); (4) **bigger/fewer
  motions**, tune count via wind-up speed (`--density`, ~30%), NOT global speed; (5) camera =
  sub-pixel handheld drift + slow 5% push-in. Output **60fps**; `--speed` is a post-effect only.
- **Virtual camera** (`src/music_channel/shorts/camera.py`): per-frame OpenCV affine simulated in
  post, driven by the dance — reframe on pose-ends, frequency from a restlessness model, framing by
  pose depth, loop-aware, snap-masking jarring reversals. Same engine + knobs = different shots
  (selfie/model/performance/candid). See **`SHORTS_CAMERA_SCENARIOS.md`**.
- **Finish at 4K vertical 2160×3840** via the PIPED `src/music_channel/shorts/upscale_4k.py`:
  in-process decode → Real-ESRGAN x4 (anime6b, loaded once) → raw frames piped to ffmpeg, **encoded
  by NVENC** (hardware HEVC) + source audio — no PNG round-trip. NVENC is load-bearing (software
  libx265 can't drain the pipe → ffmpeg buffers frames in system RAM unbounded). `BATCH=2` mandatory.

### Metadata + Upload

**`metadata.py`**: Jinja2 title (`… | Vol {{ volume }}`), tracklist + timestamps, hashtags, tags.
One QWOPUS call writes the intro blurb — **inferred from the finished mix's songs** (their lyric-
derived titles), not mood/theme; title + tags still use the profile `moods`/`themes`.
`--character <name>` prepends the featured girl's personal hashtags ahead of the genre tags. Skill:
**`youtube-metadata`**.

**`youtube_upload.py`**: OAuth2 (`client_secret.json` / `token.json`, gitignored). **Always
`--privacy private` by default.** Skill: **`youtube-upload`**.

### Housekeeping

Delete intermediate/cache files at every stage (frames, segment clips, window-tracks, logs) — the
4K/video stages generate GBs; keep only deliverables.
