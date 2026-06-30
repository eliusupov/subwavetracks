# Genre addon — Techno (progressive techno)

Overrides for `docs/FULL_PROCESS.md` when genre = `techno`. Everything else = the base runbook.

- **LoRA/params:** `config/genres/progressive_techno.yaml` (+ `_deep`, `_melodic` forks) — LoRA
  `progressive_techno\final` @ **scale 0.5** (was 0.35; validate sweep 0.4–0.6), **`lm_temperature 0.4`**,
  no `lm_cfg` override (engine default). BPM pocket ~118–126 (`bpm_pool` weighted to 123/118; range
  [118,130]), length **[210,450]s (3:30-7:30 — from measured deadmau5 refs: p10 3:29 / median 6:11 /
  p90 8:21; NOT a 6-min floor)**. ACE-only.
  (ACE hard cap is `DURATION_MAX` 600s; quality is trained best ≤~240s so very long tracks may drift
  at the very end — judge by ear.) Each instrumental take draws an arrangement skeleton from the
  profile's **`instrumental_structures`** pool (where the long build peaks / groove shifts).
- **Generation:** **60 instrumental, 0 vocal**, via **`generate-tracks`** (prog_techno, `--instrumental`).
- **Lyric world:** none (instrumental genre).
- **Mastering (Stage 3):** **`auto-master` agent** — the objective grader has a techno reference.
- **Cover scene:** the girl, on-recipe, in a techno-appropriate scene (subtle/animatable, named clothing color).
- **Metadata:** title `{{theme}} | Progressive Techno Mix | Vol N`; hashtags `progressivetechno,
  melodictechno, techno, afterlife, melodichouse, deeptechno…`; no DnB SEO (`build_tags` is genre-aware).
