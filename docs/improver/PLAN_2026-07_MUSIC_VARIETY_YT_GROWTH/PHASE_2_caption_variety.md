# PHASE 2 — Caption variety on the single-prompt path (the biggest sameness fix)

Status: DONE (2026-07-08: T1/T2/T3 landed; captions verified varying live in a REPL — 4 distinct captions across 6 seeds, byte-identical without the field. T4 GPU A/B batch WAIVED by user same day; first real volume run doubles as the ear check.)

## Goal
Liquid DnB (and any future single-prompt profile) stops sending the IDENTICAL caption on every
take: one sampled, LoRA-achievable flavour add-on per take, mirroring the legacy path's
`ace_style_pool` lever.

## Why
- `profiles.build_caption` (`src/music_channel/profiles.py:144`): when a profile has no
  `ace_style` (the single-prompt path — `liquid_dnb`, `liquid_dnb_atmospheric`,
  `liquid_dnb_male_pendulum`), the caption = `music_prompt` verbatim (+ singer on vocal takes).
  `ace_style_pool` is only read on the legacy path. So every liquid instrumental take in a batch
  shares one caption; variety today = key + structure archetype + LoRA noise only.
- The yamls document this as intentional ("per-take variety comes from lyrics/singer/key/bpm, NOT
  rewriting the caption") — but that note predates the sameness complaint; the fix keeps the
  self-contained `music_prompt` and adds ONE small sampled accent, which is exactly the
  anti-sameness pattern already proven on the legacy path (`ace-caption-anti-sameness-pools`
  memory).
- **Hard lesson to respect** (techno, 2026-07): caption text must describe only sounds the LoRA
  actually renders — unhearable claims (venues, brands, mixing-console phrases) score negative
  and pull generations off-target.

## Tasks

### T1 — Minimal code change in `profiles.build_caption`
1. In the single-prompt branch (`src/music_channel/profiles.py:171-189`, the `if not ace_style:`
   block), after appending the voice (and before `pick_effects`), add:
   ```python
   pool = genre.get("prompt_add_pool")
   if pool:
       parts.append(rng.choice(pool))
   ```
   Name it `prompt_add_pool` (NOT `ace_style_pool` — that name is legacy-path-only in every doc;
   reusing it would silently change legacy-path behavior via `build_prompt`'s generic `*_pool`
   sampling is not a concern here since build_caption doesn't iterate pools, but doc-clarity is).
   NOTE (historical — SA3 and `build_prompt` were since removed; ACE-Step 1.5 is now the only
   engine): `build_prompt` (SA3 path, then at profiles.py:109-114) sampled EVERY `*_pool` key
   generically — `prompt_add_pool` ended there too, which was fine/desirable for SA3 takes (same
   flavour lever).
2. Docstring: one sentence in `build_caption`'s docstring documenting the new field.
3. Runnable check (ponytail rule): a tiny `assert`-based check, e.g. extend an existing test file
   if one covers profiles, else `tests/test_profiles_caption.py` with:
   - profile dict without `prompt_add_pool` → caption unchanged (byte-identical to before).
   - with a 2-entry pool + fixed `random.Random(0)` → caption ends with a pool member; two
     different seeds can produce different captions.
   Run with `D:\ai-music\.venv\Scripts\python.exe -m pytest tests/test_profiles_caption.py -q`
   (or plain `python` if the repo has no pytest — check `Glob tests/**` first and match the
   existing convention; **no new framework**).

### T2 — Author the flavour pools (liquid profiles)
Edit `config/genres/liquid_dnb.yaml` + `liquid_dnb_atmospheric.yaml`. Rules for every entry:
- Only sounds the v3 LoRA renders (trained on Liquicity catalog: piano, plucks, pads, vocal
  chops, sub, breaks). NO new lead instruments the base prompt deliberately excludes (sax,
  strings-as-solo-lead, grand-piano-solo pulled ACE off-genre before — see the yaml's own note).
- Short (5-12 words), concrete sound sources, no mixing-console language, no BPM/key words
  (params own those), no vocal claims (the singer line owns that).
- Don't repeat vocabulary already in `music_prompt` (same rule the techno/mallsoft pools follow).
1. `liquid_dnb.prompt_add_pool` (4 entries), suggested starting set — refine against the base
   prompt's wording before committing:
   - `"led by a bright emotive piano hook"`
   - `"led by warm plucks and airy chopped vocal phrases"`
   - `"dark rolling bassline focus, moody and nocturnal"`
   - `"glittering arpeggiated synth motif, weightless and starry"`
2. `liquid_dnb_atmospheric.prompt_add_pool` (3 entries in its cinematic/spacious register), e.g.
   deep-pad-wash focus / distant-piano-in-reverb focus / slow-swelling-strings-pad texture.
3. `liquid_dnb_male_pendulum`: skip (benched).
4. Comment above each pool: purpose (single-prompt anti-sameness), authoring rules (achievable
   sounds only), date.

### T3 — (Optional, cheap) wire `ace_keyscale_pools` for techno
The machinery exists unused (`profiles.py:311` `ace_keyscale_for`, parallel to `ace_style_pool`).
1. In `config/genres/progressive_techno.yaml`, add `ace_keyscale_pools` parallel to its 2-entry
   `ace_style_pool`: index 0 (percussive/driving flavour) → darker keys (e.g. C/D minor), index 1
   (soaring/melodic flavour) → brighter minors (e.g. E/F minor). Use only keys already justified
   by Phase 1 T1's histogram.
2. Confirm the generation path actually calls `pick_ace_style` → `ace_keyscale_for` (grep
   callers in `src/music_channel/ace15.py`); if the caller doesn't pass the paired
   key through, DON'T build new plumbing — drop this task and note why (YAGNI).

### T4 — Verify: A/B batch + ear review (GPU — ask user first if > ~30 min)
1. GPU check, then generate 3-4 liquid instrumental takes with the new pool (seedless, gated):
   `D:\ai-music\.venv\Scripts\python.exe src\music_channel\run_full_generation.py --engine ace15 --profile liquid_dnb --target 3 --batch 3`
2. Confirm each take's logged caption (run log / qc_report) carries a DIFFERENT pool entry (with
   4 entries and 3 takes, collisions are possible — confirm at least 2 distinct).
3. PQ floors hold vs recent liquid runs. If a specific flavour consistently gates out or drifts
   off-genre, delete that entry (pool entries are individually disposable).
4. User ear review of the passers: "more varied, not worse" is the bar.

## Verification
- T1 assert-check passes; captions without the field are byte-identical to pre-change (zero risk
  to citypop/techno legacy-path profiles — they don't enter this branch anyway).
- T4 batch shows distinct captions per take, PQ held, user verdict positive.

## Success criteria
- Two same-profile liquid takes in one batch no longer share an identical caption.
- No regression on any legacy-path genre (spot-check one citypop caption before/after the code
  change with a fixed rng seed in a REPL — should be unchanged).
- Doc sync: note the new `prompt_add_pool` field in `docs/ENGINE_NOTES.md` (profiles section) and
  update the `craft-music-prompt` skill if it documents profile fields.
