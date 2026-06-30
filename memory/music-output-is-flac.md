---
name: music-output-is-flac
description: "all generated music is FLAC now (was WAV) — lossless but lighter/faster; ACE-Step + SA3 + _master rename + remix + download all WRITE .flac; every reader accepts BOTH .flac and legacy .wav so in-flight wav sessions still assemble"
metadata: 
  node_type: memory
  type: project
  originSessionId: ab22e76c-d799-4e58-93b6-734542f7ca40
---

**Music output switched WAV → FLAC on 2026-06-29** (user: "output music as .flac from now on, faster and
lighter… no more .wav"). FLAC is **lossless**, so no quality loss — just smaller files + faster I/O. Done
across generation AND the video pipeline.

**Writes `.flac`** (no new `.wav`): `ace15.py` / `ace15_base.py` / `ace15_extract.py` (`audio_format="flac"`
— FLAC is ACE-Step's own `AudioSaver` default, fully supported), `music.py` (SA3, `torchaudio.save(...,
bits_per_sample=24)` so the float master isn't truncated to FLAC's 16-bit default), `run_full_generation.py`
+ `remix.py` (`_master.flac`; remix analysis slice `.flac`), `download.py` (`mix.flac`).

**Reads accept BOTH `.flac` + legacy `.wav`** so existing wav tracklists (e.g. mira_vol1) still assemble:
all globs match both (`name_tracks`, `run_full_flow` ×3, `master_tracklist`); the track/seed/master regexes
(`metadata.TRACK_RE` = `\[(.+)_(\d+)\]\.(?:wav|flac)$`, etc.) accept both; **final naming + tracklist staging
PRESERVE the source extension** (new takes stay `.flac`, legacy `.wav` stays `.wav`). `master_tracklist.py`
picks the render codec by container — **24-bit FLAC** (`-c:a flac -sample_fmt s32`) for `.flac`, `pcm_s24le`
for legacy `.wav` (the old hardcoded `pcm_s24le` would have failed the FLAC muxer). `quality.py`
(`torchaudio.load`) and the ffmpeg crossfade/mux in `video.py` are format-agnostic — no change; **final
video audio stays AAC 320k**.

**Verified** end-to-end (2026-06-29): synthetic-FLAC smoke test through master_tracklist (→ flac 24-bit) →
torchaudio.load → metadata regex → ffmpeg crossfade→aac all pass; all 11 touched files `py_compile` clean.

**Not converted (deliberate):** bespoke per-Short scratch (`build_dance.py`/`camera.py` `_au.wav`) — frozen
one-off throwaways. The reusable `clip_to_short.py` scratch IS `.flac` now. Relates to
[[mastering-removed-from-pipeline]], [[two-engine-music-pipeline]], [[video-static-only]].
