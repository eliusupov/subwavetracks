# Genre addon — DnB (liquid DnB, v2)

Overrides for `docs/FULL_PROCESS.md` when genre = `dnb`. Everything else = the base runbook.

- **LoRA/params:** dialed in `config/genres/liquid_dnb.yaml` — v2 (`liquid_dnb_v2\final`, 800ep) @ scale
  0.5, `lm_temperature 0.3`, `lm_cfg_scale 2.5` (modern DnB; classic parked).
- **Generation:** **25 VOCAL + 5 INSTRUMENTAL songs on `liquid_dnb`** (user 2026-07-03; the 5
  instrumentals give the mix breathing-room/rolling interludes) via the autonomous PQ gate, run until
  all pass (or you stop it). **Two commands, same profile:**
  - **Vocal (25):** `run_full_generation.py --engine ace15 --profile liquid_dnb --target 25 --vocal
    --lyrics-files <l1,l2,…,l25>`. The agent writes **25 DISTINCT lyrics**, each sized to its own vocal
    duration (3:00–4:30, `vocal_length_range_sec`) — vary the lengths so durations are unique. Each
    lyric is a SLOT the gate re-rolls (**same lyric + duration, fresh seed**) until that render clears
    the **vocal** `pq_floor` **8.08** (by ear 2026-07-01 — DnB vocals cluster ~8.0–8.2 on PQ, so the
    instrumental 7.95 is too low; `gate_params(..., vocal=True)` picks it).
  - **Instrumental (5):** `run_full_generation.py --engine ace15 --profile liquid_dnb --target 5
    --batch 5` (count mode, NO `--vocal`, NO lyrics — renders the profile's `structure:` arc; ACE
    arranges to it). Each cleared against the **instrumental** `pq_floor` **7.95**.
  - Rejects deleted (both). See **`generate-tracks`** + **`write-lyrics`**.
- **Lyric world:** DnB craft — `docs/lyrics/LYRIC_CRAFT.md` + `docs/lyrics/` (agent writes **25 distinct** sets, one
  per song, each to its own target duration).
- **Mastering (Stage 3):** **`auto-master` agent** — the objective grader has a DnB reference.
- **Cover scene:** the girl, on-recipe, in a DnB-appropriate scene (subtle/animatable, named clothing color).
- **Metadata:** DnB SEO tags are allowed (`build_tags` is genre-aware).
