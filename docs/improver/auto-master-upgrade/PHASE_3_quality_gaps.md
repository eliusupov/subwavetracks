# Phase 3 — Close the documented quality gaps

Four gaps, three of them already diagnosed in `docs/mastering/STUDIO_MASTER_PLAN.md` and never built
(1c, 1d) or built only for stems (tilt vocabulary). Plus one gate blind-spot (sharpness excerpt).

Order inside the phase: 3.2 → 3.3 → 3.4 → 3.1 → 3.5 (loop fixes first so the grader change is
tested against a loop that can actually respond to it).

---

## Task 3.1 — 1c: curve-aware SHAPE lane in `master_grade.py`

**Files:** `src/music_channel/mastering/master_grade.py` (+ read-only: `master_measure.py` for
`avg_shape`/`CENTERS`/`extreme_top_rel`, `build_reference.py` for how `*_ref_curve.npy` is built)

**Why:** the grader gates region AVERAGES inside wide ranges; the 2026-07-02 audit proved the
coarse 8–14k average HID the tilt (dark 6–10k + hot >14k averaged to a pass). The shape work
fixed the chain but the grader still can't SEE shape, so the loop can drift back.

### Design (guardrails philosophy — refine, don't dominate)
- Resolve the curve file from the stats file name: `<x>_ref_stats.json` → `<x>_ref_curve.npy`,
  same directory-resolution logic as `load_stats` (try as-given / HERE / basename). If the curve
  is missing → skip the SHAPE lane entirely (print an info note), never crash: pendulum has
  `dnb_ref_stats_pendulum.json` — check whether a matching curve exists; if not it just skips.
- Track shape: reuse the `avg_shape(path, xsr)` result ALREADY computed in `grade()` (no extra
  FFT). `dev = ref_curve − (shape)`; both are mean-relative on the same `CENTERS` grid — assert
  `len(ref) == len(CENTERS)` and skip with a warning if not.
- Sub-band lanes (soft score only, in `soft_score()`):
  - `shape/open` = mean dev over CENTERS in [6000, 10000) — the openness/muffle band
  - `shape/top` = mean dev over CENTERS in [10000, 16000)
  - `shape/xtop` = `extreme_top_rel(path)` vs `EXTREME_TOP_TARGET` (−22), import both from
    `master_measure`; this covers 16–20k which the curve can't see. Compute it inside `grade()`
    (needs the file path) and stash in `res["metrics"]["xtop"]`.
- Scoring: dead zone ±2.0 dB around the curve (0 loss inside), quadratic beyond with `soft=3.0`;
  weights: open 5.0, top 3.0, xtop 3.0 (total ≤ 11 pts — refines, cannot dominate the crest/sharp
  lanes). Excess and deficit both penalized (two-sided).
- ONE hard gate only, for gross tilt: `SHAPE/tilt` FAILS when `shape/open` deficit > 3.5 dB
  (muffle) OR `xtop` > `EXTREME_TOP_TARGET + 8` (raw-AI fizz). Everything subtler stays
  soft-score-only. Gate detail string must name the numbers + the fix
  (`--brilliance +` / `--lowpass`).

### Subtasks
3.1.1 `load_curve(stats_name)` helper next to `load_stats` (same resolution ladder, returns
`np.load(...)` or None).
3.1.2 Wire into `grade()`: compute dev bands + xtop, add the `SHAPE/tilt` gate (only when curve
present), put `shape_open/shape_top/xtop` into `res["metrics"]`.
3.1.3 Wire the three lanes into `soft_score()` (only when the metrics are present).
3.1.4 The loop must know the fix: in `auto_master_loop.adjust()` add a `SHAPE/tilt` branch —
deficit → `brilliance += 2`; xtop hot → set `lowpass` via the same bounded formula
`master_measure` uses (`np.clip(16800 − (xtop − TARGET)*80, 15800, 16800)`). (Do after 3.3 which
adds `brilliance`/`lowpass` to the loop's flag dict.)

### VERIFY
- `master_grade.py <known-good master> --stats techno_ref_stats.json --score` on
  `output/mastering-work/techno_21d0e3da/src_MASTERED.wav`: score within 2 pts of its pre-change value,
  no `shape/*` lane in `worst` (it matched the curve when built — if a shape lane DOES fire >1
  pt, investigate before shipping; the tilt chain built that master, so firing = a bug in the
  lane math, not the master).
- `master_grade.py <RAW bench track> --score`: `shape/open` and/or `shape/xtop` SHOULD now
  appear in `worst` (raw AI = muffled + fizzy — that's the whole point). Paste both outputs into
  `BENCH_LOG.md`.
- `--json` output still valid JSON (numpy coercion covers the new fields).

---

## Task 3.2 — 1d: start the gate loop from the measured tilt baseline

**Files:** `src/music_channel/mastering/master_measure.py`, `src/music_channel/mastering/auto_master_loop.py`

**Why:** the loop starts FLAT and spends iterations rediscovering what one measurement already
knows (proven: the 1b baseline lands ~80% of the tone). Fewer iterations = faster AND less risk
of the blunt-air path.

### Subtasks
3.2.1 Refactor `master_measure.py`: extract the flag-derivation in `main()` (the block computing
`bass/mud/mid/umid/pres/brill/toproll/lowpass` from `dev`) into
`derive_baseline(track, ref_path) -> dict` returning
`{"bass":…, "mud":…, "mid":…, "umid":…, "pres":…, "brilliance":…, "toproll":…, "lowpass":…}`.
`main()` calls it (identical printout/behavior — pure refactor, keep the r2/np.clip caps exactly).
3.2.2 `auto_master_loop.py`: add `--ref CURVE.npy` (default: derive from `--stats` name like
3.1.1; fall back to flat start with a printed note when no curve). Before the loop, call
`derive_baseline(src, ref)` and overlay onto `START` (copy). Add `--no-baseline` to keep the old
flat start.
3.2.3 The loop's `START`/`CLAMP`/`adjust` don't know `brilliance/toproll/lowpass` yet — that's
Task 3.3; do 3.3 together with this or accept baseline values passing through untouched
(they're not in CLAMP → `cl()` skips them; verify `render()` forwards them — it does, since it
overlays onto ozone_tune's full parser defaults... CHECK: `render()` filters `{k: v for k,v in
flags.items() if k in p}` — ozone_tune's parser HAS brilliance/toproll/lowpass, so they forward.
Good.)

### VERIFY
On both bench tracks, run the loop old-way (`--no-baseline`) and new-way; record
iterations-to-terminate and final grade in `BENCH_LOG.md`. New way must terminate in ≤ the old
iteration count and grade equal-or-better (specifically: air/openness gates should pass EARLIER).

---

## Task 3.3 — Teach the 2-buss `adjust()` the tilt vocabulary

**File:** `src/music_channel/mastering/auto_master_loop.py`

**Why:** `adjust()`'s `BALANCE/air` branch is the OLD blunt path — `--air` shelf then
`--exciter`. The shape audit proved that lifts 16–20k fizz with the wanted presence;
`stem_master.py` was already fixed to use `--brilliance` (bell) + buss `--lowpass`; the default
2-buss loop never was. This un-does part of the muffle fix on every 2-buss master.

### Subtasks
3.3.1 Add to `START`: `"brilliance": 0, "toproll": 0, "lowpass": 0`. Add to `CLAMP`:
`"brilliance": (-2, 10)` (mirror stem_master's CLAMP).
3.3.2 Rewrite the `BALANCE/air` branch precedence:
- deficit (v < floor): `brilliance += 2` first; when `brilliance` maxed → `exciter += 2`; keep
  the `air` shelf ONLY as the last resort (both maxed) and cap it lower (`CLAMP["air"]` →
  `(-3, 4)` since brilliance now carries the openness).
- excess (v > hi): `brilliance -= 1.5` when `brilliance > 0`, else `air -= 1.0` (as today).
3.3.3 `CLEAN/airharsh` branch: after `dyneq_hi` maxes (CLAMP 4), engage `lowpass` (set to 16000
if 0, else −300 per step, floor 14500 — mirrors the stem buss default).
3.3.4 Update the brightness-ceiling logic (`tool_lim`) to include brilliance:
`tool_lim = brilliance>=max and exciter>=max and air>=max`.

### VERIFY
Loop run on the RAW techno bench with `--no-baseline` (isolate this change): when BALANCE/air
fails, the printed adjusts must show `brilliance` moves before any `air`/`exciter` move. Final
master's `shape/xtop` (from 3.1) must NOT regress vs the pre-change loop output. Record in
`BENCH_LOG.md`.

---

## Task 3.4 — Wire the two unwired gates (width, mono)

**File:** `src/music_channel/mastering/auto_master_loop.py` (`adjust()`)

`ozone_tune.py` already has the tools; the loop just never calls them.
- `STEREO/width`: `v < lo` → `flags["widen"] = min(flags.get("widen",0)+10, 40)` (Imager band
  width %, bands 2–4); `v > hi` → `flags["narrow_high"] = min(flags.get("narrow_high",0)+2, 8)`.
  Add both to START (0) + CLAMP (`widen (0,40)`, `narrow_high (0,8)`). Replace the "Imager not
  wired -> flagged" message.
- `MONO/bass`: `flags["mono_below"] = min(flags.get("mono_below",0)+60 if flags.get("mono_below")
  else 90, 200)` (start at 90 Hz, widen if still failing). Add to START (0) + CLAMP `(0, 200)`.
  Today the gate can fail forever with no action.

### VERIFY
Hard to trigger naturally — synthesize: take the bench track, create a WIDE/phase-broken variant
on D: (`ffmpeg -i in.wav -af "extrastereo=m=2.5" wide.wav`) and run the loop on it; confirm the
new branches fire (printout) and the gates converge or clamp out (no infinite loop — max-iter
still bounds). Record.

---

## Task 3.5 — Multi-window sharpness (kill the excerpt blind spot)

**File:** `src/music_channel/mastering/perceptual.py`

**Why:** sharpness (the ONE perceptual gate) is measured on a single middle 45 s slice. A harsh
intro/outro/drop outside that window passes the gate today.

### Subtasks
3.5.1 Replace `_excerpt` usage in `score_one` for the SHARPNESS metric only: compute on up to 3
windows of 30 s — start at 10% of duration, middle, end at (90% − 30 s); dedupe/clip windows for
short tracks (< 100 s → single middle window as today). `sharp_mean` = mean of window means;
`sharp_p95` = **max** of window p95s (worst window governs — that's the fatigue the gate
protects). Keep `centroid/onset` on the middle window (cheap consistency, not a gate).
3.5.2 Audiobox `score_take` path unchanged (it reads the file itself).
3.5.3 mosqito runtime: 3×30 s ≈ 2× today's 45 s cost — acceptable; it runs inside the daemon.
Note it in the docstring.

### VERIFY
- On 3 already-passing masters (the techno bench master + 2 from any `output/*/tracklist/`),
  new `sharp_p95` must stay ≤ 2.05 — if a systematic upward shift appears (all +0.1 etc.), STOP
  and report to the user before shipping; do NOT move `SHARP_MAX` yourself (hard rule 4).
- On the RAW bench track, new `sharp_p95` ≥ old value (worst-window ≥ middle-window by
  construction). Record all values in `BENCH_LOG.md`.

---

## Rollback
All changes are in 3 files (`master_grade.py`, `auto_master_loop.py`, `perceptual.py`) +
1 refactor (`master_measure.py`); each task is a coherent commit — commit per task so any can be
reverted alone.
