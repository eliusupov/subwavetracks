# Phase 4 — Script the standard optimize ladder (`auto_master_loop.py --optimize`)

**Depends on Phases 1–3.** Extends the EXISTING script with a flag (memory:
feedback_no_duplicate_scripts) — no new parallel script.

**Why:** the agent doc prescribes a near-deterministic ladder (baseline → gate loop → density →
loudness sweep → targeted refinement → budget/deadlock rules), yet a Sonnet agent executes it as
dozens of tool turns. Observed failures: background-orphaned loops (FLAC never finalized) and a
28-render air↔sharp grind. Scripting the ladder makes those impossible in the default path and
collapses per-track agent work to ~1 call + a read.

---

## Task 4.1 — `--optimize` mode in `auto_master_loop.py`

**File:** `src/music_channel/mastering/auto_master_loop.py`

Sequence when `--optimize` is passed (all in-process, warm `_CACHE`, perceptual via daemon):

1. **Baseline + gate loop** — existing behavior (with the Phase-3 baseline start + tilt
   vocabulary). Result = the tone-passing recipe R0.
2. **Density ladder** — candidates: R0 plus R0×{(comp 2, tape 2), (comp 4, tape 3, clip 1.5),
   (comp 5, tape 4, clip 2)}. For each, run the Phase-2 drive-coupled LUFS sweep over
   `[-14, -12, -11, -10, -9]` (skip climbed rungs after a `clamped`/identical-output note).
   Score every render with `soft_score` incl. real perceptual. Keep the global best.
3. **Targeted refinement** — up to `--refine N` (default 6) extra candidates: read the best's
   top `worst` lane, apply the SAME mapping `adjust()` uses (reuse the function — factor it so
   it can map a lane→knob-delta without mutating loop state), re-render+score. Stop early on
   plateau (best unchanged for 2 consecutive refinements).
4. **Deadlock rule (the air↔sharp guard)** — keep a history of (lane_fixed → lane_broken)
   pairs; if applying a fix for lane A breaks lane B and a subsequent fix for B re-breaks A →
   STOP, pick the sharp-passing side (prefer not-harsh), mark an `air_ceiling`-style note, return
   BEST-EFFORT. Hard budget `--budget` (default 14 total renders incl. sweep rungs).
5. **Emit** — winner to `--out`, full final grade (perceptual), `--out+".grade.json"` extended
   with `{"optimize": {"candidates": n, "best_score": s, "knee_lufs": L, "history": [...]}}`,
   same `*** STUDIO-QUALITY PASS ***` / BEST-EFFORT verdict strings (contract with the agent).

### Subtasks
4.1.1 Factor `adjust()` into a pure lane→knob-delta mapping reused by both modes (gate loop
mutates flags with it as today; refinement applies it to a COPY of the best recipe).
4.1.2 Implement the ladder (steps 1–2). Reuse the Phase-2 sweep implementation — if it lives in
`master_try.py`, extract the shared sweep helper into a function importable by both (same venv,
same dir; a tiny `_sweep(p, rungs, cache, stats, score_lufs)` in `master_try.py` imported by the
loop is fine — no new file).
4.1.3 Plateau/deadlock/budget logic (steps 3–4).
4.1.4 `--refine` / `--budget` flags; `--optimize` implies the perceptual scoring path.
4.1.5 One runnable check: `--optimize --budget 4` on the techno bench completes, prints a best
score ≥ the plain gate-loop's score, and the grade.json has the `optimize` block.

### VERIFY
On both bench tracks compare (a) plain loop, (b) the agent-style manual ladder cost estimate from
BENCH_LOG Phase-1/2 timings, (c) `--optimize`. Require: score(c) ≥ score(a); wall-time(c) ≈ the
sum of its renders with warm cache (no per-candidate reload); render count ≤ budget. Record in
`BENCH_LOG.md`.

---

## Task 4.2 — Slim the agent doc to match

**File:** `.claude/agents/auto-master.md`

T5 becomes: run
`auto_master_loop.py RAW --out $OUT/master.wav --stats $STATS --optimize [--instrumental]`
FOREGROUND; read the verdict + grade.json. The agent intervenes only when: (a) BEST-EFFORT with
the vocal-sibilance case → stem escalation (unchanged), (b) the user asked for something
non-default. Delete the now-redundant hand-ladder mechanics from the T5/OPTIMIZE-LOOP sections
but KEEP: the philosophy notes, the genre step (Step 0), the batch/daemon section, the stem path,
finalize, the NEVER list, and the soft guardrails (reworded: "the script enforces these; if you
bypass it with manual `master_try` probing, they bind you").
`master_try.py` stays documented for manual probing on best-efforts.

### VERIFY
The doc's example commands run copy-paste against the bench track; no stale references to the
removed hand-ladder as the default path.

---

## Rollback
`--optimize` is additive; the default loop path is untouched. Commit per task.
