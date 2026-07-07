---
name: stem-mastering-path
description: "stem_master.py — opt-in studio mastering that extracts every stem, fixes each in isolation, reassembles losslessly, grades the 2-buss"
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
