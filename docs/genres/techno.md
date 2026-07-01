# Genre addon — Techno (progressive techno)

Overrides for `docs/FULL_PROCESS.md` when genre = `techno`. Everything else = the base runbook.

- **LoRA/params:** `config/genres/progressive_techno.yaml` (+ `_deep`, `_melodic` forks) — LoRA
  `progressive_techno\final` @ **scale 0.5** (was 0.35; validate sweep 0.4–0.6), **`lm_temperature 0.4`**,
  no `lm_cfg` override (engine default). BPM pocket ~118–126 (`bpm_pool` weighted to 123/118; range
  [118,130]), length **[210,450]s (3:30-7:30 — from real prog/techno tracks, deadmau5 p10 3:29 /
  median 6:11; user 2026-07-01, restored from the pre-cap measured range)**. ACE-only. Each instrumental take renders the
  genre's `structure:` block (Build→Drop→Breakdown→Build→Drop→Outro, no cold `[Intro]`); duration is uniformly random across the range.
- **Generation:** **20 VOCAL songs on `progressive_techno`** (vocals-only, user 2026-07-01) via the
  autonomous PQ gate, run until all 20 pass (or you stop it):
  `run_full_generation.py --engine ace15 --profile progressive_techno --target 20 --vocal
  --lyrics-files <l1,…,l20>`. The agent writes **20 DISTINCT mantra lyrics**, each sized to its own
  vocal duration (3:30–5:00, `vocal_length_range_sec`) — vary the lengths. Each lyric is a SLOT the
  gate re-rolls (**same lyric + duration, fresh seed**) until it clears `pq_floor` **7.85**; rejects
  deleted. The 2-voice pool (Evelynka / Sarah de Warren, `ace_voice_pools`) samples per take.
- **Lyric world:** hypnotic techno mantra — `progressive_techno.yaml` `vocal.lyric_style` (ONE short
  repeated phrase, not a story; nocturnal, cold, breathy, half-submerged). Agent writes 20 distinct sets.
- **Mastering (Stage 3):** **`auto-master` agent** — the objective grader has a techno reference.
- **Cover scene:** the girl, on-recipe, in a techno-appropriate scene (subtle/animatable, named clothing color).
- **Metadata:** title `{{theme}} | Progressive Techno Mix | Vol N`; hashtags `progressivetechno,
  melodictechno, techno, afterlife, melodichouse, deeptechno…`; no DnB SEO (`build_tags` is genre-aware).
