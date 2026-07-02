---
name: mastering-genre-aware
description: "mastering resolves GENRE first (ask→detect) and grades vs a per-genre reference envelope, not always DnB"
metadata: 
  node_type: memory
  type: project
  originSessionId: 57434a7f-8afe-4b9b-94b4-d23cb55c77b6
---

Mastering is genre-aware now — the reference (baseline curve + `master_grade.py` envelope) is
per-genre, and the WRONG one masters to the wrong target (techno vs DnB chases huge sub + a dark top;
DnB vs techno guts the bass). The **auto-master agent** does **Step 0 — genre first**: use the
user's genre if given → else DETECT (it has no AskUserQuestion, so it can't ask directly).

- **Detector:** `Mastering/scripts/detect_genre.py` (`.venv-baker`, CLAP zero-shot, reuses `clap_util`).
  Prints ranked genres + the exact `--stats`/`--ref` to use; resolves genre→slug→`<slug>_ref_stats.json`,
  falls back to `dnb_ref_stats.json` and SAYS SO when no reference exists. Validated: the techno track
  → "progressive house"/techno → slug `techno`.
- **References present** (`Mastering/scripts/*_ref_stats.json` + `*_ref_curve.npy`): `dnb`, `dnb_pendulum`,
  `techno` (60 Progressive Collection Vol.19 masters: bass ~+19 over mid, dark air ~−16), `citypop`
  (built 2026-06-30 from Tomoko Aran *Sunny Side Memories* 2017 remaster, n=12: air rolled −20 dB,
  warm low-mid, crest ~16.7, −14 LUFS; narrow min/max — one album, widen with more). `detect_genre.py`
  maps `city pop`→`citypop`.
- **Wiring:** `master_measure.py --ref <slug>_ref_curve.npy`; `master_grade.py`/`auto_master_loop.py
  --stats <slug>_ref_stats.json`. `build_reference.py` now: glob-escapes the folder (paths with `[]`),
  parallelizes with `--jobs` (default min(cpu,8)), and writes `<slug>_ref_curve.npy` from `--out` (no
  longer clobbers `dnb_ref_curve.npy`). `loudness()` now decodes ffmpeg stderr `encoding="utf-8",
  errors="replace"` — non-ASCII tags (e.g. Japanese 亜蘭知子) previously crashed the whole build via cp1252.
- **Validated win:** the techno track auto-mastered to a STUDIO-QUALITY PASS vs the techno envelope by
  ACCEPTING the big bass (+22) + woody knock (+4.2) and only brightening the top — moves the DnB ref
  would have gotten wrong. See [[objective-master-grader-loop]], [[mastering-is-genre-agnostic]],
  [[auto-master-agent]].

**master_tracklist.py itself (the mandatory pre-video master) is genre-AGNOSTIC** — pure measurement:
tames harsh-zone resonance spikes (2.2–13k) dynamically, **preserves air** (guards `dAir > -1.5`, never
brightens OR darkens), levels to −12 LUFS. No `genre`/`profile`/`reference` branch — safe on any genre
as-is (it does NOT fight vaporwave's intentionally rolled-off highs). The genre-specific bias lives ONLY
in the grader/auto-master path above — do NOT grade a genre against another genre's reference stats;
making the grader work for a new genre = build its `build_reference.py` corpus first.
(Absorbed the former `mastering-is-genre-agnostic` memory, 2026-07-02.)
