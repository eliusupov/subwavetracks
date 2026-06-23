---
name: master-tracklist
description: Master a folder of AI-generated .wav tracks before building a video — fixes the harsh/piercing upper-mid+high resonance defect of ACE-Step/SA3 output via multiband DYNAMIC de-resonance, applies a measured tone correction, and levels to -12 LUFS. Use before assembling any volume/video, or whenever the user says tracks sound harsh/bitey/piercing/screechy. This is the MANDATORY pre-video mastering gate.
---

# Master a tracklist (de-resonance + tone + leveling)

The single source of truth is **`MASTERING_PLAYBOOK.md`** (root) — read it for the full reasoning.
The tool is **`src/music_channel/master_tracklist.py`**. This skill is the quick operating guide.

## The defect you're fixing

ACE-Step / SA3 tracks carry sharp, often **sweeping** resonant peaks in the upper-mids/highs
(vocal bite, sibilance, fizz) that sound *ear-piercing*. You CANNOT fix this with a static notch
(the peak moves) or a treble cut (the whole track goes dark). The fix is a **multiband dynamic
de-resonator**: narrow independent bands across 2.2–12k, each ducking only when a resonance spikes
through it, so steady air survives.

## Run it

```bash
PY=D:/ai-music/.venv/Scripts/python.exe
# pre-video master, IN PLACE on the picked tracklist (the standard call):
$PY src/music_channel/master_tracklist.py --src output/<ts>/tracklist --out output/<ts>/tracklist
# keep originals untouched — render copies into a sibling folder:
$PY src/music_channel/master_tracklist.py --src .../tracklist --out .../tracklist_eq
```

Flags:
- `--trim "<name-prefix>:<cut_s>:<fade_s>"` — one-off: cut from the END + fade out (e.g.
  `--trim "02 resonance:8:3"`). Repeatable.
- `--no-tone` — de-resonance + leveling only (the "CLEAN" variant). Default is tone **on** (it
  won the A/B).
- `--lufs -14` — project-standard loudness instead of the default −12.

## What it prints (verify every run)

Per track: `harshIN  @Hz  harshOUT  @Hz  dAir`.
- **harshOUT** = worst harsh-zone (2.2–13k) peak prominence over local trend. **Target ≤ ~3.5 dB.**
- **dAir** = air change vs the input. Slightly negative is fine (we tame the raw top); a full-tone
  master reads ~−2 vs the *raw* original, ~−1 vs a prior EQ'd master. Watch for runaway darkening.

If a track stays harsh (harshOUT high), that take likely needs **regeneration** (higher steps),
not more EQ — mastering is polish, not repair.

## Hard rules

- **Never modify the source library.** In the full-flow, `tracklist/` holds the user's *picked
  copies*, so in-place is correct there. If the user says "don't touch originals," render to a
  separate `--out` folder.
- **Only treat ≥ 2.2 kHz.** Below that, prominent peaks are the melody/vocal — flattening them
  guts the music. Do not "fix every band."
- **Two-pass loudnorm, `-ar 48000` explicit** — the tool already does this; don't hand-roll a
  one-pass version.

## Pipeline wiring

`run_full_flow.py --mode assemble` runs this **automatically** in place on `tracklist/*.wav`
before the video build (guarded by a `.mastered` sentinel so re-running assemble won't
double-process). When assembling via the orchestrator you don't call this by hand — it's the
mandatory gate. Call it manually only for ad-hoc mastering or when not using the orchestrator.
