# Profile Baker

> Reference-driven, **fully-automated** profile generation for the music pipeline.
> Take a DnB mix the user likes → analyze it ONCE (model-agnostic) → derive a **separate,
> engine-tuned `baked_profiles/baked_<name>_<engine>.yaml` per engine** (SA3, ACE 1.5) from
> that same source → generate → auto-score against the reference → **loop until enough
> takes pass the threshold**. No paid APIs; everything local on the RTX 4080 SUPER. Baked
> profiles stay in `baked_profiles/`, out of the parent `config/genres/`, until a human
> decides one is fit and promotes it by copying the yaml over.

**Core is model-agnostic; output is per-engine.** download/segment/analyze fingerprint the
source once into `refs/analysis.json`. Synthesis and baking then branch per engine, because
the engines read different fields (`engine_specs.py` is the single source of that boundary):
SA3 (`build_prompt`) keys off the rich `music_prompt` + pools; ACE 1.5 (`build_caption`)
IGNORES `music_prompt` and keys off `display_name` (the style string), `bpm_range`, the
`vocal:` block and `effects_pool`. So one source → two profiles, each optimized for its engine.

This folder is a self-contained subsystem of the parent `youtube-music-channel` project.
Read the parent `../CLAUDE.md` and `../PROGRESS.md` for the engine/venv layout first.

---

## Why this exists

The parent pipeline's `config/genres/*.yaml` profiles were hand-written guesses. The user
wants profiles **derived from real reference tracks they actually like** — starting from a
liquid/melodic DnB mix (`youtube.com/watch?v=7j4WQ5qOBZY`). "Good" means **genre-fitting
and not boring** — better than generic AI slop. Because judging that by hand for every take
is slow, the baker judges it with an **automated battery of metrics** and iterates the
profile unattended until the battery passes.

## The process (end to end)

```
download → segment → analyze → synthesize profile → generate → score → (iterate) → ship
```

1. **download** (`download.py`) — `yt-dlp` pulls the mix to `refs/mix.wav` (+ metadata
   incl. chapters/description to `refs/mix.json`). Needs ffmpeg on PATH (winget).
2. **segment** (`segment.py`) — split the continuous mix into individual songs.
   **Tracklist first:** use the video's chapters; else parse a timestamped tracklist from
   the description. **Audio fallback:** if neither exists, librosa novelty segmentation.
   Slices land in `refs/tracks/NN_<slug>.wav` (a few seconds trimmed at each boundary to
   skip beatmatched crossfades).
3. **analyze** (`analyze.py`) — per slice: **librosa** → BPM, key+mode, structure (segment
   count), RMS/dynamic-range, spectral movement, onset density; **CLAP** → top-k zero-shot
   tags from a DnB vocabulary (leads, moods, textures, vocal presence) + a 512-d audio
   embedding. Writes `refs/analysis.json` plus a **reference centroid embedding** and the
   in-reference track→centroid similarity distribution (this calibrates the genre-fit
   threshold; see Scoring).
4. **synthesize** (`profile_synth.py --engine sa3,ace15`) — from the one analysis, emit a
   profile **per engine** (`baked_profiles/baked_<name>_<engine>.yaml`), each shaped for
   the fields that engine consumes (`engine_specs.py`):
   - **SA3**: LLM-written rich `music_prompt` + `negative_prompt`, dominant keys → `key_pool`,
     lead tags → `lead_pool`, mood tags → `mood_pool`, effect tags → `effects_pool`.
   - **ACE 1.5**: LLM-written `display_name` STYLE string (what `build_caption` keys on),
     `bpm_range`, a TUNED `vocal:` block (`_voice_for`), and `effects_pool`. Voices are
     **warm + low-register** ("low alto, mellow, full-bodied") — the earlier breathy/airy
     descriptor pushed ACE into shrill high vocals; anti-shrill terms also go in
     `negative_prompt` (SA3 uses it). ACE **still sings** by default; instrumental is an
     **explicit opt-in** — set `vocal: {instrumental: true}` and `ace15.py` skips lyric
     writing, passes `lyrics="[Instrumental]"` + `instrumental=True`, and `build_caption`
     drops the voice descriptor. (We do NOT auto-force instrumental from a CLAP "no vocals"
     tag — that wrongly silenced vocals; the fix for bad vocals is tuning, not removal.)
   `profiles.load_genre` checks `config/genres/` first, then falls back to
   `baked_profiles/`, so engine scripts and an explicit `--profile baked_x` resolve these
   by name without any promotion — but the orchestrator's default "every
   `config/genres/*.yaml`" run never sees them, since they don't live there.
5. **generate + score + iterate** (`bake.py --name <name> --engine sa3,ace15` + `score.py`) —
   bakes **each engine independently**, optimizing ITS OWN profile: per round, generate K
   seeds with that engine → master (parent `master.py`) → **name** → score every take → keep
   passers. If `< M` passers, the LLM revises the field THAT engine reads
   (`engine_specs.tweak_field` — SA3's `music_prompt`, ACE's `display_name` style),
   regenerate. Repeat until `≥ M` passers **or** the per-engine round/time budget. Per-engine
   tables in `reports/<engine>/round_NN.{json,md}`; `reports/summary.md` covers all engines.
   **Naming is the baker's job:** each round's takes are titled by `name_takes` (which shells
   out to the parent `name_tracks.py --baked`), giving baked takes a `baker_` filename prefix
   and a `baker_track_names.md` per round folder. The orchestrator's naming pass skips
   `baked_*` profiles, so baked titles only ever come from here.

## Scoring — what "good" means (the automated gate)

A take **PASSES** only if it clears ALL of the **objective** checks. The gate is
deliberately a **battery of independent checks** (not one composite score) so slop can't
pass by gaming a single number. Every sub-score is logged to `reports/` for ranking.

1. **BPM** within ±3 of the profile target (tolerates half/double-time detection);
   **key** detectable and stable (not atonal, `key_confidence ≥ 0.30`).
2. **Loudness/quality** — finite samples, audible (peak above the silence floor); the
   master limiter handles true-peak so clipping isn't separately gated.
3. **Anti-boring battery** (must pass ≥3 of 5): structural novelty (≥N distinct segments —
   has intro/build/drop, not one loop); dynamic-range above floor; spectral movement above
   floor; repetition not excessive (self-similarity off-diagonal in a target band); onset
   density in a sensible band.

**Genre fit is NOT a hard gate (changed 2026-06-17).** CLAP audio↔audio cosine similarity
to the reference **centroid** (`centroid_sim`) is computed and logged, but only as a
**ranking / tweak-steering** signal — never pass/fail. Why: it's a *relative* distance.
With a small batch the old "≈60th-percentile calibrated threshold" rejected perfectly
listenable takes just for sorting below the batch median (the real-vs-AI domain gap means
even good AI takes sit ~0.6–0.78 vs the reference's ~0.87 self-similarity). Genre fit is
instead enforced **upstream** — the profile is *derived from the reference* — so the gate
stays objective and `centroid_sim` ranks the survivors and points the LLM tweak toward the
reference sound. (The audio↔text DnB-vs-off-genre margin is still computed, logged-only.)

> **Known risk:** any automated "interesting" metric is gameable. Mitigations: the battery
> (multiple independent checks), data-driven thresholds, and full logging. Sanity gates in
> tests: a real reference track must PASS `score.py`; an off-genre clip must FAIL.

## Environment

Isolated venv **`D:\ai-music\.venv-baker`** (Python 3.11) — same one-venv-per-stack rule as
the rest of the project. The baker orchestrator runs here and **shells out** to the engine
venvs for generation (exactly like `../src/music_channel/run_full_generation.py`).

| piece | where |
|-------|-------|
| baker venv | `D:\ai-music\.venv-baker\Scripts\python.exe` |
| tool stack | `requirements-baker.txt` (yt-dlp, librosa, soundfile, numpy, scipy, laion_clap, torch+torchvision cu124) |
| CLAP checkpoint | `D:\ai-music\clap-models\music_audioset_epoch_15_esc_90.14.pt` (HTSAT-base, `enable_fusion=False`) |
| SA3 engine | `D:\ai-music\.venv\Scripts\python.exe` `../src/music_channel/music.py` |
| ACE 1.5 engine | `D:\ai-music\.venv-ace15\Scripts\python.exe` `../src/music_channel/ace15.py` |
| mastering | parent `../src/music_channel/master.py` (engine-agnostic) |
| LLM | **LM Studio** `http://localhost:1234`. Baker default is the `QWOPUS` constant in `llm.py`, now `qwen3.6-35b-a3b-uncensored-hauhaucs-aggressive@iq4_xs` (2026-06-18; load→synthesize→unload, monopolizes the GPU so we free it before generating). `--llm qwopus_fallback` falls back to the older `qwopus3.6-35b-a3b-v1-mtp`; `--llm gemma` falls back further to `google/gemma-4-e4b`. Reuses the `../src/music_channel/lyrics_llm.py` HTTP/load/unload pattern. |
| ffmpeg | winget (`C:\Users\elius\AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe`) or PATH |

YuE is intentionally **excluded** from the bake loop (slowest engine); revisit once SA3 +
ACE 1.5 profiles prove out.

## Commands

```bash
PY=D:/ai-music/.venv-baker/Scripts/python.exe

# 1. download the reference mix
$PY profile_baker/download.py "https://www.youtube.com/watch?v=7j4WQ5qOBZY"
# 2. split into per-song slices
$PY profile_baker/segment.py
# 3. analyze each slice -> refs/analysis.json (+ centroid, sim distribution)
$PY profile_baker/analyze.py
# 4. synthesize a profile PER engine -> profile_baker/baked_profiles/baked_<name>_<engine>.yaml
$PY profile_baker/profile_synth.py --name liquid_baked --engine sa3,ace15
# 5. run the bake loop (bakes each engine's own profile, independently)
$PY profile_baker/bake.py --name liquid_baked --engine sa3,ace15 \
    --seeds 4 --target-pass 3 --max-rounds 6
```

### Bake from a SINGLE song (not the whole-mix aggregate)

The core is not hard-wired to the whole mix. `analyze.py --only <substr>` fingerprints
just the matching slice(s) to a custom `--out`; `profile_synth.py` / `bake.py` /
`score.py` all take `--analysis <path>` to use it. So one reference *track* can drive its
own profiles (e.g. track 31 "Flite – Kairos"):

```bash
$PY profile_baker/analyze.py --only flite_kairos --out profile_baker/refs/analysis_kairos.json
$PY profile_baker/profile_synth.py --name kairos --engine sa3,ace15 \
    --analysis profile_baker/refs/analysis_kairos.json
$PY profile_baker/bake.py --name kairos --engine sa3,ace15 --seeds 4 --target-pass 3 \
    --max-rounds 3 --analysis profile_baker/refs/analysis_kairos.json
```

### "Listen" to a slice — a deep human-readable report for tuning

`listen.py` dumps EVERYTHING about one slice (full features, ALL CLAP tags ranked per
category, a section-by-section evolution pass, LLM prose notes, and a "profile knobs"
block) to `refs/listen_<stem>.md` — for tuning profiles by ear-on-paper. Use `--llm gemma`
for the prose: the big qwopus model is a reasoner and spends its token budget thinking,
returning empty content here.

```bash
$PY profile_baker/listen.py --track flite_kairos --llm gemma
```

## Layout

```
profile_baker/
  CLAUDE.md  requirements-baker.txt
  engine_specs.py   # THE model boundary: per-engine plumbing + which fields it consumes
  download.py  segment.py  analyze.py     # model-agnostic core (fingerprint the source)
  #   analyze.py: --only <substr> + --out <path> -> fingerprint a SINGLE slice
  features.py  clap_util.py  llm.py        # shared helpers
  listen.py                                # deep human-readable report for one slice
  profile_synth.py  score.py  bake.py      # per-engine synthesis + scoring + bake loop
  #   all three accept --analysis <path> (default refs/analysis.json)
  refs/                  # mix.wav, mix.json, tracks/, analysis.json     (gitignored)
  candidates/<profile>/  # generated+mastered+NAMED takes per round       (gitignored)
  #   takes are 'baker_<Title> [<profile>_<seed>].wav' + baker_track_names.md per round
  reports/<engine>/      # round_NN.{json,md}; reports/summary.md         (gitignored)
  baked_profiles/        # baked_<name>_<engine>.yaml — NOT config/genres/, see below
```

Output profiles (one per engine, both resolved via `profiles.load_genre`'s
`config/genres/` → `baked_profiles/` fallback):
`profile_baker/baked_profiles/baked_<name>_sa3.yaml`,
`profile_baker/baked_profiles/baked_<name>_ace15.yaml`. They stay out of
`config/genres/` — and so out of the orchestrator's default run — until a human listens
and promotes a winner by copying its yaml into `config/genres/`.

## Status / resume-here

- **Phase 0 (tooling) — DONE.** `.venv-baker` built; torch 2.6.0+cu124 + torchvision
  0.21.0 (CUDA verified), librosa 0.11, soundfile, numpy 1.26.4, scipy, yt-dlp, laion_clap
  1.1.7 (transformers 5.12.1 — loads + embeds on GPU, verified). CLAP music checkpoint
  downloaded.
- **Phase 1–3 — DONE & RUN on the reference mix.** `download.py` pulled the mix (148.7 min,
  1.7 GB wav, **89 chapters**); `segment.py` cut **84** slices via chapters; `analyze.py`
  wrote `refs/analysis.json` (BPM 172, dominant key F minor, leads = vocal-like synth /
  strings / Rhodes, mostly instrumental).
- **Per-engine synthesis — DONE.** `profile_synth.py --engine sa3,ace15` (via qwopus) wrote
  `baked_liquid_baked_sa3.yaml` (rich music_prompt + pools) and `baked_liquid_baked_ace15.yaml`
  (display_name style = "melodic liquid drum and bass, soulful, atmospheric, rolling breakbeats"
  + vocal + effects). Both load + build correctly (SA3→build_prompt, ACE→build_caption).
- **`score.py` — DONE & validated:** real reference tracks PASS, pink-noise/sine FAIL;
  genre-fit cleanly separates (real ≈0.85–0.92 vs noise 0.04 / tone 0.16).
- **`bake.py` — refactored to per-engine + de-gated genre-fit; exercised on both engines.**
  Single-slice **Kairos** bakes run end-to-end (`analysis_kairos.json` → `baked_kairos_sa3`
  / `baked_kairos_ace15`). 4-seed/engine run: all takes clear the objective gate; ranked by
  `centroid_sim`.
- **Single-slice analysis (2026-06-17):** `analyze.py --only/--out` + `--analysis` on
  synth/score/bake let one reference *track* drive its own profiles. `listen.py` added for
  deep per-slice inspection (Kairos report at `refs/listen_31_flite_kairos.md`).
- **ACE vocal tuning (2026-06-17):** the off-putting high vocals were a too-airy voice
  descriptor, not a reason to drop vocals. `_voice_for` now emits WARM, LOW-register voices;
  anti-shrill terms added to `negative_prompt`. ACE keeps singing by default; `vocal:
  {instrumental: true}` is an explicit opt-in (wired via `is_instrumental` + `build_caption`
  + `ace15.py`), NOT auto-set from CLAP.
- **Baker-owned naming (2026-06-17):** `bake.py` now names each round's takes
  (`name_takes` → `name_tracks.py --baked`), so baked takes get a `baker_` filename prefix
  + `baker_track_names.md`. The orchestrator's `name_tracks.py` pass now SKIPS `baked_*`
  profiles (default), so baked titles come only from the baker; orchestrator generation is
  untouched.
- **Baked profiles relocated out of `config/genres/` (2026-06-17):** they now live in
  `profile_baker/baked_profiles/` so the orchestrator's default "every
  `config/genres/*.yaml`" run is generation-clean of unvetted bakes too, not just
  naming-clean. `profiles.GENRE_DIR`/`load_genre` (parent `src/music_channel/profiles.py`)
  falls back to `BAKED_DIR` when a name isn't found in `config/genres/`, so `bake.py`,
  `profile_synth.py`, and an explicit `--profile baked_x` orchestrator run still resolve
  them by name. Promotion is a manual step: copy the chosen `baked_<name>_<engine>.yaml`
  into `config/genres/` (rename if you want it out of the `baked_` naming convention).
- **Next:** listen to the Kairos takes (`candidates/baked_kairos_*/round_01/`) and decide
  whether the de-gated objective bar is the right quality bar, or whether to re-add a soft
  `centroid_sim` floor. Then bake the whole-mix `liquid_baked` profiles the same way.

## Remix — input-based "inspiration" generation (2026-06-18, `remix.py`)

`remix.py` is a second front-end (distinct from `bake.py`, which optimizes *profiles*): it
**generates finished original tracks**, either from a saved profile or **inspired by an
input song / YouTube URL**. Verified end-to-end.

- **Two modes, one generator (ACE-Step 1.5 text2music, original audio + fresh lyrics):**
  `--profile <name>` (profile-based) and `--input <file>` / `--url <youtube>` (input-based).
  All three flags repeat → **one batch per input/profile**. `--tracks N` per batch.
- **Input-based = "inspiration", NOT cover:** analyze the input's style (librosa bpm/key +
  CLAP mood/texture/vocal tags via `analyze_one`) → write a derived ace15 profile
  (`baked_<name>_ace15.yaml`, vocal so lyrics are fresh) → generate. **No source audio
  enters the output.** Not enough input (bad download / silent / <20s) → `--fallback-profile`.
- **WHY not a literal cover (copyright — load-bearing):** ACE's audio-to-audio `cover` task
  (wired in `ace15.py --cover`, kept only for OWNED/licensed material) cannot be made
  takedown-safe. Measured chroma-similarity to source (per-frame chroma-cosine; 0.54 =
  different-song floor, ~1.0 = identical): `cover-noise 0.05→0.50`, `0.10→0.85`, `0.20→0.88`,
  `0.5→0.94`, `0.9→0.98` — a cliff between 0.05 and 0.10 with no safe middle, AND any cover
  embeds the source audio that YouTube **Content ID** fingerprints. `audio_cover_strength`
  barely moves similarity (0.15/0.3/0.5 all ≈0.88). So covering copyrighted tracks = strike
  bait. **Inspiration output measured 0.564 vs the source = transformative/safe**, at
  PQ 7.93 / CE 7.18 (passed the quality gate, with vocals).
- **Lyrics are always new:** `ace15` → `lyrics_llm` (qwopus, `max_tokens=4096` so the reasoner
  finishes thinking and emits; static fallback). Never the source's words.
- **Gate = quality-only** (`src/music_channel/quality.py`, Audiobox PQ/CE). Vocal caveat: ACE
  vocals are inconsistent and often dip below the gate — treat it as ranking, generate more
  `--tracks`, pick by ear. Output → `candidates/remix/<name>/`, report → `reports/remix/<name>.md`.
- **GPU:** CLAP (analysis) is freed (`_free_clap`) before generation; ace15 loads its own
  lyric LLM + audio model. See the `remix-songs` skill and the `remix-inspiration-mode` memory.

```bash
PY=D:/ai-music/.venv-baker/Scripts/python.exe
$PY profile_baker/remix.py --url "https://www.youtube.com/watch?v=XXXX" --tracks 3   # inspired-by
$PY profile_baker/remix.py --input a.wav --input b.wav --tracks 3                    # one batch each
$PY profile_baker/remix.py --profile liquid_dnb --tracks 4                           # profile-based
```

## Gotchas (hard-won)

- `laion_clap` needs **torchvision** (undeclared dep) — install the matching cu124 build.
- `laion_clap` downgrades **numpy to <2** (1.26.4); that's expected and fine for the stack.
- The CLAP music checkpoint requires `CLAP_Module(enable_fusion=False, amodel='HTSAT-base')`
  — wrong amodel/fusion = shape-mismatch on load.
- `yt-dlp` wav extraction needs ffmpeg; pass `--ffmpeg-location` or have it on PATH.
- The LLM and the audio engines both want the 16 GB VRAM — never co-resident. Always
  unload the LLM (`lyrics_llm.unload_model`) before generating.
- Don't trust a piped command's exit code (it's the pipe's). Verify audio with `ffprobe`;
  grep out engine noise (`Xet`/`hf_xet`/`it/s`).
