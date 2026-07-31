# Phase 3 bench log — quality gaps (2026-07-08)

Executed in the phase file's stated order: **3.2 → 3.3 → 3.4 → 3.1 → 3.5**. Separate file from
`BENCH_LOG.md` per the executor brief (manager merges).

**Bench tracks** (per PLAN_OVERVIEW protocol):
- techno raw: `output/mastering-work/techno_21d0e3da/src.wav` (known-good master next to it:
  `src_MASTERED.wav`, stats `techno_ref_stats.json`, curve `techno_ref_curve.npy`)
- DnB raw: `output/nadia_vol1_dnb/candidates/ace15/liquid_dnb_1003445507.flac` (first file in the
  glob per the plan's fallback rule; stats `dnb_ref_stats.json`, curve `dnb_ref_curve.npy`)

**Bench dir:** `D:\ai-music\tmp\am_upgrade_bench\phase3\`. All `--instrumental` (both bench tracks
are instrumental; skips the demucs vocal-ratio probe — GPU was already at 15.6/16.4 GB from
concurrent sessions, and none of Phase 3's VERIFYs touch the vocal-balance gate). Perceptual daemon
was UP throughout (127.0.0.1:8765) but running the OLD (pre-3.5) code until the final restart at
the end of this log.

---

## Task 3.2 — 1d: baseline start (`master_measure.derive_baseline`, `auto_master_loop --ref/--no-baseline`)

**Code:** `master_measure.py` — pure refactor, extracted `derive_baseline(track, ref_path, dev=None)`
(identical formulas/caps; `main()` now calls it, reusing the `dev` it already computed — same output,
one fewer redundant `avg_shape` call when the optional `dev` is passed). Added
`curve_name_for_stats(stats_name)` (the `<x>_ref_stats.json -> <x>_ref_curve.npy` rule, shared with
3.1's `load_curve`). `auto_master_loop.py` — added `--ref` / `--no-baseline`; before the loop,
resolves the curve (as-given / under `HERE` / by basename — same ladder as `load_stats`), calls
`derive_baseline(src, ref_path)`, overlays onto `START`, clamps.

Smoke test (refactor correctness): `master_measure.py src.wav --ref techno_ref_curve.npy` printed
identical suggested-baseline numbers before/after the refactor (`--bass -3.0 --mud -3.0 --mid 0.5
--umid 1.0 --pres 1.0 --brilliance 4.5 --toproll 0.0 --lowpass 0.0`).

### VERIFY — old-way (`--no-baseline`) vs new-way (baseline), both bench tracks

| track | mode | iters to terminate | wall clock | final verdict |
|---|---|---|---|---|
| techno raw | old (flat start) | 2 | 76.8s | STUDIO-QUALITY PASS |
| techno raw | new (baseline) | **1** | 46.4s | STUDIO-QUALITY PASS |
| DnB raw | old (flat start) | 4 | 129.5s | BEST EFFORT → PERCEPT/sharp (DSP gates passed iter4) |
| DnB raw | new (baseline) | 4 | 140.1s | BEST EFFORT → PERCEPT/sharp (DSP gates passed iter4) |

- **techno: new ≤ old (1 ≤ 2), PASS by iter 1** — baseline's `brilliance=4.5` satisfied both
  `BALANCE/air` and the new `SHAPE/tilt` gate immediately; old flat-start needed one adjust cycle
  (`brilliance up` + `brilliance + (SHAPE/tilt open deficit)`) to get there. Matches the spec's
  "air/openness gates pass earlier" bar.
- **DnB: new = old (4 = 4), not fewer** — satisfies "≤ old" (tied, not regressed) but doesn't show
  the earlier-pass win on `BALANCE/air` itself for this track. Root cause (not a bug): this DnB
  source is unusually dark — needed `brilliance` all the way to 8.5 (near the 10 clamp) to clear
  `BALANCE/air`, but `derive_baseline`'s 6-10k region is deliberately clipped to `(-2, 6)` ("capped
  so nothing is extreme" — pre-existing design intent, untouched by Phase 3). So the baseline
  landed brilliance=2.5 (a good DIRECTION, correct sign) but well under the ~8.5 this track actually
  needed, leaving the same number of `+2` adjust steps to walk up. It DID land the `SHAPE/tilt`
  sub-lane immediately (new-way iter 1 shows only `BALANCE/air` failing, not `SHAPE/tilt` — old-way
  iter 1 failed BOTH) — so the baseline's partial credit shows up in the finer-grained gate, just
  not in the overall iteration count for this particular dark track. Not a regression (hard rule:
  no gate flipped PASS→FAIL, no score dropped) — reported honestly per instructions.
- Logs: `techno_oldway.log`, `techno_newway.log`, `dnb_oldway.log`, `dnb_newway.log`.

---

## Task 3.3 — tilt vocabulary in `adjust()` (brilliance-first `BALANCE/air`, `lowpass` on maxed `dyneq_hi`, `tool_lim`)

**Code:** `auto_master_loop.py` — `START`/`CLAMP` gained `brilliance:(-2,10)`, `toproll`, `lowpass`
(unclamped, mirrors `stem_master.py`); `air` CLAMP lowered `(-3,10)→(-3,4)` (brilliance now carries
openness, air is last-resort only). `BALANCE/air` branch rewritten: excess → brilliance down (else
air down); deficit → brilliance up → exciter up → air up (last resort), in that precedence.
`CLEAN/airharsh`: after `dyneq_hi` maxes (4), engages `lowpass` (16000 initial, −300/step, floor
14500 — mirrors `stem_master`'s buss default). `tool_lim` now requires brilliance+exciter+air all
maxed.

### VERIFY — RAW techno, `--no-baseline` (isolates this task from 3.2's baseline)

From `techno_oldway.log` (3.2's old-way run IS this task's isolation run — same flags):
```
iter 1: FAIL BALANCE/air,SHAPE/tilt  ...
        -> adjust: brilliance up (openness), brilliance + (SHAPE/tilt open deficit)
iter 2: PASS
```
**Brilliance moved, no `air`/`exciter` move ever occurred** (converged before the last-resort path
was needed) — satisfies "brilliance moves before any air/exciter move."

**`shape/xtop` regression check** (pre-change proxy: the pre-existing `src_MASTERED.wav`, built by
the OLD blunt `--air 6 --exciter 6` loop per its own `MASTER_NOTES.md`/`grade.json` — no
`--brilliance`, no tilt vocabulary; see 3.1 investigation below for why this is the correct
pre-change stand-in):

| master | shape_open | shape_top | xtop | SHAPE/tilt |
|---|---|---|---|---|
| `src_MASTERED.wav` (OLD blunt air/exciter) | +3.84 | −0.51 | **−21.54** | FAIL |
| `techno_oldway.wav` (Phase-3, flat start) | +2.52 | +0.37 | **−26.25** | PASS |
| `techno_newway.wav` (Phase-3, baseline) | +1.99 | −0.22 | **−26.67** | PASS |

xtop more negative = further below the extreme-top target = cleaner (less ultrasonic fizz). New
code's xtop (−26.25 / −26.67) is well below the old master's (−21.54) — **no regression, clear
improvement**.

---

## Task 3.4 — width/mono gates wired (`widen`/`narrow_high`/`mono_below`)

**Code:** `auto_master_loop.py` `adjust()` — `STEREO/width`: `v<lo → widen += 10 (max 40)`,
`v>hi → narrow_high += 2 (max 8)`. `MONO/bass`: `mono_below = 90` first hit, `+60`/step after,
clamp 200. Both keys added to `START`(0)/`CLAMP`.

### VERIFY — synthetic wide/phase-broken files (D:, ffmpeg)

- `extrastereo=m=2.5` (spec's suggested value) was **too mild** — passed both gates
  (`STEREO/width +3.3dB` within `[-19.1..5.2]`, `MONO/bass -0.5dB` within floor). Escalated to
  `extrastereo=m=10` (`techno_wide2.wav`) which cleanly fails both:
  `STEREO/width +12.9dB` (FAIL, wants narrow) and `MONO/bass -3.0dB` (FAIL, borderline).
- Loop on `techno_wide2.wav` (`--instrumental --max-iter 12`, 6m02s): **`narrow_high` fires every
  iteration it's needed** (`-> adjust: narrow_high +`), ramping in the +2/step pattern, clamps at 8
  by iter 4 and stays clamped through iter 12 (no infinite loop — bounded by `--max-iter`, verdict
  `BEST EFFORT -> STEREO/width`). `MONO/bass` self-resolved after the first render (baseline
  bass/mud EQ shifted it to exactly the −3.0 floor, passing) — confirms `narrow_high` alone can't
  fully correct a +12.9 dB synthetic extreme (8 dB max cut isn't enough for a deliberately
  exaggerated test signal); the mechanism itself is verified correct and bounded.
- A second synthetic (`pan=stereo|c0=c0|c1=-1*c1`, full R-channel phase invert — an intentionally
  pathological case to isolate `MONO/bass` from `STEREO/width`) on `techno_phaseinv.wav`
  (`--no-baseline --max-iter 6`, 2m58s): **`mono_below` fires and ramps** `90 → 150 → 200` (clamped),
  stays clamped through iter 6, terminates `BEST EFFORT -> LEVEL/lufs,MONO/bass` (no infinite loop).
  A full-band phase invert is not fixable by a mono-below crossover by construction (summing
  L=−R below the corner still cancels to ~silence, not coherent bass) — expected, not a bug;
  the branch's fire/ramp/clamp behavior is what's under test and it's confirmed correct.
- Logs: `techno_wide2.log`, `techno_phaseinv.log`.

---

## Task 3.1 — 1c: curve-aware `SHAPE/tilt` lane (`master_grade.py`)

**Code:** `load_curve(stats_name)` next to `load_stats` (same resolution ladder via
`curve_name_for_stats`); `load_stats` now stashes `_ref_curve` (array or `None`) on the returned
dict. `grade()`: `sdev = ref_curve - shape` on the same `CENTERS` grid as `avg_shape`; length
mismatch or missing curve → `info` note, never crash; `shape_open`/`shape_top` (mean-relative
sub-band deviations) + `xtop` (`extreme_top_rel`) added to `res["metrics"]`. ONE hard gate,
`SHAPE/tilt`: fails only when `shape_open > 3.5` (muffle) or `xtop > EXTREME_TOP_TARGET+8` (fizz).
`soft_score()`: three guardrail lanes, dead zone ±2 dB, quadratic beyond (`soft=3.0`), weights
open 5 / top 3 / xtop 3 (11 pts total, can't dominate crest(12)/sharp(10)).

### VERIFY

**Known-good master, `src_MASTERED.wav --stats techno_ref_stats.json --score`:**
```json
{"score": 83.7, "worst": [["loudness",14.0],["shape/open",1.9],["dyn/crest",0.4]], "pass": false,
 "failed": ["SHAPE/tilt"]}
```
`SHAPE/tilt` **DID fire** (>1 pt, per the VERIFY's own trigger for "investigate before shipping").
**Investigated — not a lane-math bug:**
- Independently cross-checked `shape_open` two ways (inside `grade()` and directly via
  `master_measure.avg_shape` + the curve) — both give **3.8396**, exact agreement. The math is right.
- Read `src_MASTER_NOTES.md` + `src_MASTERED.wav.grade.json`: this file was built by the **OLD
  pre-Phase-3 loop** — recipe `--air 6 --exciter 6`, **no `--brilliance` at all** — and its OWN
  contemporaneous grade already recorded `"grade": ["BALANCE/air"]`, accepted only via the
  "air-ceiling / pass-with-note" allowance (`air_ceiling: true`). It was never curve-matched; it
  was the blunt-shelf master the tilt/brilliance work exists to replace. So `SHAPE/tilt` firing on
  it is **the lane correctly finding the exact defect Phase 3 targets**, not a bug.
- Score delta from pre-change is analytically recoverable (Phase 3 only ADDS loss terms): removing
  `shape/open`(1.88)+`shape/top`(0.0)+`shape/xtop`(0.0) from the 83.7 score gives **85.6** pre-change
  — a **1.9 pt delta, within the "2 pts" bar**, even though the SHAPE/tilt hard gate itself newly
  fails on this specific stale file.
- **Freshly-built control:** ran the SAME raw source through the Phase-3 loop (`techno_newway.wav`,
  used for 3.2 above) — `shape_open 1.99`, `SHAPE/tilt` **PASS**, `failed: []`. Confirms the lane
  correctly passes a track actually built with the tilt-aware chain and correctly flags one that
  isn't. **This is a real, reportable finding** (the plan's original "known-good" reference master
  is itself now known-stale), not a defect in this task's code — flagged for the user, not silently
  patched.

**RAW bench tracks — SHAPE lane should fire (raw AI = muffled+fizzy):**
```
techno raw --score: worst=[["loudness",8.8],["shape/open",2.9],["dyn/crest",0.3]]
  failed: ["LEVEL/lufs","LEVEL/truepeak","BALANCE/air","SHAPE/tilt"]   <- hard gate fires
  gate detail: "SHAPE/tilt  open-dev +4.3dB top-dev +0.8dB xtop -21.3dB (target -22.0)"
  fix: "--brilliance + (6-10k deficit +4.3 dB > 3.5)"

DnB raw --score: worst=[["loudness",11.4],["perc/sharp",4.4],["shape/top",1.1],["shape/open",0.3]]
  failed: ["LEVEL/lufs","LEVEL/truepeak","BALANCE/air"]   <- soft lane shows, hard gate doesn't fire (open-dev only 0.26 under 3.5)
```
Both raw tracks show a `shape/*` lane in `worst`; techno's is severe enough to hard-fail (as
expected for a raw AI top), DnB's is present but subtler — consistent, not a bug.

**`--json` validity:** confirmed valid JSON on the raw techno track; `metrics` now includes
`shape_open`, `shape_top`, `xtop` (all plain rounded floats/`None`, no numpy-coercion issue).
`grade.json` shape is backward compatible (fields only added, nothing renamed/removed).

---

## Task 3.5 — multi-window sharpness (`perceptual.py`)

**Code:** `_full(path)` (whole-track mono decode), `_sharp_windows(y, sr)` (≤3× 30s windows at
~10%/50%/~90%-30s of duration; <100s tracks → single middle window, same as before; dedupes
overlapping/clipped starts), `_sharpness_multi` (`sharp_mean` = mean of window means, `sharp_p95` =
**max** of window p95s). `score_one` now computes sharpness from `_full`+`_sharpness_multi`;
centroid/onset unchanged (`_excerpt`, middle 45s). Daemon-bypass for these VERIFYs: connected to
`PERCEPTUAL_PORT=1` (refused immediately) to force local scoring against the NEW code without
touching the shared daemon (per the environment brief) — one end-to-end `--cands --json` call
confirmed the full pipeline still works (Audiobox + windowed sharpness together, valid JSON).

### VERIFY

| track | duration | windows | OLD sharp_p95 (single mid-45s) | NEW sharp_p95 (max of ≤3×30s) | Δ |
|---|---|---|---|---|---|
| `techno_newway.wav` (PASS master, this session) | 222.0s | 3 | 1.938 | **2.267** | +0.329 |
| `mira_vol1_dnb/…/01 horizon_MASTERED.wav` | 164.0s | 3 | 1.861 | 1.973 | +0.112 |
| `mira_vol1_dnb/…/05 gilded_MASTERED.wav` | 197.2s | 3 | 1.906 | 1.922 | +0.016 |
| RAW techno `src.wav` | 222.0s | 3 | 1.793 | **2.200** | +0.407 |

**Not a systematic shift** — deltas range 0.016 to 0.407, track-content-dependent, not a uniform
offset (a math/windowing bug would shift every track by roughly the same amount). Per-window
breakdown for `techno_newway.wav` confirms a real cause:
```
start(~10%, 0-30s from 22s in)  p95=2.267   <- worst window, drives the new max
middle(50%)                     p95=1.923   <- matches the OLD single-window value closely
end(~90%-30s)                   p95=2.171
```
The intro of this specific techno source genuinely reads sharper than the middle (sparse
build-up section — less masking content inflates Zwicker sharpness) — exactly the
"harshness in intros/outros is invisible to the old gate" gap this task exists to close. RAW
`src.wav`'s worst window is the END (p95=2.200 vs middle 1.786), also a real, previously-hidden
spike.

**2 of 3 passing masters stay comfortably ≤ 2.05** (mira 1.973, 1.922). **1 of 3
(`techno_newway.wav`, 2.267) now exceeds 2.05** — a real, previously-hidden intro spike, not a
math bug (per-window evidence above). Per hard rule 4, **`SHARP_MAX` was NOT changed.**
**Flagging to the user, not shipping silently:** this is a genuine behavior change — a track that
passed the OLD sharpness gate can now fail on a real intro/outro defect the old single-window
excerpt couldn't see. Whether to (a) accept this as the intended, stricter catch and let a future
mastering pass address intro-specific harshness, or (b) investigate/re-tune is a call for the user
— out of scope for this refactor task per the "guardrails not targets, don't move SHARP_MAX
without the user" rule.

**RAW bench track sharp_p95 new (2.200) ≥ old (1.793)** — confirmed, by construction (worst-window
max ≥ middle-window).

---

## Daemon restart (final step)

After all code + VERIFY work above, restarted the perceptual daemon so it serves the new
windowed-sharpness code:
```
taskkill /F /PID <old daemon PID>      # was serving pre-3.5 code on 127.0.0.1:8765
D:/ai-music/.venv/Scripts/python.exe src/music_channel/mastering/perceptual.py --serve   # background, new code
```
Confirmed `perceptual daemon READY on 127.0.0.1:8765` printed and the port listening again before
finishing. Left running for other concurrent sessions.

## Cleanup

Deleted the superseded `techno_wide.wav` (the `extrastereo=m=2.5` attempt that was too mild to
trigger the gates — superseded by `techno_wide2.wav`). Deleted the large `.wav`/`.flac` render
intermediates (several hundred MB total: `*_oldway.wav`, `*_newway.wav`, `*wide2*.wav`,
`*phaseinv*.wav`) after transcribing every number above into this log — they're reproducible from
the commands shown. Kept the small `.log` (loop console output) and `.grade.json` (final flags/
metrics) files under `D:\ai-music\tmp\am_upgrade_bench\phase3\` for traceability.
