---
name: train-music-lora
description: Train (or retrain) a music-genre LoRA on ACE-Step from a folder of real reference tracks — genre-aware dataset cutting, annotate, preprocess, train, validate. Use to build/improve a genre's adapter from a local catalog ("train a DnB v3 LoRA from these tracks", "retrain the techno LoRA on this folder"). NOT inventing a new genre+profile end-to-end (new-genre); NOT a character/image LoRA (create-character).
disable-model-invocation: false
---

# Train a music-genre LoRA from local tracks

Train one ACE-Step style LoRA on a curated folder of full songs. This is the LoRA-only
subset of `new-genre` — use it when the genre/profile already exists and you just want a
better adapter from real audio (e.g. `liquid_dnb_v3` from the Liquicity catalog vs v2's
mix-slices). Everything local on the RTX 4080 (16 GB); no paid APIs.

**Mechanics live in `genre-initiator/NEW_GENRE_PLAYBOOK.md` (stages 3–8) — read it.** This
skill adds the one thing it doesn't spell out: **the cut/annotate knobs are GENRE-DEPENDENT.**
Reuse the existing scripts (`build_dataset.py`, `annotate.py`, ACE `train.py`) — do NOT write
new cut code (we already shipped a worse energy-max-sum cutter once; the canonical
`pick_window` is better — see below).

## ⭐ The genre decides the approach — don't default these

### 1. Where to cut each song (the load-bearing one)
`build_dataset.py --audio-dir` cuts **ONE energy-PEAK-centered window per song** via
`pick_window`: it finds the smoothed (~12 s) energy peak (the drop) and places the window so
the peak sits ~45 % in → the clip spans **build → drop → breakdown** in one piece. That
lead-in *before* the drop is the point.

| Genre shape | Cut approach |
|---|---|
| **Drop-centric electronic** (DnB, dubstep, neuro, jump-up, big-room/house, trap) | Peak-centered window (`build_dataset.py --audio-dir`, default `lead_frac 0.45`). Captures the build INTO the drop. ✅ this is the proven method. |
| **Long-form** (prog/melodic techno, trance, 6–12 min tracks) | Windowing is **mandatory** — ACE preprocess front-truncates to the first ~240 s and would lose the drop. Same peak-centered cut. |
| **Steady / loop / formless** (vaporwave, mallsoft, ambient, lofi) | No single "drop" to center on — peak-centering is harmless but not meaningful. Vaporwave used **chopped-loop** slicing (Eccojams aesthetic), not this. Match the genre's real form; the lyric/loop handling matters more than the window. |

**NEVER use a max-energy-SUM window** (slide window, pick highest total RMS). It sits *on* the
loudest sustained block and starts mid-drop, dropping the buildup. Peak-centered ≠ energy-max.

**Window length:** ≤240 s (preprocess cap). 180–220 s typical. Keep ≤180 if 16 GB VRAM is
tight at train time (or add `--gradient-checkpointing`). `--window-sec` sets it.

### 2. BPM floor — librosa half-times fast genres
`bpm_floor` doubles any detection below it. Set it BELOW the real tempo, ABOVE the half-time.

| Genre | Real BPM | `bpm_floor` |
|---|---|---|
| DnB / liquid / neuro | 170–176 | **120** (doubles ~85→172) |
| Prog / melodic techno | 120–125 | **75** (doubles only true half-times; leaves 118/123 alone) |
| Lofi / vaporwave / chill | 70–90 | **0** (NEVER double — it's already right) |

### 3. Vocal policy — does the genre sing?
- **Vocal genres** (liquid DnB, pop, city pop): leave `instrumental_only` unset → Whisper
  auto-detects vocal vs instrumental per clip, captions `emotive sung vocals`/`instrumental`,
  grabs approximate lyrics free. (We write our own lyrics at gen time, so transcription
  accuracy is not load-bearing — no manual review needed for a *sound* LoRA.) Set
  `vocal_tracks: [..]` only if you know the vocal clips by ear (beats auto-detect).
- **Instrumental genres** (techno, ambient): `instrumental_only: true` → skips Whisper
  entirely, tags every clip `[Instrumental]`. Faster, no GPU for annotate.

**Lyrics from ONLINE beats Whisper when the tracks are KNOWN** (a named label catalog, e.g.
Liquicity). The real published lyrics are on the web (Genius/Musixmatch/etc.) and are far
cleaner than Whisper, which *mishears* heavily-produced/reverbed melodic singing AND — worse —
**stalls/loops for 30s+ on instrumental clips** (its temperature-fallback retries every
"failed" segment ~6×). For a known catalog, prefer: identify the vocal clips, fetch their real
lyrics online, and only fall back to Whisper for anything you can't find. This is both higher
quality and avoids the instrumental-clip stalls entirely.
- If you DO run Whisper: pass `temperature=0` + `condition_on_previous_text=False` (kills the
  loop/stall) and DON'T use `vad_filter` (Silero VAD silently drops melodic singing — measured
  0 vs 80–396s of vocals on known-vocal tracks).
- `annotate.py` fast-path spec flags (uniform-tempo + vocal-marked windows, e.g. liquid_dnb_v3):
  `fixed_bpm: <n>` skips librosa entirely; `vocal_window_marker: v` = a clip is vocal iff its
  build window-type token is `v` (Whisper only those; energy windows tagged instrumental with
  no Whisper). Cuts Whisper to the vocal clips only — no stalls.

### 4. Exclusions (catalog hygiene, set per dataset)
A label discography bundles junk that poisons training — filter at cut time:
`--max-sec 1200` drops continuous **DJ "Album Mix" megamixes** (transition-contaminated —
the playbook's core warning); `--min-sec 90` drops fragments/interludes.

### 5. Epochs scale with DATASET SIZE, not genre
ACE LoRA tutorial + Side-Step guide. **Do NOT reuse a small-set epoch count on a big set**
(v2's 800 ep was for ~20 mix-slices; 366 tracks ≈ 60).

| Dataset | Epochs |
|---|---|
| 1–10 songs | 200–500 |
| 10–50 songs | 100–200 |
| **50+ songs** | **50–100** |

Train params (genre-agnostic): `--adapter-type lora --rank 64` (alpha 128, lr 1e-4,
`training_shift 3.0` for turbo, batch 1, grad-accum 4), `--save-every 10`. **LoKr** is a ~10×
faster alternative adapter (experimental). Watch `loss/train` — flat early or rising = stop
(overfit).

## Pipeline (reuse these, two venvs — CHECK GPU first, per CLAUDE.md)

```bash
PYB=D:/ai-music/.venv-baker/Scripts/python.exe       # cut + annotate
PYA=D:/ai-music/.venv-ace15/Scripts/python.exe       # preprocess + train
WS=D:\ai-music\<genre>-tuner-workspace

# 1. CUT — genre-aware window per song (local-files mode)
$PYB genre-initiator/tuner/build_dataset.py --audio-dir "<src folder(s)>" \
     --out "$WS\dataset" --window-sec 220 --min-sec 90 --max-sec 1200

# 2. ANNOTATE — BPM/key/caption (+ Whisper vocal-detect unless instrumental_only)
$PYB genre-initiator/tuner/annotate.py --spec genre-initiator/specs/<genre>.yaml

# 3. PREPROCESS — audio+annotations -> tensors (EXITS; rm -rf tensors_xl first if re-annotating)
PYTHONUTF8=1 $PYA D:\ai-music\ACE-Step-1.5\train.py --yes --plain fixed --preprocess \
    --audio-dir "$WS\dataset" --dataset-json "$WS\dataset\dataset.json" \
    --tensor-output "$WS\tensors_xl" --dataset-dir "$WS\tensors_xl" \
    --checkpoint-dir D:\ai-music\ACE-Step-1.5\checkpoints \
    --model-variant acestep-v15-xl-turbo --base-model xl_turbo \
    --output-dir D:\ai-music\lora\<genre>

# 4. TRAIN — epochs by dataset size (table above)
PYTHONUTF8=1 $PYA D:\ai-music\ACE-Step-1.5\train.py --yes --plain fixed \
    --dataset-dir "$WS\tensors_xl" --output-dir D:\ai-music\lora\<genre> \
    --checkpoint-dir D:\ai-music\ACE-Step-1.5\checkpoints \
    --model-variant acestep-v15-xl-turbo --base-model xl_turbo \
    --adapter-type lora --rank 64 --epochs <by-size> --save-every 10
```

## Steps
1. **Spec** — `genre-initiator/specs/<genre>.yaml`: `genre`, `workspace`, `base_style`
   (genre-true caption stem), `bpm_floor` (table 2), vocal policy (table 3), `language`.
2. **Cut** (baker) — pick window approach by table 1; set `--window-sec` + exclusions (table 4).
   Verify the count and spot-check 2–3 window placements look like build→drop→breakdown.
3. **Annotate** (baker, GPU if vocal) — writes `dataset/dataset.json`. Check vocal/instr split.
4. **Preprocess** (ace15, GPU) — tensors. `rm -rf tensors_xl` first if you re-annotated.
5. **Train** (ace15, GPU, ~1 hr) — epochs by table 5. Watch the loss; keep best checkpoint.
6. **Wire + validate** — point the profile's `lora:` at the new adapter, sweep scale (0.4–0.6),
   quality-gate takes, **chroma-check vs training tracks** for originality. Keep the prior
   version as rollback until the new one wins.

## Gotchas
- **GPU contention** — annotate (Whisper) + preprocess + train all need VRAM. CHECK first
  (`nvidia-smi`); if the user is generating, queue these — don't overlap loads.
- **Re-annotate ⇒ `rm -rf tensors_xl`** — preprocess keys on audio and SKIPS existing tensors,
  silently reusing stale captions/lyrics otherwise.
- **`--output-dir` is required even for `--preprocess`** (ACE `fixed` exits 2 without it).
- `build_dataset.py` writes **WAV**; `annotate.py` reads wav+flac. ACE preprocess accepts both.
