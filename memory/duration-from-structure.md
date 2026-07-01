---
name: duration-from-structure
description: "track duration: instrumental = uniformly random (no long-bias since 2026-07-01); vocal = counted from the agent's lyrics; per-genre structure: block (opt-in) via instrumental_structure = one CANONICAL fixed arc, DATA-DRIVEN from yaml `sections` (techno Build→Drop→Breakdown→Build→Drop→Outro no [Intro]; DnB Intro→Build→Drop→Breakdown→Build→Drop→Outro keeps a musical [Intro]), ONE breakdown, no [Rebuild], length does NOT add stages"
metadata:
  node_type: memory
  type: project
  originSessionId: f897a9df-8080-4a80-ab44-0ce0179d8590
---

Track DURATION (2026-06-30 — superseding the short-lived structure-calibrated system, which was
over-engineered): **no structure pools.** `profiles.duration_for(genre, lyrics, instrumental, rng)`:

- **Instrumental** → a **uniformly-random** length: `rng.uniform(lo, hi)` over `length_range_sec`
  (the old `triangular(lo,hi,hi)` long-bias was dropped 2026-07-01, user asked for plain min–max).
  The take renders the bare `[Instrumental]` token **unless the genre carries a `structure:` block** —
  then `profiles.instrumental_structure(genre, dur, bpm, rng)` (wired in `ace15.generate_one` after
  dur+bpm are picked) replaces it with a **canonical FIXED arc**. The arc is **DATA-DRIVEN** — read from
  the block's `sections:` (else the techno default); `[Outro]` is auto-appended, `long_extra` optionally
  overrides the added trio. **Techno** = `Build→Drop→Breakdown→Build→Drop→Outro` (research-revised
  2026-07-01: ONE big breakdown, TWO drops; dropped the non-canonical `[Rebuild]`, renamed
  `[Main]`→`[Drop]` = ACE-standard peak tag; the post-breakdown re-tension is just another `[Build]`;
  dropped the cold `[Intro]` — dead air for a listening channel, open on the `[Build]`). **DnB** (all 3
  `liquid_dnb*`, research 2026-07-01) = `Intro→Build→Drop→Breakdown→Build→Drop→Outro` — KEEPS a `[Intro]`
  because liquid's intro is a MUSICAL signpost (piano/pad/emotional theme = the appeal), not techno's
  dead-air DJ mix-in. **Length does NOT add stages** — the earlier "macro-cycles fill the bar budget"
  design (`total_bars = dur*bpm/240`, one breakdown per ~minute) was the "too many stages" bug; killed
  2026-07-01. Length is carried by the duration PARAM; only a long track (`dur > structure.long_track_sec`
  — techno/base-DnB 6 min, Pendulum album 5:30) gets ONE extra `Breakdown→Build→Drop`, capped at 2
  breakdowns ever (a breakdown is the rare emotional event, not a metronome). yaml merge is SHALLOW so a
  fork tweaking one structure sub-key restates the whole block (Pendulum restates `sections` to lower
  `long_track_sec` to 330). ACE reads tags as HINTS — tune by ear. **Still different from the deleted
  structure POOLS** (`instrumental_structures`/`pick_instrumental_structure`, fixed hand-listed
  arrangements picked at random): this is one canonical arc, length-gated. techno + DnB have a block;
  author others via the [[structure-creator-for-genre]] skill.
- **Vocal** → **counted from the agent's lyrics** (`_estimate_vocal_seconds`): ~7 s per sung line
  (`_SEC_PER_LINE`) + ~18 s per empty `[Intro]`/`[Instrumental]`/`[Outro]` section (`_SEC_PER_BREAK`),
  clamped to `vocal_length_range_sec` (falls back to `length_range_sec`).
- No range → `-1.0` (model-inferred). Only binds under `--bound-length`.

**Flow:** the driving agent is handed a TARGET duration when writing a vocal lyric (pick leaning long
within the vocal range), sizes the lyric so the count lands there (`(target − 18×instr_sections) ÷ 7 ≈
sung lines`), and the engine reads it back. The [[write-lyrics]] skill carries the sizing box.

**Ranges are PER-GENRE, from measured reference tracks** (user 2026-07-01 — reverted the flat
~4:45/3:15 coherence cap tried 2026-06-30; back to genre-authentic streaming/release lengths, judge
coherence by ear per take): liquid_dnb 3:15–5:00 / vocal 3:00–4:30, liquid_dnb_male_pendulum (kept at
REAL ALBUM length, "do pendulum as album") 4:40–7:30 / vocal 4:30–7:00, progressive_techno 3:30–7:30
(no vocal override), citypop 3:15–4:30 (no vocal override), citypop_mallsoft 4:00–6:30 (no vocal
override). Live per profile in `config/genres/*.yaml`.

**Why:** simpler than the structure→duration calibration, and the lyric IS the real driver of a vocal
song's length. The yaml `vocal_structures`/`instrumental_structures` pools were removed from every
profile; the genre `.md §4.5` lyric-FORM pools STAY (a lyric-variety aid, not duration). See CLAUDE.md
"Song length is PER-GENRE", ENGINE_NOTES Duration bullet, [[show-prompt-before-generating]]. Built over
[[lyrics-diversity]] (dc8f520).
