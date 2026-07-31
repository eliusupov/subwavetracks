# Phase 2 — Make the loudness sweep correct and first-class

## The defect (verified by reading `ozone_tune.py:render_file`, lines ~177–197)

The finalize step applies a single flat gain: `gain = min(lufs_target − I, ceiling − TP)`.
After the Maximizer the render's true-peak sits ≈ at `--ceiling` (−1), so `ceiling − TP ≈ 0` —
**the finalize can only turn the render DOWN, never up.** Consequence: re-rendering the same
recipe with a hotter `--lufs` (−12 → −10) produces a (near-)identical file. The agent-doc's
"SWEEP --lufs and keep the top score" only does anything when the agent ALSO raises
`--maxdrive`/density per rung — which the doc implies but nothing enforces. Sweeps observed in
practice can silently evaluate the same audio N times.

Loudness above the clamp must come from PRE-limiter level (maxdrive) and density
(comp/tape/clip). The fix: a sweep mode that couples the rung to the drive automatically.

## Task 2.1 — `--sweep-lufs` in `master_try.py`

**File:** `src/music_channel/mastering/master_try.py` (extends the Phase-1 in-process version; do Phase 1
first).

### Behavior
`--sweep-lufs "-14,-12,-11,-10,-9"` (mutually exclusive with `--recipes`): take the base recipe
from `--flags`, and for each rung render a candidate that ACTUALLY LANDS at that rung:

1. Parse the base flags into a params dict `p` once. Record `base_lufs = p["lufs"]` and
   `base_drive = p["maxdrive"]`.
2. For each rung `L` (ascending loudness): set `p["lufs"] = L` and set
   `p["maxdrive"] = base_drive + (base_lufs − L)` — i.e. push the pre-limiter input up by the
   same dB the target rises, clamped to `[0.5, 12]` (raise the clamp only inside the sweep; the
   normal CLAMP for the gate loop stays (0.5, 3)).
3. Render (warm cache), then MEASURE the result's integrated LUFS (reuse
   `master_grade.loudness()`); if it undershoots the rung by > 0.7 dB, bump `maxdrive` +1.5 and
   re-render, at most 2 corrections per rung. If it still undershoots, keep the closest render
   and mark the rung `"clamped": true` in its JSON — that IS the song's ceiling; do not force it.
4. Grade + soft-score each rung (perceptual via daemon), one JSON line per rung with an added
   `"lufs_rung"` and `"lufs_measured"` field, then a final line
   `{"best": {...}, "knee": <rung of best>, "n": N}`.
5. Log every rung to `master_search.log` as usual.

### Why maxdrive and not density for the auto-coupling
Density (`--comp/--tape/--clip`) choices are MUSICAL and stay the agent's/optimizer's call (they
are in the base `--flags`). The sweep's job is only "same recipe, hotter landing" — pre-limiter
input gain is the one knob that does exactly that. The crest guardian in the score then judges
whether the hotter rung crushed detail — that's the knee-finding working as designed. Do NOT
auto-add comp/tape inside the sweep.

### Subtasks
2.1.1 Implement as above.
2.1.2 Detect the identical-output trap explicitly: if two consecutive rungs measure within
0.2 LUFS of each other, print a `"note": "ceiling-clamped; rungs identical"` field so the caller
stops climbing.
2.1.3 Unit-ish check (one runnable check, no framework): a `if __name__ == "__main__"` path is
the CLI itself; instead add `--dry-run` that prints the per-rung derived params (lufs, maxdrive)
without rendering, and assert ascending maxdrive. Keep it ~10 lines.

### VERIFY
- On the techno bench track with a mid-density base recipe
  (`--flags "--bass -2 --brilliance 3 --lowpass 16000 --comp 3 --tape 2 --lufs -14 --maxdrive 2"`),
  run `--sweep-lufs "-14,-12,-11,-10"`. Confirm: measured LUFS per rung within ±0.7 of each rung
  (or flagged clamped), scores differ across rungs, and the best-scoring rung is NOT trivially
  the first. Record the table in `BENCH_LOG.md`.
- Confirm the OLD behavior was broken (evidence for the log): render the base recipe twice with
  only `--lufs` changed (−14 vs −10), measure both with
  `master_grade.py <f> --json` → LUFS nearly identical → paste the two numbers into
  `BENCH_LOG.md` as the "before" row.

## Task 2.2 — Update the agent doc's sweep instructions

**File:** `.claude/agents/auto-master.md`

Replace the hand-rolled "sweep the render --lufs (start −11, then −10, −9 …)" instructions (T5
and the "Loudness is SWEPT" section) with: run ONE
`master_try.py <RAW> --stats $STATS --flags "<winning recipe>" --sweep-lufs "-14,-12,-11,-10,-9" --out $OUT/sweep`
call, read the `best`/`knee` from the final JSON line, keep that render. Keep the philosophy text
(floor-not-cap, crest brake) intact — only the MECHANICS change. Also note the clamped-rung
semantics (a clamped rung = the song's ceiling, not a failure).

### VERIFY
Re-read the edited section; no stale "render each rung by hand" instructions remain; the
`--sweep-lufs` example command actually runs (copy-paste it against the bench track once).

## Rollback
`git checkout -- src/music_channel/mastering/master_try.py .claude/agents/auto-master.md`.
