# PHASE 1 — Keys & BPM: data-driven pools, majors where the genre earns them

Status: DONE (2026-07-08 — T4 gated batch output/20260708_101745: 5/6 takes passed PQ floor 7.95; new pools landed in real takes — BPM 174/175/176, keys incl. A minor + G major from the expanded pool)

## Goal
Every profile varies key per take from a pool grounded in real reference-track data (like techno's
`bpm_pool` already is), city pop's key stops being uncontrolled, and liquid DnB gets tempo
variation around its canonical 174.

## Why
- `config/genres/liquid_dnb.yaml` → `vocal.keyscale_pool: ["E minor", "F minor", "G minor"]` —
  3 adjacent minors, no majors, though euphoric festival liquid uses relative-major lifts.
- `config/genres/citypop.yaml` → **no `vocal.keyscale_pool` / `keyscale` at all** →
  `profiles.vocal_keyscale` falls back to `DEFAULT_KEYSCALE = ""` (`src/music_channel/profiles.py:63`)
  = ACE auto-detects the key, uncontrolled (the exact drift the pin was added to prevent).
  `citypop.key_pool` (text) only fed the since-removed SA3 `build_prompt` path — vestigial, citypop is ACE-only.
- `liquid_dnb.bpm_range: [174, 174]` — zero tempo variety.
- Keys must be ACE canonical `"<Note> minor"` / `"<Note> major"` — validate against
  `VALID_KEYSCALES` in the ACE checkout (`D:\ai-music\ACE-Step-1.5\acestep\constants.py`).

## Tasks

### T1 — Measure real key/BPM distributions from the LoRA training datasets (no GPU)
The training datasets were already annotated — per-clip `keyscale` + `bpm` live in each
workspace's `dataset/dataset.json` (written by `src/music_channel/training/annotate.py`).
1. Locate the dataset.json files: `Get-ChildItem D:\ai-music\*workspace*\dataset\dataset.json`
   (known: liquid v3 = `D:\ai-music\liquicity-tuner-workspace\dataset\dataset.json`; techno and
   vaporwave workspaces are siblings under `D:\ai-music\` — find them the same way).
2. Write a THROWAWAY script under `D:\ai-music\tmp\` (never C:) that loads each dataset.json and
   prints the keyscale histogram and bpm histogram (samples[].keyscale / samples[].bpm — check the
   actual field names in the file first). Any venv with stdlib json works; no GPU.
   - Caveat: liquid v3 was annotated with `fixed_bpm: 174` (see
     `src/music_channel/training/specs/liquid_dnb_v3.yaml`), so its BPM column is useless — for liquid BPM use
     research instead (T3). Its KEY column is real (librosa key detection ran).
   - If a genre's dataset.json is missing or lacks keys, fall back: run key detection over its
     source FLACs with a small librosa script in `.venv-baker`
     (`D:\ai-music\.venv-baker\Scripts\python.exe`), writing results to `D:\ai-music\tmp\`.
3. Record the histograms in this file (paste under a `## T1 results` heading) — they justify T2.

### T2 — Expand each profile's `vocal.keyscale_pool`
Edit the `config/genres/*.yaml` files. Pool entries must appear in ACE `VALID_KEYSCALES`.
Weight by repetition (a pool is sampled uniformly — repeat an entry to weight it), like
`citypop.bpm_pool` already does.
1. **liquid_dnb**: keep E/F/G minor dominant; add the top 2-3 additional minors from T1's
   histogram AND 1-2 relative majors for the euphoric lane (e.g. G major/A♭ major if E/F minor
   dominate — relative major of the measured minors). Target pool size ~6-8 with weighting.
2. **liquid_dnb_male_pendulum**: leave as-is (profile is benched, `disabled: true`; its 4-key pool
   already comes from the real In Silico catalogue). Skip.
3. **progressive_techno**: widen modestly from T1 (its dataset histogram) — add 1-2 measured
   minors; NO majors (prog techno stays dark; the citypop lesson about genre-true harmony cuts
   both ways). `progressive_techno_melodic` inherits (yaml `base:`) — confirm it doesn't restate
   `vocal:` (shallow merge would drop the pool; today it doesn't restate it).
4. **citypop**: add its FIRST explicit `vocal.keyscale_pool` + `keyscale` fallback, from T1's
   vaporwave-dataset histogram + city-pop research (WebSearch: real city pop lives in major-7
   territory and its relative minors — e.g. "Plastic Love" = D minor over major-7 changes).
   Target ~5-6 entries mixing majors + relative minors. **citypop_mallsoft** inherits `vocal:`
   only if it doesn't restate it — mallsoft DOES restate `vocal:` (shallow merge!) so add the same
   pool (or a darker subset) to mallsoft's `vocal:` block explicitly.
5. Update the comment above each pool: source = measured histogram + date, mirroring the
   documentation style already used in those yamls.

### T3 — Unlock liquid BPM
1. In `config/genres/liquid_dnb.yaml`, replace `bpm_range: [174, 174]` with a weighted
   `bpm_pool: [172, 174, 174, 174, 175, 176]` (`pick_bpm` prefers `bpm_pool` over `bpm_range` —
   `src/music_channel/profiles.py:237`). Keep `bpm_range: [172, 176]` as documented intent.
   174 stays dominant (3× weight): the canonical tempo remains the center, the variation is felt
   as groove, not genre drift.
2. `liquid_dnb_atmospheric` inherits (it sets no bpm fields — verify). Pendulum overrides its own
   `bpm_range` — untouched.
3. Do NOT put BPM in any prompt text (hard rule in the yaml comments: tempo is a PARAM).

### T4 — Verify with a gated generation batch (GPU — ask user first if > ~30 min)
1. Check GPU free (`nvidia-smi`), then run one instrumental batch through the existing gate, e.g.:
   `D:\ai-music\.venv\Scripts\python.exe src\music_channel\run_full_generation.py --engine ace15 --profile liquid_dnb --target 3 --batch 3`
   (seedless; the `--target` loop applies the PQ floor automatically).
2. Confirm in the run's `qc_report.md` / ACE score sheet that keys and BPMs vary across takes and
   match the new pools; confirm the PQ pass-rate is not worse than recent liquid runs.
3. Repeat for citypop with a 2-3 take batch (its floor via `quality_gate.py` defaults).
4. Delete rejected takes' intermediates (housekeeping); keep the passing FLACs for the user.

## Verification
- `python -c` smoke: `profiles.load_genre('citypop')` returns the new pool;
  `profiles.vocal_keyscale(g, random.Random())` over 50 draws returns only pool members (no `""`).
- Every pool entry string-matches an entry in ACE's `VALID_KEYSCALES`.
- T4 batch: keys/BPMs vary per take; PQ floors hold; user listens to 2-3 takes and confirms
  no genre drift (especially the major-key liquid takes — if they read as "not liquid", drop the
  majors back out; the pool change is one-line reversible).

## Success criteria
- No profile resolves to `DEFAULT_KEYSCALE ""` anymore.
- liquid_dnb: ≥6 keys incl. ≥1 major; BPM varies within 172-176, 174 dominant.
- All changes documented in-yaml (source + date), and this file's Status set DONE with the T1
  histograms pasted in.

## T1 results (2026-07-08)

**Dataset/source-audio inventory** (`Get-ChildItem`-equivalent sweep of `D:\ai-music\*workspace*`):
only `liquicity-tuner-workspace\dataset\dataset.json` (liquid_dnb_v3, 511 samples) exists.
`progtech-tuner-workspace/` and `vaporwave-tuner-workspace/` were cleaned post-training (only a
stray yt-dlp `mix.info.json` remains in each — no dataset.json, no source audio for vaporwave).
Progressive techno's *original* source FLACs (120 tracks, per `src/music_channel/training/specs/
progressive_techno.yaml`) still exist under `D:\Downloads\VA - Progressive Collection [Forward
Music] FLAC\...\Vol. 18-2025` and `...\Vol. 19-2026` — used those directly. Vaporwave/citypop has
no local audio left anywhere → fell back to WebSearch research for its key pool (T2.4).

**liquid_dnb_v3** — `dataset.json`'s `keyscale` column is **EMPTY for all 511 samples** (`Counter({'':
511})`) — annotate.py's fast/fixed_bpm path apparently skipped key detection entirely, not just
BPM (the phase file's assumption that "its KEY column is real" was wrong). Fell back to running
librosa Krumhansl-Schmuckler key detection directly on the 511 dataset WAV clips (30s/clip, stride-3
sample = 171 files, `D:\ai-music\tmp\t1_key_detect.py`):
```
F minor: 16   E minor: 13   C minor: 13   G major: 10   G minor: 9   C# minor: 9   A minor: 9
D# major: 9   C major: 8    B minor: 7    G# minor: 7   D major: 6   F major: 6    E major: 6
F# minor: 6   D# minor: 5   A# major: 5   A major: 5    A# minor: 4  C# major: 2   G# major: 2
B major: 1
```
(`bpm` column is `Counter({174: 511})` — confirmed useless, `fixed_bpm: 174` per spec; T3 used
researched groove-variation instead, not this column.)

**progressive_techno** — no dataset.json/annotated data survived; ran the same librosa key-detect
script over the actual 120-track training corpus (stride-2, 30 files/vol × 2 vols = 60 files,
30s/clip):
```
Vol.18: G# minor 5, G minor 5, F minor 4, F# minor 4, D major 3, C major 2, D minor 2, G major 2, E minor 2, A minor 1
Vol.19: G# minor 5, F minor 5, F# minor 3, C# major 3, G minor 3, A minor 2, D minor 2, A major 1, E major 1, C# minor 1, G major 1, C major 1, A# minor 1, C minor 1
Combined top minors: G# minor(10), F minor(9), G minor(8), F# minor(7), D minor(4), A minor(3)
```

**citypop / vaporwave** — no source audio survives locally (workspace holds only a yt-dlp info.json
for the single source mix video, no downloaded audio, no dataset.json). Used WebSearch research
instead (T2.4): "Mayonaka no Door / Stay With Me" (Miki Matsubara) = F major; "Ride On Time"
(Tatsuro Yamashita) = D major; "Plastic Love" (Mariya Takeuchi) = D minor over major-7 changes
(F major's relative minor) — [Hooktheory/tab sources cited in T2.4's yaml comment].
