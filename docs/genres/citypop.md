# Genre addon — City Pop (citypop + mallsoft)

Overrides for `docs/FULL_PROCESS.md` when genre = `citypop`. Everything else = the base runbook.
Rebranded from "vaporwave" 2026-06-29 (base vaporwave profile drifted to noise → dropped; the LoRA
artifact is still the vaporwave-trained adapter — branding ≠ retraining). Locked defaults below.

- **LoRA/params:** `config/genres/citypop.yaml` (self-contained base) + `citypop_mallsoft.yaml`
  (`base: citypop`) — LoRA scale **0.3** for citypop, **0.1** for mallsoft (dropped 2026-07-01, ambient
  wants less genre-push), `lm_temperature 0.5`, `lm_cfg_scale 2.6`. **The yamls are authoritative** for
  lengths (citypop `[195,270]`, mallsoft `[240,390]`) and voice — don't trust a number copied here.
  ACE-only genre (SA3 gets nothing). `--lm-cfg`
  overrides the 5Hz-LM CFG; `--bound-length` default-ON. Param/resolution
  depth → `docs/ENGINE_NOTES.md`.
- **Generation:** **INSTRUMENTAL only** (user 2026-07-01), **15 `citypop` + 8 `citypop_mallsoft` = 23**,
  via the autonomous PQ gate — one run per profile, each run until its target passes (or you stop it):
  `run_full_generation.py --engine ace15 --profile citypop --target 15` and
  `--profile citypop_mallsoft --target 8`. Each cycle makes `--batch B` distinct songs on one ACE
  load, gates at the profile's `pq_floor` (**citypop 8.15, mallsoft 7.95**), regenerates until the
  target passes; rejects are deleted. No lyrics (instrumental).
- **Lyric world:** `lyrics/genres/citypop.md` — citypop = neon-city romance hooks; mallsoft = dead-mall
  PA announcements ("attention shoppers / now closing…"). *(Unused while instrumental-only; kept for
  a future vocal volume.)*
- **Mastering (Stage 3):** **`auto-master` agent** — citypop has its own grader envelope
  `Mastering/scripts/citypop_ref_stats.json` (Tomoko Aran *Sunny Side Memories*, 2017 remaster);
  `detect_genre.py` maps `city pop`→`citypop`. `master_tracklist.py` stays the fallback.
- **Cover scene:** Mira on-recipe (`gen_image.py --engine wai --character mira`), neon city / retro
  outfit, sexy *her way* (subtle dial), **full girl image — NO frame, no win98, no overlay** (she IS
  the brand).
- **Metadata:** `metadata.py --genre citypop --character mira` — **`--genre citypop` is REQUIRED**
  (curated filenames carry stale `[vaporwave_*]`/UUID tags that mis-detect as DnB). Title
  `{{theme}} | City Pop Mix | Vol N`; no DnB SEO.
