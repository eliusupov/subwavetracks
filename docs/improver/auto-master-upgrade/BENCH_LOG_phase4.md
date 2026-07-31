# Phase 4 bench log — scripted optimizer `--optimize` (2026-07-08)

Separate file per the executor brief (manager merges into `BENCH_LOG.md`).

**Bench tracks** (per PLAN_OVERVIEW protocol, same pair as Phase 3):
- techno raw: `output/mastering-work/techno_21d0e3da/src.wav` (3.7 min; stats `techno_ref_stats.json`, curve `techno_ref_curve.npy`)
- DnB raw: `output/nadia_vol1_dnb/candidates/ace15/liquid_dnb_1003445507.flac` (4.6 min; stats `dnb_ref_stats.json`, curve `dnb_ref_curve.npy`)

**Bench dir:** `D:\ai-music\tmp\am_upgrade_bench\phase4\`. All runs `--instrumental` (both tracks
instrumental — skips the demucs probe, same as Phase 3). **Perceptual daemon: UP throughout**
(127.0.0.1:8765, PID 43844, the post-Phase-3.5 windowed-sharpness code — SHARED with a concurrent
agent, verified listening before/after every run, never restarted). GPU 12–15/16 GB busy with a
concurrent session's job throughout — irrelevant to these CPU renders; every perceptual call routed
to the daemon.

---

## Task 4.1 — code

- **4.1.1 factor `adjust()`** (`auto_master_loop.py`): the per-gate knob-delta body moved verbatim
  into `_nudge(flags, gate, res, stats, tried)` (one gate → one knob move, mutates whatever dict
  it's handed). `adjust()` is now a thin wrapper: `for g in res["failed"]: _nudge(...)` + the same
  single end-of-call CLAMP pass — the gate loop's call site and semantics are untouched.
  Refinement calls `_nudge` on a `deepcopy` of the best recipe via `refine_step()`, aimed at the top
  *scoring* `worst` lane through a `SCORE_LANE_TO_GATE` map (tone/*→BALANCE/*, harsh/*→CLEAN/*,
  dyn/crest→DYNAMICS/crest, dyn/punch→PUNCH, width/*→STEREO/width, shape/*→SHAPE/tilt,
  mono→MONO/bass; `loudness` and `perc/sharp` deliberately unmapped — the ladder/sweep owns
  loudness, sharp is the generation floor).
- **4.1.2 ladder + sweep:** `run_optimize()` renders R0 (the gate loop's flags) through the FIXED
  density ladder {}, {comp2,tape2}, {comp4,tape3,clip1.5}, {comp5,tape4,clip2} — each via the
  **imported `master_try._sweep`** (not reimplemented) over `[-14,-12,-11,-10,-9]`. `_sweep` gained
  one keyword-only `early_stop=False` param (skips remaining rungs after a `clamped`/"ceiling-clamped;
  rungs identical" note — the doc'd "skip climbed rungs"); its CLI contract is byte-identical
  (default off).
- **4.1.3/4 refinement + deadlock + budget:** up to `--refine N` (default 6) copies of the best,
  plateau-stop after 2 non-improving, deadlock guard on a (lane_fixed→lane_broken) reverse-pair in
  history → STOP preferring the sharp-passing side, note appended to `history`. `--budget`
  (default 14) counts SCORED CANDIDATES (sweep rungs + refinement renders); a rung's internal ≤2
  drive-bump corrections don't count separately (bounded already — the budget caps exploration
  width). The gate loop's own iterations stay bounded by `--max-iter` as before (step 1 of the phase
  file is "existing behavior").
- **4.1 emit:** winner → `--out`, full final grade **vs the winner's own knee LUFS** (see the
  deviation note below), grade.json gains `{"optimize": {candidates, best_score, knee_lufs,
  history}}` — all pre-existing keys unchanged. Verdict strings identical
  (`*** STUDIO-QUALITY PASS ***` / `BEST EFFORT -> ...`). Non-winner renders are deleted by
  `run_optimize` itself (verified: only the final wav + logs remained after every run).

**Refactor-correctness check (render-free, in-process asserts):**
- `adjust()` (new wrapper) vs direct `_nudge`+clamp on the same fake gate-fail → **identical flags
  dict + identical changed-list**.
- `refine_step` on `worst=[loudness, perc/sharp, tone/pres]` → maps to `BALANCE/pres`, nudges the
  COPY, original dict untouched.
- `refine_step` on unmapped-only lanes (`loudness`, `perc/sharp`) → `(None, [])` → refinement stops
  (no wasted render).
- Deadlock reverse-pair `(sharp→air)` after `(air→sharp)` in history → detected.
- `_dict_to_flags_str` → `_parse_recipe` round-trip on the full START dict → identical params.

## 4.1.5 smoke check — `--optimize --budget 4`, techno

`auto_master_loop.py src.wav --out ... --stats techno_ref_stats.json --instrumental --optimize --budget 4`
→ completed in **3m59s**; gate loop PASSed iter 1 (baseline start); 4 sweep candidates (budget-sliced
to the first density rung set); best 78.1 @ −11; grade.json has the `optimize` block
(`candidates: 4, best_score: 78.1, knee_lufs: -11.0, history: []`). Best score 78.1 ≥ plain-loop
score 73.6 ✓. (`techno_smoke4.log`, `techno_smoke4.wav.grade.json` kept.)

## VERIFY — plain loop (a) vs manual-ladder estimate (b) vs `--optimize` (c), BOTH tracks

| track | mode | score | verdict | renders | wall clock |
|---|---|---|---|---|---|
| techno | (a) plain loop | 73.6 | BEST EFFORT → PERCEPT/sharp | 1 iter (+final) | **44.9s** |
| techno | (c) `--optimize --budget 14` | **78.1** (knee −11) | BEST EFFORT → PERCEPT/sharp¹ | **14** candidates (= budget) | 25m55s² |
| DnB | (a) plain loop | 73.0 | BEST EFFORT → PERCEPT/sharp | 4 iters (+final) | 7m48s² |
| DnB | (c) `--optimize --budget 14` | **81.6** (knee −9) | BEST EFFORT → PERCEPT/sharp | **12** candidates (≤ budget; early-stop) | **16m39s** (clean, solo) |

¹ techno_opt14 ran BEFORE the final-grade-vs-knee fix and printed `BEST EFFORT -> LEVEL/lufs,PERCEPT/sharp`;
re-graded vs its knee (−11): `failed: ['PERCEPT/sharp']` — the corrected verdict shown. The fix was then
verified live end-to-end by the doc-verify run below (prints `BEST EFFORT -> PERCEPT/sharp` directly).
² wall-clock contaminated: techno-opt14 and dnb_plain ran CONCURRENTLY for ~8 min (my scheduling
mistake), plus another session's GPU job all day. Uncontaminated per-candidate evidence: the first
three techno sweep rungs before the overlap timestamp at exactly **40s apiece**
(`techno_opt14.wav.optimize_search.log`: 11:26:43 → 11:27:23 → 11:28:03), and the solo DnB run
lands at 16m39s / ~17 total renders (4 gate iters + 12 candidates + final grade) ≈ **59s/render**
on a 4.6-min file — i.e. wall-time(c) ≈ sum of its renders with the warm in-process cache, no
per-candidate VST reload (the Phase-1 isolated cold-load cost was 4.4s/candidate; none of it recurs).

- **score(c) ≥ score(a):** techno 78.1 ≥ 73.6 ✓; DnB 81.6 ≥ 73.0 ✓ (+4.5 and +8.6 pts — the sweep
  finds the knee the plain −14 loop never approaches).
- **render count ≤ budget:** 14 ≤ 14 ✓; 12 ≤ 14 ✓. The DnB run's density-2 and density-3 rungs
  each stopped after ONE clamped −14 rung (`early_stop`) — the heavier density recipes couldn't
  reach even −14 on this source, so the skip saved 8 pointless renders inside the same budget.
- **(b) manual-ladder estimate** (from BENCH_LOG Phase-1/2 numbers, not re-run): pure compute for
  the same exploration ≈ one gate-loop call (45–140s) + 2–3 sweep calls (5.5 min each, Phase-2
  measured) + 4–6 single `master_try` probes (~32s each, Phase-1 measured) ≈ **15–18 min compute**
  — already ≈ (c)'s unattended single call — PLUS one agent tool-turn per step (read JSON → reason
  → compose next command), historically the dominant cost: dozens of turns, with the two documented
  failure modes (28-render air↔sharp grind, background-orphaned loops) as the tail risk. (c)
  collapses that to ONE call + one read, and makes the grind/orphan modes structurally impossible
  (in-process, hard budget, deadlock guard).
- **Refinement/deadlock on the real benches:** both runs ended refinement without extra renders —
  techno exhausted the budget in the ladder; DnB's best had only `loudness`+`perc/sharp` as `worst`
  lanes (both deliberately unmapped) so `refine_step` correctly declined to render an EQ no-op.
  `history` = [] in both. The refinement/deadlock branches are covered by the render-free asserts
  above instead — recorded honestly rather than forcing a synthetic render.

## Plain path unchanged (hard rule)

- Recipe-level: today's post-Phase-4 plain runs produce **flag-for-flag identical recipes** to the
  Phase-3 bench records (compared `grade.json.flags` against
  `phase3/techno_newway.wav.grade.json` / `phase3/dnb_newway.wav.grade.json`: **NONE differ**).
  Same iteration count (techno 1, DnB 4), same iter-1 print lines.
- Gate outcome: DnB identical (`PERCEPT/sharp`, sharp 2.167 vs phase3's 2.127 — the delta is the
  Phase-3.5 daemon swap mid-phase-3, already documented there). Techno's verdict changed
  PASS → BEST EFFORT (sharp 2.267) **for the same documented reason**: the phase-3 run was graded
  by the pre-3.5 daemon; BENCH_LOG_phase3 itself flags this exact track at 2.267 under windowed
  sharpness. Not a Phase-4 effect.
- `adjust()` refactor equivalence proven by the in-process assert above; both scripts `py_compile`
  clean; `master_try`'s CLI (`--flags`/`--recipes`/`--sweep-lufs`/`--dry-run`) untouched
  (`early_stop` is keyword-only, default off, unreachable from the CLI).

## Task 4.2 — agent doc slim + copy-paste VERIFY

`.claude/agents/auto-master.md`: **T5** is now the ONE `--optimize` call (+ read verdict &
grade.json `optimize` block). **THE LOOP** section reframed as "what step 1 of `--optimize` does"
(kept as a fallback flag, mechanics text intact). **THE OPTIMIZE LOOP** section: hand-ladder
mechanics (the numbered "loop YOU run", the hand-driven sweep walkthrough) replaced by a
description of what the script runs + the `optimize` grade.json contract; philosophy notes
(guardrails-not-targets, detail-guardian, density-not-brute-limiting, −14-is-a-floor) all KEPT.
`master_try.py` kept documented for manual probing on best-efforts (incl. the `--sweep-lufs=`
equals-form gotcha). **SOFT GUARDRAILS** reworded: "the script enforces these; manual `master_try`
probing still binds you" — foreground + budget rules retained verbatim in spirit. Step 0 genre,
batch/daemon section, stem path, finalize, NEVER list: untouched.

**Copy-paste VERIFY:** the doc's T5 command run verbatim from the repo root
(`$MPY $S/auto_master_loop.py "output/mastering-work/techno_21d0e3da/src.wav" --out "$OUT/master.wav"
--stats $STATS --optimize --instrumental`, with `--budget 4` appended to avoid a second ~25-min
default-budget run — the full default-budget form is the techno (c) row above, identical flags):
exit 0 in 3m6s, printed `VERDICT: BEST EFFORT -> PERCEPT/sharp`, `candidates 4 best_score 78.1
knee_lufs -11.0`, grade.json has the `optimize` block — and confirms the final-grade-vs-knee fix
live (no false LEVEL/lufs). Artifacts: `doc_verify/master.wav.grade.json`.

## Deviations from the phase file (flagged, not silent)

1. **Final grade target = the winner's knee, not `--target-lufs`.** The phase file says "full final
   grade" without a target; grading the −11/−9 winner vs −14 fails `LEVEL/lufs` by construction on
   every good loud master (the whole point of the sweep is landing hotter than −14), making
   `*** STUDIO-QUALITY PASS ***` unreachable in optimize mode. The final grade now uses the winner
   recipe's own `--lufs` (the knee), so LEVEL/lufs verifies the render actually landed where the
   optimizer chose. Plain-loop path unaffected (still grades vs `--target-lufs`).
2. **`--budget` counts scored candidates** (sweep rungs + refinement renders), not the gate loop's
   `--max-iter`-bounded iterations nor a rung's ≤2 internal drive corrections — reading step 1 as
   "existing behavior" outside the budget. Both bench runs land at/under 14 scored candidates.
3. **techno (c) verdict/timing caveats** per footnotes ¹/² above — the LEVEL/lufs re-grade and the
   concurrent-run contamination are both documented rather than re-run (the DnB (c) run and the
   doc-verify run cover the corrected code path end-to-end, solo).

## Cleanup

All bench `.wav` renders deleted after transcription (reproducible from the commands above);
`run_optimize` had already deleted every non-winner candidate itself. Kept under
`D:\ai-music\tmp\am_upgrade_bench\phase4\`: the console `.log`s, `.grade.json`s, and
`.optimize_search.log`s referenced above.
