# Genre addon — DnB (liquid DnB, v2)

Overrides for `docs/FULL_PROCESS.md` when genre = `dnb`. Everything else = the base runbook.

- **LoRA/params:** dialed in `config/genres/liquid_dnb.yaml` — v2 (`liquid_dnb_v2\final`, 800ep) @ scale
  0.5, `lm_temperature 0.3`, `lm_cfg_scale 2.5` (modern DnB; classic parked).
- **Generation:** **25 VOCAL songs on `liquid_dnb`** (vocals-only, user 2026-07-01) via the
  autonomous PQ gate, run until all 25 pass (or you stop it):
  `run_full_generation.py --engine ace15 --profile liquid_dnb --target 25 --vocal --lyrics-files
  <l1,l2,…,l25>`. The agent writes **25 DISTINCT lyrics**, each sized to its own vocal duration
  (3:00–4:30, `vocal_length_range_sec`) — vary the lengths so durations are unique. Each lyric is a
  SLOT the gate re-rolls (**same lyric + duration, fresh seed**) until that render clears the **vocal**
  `pq_floor` **8.08** (by ear 2026-07-01 — DnB vocals cluster ~8.0–8.2 on PQ, so the instrumental 7.90
  is too low; `gate_params(..., vocal=True)` picks it); rejects deleted. See **`generate-tracks`** +
  **`write-lyrics`**.
- **Lyric world:** DnB craft — `LYRIC_CRAFT.md` + `lyrics/` (agent writes **25 distinct** sets, one
  per song, each to its own target duration).
- **Mastering (Stage 3):** **`auto-master` agent** — the objective grader has a DnB reference.
- **Cover scene:** the girl, on-recipe, in a DnB-appropriate scene (subtle/animatable, named clothing color).
- **Metadata:** DnB SEO tags are allowed (`build_tags` is genre-aware).
