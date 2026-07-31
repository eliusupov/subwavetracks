# Genre addon — Techno (progressive techno)

Overrides for `docs/FULL_PROCESS.md` when genre = `techno`. Everything else = the base runbook.

- **LoRA/params:** `config/genres/progressive_techno.yaml` (+ the `_melodic` fork; the old `_deep`
  fork was dropped) — LoRA
  `progressive_techno\final` @ **scale 0.5** (was 0.35; validate sweep 0.4–0.6), **`lm_temperature 0.4`**,
  no `lm_cfg` override (engine default). BPM pocket ~118–126 (`bpm_pool` weighted to 123/118; range
  [118,130]), length **[210,450]s (3:30-7:30 — from real prog/techno tracks, deadmau5 p10 3:29 /
  median 6:11; user 2026-07-01, restored from the pre-cap measured range)**. ACE-only. Each instrumental take renders the
  genre's `structure:` block (Build→Drop→Breakdown→Build→Drop→Outro, no cold `[Intro]`); duration is uniformly random across the range.
- **Generation:** **INSTRUMENTAL only** — **BOTH profiles, 13 each = 26 total** (`progressive_techno`
  + `progressive_techno_melodic`) via the autonomous PQ gate. `--target` is PER-PROFILE (the loop is
  profile-serial), so run until 13 pass on each: `run_full_generation.py --engine ace15 --profile
  progressive_techno,progressive_techno_melodic --target 13` (instr `pq_floor` **7.95** — `quality_gate.py` is authoritative); rejects
  deleted. **Vocals DROPPED
  2026-07-01** (user "drop vocal for now, I'll train a new LoRA later"): this LoRA is
  instrumental-trained (`instrumental_only: true`, 120 instr tracks) so grafted vocals don't fit —
  DnB's vocal-trained LoRA fits, this one can't. The vocal groundwork (2 validated voices, submerged
  `vocal.mix`, mantra `lyric_style`, `pq_floor_vocal` slot) sits DORMANT in the profile, ready for a
  future vocal-techno LoRA.
- **Lyric world:** none (instrumental). The hypnotic-mantra craft (`docs/lyrics/genres/progressive_techno.md`
  + `vocal.lyric_style`) is kept for the eventual vocal LoRA.
- **Mastering (Stage 3):** **`auto-master` agent** — the objective grader has a techno reference.
- **Cover scene:** the girl, on-recipe, in a techno-appropriate scene (subtle/animatable, named clothing color).
- **Metadata:** title `{{theme}} | Progressive Techno Mix | Vol N`; hashtags `progressivetechno,
  melodictechno, techno, afterlife, melodichouse, deeptechno…`; no DnB SEO (`build_tags` is genre-aware).
