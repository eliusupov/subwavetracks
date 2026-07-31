# Phase 1 — Evaluator hot-path speed (zero behavior change)

Every optimize candidate today costs: subprocess `ozone_tune.py` (cold-loads ~6 VST3 plugins from
disk), a second subprocess `master_grade.py`, and inside that a third subprocess `perceptual.py`
that imports torch (~10–30 s) BEFORE checking whether the resident daemon is up. This phase removes
all three costs without changing a single output sample or score.

Success criteria for the whole phase: identical scores/gates on the bench track (bit-identical
renders where applicable), candidate wall-time cut by at least half with the daemon up.

---

## Task 1.1 — Lazy torch import in `perceptual.py`

**File:** `src/music_channel/mastering/perceptual.py`

The client path (`--cands` with the daemon up) never runs the model locally, yet the module-top
import `from music_channel.quality import score_take` (line ~37) drags in torch on every call.
`master_grade.perceptual()` shells this script once per grade → every grade in every loop pays it.

### Subtasks
1.1.1 Move the import into `score_one()`:
```python
def score_one(path):
    from music_channel.quality import score_take   # lazy: torch only when scoring locally
    aes = score_take(path)
    ...
```
Keep the `sys.path.insert(...)` line at module top (it's cheap and `score_one` relies on it).
Delete the module-top `from music_channel.quality import score_take` line.

1.1.2 Also make `_sharpness`/`_librosa_feats` deps stay lazy (they already import inside the
functions — verify, don't change).

1.1.3 Check nothing else imports `score_take` from `perceptual` (grep `from perceptual import`,
`import perceptual` across the repo; `master_grade.py` only SHELLS it — confirm).

### VERIFY
- Daemon DOWN: `D:/ai-music/.venv/Scripts/python.exe src/music_channel/mastering/perceptual.py --cands <bench wav> --json`
  → same JSON fields/values as before the change (local fallback still works).
- Daemon UP (`... perceptual.py --serve` in a separate background shell): time the same `--cands`
  call before vs after the change. After must be several seconds faster (no torch import). Record
  both times in `BENCH_LOG.md`.
- Kill the daemon when done.

---

## Task 1.2 — `master_try.py`: in-process render + grade, and a batch mode

**File:** `src/music_channel/mastering/master_try.py` (52 lines — small; rewrite is fine but keep the CLI
and the output JSON contract EXACTLY: `{score, worst, pass, recipe, out}` printed as one line,
plus the `master_search.log` append).

Current: `subprocess.run([PY, TUNE, ...])` then `subprocess.run([PY, GRADE, ...])`. Both scripts
are importable in the SAME venv (`.venv-matchering`); `auto_master_loop.py` already renders
in-process with a warm `_CACHE` — copy that pattern.

### Subtasks
1.2.1 In-process render:
```python
import ozone_tune as oz
_CACHE = {}
def render(src, out, flags_str):
    p = vars(oz.build_parser().parse_args([src, out, *shlex.split(flags_str)]))
    oz.render_file(p, _CACHE)
```
(`sys.path.insert(0, HERE)` first, like auto_master_loop does.)

1.2.2 In-process grade + score:
```python
import master_grade as mg
stats = mg.load_stats(a.stats)
if stats is None: sys.exit("ERROR: --stats not found")   # keep the fail-loud contract
pq, ce, sharp = mg.perceptual(out)                        # routes to the daemon when up
r  = mg.grade(out, stats, a.target, pq, ce, sharp)
sc = mg.soft_score(r, stats, a.target)
```
NOTE the current subprocess call passes `--score --target-lufs <target>` — in `master_grade.main`
that makes `soft_score(r, stats, a.score_lufs)` use `--score-lufs` **default LOUD_AIM −6**, NOT
`--target`. Replicate EXACTLY: add `--score-lufs` (default `mg.LOUD_AIM`) to master_try's parser
and pass THAT to `soft_score`; pass `a.target` to `grade()` as target_lufs. Getting this wrong
changes every score — the current behavior is: `grade(target_lufs=a.target)`,
`soft_score(target_lufs=-6)`. Read `master_grade.main()` lines ~310–320 to confirm before coding.

1.2.3 Batch mode — `--recipes FILE`: FILE = text file, one ozone_tune flag-string per line
(blank lines / `#` comments skipped). Mutually exclusive with `--flags`. For each line: render to
`<out-base>_<i>.wav` (or `--out` treated as a directory), grade, print one JSON line per
candidate, and at the end print a final summary JSON line
`{"best": {…the winning candidate dict…}, "n": N}`. All candidates share `_CACHE` → VSTs load
once per batch instead of once per candidate. Append each to `master_search.log` as today.

1.2.4 Keep `--out` default (`_try.wav` next to source) and `--log` behavior unchanged for the
single-`--flags` path.

### VERIFY
- Single-candidate parity: run the OLD script (git stash or `git show HEAD:...` to a temp file on
  D:) and the NEW one with the same `--flags` on the bench track → same `score`, same `worst`
  lanes, same `pass`. (Renders go through the identical `render_file`, so scores must match to
  ±0.1 — perceptual GPU nondeterminism is ~0.)
- Batch speed: a 4-line `--recipes` file vs 4 sequential old-style calls; record wall times in
  `BENCH_LOG.md`. Expect the batch to save ~the VST load + interpreter + torch-import cost × 3.

---

## Task 1.3 — Confirm `master_grade.perceptual()` subprocess is now cheap

**File:** `src/music_channel/mastering/master_grade.py` (no code change expected)

After 1.1, `mg.perceptual()`'s subprocess is a thin client when the daemon is up. Time
`master_grade.py <bench master> --perceptual` daemon-up before/after Phase 1: the delta IS the
task-1.1 win at the grade level. If it's still slow with the daemon up, profile what else the
client imports at module top (numpy/soundfile are fine; anything torch-adjacent is not) and make
it lazy the same way.

### VERIFY
Timed run recorded in `BENCH_LOG.md`; grade output identical before/after.

---

## Rollback
Each task is one file; `git checkout -- <file>` reverts. No data formats change.
