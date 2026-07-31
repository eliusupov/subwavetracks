# Phase 5 — Stems: make the highest-quality path fast (then let the user decide the default)

**Depends on Phase 1 only.** Stems beat the 2-buss on openness/quality (verdict 2026-07-03:
better 6–14k match, 23/23 PASS) but cost ~9 min extraction + serial renders. Three speedups,
then a USER decision gate.

---

## Task 5.1 — Parallel per-stem renders in `stem_master.build_master`

**File:** `src/music_channel/mastering/stem_master.py`

Changed-stem renders are independent `ozone_tune.py` subprocesses run serially today (the loop in
`build_master`, ~lines 194–207). Launch them concurrently:
- Collect the (flags, rawp, procp) triples whose cache key changed.
- `subprocess.Popen` up to `min(len(jobs), max(2, os.cpu_count()//2))` at a time; wait; check
  every returncode (fail loud on any nonzero — a silently missing stem corrupts the sum).
- Update the flags-cache entries only AFTER a successful render. Keep the cache logic itself
  untouched.

### VERIFY
Run stem master twice on the same track (cached stems), once with parallelism forced to 1 (env
var like `STEM_JOBS=1`, or a temp edit) and once normal → the final masters must grade
identically (same gate table; scores within noise). First-iteration wall time drops roughly by
the parallel factor — record in `BENCH_LOG.md`.

---

## Task 5.2 — Genre-aware reduced default stem set

**File:** `src/music_channel/mastering/stem_master.py`

ACE separation on electronic material leaves the beat/synth body in the residual anyway
(documented in MASTERING_TODO §2/B2 notes), and reassembly is lossless by construction for ANY
subset (`residual = source − Σ stems`). So most of the 12 extractions buy nothing on DnB/techno.

- Default `--tracks` for electronic genres: `vocals backing_vocals drums bass synth`
  (5 extractions ≈ 4–5 min vs ~9).
- Resolve "electronic" from the `--stats` slug (`dnb*`, `techno*` → reduced; `citypop*`/unknown →
  `ALL_TRACKS`). An explicit `--tracks` always wins.
- Print which set was chosen and why (one line).

### VERIFY
Stem-master the DnB bench track with the reduced set → grade PASS-equivalent to the full-set run
(compare gate tables); extraction time recorded before/after in `BENCH_LOG.md`.

---

## Task 5.3 — Batch extraction (one model load for N tracks)

**File:** `src/music_channel/ace15_extract.py` (venv: `.venv-ace15`)

Today each invocation pays the ~99 s XL-base model load for ONE source. Accept multiple sources:
- Change the `src` positional to `nargs="+"`; load the base model ONCE, loop sources × tracks.
- Same per-file output naming (`<src_stem>__<track>.flac`) into `--out-dir`, or — when `--out-dir`
  is not given — each source's OWN sibling `stems/` dir (per-source default, matching what
  `stem_master.ensure_stems` expects).
- Backward compatible: a single src behaves exactly as before.

Then document the batch recipe (auto-master.md batch section + FULL_PROCESS Stage 3, done
properly in Phase 6): for a stems batch, the CALLER pre-extracts all tracks in ONE
`ace15_extract.py` call, then runs `stem_master.py --no-extract` per track (cache hit).
⚠️ GPU rule applies: check `nvidia-smi` before the extraction job; extraction and the perceptual
daemon can co-exist (daemon ~1.8 GB) but verify headroom.

### VERIFY
2-track batch extraction: both `stems/` dirs populated, model loaded once (log shows ONE
"loading XL base model"), and `stem_master --no-extract` runs clean on both. Time vs 2 single
calls recorded (~99 s saved per additional track).

---

## Task 5.4 — Stems-by-default decision (USER GATE — do not flip alone)

After 5.1–5.3: master 2 bench tracks BOTH paths end-to-end (optimized 2-buss from Phase 4 vs the
stem path), record wall-time + final score + gate tables → a small comparison table appended to
`BENCH_LOG.md` and surfaced to the user. **STOP and ask the user** whether stems become the
default for release masters. Only edit the docs after their call.

> **✅ ANSWERED 2026-07-10 — stems are the DEFAULT for VOCAL tracks**, opt-in for INSTRUMENTAL ones
> (which stay on the 2-buss `--optimize` loop; the matched-loudness bench found no gain there).
> Live in `.claude/agents/auto-master.md` + `docs/mastering/README.md`. This phase doc is history.

---

## Rollback
All additive; `--tracks`/single-src behavior preserved. Commit per task.
