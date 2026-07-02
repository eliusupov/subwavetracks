# Tuner — liquid-DnB LoRA for ACE-Step 1.5

Goal: **better drum & bass.** Train a LoRA on real liquid/melodic DnB so ACE-Step 1.5
generates fully ORIGINAL, full-length tracks in that style — and specifically **fix the
vocal defect** (out of the box ACE sings too high / in the wrong key; the keyscale-pin +
warm-voice settings only band-aid it). Design rationale + risks: `../docs/improver/LORA_TRAINING_PLAN.md`.

## Stack (uses the vendored ACE-Step-1.5 trainer)

- Trainer: `D:\ai-music\ACE-Step-1.5\train.py` (Side-Step "training_v2"), run with the
  **ace15 venv** `D:\ai-music\.venv-ace15\Scripts\python.exe`.
- `train.py --preprocess` (audio+lyrics+annotations → tensors) then `train.py fixed
  --model-variant turbo` (trains against the **turbo** DiT we actually run → no base-mismatch).
- LoKr alternative exists (~10× faster, ~5 min) — consider if LoRA training is slow.
- Dataset-prep helpers live HERE in `tuner/`; audio/dataset live on **D:** (never C:).

## FULL SONGS, not mix slices (2026-06-21)

The original LoRA was trained on chapter slices cut from ONE continuous DJ mix
(7j4WQ5qOBZY). A DJ mix crossfades away every intro/outro, so those ~66–145 s slices were
song MIDDLES — the model never saw a full intro → build → drop → outro arc. The dataset is
now built from **full standalone tracks** (the same 20), downloaded individually, and the
preprocess pass no longer truncates them. `build_dataset.py` downloads full songs;
`preprocess.py` auto-sets `--max-duration` to the longest track so nothing is clipped.

## Workspace (on D:, gitignored — large audio)

```
D:\ai-music\tuner-workspace\
  dataset\NN_<slug>.wav         # the 20 FULL training tracks (downloaded by build_dataset.py)
  dataset\dataset.json          # per-track caption/bpm/keyscale/lyrics (annotate.py)
  tensors_xl\                   # preprocessed training tensors (preprocess.py)
D:\ai-music\lora\liquid_dnb\    # trained adapter output (train.py)
```

## Pipeline

1. **Download full songs** — `build_dataset.py`: yt-dlp `ytsearch1:` each of the 20 tracks
   → `dataset/NN_<slug>.wav`, full length, NO slicing/edge-trim. `--list` prints the list.
2. **Annotate** — `annotate.py`: per track caption + bpm + keyscale + language + lyrics
   (Whisper for vocal tracks, `[Instrumental]` otherwise) → `dataset/dataset.json`.
3. **Preprocess** — `preprocess.py`: clears `tensors_xl`, auto-sets `--max-duration` to the
   longest track (so outros survive), runs ACE `fixed --preprocess` → `tensors_xl/`.
4. **Train** — `train.py` → `D:\ai-music\lora\liquid_dnb` (xl_turbo, 400 epochs, batch 1).
5. **Wire in** — add `--lora <path>` + `--lora-scale` to `src/music_channel/ace15.py`.
6. **Validate** — generate originals (no source audio), `quality.py` gate, listen,
   chroma-check vs. training tracks to confirm it generalizes (not memorizes).

## The 20 training tracks (2 Maduk + 9 vocal + 9 instrumental)

Source mix has only 2 Maduk tracks; chosen with the user 2026-06-19 as "2 Maduk + 18 from
this mix, balanced vocal/instrumental spread." Re-run `build_dataset.py --list` to see all.

Maduk: Colours, Company (feat. Juul). Vocal: Flume/Vera Blue, Technimatic, Monrroe,
Andromedik, Hybrid Minds, Dossa & Locuzzed, Grafix/Royall, The Outsiders, The Prototypes.
Instrumental: Sub Focus, Camo & Krooked ×2 (Kallisto, Loa), Grafix ×2 (Radiance, Rain Fall
Down), Flite, GLXY, Logistics, Silence Groove.

## Status / resume-here (2026-06-21)

- The first LoRA (`D:\ai-music\lora\liquid_dnb\final`, 400 ep, loss ~0.78) was trained on
  mix SLICES — logs in `tuner-workspace/{train,preprocess_xl}.log`.
- RETRAIN ON FULL SONGS pending: `build_dataset.py` now downloads the 20 full tracks (no
  slicing) and `preprocess.py` preserves outros. To redo:
  1. `.venv-baker` python `tuner/build_dataset.py`  (download 20 full songs)
  2. `.venv-baker` python `tuner/annotate.py`        (→ dataset.json)
  3. `.venv-ace15` python `tuner/preprocess.py`      (auto max-duration, fresh tensors_xl)
  4. `.venv-ace15` python `tuner/train.py`           (~1 hr)
  Then re-validate (scale sweep + quality gate + chroma-check) before shipping.

## Vocal vs instrumental — generation policy (user, 2026-06-19)

Generation is **ace15-only**, and **the model decides** whether to sing. At generation time
we will sometimes pass **no lyrics** and let it choose vocals-or-instrumental, so the LoRA must
do both. The dataset therefore keeps both modes: vocal tracks carry transcribed `.lyrics.txt`;
instrumental tracks use `[instrumental]`. Lyric *accuracy* is secondary (we're teaching vocal
register/pitch/key + the instrumental mode), so a quick local transcription suffices — no
hand-perfecting.
