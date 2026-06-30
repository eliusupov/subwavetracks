# Genre addon — City Pop (citypop + mallsoft)

Overrides for `docs/FULL_PROCESS.md` when genre = `citypop`. Everything else = the base runbook.
Rebranded from "vaporwave" 2026-06-29 (base vaporwave profile drifted to noise → dropped; the LoRA
artifact is still the vaporwave-trained adapter — branding ≠ retraining). Locked defaults also in the
`citypop-volume-flow-locked` memory.

- **LoRA/params:** `config/genres/citypop.yaml` (self-contained base) + `citypop_mallsoft.yaml`
  (`base: citypop`) — LoRA scale **0.3**, `lm_temperature 0.4`; per-profile lengths (citypop `[135,190]`,
  mallsoft `[135,215]`) + voice live in those yamls. ACE-only genre (SA3 gets nothing). `--lm-cfg`
  overrides the 5Hz-LM CFG (default 3.0; recent runs 2.5); `--bound-length` default-ON. Param/resolution
  depth → `docs/ENGINE_NOTES.md`.
- **Generation:** profiles `citypop` + `citypop_mallsoft` via **`ace15.py`** directly — each `--count N`
  track samples its own caption/bpm/key/length (anti-sameness), model loads once. Target ~10–20
  instrumental (+ vocal) per profile:
  `PYTHONUTF8=1 ace15.py citypop citypop_mallsoft --instrumental --count 10 --out-dir output/<ts>/candidates`.
  Vocals: add `ALLOW_VOCALS=1` + a distinct agent-written `--lyrics-file` per take. (TODO: a
  `--lyrics-dir` to cycle distinct lyric files per take — today only one `--lyrics-file`.)
- **Lyric world:** `lyrics/genres/citypop.md` — citypop = neon-city romance hooks; mallsoft = dead-mall
  PA announcements ("attention shoppers / now closing…").
- **Mastering (Stage 3):** **`auto-master` agent** — citypop has its own grader envelope
  `Mastering/scripts/citypop_ref_stats.json` (Tomoko Aran *Sunny Side Memories*, 2017 remaster);
  `detect_genre.py` maps `city pop`→`citypop`. `master_tracklist.py` stays the fallback.
- **Cover scene:** Mira on-recipe (`gen_image.py --engine wai --character mira`), neon city / retro
  outfit, sexy *her way* (subtle dial), **full girl image — NO frame, no win98, no overlay** (she IS
  the brand).
- **Metadata:** `metadata.py --genre citypop --character mira` — **`--genre citypop` is REQUIRED**
  (curated filenames carry stale `[vaporwave_*]`/UUID tags that mis-detect as DnB). Title
  `{{theme}} | City Pop Mix | Vol N`; no DnB SEO.
