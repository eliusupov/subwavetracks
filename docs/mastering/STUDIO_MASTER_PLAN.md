# Studio-Quality Mastering Upgrade — Plan (2026-07-02)

Goal: masters that match the **tonal shape of real commercial releases per genre** = studio quality,
for every genre. Driven by real reference tracks the user supplied. **Deferred — build later.**

Locked decisions: match to the **60-song genre AVERAGE** (not one song); **techno first, then extend**.
User has high-quality reference material for **all** genres.

GPU: only stem *extraction* (ACE ~9 min/track) + final *perceptual* check (Audiobox, seconds) need GPU.
**All chain-building + 2-buss mastering is CPU-only.**

---

## The diagnosis (already measured — don't re-derive)

Reference envelope = **360 real masters** (Forward Music *Progressive Collection* Vols. 14–19, 2021–2026)
→ `techno_ref_stats.json` + `techno_ref_curve.npy` (rebuilt 2026-07-03; 60-track Vol.19 version backed up
as `*_60.bak`). Going 60→360 shifted every band ≤0.5 dB (air −16.1→−16.6) — confirms ~60 masters is
already statistically enough; the bigger set just smooths + widens the ranges. These are **instrumental**
prog/techno → this is the INSTRUMENTAL reference; a VOCAL volume needs its own curve (vocals add a 1–5 kHz
mid bump; an instrumental target can recess a vocal). NOTE: these read directly (mjpeg art OK); the
earlier Vol.19 PNG-art strip is not needed for this set.

**Our master matches commercial on EVERY band except the top.** The "muffle" is a **TILT problem, not a
level problem.** Normalized to 1–3 kHz body:

| band | OUR (agent air-fix) | raw | REAL mean | REAL range |
|------|------|------|------|------|
| 6–8k | −8.2 | −9.2 | **−5.5** | −10..+0.6 |
| 8–11k | −8.3 | −10.7 | **−7.2** | −13..−2.6 |
| 11–14k | −7.0 | −11.1 | −10.1 | −18..−5.3 |
| 14–16k | −8.0 | −12.6 | −15.3 | −22..−9.5 |
| 16–18k | −8.0 | −12.5 | −19.6 | −27..−13 |
| 18–20k | −9.3 | −13.9 | **−27.8** | −37..−18 |

- **6–10 kHz (openness) is ~2.7 dB too DARK vs real → THIS is the muffle.**
- **Above 14 kHz we're +7..+18 dB too HOT** (flat exciter *fizz*); real masters roll off HARD.
  This drives perceived sharpness up (2.00) without adding openness.
- Harshness headroom is huge and UNUSED: airharsh +0.6 vs +5.6 ceiling. We never hit the harsh ceiling.
  The real brightness limiter is **perceptual sharpness (≤2.05)**, not band-harshness.
- The grader's coarse **8–14 kHz average hid the tilt** (dark-low + hot-high averaged to a passing −16.1).

**Raw pre-master takes EXIST** → `output/nadia_vol1_techno/candidates/ace15/progressive_techno_<seed>.flac`
(static = seed 1093832098, raw −13.08 LUFS vs tracklist master −14.00). **Master from RAW, not the
already-mastered tracklist** (avoids double-processing — the user flagged this).

---

## What the chain is MISSING (3 gaps)

1. **No spectral-shape match to the reference curve.** Ozone **Match EQ = 0 uses**; the **matchering**
   library isn't wired in. We own both. Today we chase region *averages* with fixed-freq broadband
   shelves instead of matching the actual curve.
2. **The EQ can't shape the top's tilt.** `ozone_tune.py --air` is a single high-shelf @10k — lifts
   everything >10k equally (why our fix raised 16–20k fizz with the wanted presence). **No presence
   shelf (~7–8k) decoupled from a top rolloff (>15k); no low-pass at all.**
3. **The grader is shape-blind.** Gates on region averages inside wide ranges. Should score **deviation
   from `techno_ref_curve.npy` per sub-band**, with the top split (6–9k / 9–14k / 14–20k).

---

## Plan

### Phase 0 — Master from the RAW source ✅ (raws confirmed present)
Use `candidates/ace15/*.flac`, not the tracklist (already −14 LUFS = mastered).

### Phase 1 — Give the chain shape-matching (CPU only)
- **1a. ✅ DONE — three EQ knobs added to `ozone_tune.py`:** `--brilliance` (bell, default 8500 Hz, Q 0.7 —
  the 6–14k openness band, decoupled from the fizz a shelf would raise), `--toproll` (high-shelf CUT for
  an 11–16k excess), and `--lowpass` (STEEP 2nd-order rolloff, corner ~16k — the ultrasonic >16k fizz a
  flat shelf can't match without eating the audible 14–16k air). The top can now be fully **tilted + rolled**.
- **1b. ✅ DONE + PROVEN — tilt-match baseline in `master_measure.py`:** replaced the blunt broadband
  `--air` derivation with `--brilliance` (from the 6–10k curve deficit) + `--toproll` (from a direct
  15–20k excess measurement, since the ref curve stops at 16k). Run:
  `master_measure.py RAW --ref techno_ref_curve.npy --render OUT.wav`.
  **Proven on `03 static` from RAW** (CPU, no GPU): matches real commercial within ~1.4 dB across the
  WHOLE spectrum incl. the top — openness 6–8k −6.1 (real −5.4), air 14–16k −16.2 (−15.7), 16–18k −19.5
  (−20.6), 18–20k −26.4 (−28.1). Muffle gone, ultrasonic fizz gone. Recipe: `--bass -2.5 --brilliance 4.5
  --lowpass 15954` (lowpass corner auto-derived from the extreme-top excess, bounded 15.8–16.8k to spare 14–16k).
- **1c. ✅ DONE (auto-master-upgrade Phase 3, Task 3.1)** — `master_grade.py` now curve-aware:
  `SHAPE/tilt` hard gate + `shape_open`/`shape_top`/`xtop` soft-score lanes vs `*_ref_curve.npy`.
  Detail → `docs/improver/auto-master-upgrade/BENCH_LOG_phase3.md`.
- **1d. ✅ DONE (auto-master-upgrade Phase 3, Task 3.2)** — `auto_master_loop.py --ref/--no-baseline`
  starts from `master_measure.derive_baseline()` instead of a flat `START`; techno reaches PASS in 1
  iter instead of 2. Detail → `docs/improver/auto-master-upgrade/BENCH_LOG_phase3.md`.
- **Sweep clamp fix (auto-master-upgrade Phase 2):** `master_try.py --sweep-lufs` is now drive-coupled
  (bumps `--maxdrive` per rung, ≤2 corrections) — the old sweep silently rendered identical files
  because `ozone_tune.render_file`'s finalize gain clamps to `ceiling − TP`, so raising `--lufs` alone
  never moved the actual loudness. Detail → `docs/improver/auto-master-upgrade/BENCH_LOG_phase2.md`.

### Phase 2 — Prove on `03 static`
Re-master from RAW, **both 2-buss and stems**, A/B vs references, verify by the CURVE (not averages),
hand user before/after to listen.

### Phase 3 — Roll out per genre (user has hi-q material for all)
For each genre: build envelope + curve from its real-track folder → wire per-genre. Candidate folders
on disk:
- **techno/prog:** Bedrock Collection 2024, Global Underground #49 Dublin / Select #11, Miss Monique,
  Forward Music Progressive Collection (used).
- **DnB:** Liquicity Records [FLAC], Maduk – Colours.
- **citypop:** user has material (folder TBD; `citypop_ref_stats.json` already exists).
Genres to cover: `liquid_dnb`, `liquid_dnb_atmospheric`, `liquid_dnb_male_pendulum`,
`progressive_techno`, `progressive_techno_melodic`, `citypop`, `citypop_mallsoft`.

### Phase 4 — Stem vs 2-buss verdict (the user asked)
With the upgraded chain, master several tracks both ways, score on curve-match + perceptual → **definitive
answer** on which is higher quality + when to use each. Fold in the user's speed idea: extract stems
ONCE with the model kept loaded, master stems in **parallel sub-agents** (so "stems by default" isn't slow).

---

## Done this session
- **1a + 1b built & proven** (see Phase 1 above) — the tilt-match chain works from RAW, CPU-only.
- Caps raised 6→10 for air/exciter in `auto_master_loop.py` + `stem_master.py` (false-ceiling fix).
- `master_grade.py --json` numpy-bool crash fixed (coercer).
- `build_reference.py` now globs nested dirs (recursive) + de-dups.
- `matchering_master.py` added (single-ref match) — **superseded** by the averaged-curve match (1b);
  deleted 2026-07-08 (auto-master-upgrade Phase 6, Task 6.1).
- **Whole techno volume re-mastered from RAW** with the tilt chain →
  `output/nadia_vol1_techno/master/compare/tilt/*.wav` (2-buss, for review by ear).
- Reference artifacts in `output/nadia_vol1_techno/master/`: `03 static_MASTERED.flac` (old agent air-fix,
  broadband/fizzy — NOT final) and `compare/03_static_{LOOP,STEM,MATCH,TILT}.wav`. **TILT = the new chain.**
- Stripped-ref temp dir `D:/ai-music/tmp_progref` (60 flac, ~3 GB) — safe to delete; rebuildable.

## Stem-tilt built + stem-vs-2buss verdict (2026-07-03)
Wired the tilt into `stem_master.py`: `BALANCE/air` now brightens the **top-owning part's brilliance**
(bell, surgical) instead of the buss air shelf, + a buss `--lowpass 14500` for the ultrasonic. Added
`--brilliance`/`--lowpass` to its CLI + flag dicts + CLAMP. Also fixed `ensure_stems` (looked for `.wav`,
extractor writes `.flac` — latent cache-miss bug; now accepts either + re-scans after extract).
**Result on static (STEM-TILT v2 vs 2-buss TILT):** stems match real BETTER across the audible 6–14k
openness (6–8k −5.7 vs −6.5, 8–11k −7.4 vs −8.7, 11–14k −10.2 vs −11.9; real −5.4/−6.9/−10.4), clean
(sharp 1.956, PQ 8.18, full PASS); ~1 dB hotter only in the near-inaudible 16–20k. **VERDICT: stems win
on openness/quality** — cost is the ~7-min GPU extract/track. Note: brilliance routed to the *residual*
(ACE leaves cymbal/hat content there — hard to separate), which is fine. Compare files:
`compare/03_static_{TILT,STEM2}.wav`.

## Full lane audit vs 360 commercial (2026-07-03)
Reverse-engineered a real **Mixea** master (user recording, `compare/untitled.wav`): it's a **HYPED**
target — LUFS −11.4, LRA **0.9** (crushed), TP +0.6 (clips), extreme top **+9 dB brighter than real**
(16–18k −11.6 vs real −20.6), presence +4.4 over commercial. We matched it (`03_static_MIXEAMATCH.wav`)
but **user chose the PRO/accurate route** (match real, not the hype). Keep a "Mixea-style" preset available
(bright/loud/dense) but default = accurate.
Full per-lane audit of the pro master: matches commercial on every gate. Two real deviations found+resolved:
- **High-freq width** was too wide/diffuse (highs side/mid −0.7 vs commercial −5.2; grader only gates
  full-band width so it was UNGATED). Fixed: added `ozone_tune --narrow-high` (M/S side attenuation
  above `--narrow-high-freq` 3500, applied POST-chain so the Stabilizer can't re-widen), wired into
  `stem_master` buss_flags (`narrow_high: 6`). Highs now −2.8 (in the commercial meat).
- **Dynamics (LRA 2.5 vs commercial 5.6):** GENERATION trait, not mastering — raw take is already LRA 2.7.
  AI techno is too uniform (no big breakdown→drop swing). Fix is upstream (arrangement/structure), not the master.
Loudness −14 vs −11 and air at the dark edge (−17.5 vs −16.6 mean) are deliberate.

## Full toolkit + smart optimizer BUILT (2026-07-03)
**Density/loudness toolkit added to `ozone_tune.py`** (all opt-in, 0=off — default path unchanged):
`--comp` (Ozone Dynamics multiband glue), `--tape` (Vintage Tape saturation), `--clip` (soft-clip,
pre-limiter, numpy tanh), `--widen` (Ozone Imager per-band), `--unlimiter` (Ozone Unlimiter dynamics
restore). Chain reordered: … Exciter → Imager → [narrow_high → soft-clip] → Maximizer (limiter now a
separate final stage so clip/width land pre-limiter). Wired `--comp`/`--tape`/`--clip`/`--widen`/
`--unlimiter` into stem_master CLI too. **Proven:** −11 LUFS with density = crest **11.6** (punchy, ~The
Void's 10.8) + clean (PQ 8.11, sharp 1.943, all tone/harsh pass), vs limiter-alone crush (crest 7.9).
NOT added: nothing — user wants full capability for future genres.

**Scoring philosophy = GUARDRAILS, NOT TARGETS (2026-07-03, user-directed):** each song is treated as
UNIQUE. `soft_score` costs NOTHING for tone/width/punch **inside the range real records occupy**
([min..max] per band) — it does NOT pull toward the average/homogenize. A penalty appears ONLY when a
band leaves that range (a real defect). What DRIVES the master inside the guardrails: perceptual **sharpness**
(harshness; PQ/CE are NOT scored — see below) + **loudness pushed toward a HOT ABSOLUTE aim (`LOUD_AIM` −6,
hotter than ANY genre on purpose)** so NOTHING caps loudness at the genre number — the **CREST detail-guardian is the ONLY brake**.
So each song goes **as loud as its detail allows, for every genre**: a dense track that stays punchy at −8
goes PAST the −11 techno norm; a dynamic city-pop track brakes early and stays open. Genre-appropriate
loudness EMERGES from the brake, it is NOT imposed.
- **The brake = CREST vs the genre's COMMERCIAL mean** (convex, weight 12 / scale 4; a minor crush is ~free,
  steep as it deepens). References COMMERCIAL crest = the release target. loudness weight 14 / denom 8, aim
  `LOUD_AIM −6`. VERIFIED: the agent sweeps `--lufs` and the score peaks at the good-loud knee (static → −10).
- **DENSITY is the incentivized loudness path** (verified: density hits −11 at 5% detail loss vs brute
  maxdrive crushing 43%). Density is a MAXIMIZE lever guarded by the crest brake; tone bands are NOT.
- **A MULTI-METRIC guardian (crest/punch/micro/width/distortion vs the track's own source) was built, TESTED,
  and REMOVED (2026-07-03):** vs the raw source it over-braked → masters too quiet (−12 not −10), because it
  preserves the untouched source's dynamics while a loud release SHOULD compress below it. `micro`/`dist` stay
  as reported grade diagnostics; `DETAIL_LOSS_MAX` and the `ref=` path deleted. `--score-lufs` default LOUD_AIM −6.
- **PQ & CE fully DROPPED from the master grader (2026-07-03, user call "we just want better cleaner music"):**
  both are Audiobox *generation* traits, INERT to mastering. Proven two ways — (1) on **03 static**, mastering
  moved PQ 8.18→8.17 while every commercial metric improved (curve-dist 2.03→1.89 dB, gates 17→20/20, all tone
  bands into range): better master ≠ better PQ; (2) an **iron** loudness head-to-head scoring each recipe WITH
  vs WITHOUT the PQ score-lane picked the **IDENTICAL winner** (−11) — PQ is ~constant across recipes, so it
  can't steer; the crest brake does. So the `PERCEPT/PQ`+`PERCEPT/CE` gates and the `perc/pq`+`perc/ce` score
  lanes are GONE; PQ/CE are measured + printed as DIAGNOSTICS only. Sole perceptual lane = **`perc/sharp`**.
  The per-genre PQ floor stays at the GENERATION gate (`quality_gate.py`, raw take) — a take that barely cleared
  it reads ~0.05–0.07 lower as a loud master, so re-gating the master there would false-reject it for loudness cost.

**Smart agent-driven optimizer BUILT** (the "guardrails → best UNIQUE version" system):
- `master_grade.py --score` → continuous **0–100 soft score** + `worst` per-lane loss list (soft targets:
  quadratic penalty scaled by each lane's commercial std; perceptual weighted heavy, loudness only 5 pts).
  `soft_score()` reuses the envelope grade. Both our masters score ~90.
- `master_try.py SRC --flags "…" --target -11` → renders + scores + logs to `master_search.log`; returns
  `{score, worst, recipe, out}`. The agent's per-candidate primitive.
- `auto-master.md` agent: added **"THE OPTIMIZE LOOP"** — the agent reads `worst`, aims the next recipe at
  the top loss with the right tool, keeps the highest score, branches/prunes, stops at plateau/budget,
  detects the generation floor (`perc/sharp` that won't de-harsh, or LRA), finalizes the winner via stems. This is the
  "make the best version it possibly can" system, agent-as-engineer.
- Old `master_score.py` (minimal-touch, deviation-from-raw) left as-is — different philosophy, not used by the optimizer.

**Release context (2026-07-03):** user releasing on **Bandcamp/distributor** (paid, lossless), wants best
quality/value — not just YouTube. Bandcamp does NOT normalize (loud plays loud), values dynamics. So:
deliver **lossless FLAC/WAV 24-bit** and let the **optimizer maximize the quality-weighted score** per song.
**Loudness: the optimizer OPTIMIZES to each song's clean KNEE — not a fixed target** (`docs/MASTERING_PLAYBOOK.md`
is the source of truth; `auto_master_loop.SWEEP_RUNGS = [-14, -12, -11, -10, -9]` sweeps from −14 upward and
keeps the loudest rung that still passes the crest/detail guardian, so some songs land −14 and some −11).
**−14 is the STARTING rung and the streaming reference point, not a cap**: platforms normalize playback to
~−14, so pushing past the knee buys nothing and CRUSHES the LRA (nadia_vol1_techno fell to 3.9 — that is what
the guardian exists to prevent). The separate batch pre-video gate `master_tracklist.py` is a fixed
**−12** by user preference (its own `--lufs` default). **LRA (macro-dynamics) stays the one
generation-limited lane — it is NOT fixable in post** (the B1 downward-expansion tried it and pumped 9/16
masters → REMOVED; see `docs/MASTERING_PLAYBOOK.md`). Get it from dynamic takes + the `structure:` arc.

## Warm live-tuning session — REMOVED (2026-07-03)
Built then removed the same session (user call: "I want quality — if it can't warm-session the FULL song, it
loses its purpose"). At full quality (full track + perceptual) its only edge over `master_try` was VST warmth,
against which it carried a `ctrl.json`-daemon hang and a second code path. So **`master_session.py` deleted;
`master_try.py` (full render + real perceptual grade) is the single evaluator.** `ozone_tune.py`'s importable
core (`run_chain(p,cache)` etc.) stays — harmless, and it's how a warm full-quality evaluator could be rebuilt
later if speed ever matters more than the perceptual pass.
- **`master_grade.py --score`** = soft 0-100 + `worst`; loudness aims HOT (`--score-lufs`, default LOUD_AIM −6)
  so it PUSHES; the **crest guardian** (penalize crushing below the commercial mean) brakes it → good-loud knee.
  The agent SWEEPS `--lufs` across candidates and keeps the top score (verified: static peaks −10, not −11).
- **`master_try.py`** = full-render + full-perceptual eval, the agent's single per-candidate primitive.

## Appendix — calibrated envelope numbers (from the 20-track DnB commercial corpus, 2026-06-26)

Before the shape-match work above, the first (non-shape-aware) grader was calibrated on a 20-track
commercial DnB corpus (the YouTube/LoRA training set). These are the region gates it locked, kept
here so they aren't re-derived from scratch for a DnB envelope refresh:

- **DnB bass = +14.4 dB over mid** (range +11.2..+17.6) — massive bass is CORRECT for the genre,
  never flatten it toward a flatter techno-style curve.
- **Woody/low-mid "stick on wood" knock up to +7.5 dB is NORMAL** (drum body); real masters carry
  mean +4.7 — don't chase it to zero.
- **bite ≤ +3.3, sizzle ≤ +4.3, LRA 4.9–18.5, crest 7.7–12.2** (measured at hot commercial levels;
  our −14 LUFS delivery is more dynamic than these absolute numbers suggest) — only a band ABOVE
  corpus+margin is a real defect.
- **Pendulum-specific envelope** (`dnb_ref_stats_pendulum.json`, built from the lossless *In Silico*
  (2008) album, n=12 FLAC — the genre-exact reference for `liquid_dnb_male_pendulum`): bass runs
  HIGHER than the general DnB set (+17 mean, up to +19.8), presence brighter (−8.2), air is
  TRUSTWORTHY here (source is lossless) at −15.1 [−17.9..−12.6], and harsh ceilings are TIGHTER
  (woody ≤6, airharsh ≤1.1 — no codec junk to pad the ceiling). `auto_master_loop.py` auto-picks
  this stats file when "pendulum" is in the source name.

**Why PQ/CE were dropped as grader gates (2026-07-03):** Audiobox PQ/CE are *generation* quality
traits, inert to mastering — proven two ways: (1) on the `03 static` bench, mastering moved PQ
8.18→8.17 while every commercial-match metric improved (curve-dist 2.03→1.89 dB, gates 17→20/20,
all tone bands into range) — a better master did not mean a better PQ score; (2) an iron loudness
head-to-head scoring every recipe WITH vs WITHOUT the PQ lane returned the **identical winner**
(−11) — PQ is ~constant across recipes so it can't steer the search, only the crest brake does. PQ/
CE are still measured and printed as diagnostics; the per-genre PQ floor stays where it belongs, at
generation (`quality_gate.py`, on the raw take) — see the "PQ & CE fully DROPPED" section above for
the full detail on that gate.

## Remaining (next session)
- **1c** curve-aware grader (CPU) + **1d** wire loop to start from match baseline (CPU build; GPU for perceptual final).
- **Phase 3** roll out per genre (build each genre's curve from its real-track folder — user has material for all).
- **Phase 4** stem-vs-2buss verdict (GPU: stem extract + perceptual) + parallel-stem speedup.
