---
name: stem-mastering-path
description: "stem_master.py — studio mastering that extracts every stem, fixes each in isolation, reassembles losslessly, grades the 2-buss; DEFAULT for VOCAL tracks (2026-07-10), opt-in for instrumentals"
metadata: 
  node_type: memory
  type: project
  originSessionId: 0804bd01-6ac9-416d-860d-8c75811d2f96
---

2026-06-26: built **`Mastering/scripts/stem_master.py`** — the STEM mastering path (the user's "take out
all the stems, fix each, reassemble" idea). Opt-in studio path alongside (NOT replacing) the fast 2-buss
`auto_master_loop.py`.

Pipeline: ACE-Step native `extract` ([[ace15-native-stem-extract]]) splits the track into all 12 stem
types → **per-stem projection gains + a `residual = source − Σ g·stem` stem** make reassembly **lossless
by construction** (`Σ g·stem + residual ≡ source`, null ≈ −142 dB, ANY stem count; silent stems auto-drop)
→ each stem fixed **in isolation** via `ozone_tune.py --stem` (NEW flag = skip Maximizer/loudnorm; render
at native level) → reassemble (+ vocal seat as a stem gain) → ONE 2-buss glue pass (Maximizer + loudnorm
−14/−1) → grade with the UNCHANGED `master_grade.py` (same studio-quality stop-condition).

**The win = surgical moves with no side-effects** the 2-buss can't make: de-ess/seat the vocal without
dulling cymbals, **MONO the sub at the source** (`ozone_tune --mono-below`, NEW), punch drums without
pumping bass, tame the synth sweep alone. The loop routes each failing gate to the **stem that OWNS its
frequency** (most band energy), nudges only that stem, re-grades (cached → only the changed stem
re-renders). Vocal-to-backing ratio seated by the vocal STEM gain (no separate demucs rebalance).

**Why:** masters were 2-buss only — forcing cross-band compromises a studio never makes
([[mastering-by-ear-system]] ADVANCED_TECHNIQUES §10 literally documented "no stem access"). Now we have it.

**Auto-escalate (2026-07-03):** stems are opt-in EXCEPT one auto-trigger in `auto-master.md`'s BEST-EFFORT
block — a **vocal** track whose `PERCEPT/sharp` failure sits in the **5–9k sibilance band** (de-essing it on
the 2-buss also dulls the cymbals). There the agent auto-escalates to `stem_master.py`, de-esses the vocal
stem in isolation, re-grades, and a stem PASS is a WIN (not BEST-EFFORT). **Instrumental / non-sibilance
harshness does NOT auto-escalate** — it's a real generation floor (regenerate), and extraction can't help, so
don't burn ~9 min on it. Closed the gap where a fixable vocal was mislabeled "bad take."

**How to apply:** `D:/ai-music/.venv-matchering/Scripts/python.exe Mastering/scripts/stem_master.py SRC
--out M.wav --perceptual` (auto-picks pendulum stats; `--stems-dir`, `--no-extract`, `--max-iter`).
Extraction ~9 min (base model, base/SFT-only) but CACHED to `<src>/stems/` → iterations cheap. **Verified
on `liquid_dnb_male_pendulum_1409339570`: 22/23 in ONE pass (perfect mono low end, clean PQ/CE/sharp,
vocal seated) → loop closed BALANCE/air → 23/23 PASS.** A/B vs 2-buss: both PASS, but stem is cleaner
(woody +2.6 vs +3.3, higher PQ/CE, hits air with one +2 nudge vs the 2-buss maxing its shelf to +6);
stem `sharp` lands nearer the cap (realer top). Polish-not-repair still holds. Extends [[objective-master-grader-loop]]
+ [[auto-master-agent]]; tests in `tests/test_mastering.py`.

## 2026-07-08 UPDATE — speedups (Phase 5.1-5.3) + the stems-vs-optimize verdict (Phase 5.4, USER PENDING)
`docs/improver/auto-master-upgrade/BENCH_LOG_phase5.md` has the full numbers.
- **Parallel per-stem renders** — `build_master`'s per-stem `ozone_tune.py` calls now run in a Popen
  pool (`STEM_JOBS` env, default `min(jobs, max(2,cpu//2))`) instead of serially. ~309s→~209s (−32%)
  on a 4-iteration bench run, bit-identical gate tables.
- **Genre-aware REDUCED default stem set** — a `dnb*`/`techno*` `--stats` slug now defaults to 5 stems
  (`vocals, backing_vocals, drums, bass, synth` — the beat/synth body survives fine in the residual on
  electronic genres) instead of the full 12; `citypop*`/unknown genres still get `ALL_TRACKS`.
  Extraction ~10.4min→~4.9min, PASS-equivalent grades (metrics agree within 0.1 dB), same lossless null
  test. `--tracks` always overrides.
- **Batch extraction** — `src/music_channel/ace15_extract.py` now takes multiple `src` positionals; ONE
  call loads the model once for N sources (`--out-dir` omitted → each gets its own sibling `stems/`).
  ~60s saved per additional source vs one call per track. `stem_master.py --no-extract` then reads each
  source's own cache.
- **Task 5.4 finding (data only, default NOT flipped — stays opt-in):** on the two instrumental
  broadband-harsh bench tracks (techno + DnB), the optimized 2-buss path (`--optimize`) outscored stems
  by 5.9–8.6 points — but that gap is **almost entirely the loudness lane**: `stem_master.py` has no
  `--sweep-lufs` and lands at its `--target-lufs` −14 FLOOR, while `--optimize` sweeps to each song's
  clean knee (−11/−9). At MATCHED loudness (both at −14) the two paths score the same (stems 72.2/73.0
  vs the 2-buss ladder's own −14 rung 73.6/73.0). Neither path cleared `PERCEPT/sharp` on either bench
  track — stems bought NO sharpness win here, consistent with the documented rule that stems only fix
  sharpness when the harshness is vocal-sibilance-band (5–9k), isolable on a stem; both bench tracks are
  instrumental/broadband. The stem path's documented strength (vocal-sibilance isolation) remains
  untested by this pair.
- **RESOLVED (user decision 2026-07-08): stems now SWEEP by default.** After the stem loop converges,
  `stem_master.py` sweeps the final glue stage over the same drive-coupled rungs `[-14,-12,-11,-10,-9]`
  (reuses `master_try._sweep` on the on-disk `presum.wav` — per-stem renders do NOT re-run per rung),
  keeps the best-scoring rung, and grades the winner at its OWN knee (Phase-4 convention). `--no-sweep`
  restores the fixed −14 landing; grade.json gains a `"sweep"` block. This closes the loudness-lane gap
  above by design. Stems-by-default was NOT flipped — the path stayed opt-in (superseded 2026-07-10).

## 2026-07-10 UPDATE — VOCAL tracks now DEFAULT to the stem path
User decision: **vocal tracks master via stems by DEFAULT** (not just the narrow 5–9k sibilance
auto-escalate). Instrumentals still default to the 2-buss `--optimize` loop; stems remain opt-in for
"studio quality" on instrumentals (Phase 5.4 showed stems buy no sharpness win on instrumental/broadband
harshness). The **caller passes which tracks are vocal, not only genre** — `auto-master.md` T2 resolves the
path (caller flag → else `demucs_tool.py --mode ratio`; "the filename tag lies"), and `docs/FULL_PROCESS.md`
Stage 3 tells each per-track agent its genre AND vocal/instr. Batch pre-extract now covers all vocal tracks
in the batch (one `ace15_extract.py` model load). The old sibilance auto-escalate is now just a fallback for
a vocal that wasn't routed up front.
