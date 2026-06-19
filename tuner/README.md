# Tuner — liquid-DnB LoRA for ACE-Step 1.5

Goal: **better drum & bass.** Train a LoRA on real liquid/melodic DnB so ACE-Step 1.5
generates fully ORIGINAL, full-length tracks in that style — and specifically **fix the
vocal defect** (out of the box ACE sings too high / in the wrong key; the keyscale-pin +
warm-voice settings only band-aid it). Design rationale + risks: `../improver/LORA_TRAINING_PLAN.md`.

## Stack (uses the vendored ACE-Step-1.5 trainer)

- Trainer: `D:\ai-music\ACE-Step-1.5\train.py` (Side-Step "training_v2"), run with the
  **ace15 venv** `D:\ai-music\.venv-ace15\Scripts\python.exe`.
- `train.py --preprocess` (audio+lyrics+annotations → tensors) then `train.py fixed
  --model-variant turbo` (trains against the **turbo** DiT we actually run → no base-mismatch).
- LoKr alternative exists (~10× faster, ~5 min) — consider if LoRA training is slow.
- Dataset-prep helpers live HERE in `tuner/`; audio/dataset live on **D:** (never C:).

## Workspace (on D:, gitignored — large audio)

```
D:\ai-music\tuner-workspace\
  mix.wav  mix.info.json        # the source mix (7j4WQ5qOBZY, 148.7 min, 89 chapters)
  dataset\NN_<slug>.wav         # the 20 chosen training tracks (built by build_dataset.py)
  dataset\NN_<slug>.lyrics.txt  # (next) per-track lyrics
  dataset\NN_<slug>.json        # (next) per-track caption/bpm/keyscale/language
  tensors\                      # (next) preprocessed training tensors
D:\ai-music\lora\liquid_dnb\    # (next) trained adapter output
```

## Pipeline

1. **Download** — `yt_dlp` → `mix.wav` + `mix.info.json`. (DONE for 7j4WQ5qOBZY.)
2. **Select + slice** — `build_dataset.py`: SELECTION of chapter indices → `dataset/NN_*.wav`,
   5 s edge-trim per boundary. `--list` prints the tracklist. (DONE — 20 tracks.)
3. **Annotate** *(next)* — per track: caption + bpm + keyscale + language, and lyrics
   (`.lyrics.txt`) for vocal tracks. bpm/key via librosa (reuse `profile_baker/features.py`);
   captions via LM/CLAP; lyrics via local transcription (vocal tracks) or `[instrumental]`.
4. **Preprocess** — `train.py --preprocess --audio-dir dataset --tensor-output tensors
   --checkpoint-dir <ckpts> --model-variant turbo`.
5. **Train** — `train.py fixed --dataset-dir tensors --output-dir D:\ai-music\lora\liquid_dnb
   --model-variant turbo --checkpoint-dir <ckpts>` (10–20 songs → ~800 epochs ref; batch 1).
6. **Wire in** — add `--lora <path>` + `--lora-scale` to `src/music_channel/ace15.py`.
7. **Validate** — generate originals (no source audio), `quality.py` gate, listen,
   chroma-check vs. training tracks to confirm it generalizes (not memorizes).

## The 20 training tracks (2 Maduk + 9 vocal + 9 instrumental)

Source mix has only 2 Maduk tracks; chosen with the user 2026-06-19 as "2 Maduk + 18 from
this mix, balanced vocal/instrumental spread." Re-run `build_dataset.py --list` to see all.

Maduk: Colours, Company (feat. Juul). Vocal: Flume/Vera Blue, Technimatic, Monrroe,
Andromedik, Hybrid Minds, Dossa & Locuzzed, Grafix/Royall, The Outsiders, The Prototypes.
Instrumental: Sub Focus, Camo & Krooked ×2 (Kallisto, Loa), Grafix ×2 (Radiance, Rain Fall
Down), Flite, GLXY, Logistics, Silence Groove.

## Status / resume-here (2026-06-19)

- DONE: tuner folder, mix re-downloaded (the earlier copy was deleted in the space cleanup),
  20 tracks sliced to `dataset/`.
- NEXT: annotation stage (captions + bpm/key + lyrics) — `tuner/annotate.py` to build.

## Vocal vs instrumental — generation policy (user, 2026-06-19)

Generation is **ace15-only**, and **the model decides** whether to sing. At generation time
we will sometimes pass **no lyrics** and let it choose vocals-or-instrumental, so the LoRA must
do both. The dataset therefore keeps both modes: vocal tracks carry transcribed `.lyrics.txt`;
instrumental tracks use `[instrumental]`. Lyric *accuracy* is secondary (we're teaching vocal
register/pitch/key + the instrumental mode), so a quick local transcription suffices — no
hand-perfecting.
