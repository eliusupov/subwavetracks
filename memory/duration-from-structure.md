---
name: duration-from-structure
description: "track duration: instrumental = random leaning long (no structures); vocal = counted from the agent's lyrics; structure pools removed 2026-06-30"
metadata:
  node_type: memory
  type: project
  originSessionId: f897a9df-8080-4a80-ab44-0ce0179d8590
---

Track DURATION (2026-06-30 — superseding the short-lived structure-calibrated system, which was
over-engineered): **no structure pools.** `profiles.duration_for(genre, lyrics, instrumental, rng)`:

- **Instrumental** → a RANDOM length that **leans long**: `rng.triangular(lo, hi, hi)` over
  `length_range_sec` (mode at the max, whole range still possible). The take renders the bare
  `[Instrumental]` token and ACE self-arranges — `instrumental_structures` + `pick_instrumental_structure`
  were DELETED.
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
