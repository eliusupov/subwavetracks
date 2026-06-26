---
name: remix-songs
description: Generate NEW, original drum & bass tracks via src/music_channel/remix.py — either from a saved profile, or INSPIRED BY an input song/YouTube URL (analyze its style → make an original track in that style with brand-new lyrics; no source audio in the output, so it's copyright-safe). Use when the user wants to make DnB tracks "based on"/"in the style of" a song or YouTube video, generate a batch of original tracks, or turn reference tracks into new music for the channel. NOT a literal cover/remix of the source audio (that's copyright-unsafe; see below) and NOT profile authoring (craft-music-prompt).
---

# Make original DnB tracks — from a profile, or inspired by input songs

`src/music_channel/remix.py` (runs under `.venv-baker`, the CLAP venv) is the channel's generation front-end.
It produces **fully original** DnB audio with **freshly-written lyrics** — never the source's
audio or words. Two modes, one generator (ACE-Step 1.5 text2music):

- **profile-based** — generate from a saved `config/genres` profile.
- **input-based ("inspiration")** — analyze an input song's *style* (BPM, key, mood,
  instrumentation, vocal character via librosa + CLAP) and generate an original DnB track
  in that style. The input is only a style reference; **its audio never enters the output.**

## ⚠️ Why inspiration, not a literal cover (copyright — this matters for the channel)

We tested ACE's audio-to-audio `cover` task and it CANNOT be made takedown-safe:
- `cover-noise ≤ 0.05` → ignores the source's melody anyway (≈ a different song)
- `cover-noise ≥ 0.10` → **reproduces the source composition** (chroma ~0.85–0.97 vs a
  0.54 "different-song" floor) = a derivative work
- no usable middle, AND any cover embeds the **source audio that YouTube Content ID
  fingerprints** — so covering a copyrighted track is a takedown/strike risk regardless.

So for anything not owned/licensed, **use inspiration mode** (original composition + new
lyrics ≈ the 0.54 floor → transformative). The raw `cover` task still lives in `ace15.py`
(`--cover`) for material the user owns or has licensed — never default to it for copyrighted
YouTube sources.

## Run it

```bash
PY=D:/ai-music/.venv-baker/Scripts/python.exe

# inspired by a YouTube song (reuses download.py / yt-dlp)
$PY src/music_channel/remix.py --url "https://www.youtube.com/watch?v=XXXX" --tracks 3
# multiple inputs -> ONE batch each
$PY src/music_channel/remix.py --input a.wav --input b.wav --tracks 3
# profile-based (no input)
$PY src/music_channel/remix.py --profile liquid_dnb --tracks 4
```

- `--url` / `--input` / `--profile` are all repeatable; each gets its own batch.
- `--tracks N` — tracks per input/profile (default 3). Per-seed pool sampling + fresh
  lyrics make each track in a batch different.
- `--fallback-profile` — used if an input can't be downloaded/analyzed (default `liquid_dnb`),
  so a run still produces tracks (the "not enough input → profile fallback" path).

Output (all on D: via the `output/` junction): mastered + quality-scored takes in
`output/remix/candidates/<name>/`, report (PQ/CE, ranked) at `output/remix/reports/<name>.md`.
Per-input batches are named from the file stem / URL; an inspired profile is saved to
`output/remix/profiles/baked_<name>_ace15.yaml` (which `profiles.load_genre` resolves by name).

> GPU: the script loads/frees its own models (CLAP for analysis → freed → ace15's lyric LLM
> + audio model per call). Make sure nothing big is already resident (`lms ps`).

## Constraints / notes

- **Lyrics are always new** (written by ace15's lyric LLM, themed from the profile's
  moods — never the source's words). Tracks are vocal by default.
- **Vocal-quality caveat:** ACE's sung vocals currently score below the Audiobox gate
  (PQ ~6 / CE ~3.7 vs the 6.5/5.0 floor), so vocal takes often show as `fail` in the report
  even though they're usable — treat the gate as a *ranking* here and listen, or generate
  more `--tracks` for best-of-N. (Instrumental profiles pass cleanly; tune the gate as ACE
  vocals improve.)
- **Multiple inputs = one batch per input** (per-input style, 1:1).
- Promotion is manual: a human listens to `output/remix/candidates/<name>/` and picks winners
  to compile (`video.py`). Inspired profiles in `output/remix/profiles/` can be promoted into
  `config/genres/` if one becomes a keeper.
