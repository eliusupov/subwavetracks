---
name: sort-tracklist
description: Analyze a folder of tracks with librosa and suggest a coherent DJ mix order by energy arc, key compatibility, and spectral brightness. Use to order tracks for a mix/volume before the assemble step.
disable-model-invocation: false
---

# Sort tracklist for coherent mix order

Before suggesting any order, **always analyze the audio first** — never guess from profile
names alone. `analyze_tracklist.py` (`.venv-baker`) extracts the features that actually
drive the ordering decision.

## Run the analysis

```bash
PY=D:/ai-music/.venv-baker/Scripts/python.exe
$PY src/music_channel/analyze_tracklist.py output/<session>/tracklist
# or any folder of tracks (.flac / legacy .wav)
$PY src/music_channel/analyze_tracklist.py output/mira_vol1/tracklist
```

Output columns: `File | BPM | RMS | RMS_std | Brightness | Key`

## What each feature means for ordering

| Feature | What it measures | How to use |
|---------|-----------------|-----------|
| **RMS** | Average loudness/energy | Drives the energy arc — build toward peaks, taper after |
| **RMS_std** | Dynamics within the track | High = lots of internal variation (breakdowns, drops) — good for the mix's breakdown slot |
| **Brightness** (spectral centroid) | How bright/airy vs dark/heavy | Contrast tool — alternate high/low to avoid ear fatigue |
| **Key** | Estimated musical key | Route transitions through related keys for harmonic flow |
| **BPM** | Tempo | **Unreliable for DnB** — librosa half-time-locks (86.1 = 172 BPM). All tracks from the same DnB session are the same tempo; ignore BPM for ordering. |

## Energy arc for a 14-track liquid DnB mix

```
Tracks  1–2:  low-medium (opener — don't peak early)
Tracks  3–6:  build to first peak (highest RMS track here)
Tracks  7–8:  breathe/descend (bright vocal or wordless female)
Track   9:    breakdown pivot (pick highest RMS_std track)
Track  10:    parallel key lift (e.g. C min → C maj = classic rebuild move)
Tracks 11–13: second build to climax
Track  14:    closer (can taper or end strong)
```

## Key compatibility shortcuts

- **Same key** = always safe, use for consecutive tracks in same energy zone
- **Relative major/minor** (e.g. C maj ↔ A min) = very smooth, good for rebuild section
- **Parallel major/minor** (e.g. C min → C maj) = emotional lift, ideal after breakdown
- **Half-step** (e.g. F# min → F min) = works in DnB, feels like a forward push
- **Avoid** large chromatic leaps mid-mix; save them for after a breakdown (reset moment)

## Renaming files for assemble

The assemble step sorts tracklist files by filename. Prefix with `NN ` (two digits + space):

```bash
# Example: swap tracks 11 and 12
mv "tracklist/11 foo.wav" "tracklist/12 foo.wav"
mv "tracklist/12 bar.wav" "tracklist/11 bar.wav"
```

The `ffprobe_util._title` strip removes the `NN ` prefix from display names automatically.

## After ordering: master before building the video

Once the order is locked, **master every track in `tracklist/` in place** (`.flac`; legacy `.wav` too) with
`src/music_channel/master_tracklist.py` — a MANDATORY step before any video is compiled (standing
user rule). Do it after renaming (so the `NN ` prefixes are already set) and before the
assemble step:

```bash
D:/ai-music/.venv/Scripts/python.exe src/music_channel/master_tracklist.py \
  --src output/<session>/tracklist --out output/<session>/tracklist
```

This fixes the harsh ACE-Step resonance defect (multiband dynamic de-resonance), applies a measured
tone correction, and levels every track to −12 LUFS so the volume is matched. The `assemble` mode
of `run_full_flow.py` runs it automatically. See the **`master-tracklist`** skill +
**`docs/MASTERING_PLAYBOOK.md`** + CLAUDE.md "Pre-video mastering".

## Reporting back to the user

1. Show the raw analysis table first — let the user see the data.
2. Explain the ordering in terms of the arc (what's the first peak, where's the breakdown,
   what's the second peak, what closes).
3. Note key transitions explicitly for the breakdown→rebuild pivot.
4. Rename files only after the user confirms the order.
