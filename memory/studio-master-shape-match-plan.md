---
name: studio-master-shape-match-plan
description: "Deferred plan to upgrade mastering to studio quality by matching each song to its genre's real-master tonal CURVE"
metadata: 
  node_type: memory
  type: project
  originSessionId: e1097c75-6fab-4629-8144-2a24a6f27d28
---

Planned 2026-07-02, **deferred to build later** (user: "write the plan for now, we will do it later").
Full plan + baked-in diagnosis: `Mastering/STUDIO_MASTER_PLAN.md`.

**Goal:** masters that match the tonal SHAPE of real commercial releases per genre. Locked decisions:
match to the **genre AVERAGE curve** (not one song); **techno first, then extend**; **dynamic/adaptive
matching applied PER-STEM** is the chosen quality path (stems need GPU). Techno reference rebuilt
2026-07-03 from **360 instrumental prog masters** (Forward Music Vols.14–19); 60→360 moved every band
≤0.5 dB (confirms ~60 is already enough). Instrumental set → need a separate VOCAL curve for vocal volumes
(vocals add a 1–5 kHz bump; instrumental target can recess the vocal). Reference build is CPU-only, no
stems, `--jobs` now 16.

**Core finding:** our master already matches commercial on every band EXCEPT the top, and the "muffle"
is a **TILT problem, not a level problem** — we're ~2.7 dB too DARK at 6–10 kHz (the openness band) AND
+7..+18 dB too HOT above 14 kHz (flat exciter fizz; real masters roll off hard). The grader's coarse
8–14 kHz average hid it. Harshness ceiling was never hit (~6 dB unused); the real brightness limiter is
perceptual sharpness ≤2.05.

**3 chain gaps to fix:** (1) no spectral-shape match to `*_ref_curve.npy` — Ozone Match EQ unused,
matchering not wired, though we own both; (2) `ozone_tune.py --air` is one high-shelf @10k — needs a
`--presence` (~7–8k) knob decoupled from a `--toproll` (>15k) rolloff; (3) `master_grade.py` gates on
region averages — make it curve-aware per sub-band (split the top).

**Per-stem tilt BUILT + verdict (2026-07-03):** wired the tilt into `stem_master.py` (BALANCE/air →
top-owning part's brilliance bell + buss `--lowpass 14500`; fixed `ensure_stems` .wav/.flac cache bug).
On static, **stems beat the 2-buss on the audible 6–14k openness** (closer to real, clean sharp 1.956) —
**stems win on quality**; cost = ~7-min GPU extract/track. Both masters at `compare/03_static_{TILT,STEM2}.wav`.

**Mixea reverse-engineered + full lane audit (2026-07-03):** a real Mixea master = HYPED (LUFS −11.4,
LRA 0.9 crushed, clips, extreme top +9 dB brighter than real, presence +4.4). **User chose the accurate/PRO
route** (match real, keep a Mixea-style preset optional). Pro master matches commercial on every lane except:
(1) **high-freq width** was too wide (−0.7 vs −5.2, grader-blind) → FIXED via new `ozone_tune --narrow-high`
(post-chain M/S, wired into `stem_master` buss `narrow_high:6`), now −2.8; (2) **LRA 2.5 vs 5.6 = GENERATION
trait** (raw already 2.7; AI techno too uniform) — mastering can't fix, upstream arrangement work.

**Smart optimizer + warm session BUILT (2026-07-03):** `master_grade.py --score` = soft 0-100 objective +
`worst` (loudness NOT hard-capped — crest guardian finds each song's "good loud"); `master_try.py` = full-render
eval; **`master_session.py`** = WARM live-tuner (refactored `ozone_tune` into importable `run_chain(p,cache)`;
keeps VSTs hot; re-masters a ~20s loop per recipe ~3s vs ~20s; agent writes `ctrl.json {id,flags}`, session emits
meter+score line via Monitor). Live score == final DSP score minus perceptual. `auto-master.md` OPTIMIZE LOOP wired.
Full density toolkit in `ozone_tune`: `--comp/--tape/--clip/--widen/--unlimiter/--narrow-high` (all opt-in).

**Scoring = GUARDRAILS NOT TARGETS (user-directed):** `soft_score` treats each song as UNIQUE — tone/width/
punch cost NOTHING inside the real-master range, penalized ONLY outside it (a defect); NO mean-pull/
homogenization. Loudness is an OUTCOME: aimed at a HOT ABSOLUTE (`LOUD_AIM` −6, hotter than any genre so it NEVER caps at
the genre number), braked ONLY by a MULTI-METRIC detail guardian → each song
goes as loud as ITS detail allows, past the genre norm if the material stays punchy; genre loudness EMERGES
from the brake. Guardian = detail LOSS vs the track's OWN dynamic version (session renders it first) across
crest/punch/micro-dynamics/width/distortion, brakes on WORST > DETAIL_LOSS_MAX (0.15, convex, only degradation
counts). CALIBRATED on techno: score peaks at the KNEE (−11, 5% loss); loudness weight14/denom8. DENSITY is
the incentivized loud path (verified: −11 density=5%loss/90 vs brute maxdrive9=43%loss/79) — density is a
MAXIMIZE lever, tone bands are NOT. New metrics in master_grade dsp(): micro, dist. Dial=DETAIL_LOSS_MAX (by ear). Stems = OPTIONAL (bigger quality win on vocal/busy, ~1-1.5 dB/subtle on instrumental; ~7-9min GPU).
Warm session is the DEFAULT optimize-loop iteration method.

**B1 MACRO-DYNAMICS — ⛔ REVERSED & REMOVED (2026-07-03, same day):** the "b1 should be default, always used"
call above was WRONG and is retracted. `dynamics_expand.py` downward-expanded "quiet" sections toward the genre
`lra`, but keyed on the energy percentile it couldn't tell a musical BUILD from a low section → it flattened
builds and PUMPED the level (broke 9/16 techno masters, incl. the nadia_vol1 album that had been B1 pre-staged).
**LRA IS generation-limited after all — it is NOT fixable in post.** B1 is unwired from both master paths and the
`auto-master` T3; `dynamics_expand.py` left as an unwired standalone. Get LRA from the ARRANGEMENT (dynamic takes
/ the `structure:` arc) + not over-limiting (master −14, not a −11 loud-war). See [[mastering-b1-removed]]. **Loudness-push
bug fixed:** `master_grade --score` scored loudness vs the RENDER target → never pushed past −11; now `--score-lufs`
(default LOUD_AIM −6) is the soft aim, decoupled → agent SWEEPS render --lufs, keeps top score (−11 = floor not target;
static peaks −10). auto-master agent now LOCKED to an 8-phase mission-structure w/ verify gates + Task tools. **WARM SESSION REMOVED
(2026-07-03, user call "want quality"):** `master_session.py` deleted — at full quality (full song + perceptual)
it had no edge over `master_try` and its ctrl.json daemon hung. `master_try.py` (full render + real perceptual
grade) is now the SINGLE evaluator; the multi-metric guardian stays in `soft_score(ref=…)` but is NOT wired into
the agent path (agents use the CREST-vs-COMMERCIAL-mean brake, verified: static peaks −10). **Multi-metric guardian
TESTED vs the raw source + REJECTED (2026-07-03): it over-brakes → masters too QUIET (−12 not −10), because it
preserves the untouched source's dynamics while a loud release SHOULD compress below the pristine source. Commercial-mean
ref is correct.** The multi-metric code (`soft_score(ref=)`, `master_grade --ref-src`, `DETAIL_LOSS_MAX`) was DELETED;
`micro`/`dist` kept as grade diagnostics. Sole brake = CREST vs commercial mean. STILL remaining: section-aware TONE (low value).

**PQ & CE DROPPED from the master grader entirely (2026-07-03, user call "we just want better cleaner music"):** both are
Audiobox *generation* traits, INERT to mastering — the master no longer GATES or SCORES them (the `PERCEPT/PQ` gate + `perc/pq`
+ `perc/ce` score lanes are gone; kept as printed DIAGNOSTICS). Proven two ways: (1) on **03 static**, mastering moved PQ
8.18→8.17 while every commercial metric improved (curve-dist 2.03→1.89 dB, gates 17→20/20, all tone bands into range) —
better music/master ≠ better PQ; (2) an **iron** loudness head-to-head scoring each recipe WITH vs WITHOUT the PQ lane picked
the **IDENTICAL winner** (−11) — PQ is ~constant across recipes so it never steers; the **crest brake** does. The lone
perceptual driver left at the master is **mosqito sharpness**. Per-genre PQ floor stays at the GENERATION gate
(`quality_gate.py`, on the raw take) — that's its right home; a take that barely cleared it (raw 7.95) reads ~0.05–0.07 lower
as a LOUD master, so re-gating the master there would false-reject it for the cost of loudness. CE was removed first (same
session), then PQ. Synced: `master_grade.py`, `auto-master.md`, `STUDIO_MASTER_PLAN.md`, `FULL_PROCESS.md`, [[objective-master-grader-loop]].

**Master from RAW** (`output/nadia_vol1_techno/candidates/ace15/progressive_techno_<seed>.flac`), NOT the
tracklist (already −14 LUFS = double-mastered). Also owe the user a measured **stem-vs-2buss quality
verdict**. Relates to [[objective-master-grader-loop]], [[stem-mastering-path]], [[mastering-genre-aware]].

Done this session already: air/exciter caps raised 6→10; `master_grade --json` numpy crash fixed;
`build_reference.py` recursive glob; `matchering_master.py` added (single-ref, superseded by averaged-curve match).
