---
name: track-driven-lyrics-and-metadata
description: "mood/theme system removed; lyrics now from a craft guideline prompt + lyrics/ knowledge base; YouTube description inferred from the mix's songs"
metadata: 
  node_type: memory
  type: project
  originSessionId: a364d36f-cd03-4b37-a01b-dc18446903b3
---

2026-06-24: retired the random `Mood: X. Theme: Y.` lyric driver and made downstream text
song-derived instead of YAML-sampled. Branch `feat/track-driven-lyrics`.

- **mood/theme lyric driver GONE.** `profiles.vocal_guideline` deleted. QWOPUS now writes lyrics
  from a CRAFT guideline prompt (`lyrics_llm._variants_system`): show-don't-tell, coherence, sparse
  half-time phrasing, hook discipline, explicit cliché bans (no neon / no rave tropes). The genre's
  emotional world stays in `lyric_style`. Output contract = `=== TITLES === / === LYRICS ===`
  (the dual LONG/SHORT arc was dropped 2026-06-30 — the long arc is the single standard; parser
  still accepts a bare `=== LONG ===` as a legacy alias).
- **Knowledge base = `lyrics/`** (committed): `LYRIC_CRAFT.md` (generic "under" file), `genres/<g>.md`
  (DnB done), `TRACK_TO_BRIEF.md` (feature→brief mapping, the new core), `GUIDELINE_PROMPT.md` (the
  QWOPUS-facing prompt — re-distill it when a craft/genre rule changes). Skill: **`write-lyrics`**.
- **Now-path lyric brief = target tempo + arc only.** Vocals render FREE-KEY (`DEFAULT_KEYSCALE=""`)
  and lyrics are written BEFORE the audio exists, so measured key/brightness/energy aren't available
  at lyric time. The FULL audio-derived brief (chosen track's key→valence, brightness→imagery) is the
  **deferred** instrumental→lyrics→re-render path (ACE cover on our OWN track; copyright-safe).
- **YouTube description inferred from the mix's songs.** `generate_description_blurb` now takes the
  tracklist's lyric-derived titles (not moods/themes) and asks QWOPUS to infer the mix's vibe from
  them. Per-song titles were already lyric-derived (`name_tracks`). Overall video **title** + **tags**
  still read `moods`/`themes` (left by scope); cover↔title-word coupling untouched.
- Verified: 310 tests green.

**Why:** the theme should come from the actual track/mix, not a dice roll; and a craft-rich prompt
raises lyric quality far above the thin mood/theme hint. User refined scope: per-song title ← its
lyrics (already true); description ← whole finished mix's vibe.

**How to apply:** to write/tune lyrics use the `write-lyrics` skill + `lyrics/` docs; edit a rule in
`LYRIC_CRAFT.md`/`genres/<g>.md` then re-distill `GUIDELINE_PROMPT.md` → `lyrics_llm`. The richer
audio-feel metadata + fully song-inferred overall title are the documented follow-ups. Related:
[[instrumental-only-and-effects]], [[vocal-track-names-from-lyrics]], [[full-flow-orchestrator]].
