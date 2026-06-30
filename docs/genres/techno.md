# Genre addon — Techno (progressive techno)

Overrides for `docs/FULL_PROCESS.md` when genre = `techno`. Everything else = the base runbook.

- **LoRA/params:** `config/genres/progressive_techno.yaml` (+ `_deep`, `_melodic` forks) — LoRA
  `progressive_techno\final` @ **scale 0.5** (was 0.35; validate sweep 0.4–0.6), **`lm_temperature 0.4`**,
  no `lm_cfg` override (engine default). BPM pocket ~118–126 (`bpm_pool` weighted to 123/118; range
  [118,130]), length **[200,285]s (3:20-4:45 — capped at the model's coherence ceiling; ACE can't hold
  a coherent song much past ~4 min)**. ACE-only. Each instrumental take renders the bare
  `[Instrumental]` token and ACE self-arranges (no structure pool); duration is random leaning long.
- **Generation:** **60 instrumental, 0 vocal**, via **`generate-tracks`** (prog_techno, `--instrumental`).
- **Lyric world:** none (instrumental genre).
- **Mastering (Stage 3):** **`auto-master` agent** — the objective grader has a techno reference.
- **Cover scene:** the girl, on-recipe, in a techno-appropriate scene (subtle/animatable, named clothing color).
- **Metadata:** title `{{theme}} | Progressive Techno Mix | Vol N`; hashtags `progressivetechno,
  melodictechno, techno, afterlife, melodichouse, deeptechno…`; no DnB SEO (`build_tags` is genre-aware).
