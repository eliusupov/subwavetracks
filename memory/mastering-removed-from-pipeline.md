---
name: mastering-removed-from-pipeline
description: Mastering removed from GENERATION pipeline 2026-06-19; but a MANDATORY per-volume PRE-VIDEO master is now master_tracklist.py (de-resonance+tone+-12LUFS, 2026-06-23, replaces the old HPF→limiter→loudnorm one-liner), in place on tracklist/
metadata: 
  node_type: memory
  type: project
  originSessionId: d1295840-f05e-4ba9-9446-c439705a7383
---

**PRE-VIDEO MASTERING IS MANDATORY (standing user rule).** Mastering is gone from the *generation*
pipeline (below), but before ANY video is compiled, master EVERY track in the tracklist **in place**
(no `_mastered` suffix). As of **2026-06-23** the tool is **`src/music_channel/master_tracklist.py`**
(`.venv`), which REPLACED the old `HPF→limiter→loudnorm` one-liner — that was too weak for the harsh
ACE/SA3 resonance defect. Full reasoning in **`docs/MASTERING_PLAYBOOK.md`** + the **`master-tracklist`**
skill; do NOT relearn the iteration.
```bash
D:/ai-music/.venv/Scripts/python.exe src/music_channel/master_tracklist.py \
  --src output/<ts>/tracklist --out output/<ts>/tracklist   # in place; --trim "02 resonance:8:3"; --no-tone; --lufs -14
```
**The defect:** ACE/SA3 output has sharp, often **sweeping** resonant peaks in the upper-mids/highs
(vocal bite/sibilance/fizz) that sound ear-piercing. A static notch can't catch the sweep; a treble
cut goes **dark/muted**. **The fix = multiband DYNAMIC de-resonance:** narrow independent bands
(`acrossover` 2200 2800 3500 4400 5500 7000 9000 11000 12000, 8th order) each `acompressor`-duck
**only when a resonance spikes through them** (thr 0.018, ratio 4) → steady air survives. **Only
≥2.2 kHz is treated** — below that, prominent peaks are the MUSIC (melody/vocal fundamentals);
flattening them guts the track (this was the big trap). Full chain: HPF30 → measured tone
(+2@45,−2@70,−2.5@300,+2@2.5k) → de-reson → treble −2.5@10k → limiter −1dBFS → loudnorm
**−12** LUFS/−1 TP (two-pass). **Tone ON by default** (beat `--no-tone` "clean" in an A/B —
"easy win for FULL"). **−12 not −14** by user pref (denser; YT still normalizes ~−14). Verify via the
printed `harshOUT` (target ≤~3.5 dB) + `dAir`. **Mastering is polish, not repair** — a take that stays
harsh needs **regeneration** (higher steps), not more EQ. **WIRED into `run_full_flow.py --mode
assemble`** (`master_tracklist_inplace`, `.mastered` sentinel = no double-process) before the video
build; `video.py`/`build_idle_video.py` read the `tracklist/` audio directly (**now `.flac`** — output is
FLAC everywhere as of 2026-06-29 [[music-output-is-flac]]; readers still accept legacy `.wav`). Documented in CLAUDE.md, the
`master-tracklist` + `sort-tracklist` skills. First applied: Mira Vol 1 (14 tracks) 2026-06-23 (see
[[youtube-upload-pipeline]]). `master.py` is now legacy standalone-only. Does NOT contradict the
removal below — that killed the tone+glue chain at *generation* time; this is the *video-assembly*
gate.

---

**Mastering was REMOVED from the pipeline on 2026-06-19** at the user's request ("our
mastering kills the sounds", "youtube does its own no?"). The user is correct: YouTube
re-normalizes loudness on playback (~-14 LUFS, only attenuates louder content, never boosts),
and the master chain (tone-shaping EQ + glue comp + loudnorm + limiter) was over-processing
the already-finished generator output.

**How it was removed (surgical, no naming ripple):** the orchestrator master helpers —
`run_full_generation.py::_master` and `src/music_channel/remix.py::master` (the third,
`profile_baker/bake.py::master`, went away when `profile_baker/` was deleted 2026-06-26)
— are now PASSTHROUGHS. They leave the raw take's audio untouched and only rename it to the
`_master.flac` name (was `.wav`; readers accept both) that downstream naming (`name_tracks.py` regex),
scoring (`quality.py`), and video compile still key off. The `_master` suffix is now just a label, not a processing step.
`run_full_flow.py` needed no change (it just copies the remix's already-produced track).

**`src/music_channel/master.py` survives as a STANDALONE manual tool only** — nothing in the
pipeline calls it. It gained a **`--light`** mode (added same day): rumble-cut highpass →
loudnorm → limiter only, dropping the tone EQ + glue comp (`LIGHT_PRE_CHAIN`/`LIGHT_LRA=20`,
`master(..., light=True)` / `--light` CLI flag). Use it by hand if you ever want to master one
wav; default (non-light) still runs the old full chain.

**Quality-gate caveat:** `quality.py` historically skipped a clip gate because the master was
TP-limited. With mastering gone the take is no longer TP-limited, but ACE/SA3 raw output is
internally peak-normalized below 0 dBFS so clipping still isn't a practical concern — re-add a
true-peak check in `quality.py` if that ever changes. Related: [[music-quality-gate]].
