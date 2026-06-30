# Genre addon — DnB (liquid DnB, v2)

Overrides for `docs/FULL_PROCESS.md` when genre = `dnb`. Everything else = the base runbook.

- **LoRA/params:** dialed in `config/genres/liquid_dnb.yaml` — v2 (`liquid_dnb_v2\final`, 800ep) @ scale
  0.5, `lm_temperature 0.3`, `lm_cfg_scale 2.5` (modern DnB; classic parked).
- **Generation:** **60 candidates = 30 vocal + 30 instrumental**, via the **`generate-tracks`** skill
  (per-kind LoRA split). Profile: `liquid_dnb` (modern).
- **Lyric world:** DnB craft — `LYRIC_CRAFT.md` + `lyrics/` (agent writes distinct sets per vocal take).
- **Mastering (Stage 3):** **`auto-master` agent** — the objective grader has a DnB reference.
- **Cover scene:** the girl, on-recipe, in a DnB-appropriate scene (subtle/animatable, named clothing color).
- **Metadata:** DnB SEO tags are allowed (`build_tags` is genre-aware).
