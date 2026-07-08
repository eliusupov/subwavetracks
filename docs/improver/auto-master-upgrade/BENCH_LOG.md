# Auto-Master Upgrade — Bench Log

Bench dir: `D:\ai-music\tmp\am_upgrade_bench\phase<N>\`. Bench track (techno): `Mastering/work/techno_21d0e3da/src.wav`
(raw) / `src_MASTERED.wav` (graded reference, has `.grade.json`). Perceptual daemon: `D:/ai-music/.venv/Scripts/python.exe
Mastering/scripts/perceptual.py --serve` (127.0.0.1:8765).

## Phase 1 — Evaluator hot-path speed

Daemon state for every timing below: **UP** (loaded once at ~10:09, warm for the whole bench run) unless noted.
GPU at bench start: 1.4/16 GB used, 22% util (free enough to run foreground).

### Task 1.1 — Lazy torch import in `perceptual.py`

Change: moved `from music_channel.quality import score_take` out of module top into `score_one()`.
`_sharpness`/`_librosa_feats` were already lazy (verified, no change needed). Grepped the repo for
`from perceptual import` / `import perceptual` — only `Mastering/scripts/perceptual.py` itself imports
`score_take`; `master_grade.py` only shells the script, never imports it directly.

**Correctness — daemon DOWN (local-fallback path unchanged):**
```
$ D:/ai-music/.venv/Scripts/python.exe Mastering/scripts/perceptual.py --cands src_MASTERED.wav --json
[{"file": "src_MASTERED.wav", "PQ": 8.38, "CE": 7.43, "CU": 8.15, "PC": 5.74,
  "sharp_mean": 1.535, "sharp_p95": 1.853, "centroid_hz": 2703.9, "onset": 1.837}]
```
(Matches the PQ/CE/sharp already recorded in `src_MASTERED.wav.grade.json` from the original mastering run.)

**Timing — daemon UP, `--cands` on the bench master, 3 runs each:**

| | run1 | run2 | run3 | avg |
|---|---|---|---|---|
| OLD (`git show HEAD:perceptual.py`, torch import at module top) | 5.13s | 5.29s | 4.90s | **5.10s** |
| NEW (lazy import) | 2.87s | 2.75s | 2.67s | **2.76s** |

**~2.3s faster per call (~46%) with the daemon up.** (The docstring's "10-30s" torch-import estimate
was pessimistic for this warmed-cache machine — the real number here is ~2.3s — but the mechanism is
proven: the daemon-up path no longer imports torch at all.) JSON output identical between old/new
(same 8 fields, same values, confirmed above).

Old copy for comparison: `D:/ai-music/tmp/am_upgrade_bench/phase1/perceptual_old.py` (had to keep its own
`sys.path.insert` — path resolves correctly since parent dirs of `__file__` are unaffected by content, only
by file location; run in its original in-repo location during the Task 1.3 swap test below).

### Task 1.2 — `master_try.py` in-process render + grade + `--recipes` batch mode

Rewrote to import `ozone_tune` / `master_grade` directly (same `.venv-matchering`) instead of shelling
them as two subprocesses, with a warm `_CACHE` dict across candidates (same pattern as `auto_master_loop.py`).
Added `--recipes FILE` batch mode (mutually exclusive with `--flags`) — one process, one JSON line per
candidate, final `{"best": {...}, "n": N}` summary line.

**Scoring-parity confirmed before coding** (read `master_grade.main()` lines ~304-320): the OLD subprocess
call was `master_grade.py OUT --stats S --score --target-lufs <target>` — no `--score-lufs`, so
`soft_score()` always ran with its own default (`LOUD_AIM = -6.0`), NOT `--target`. New `master_try.py`
adds its own `--score-lufs` (default `mg.LOUD_AIM`) and passes: `grade(out, stats, a.target, ...)` +
`soft_score(r, stats, a.score_lufs)` — replicating `grade(target_lufs=a.target)` / `soft_score(target_lufs=-6)`
exactly.

**Single-candidate parity** (`--flags "--hpf 30 --tame 0 --shaper 55 --shaper-mode Heavy --dyneq-hi 2
--air 6 --exciter 6 --maxdrive 1.5 --ceiling -1.0 --lufs -14"`, `--stats techno_ref_stats.json --target -14`,
on `src.wav`):

| | score | worst | pass | wall time |
|---|---|---|---|---|
| OLD (`master_try_old.py`, 2 subprocesses) | 85.6 | `[["loudness",14.0],["dyn/crest",0.4]]` | true | 33.85s |
| NEW (in-process) | 85.6 | `[["loudness",14.0],["dyn/crest",0.4]]` | true | 31.68s |

Score/worst/pass **identical** (0.0 diff, well inside the ±0.1 bar). Rendered audio compared sample-for-sample:
`old_try.wav` vs `new_try.wav`, same shape `(10656000, 2)` @ 48kHz, **max abs diff = 0.0 — bit-identical.**
(Single-candidate wall time is a wash — cold VST load dominates either way; see the isolated load-time
measurement below for where the win actually lives.)

Kept for inspection: `D:/ai-music/tmp/am_upgrade_bench/phase1/old_try.wav`, `new_try.wav`.

**Isolated mechanism — cold vs warm VST plugin load** (`ozone_tune.configure_chain`, the 5 plugins this
recipe uses: Stabilizer, Spectral Shaper, Dynamic EQ, Exciter, Maximizer):

| | time |
|---|---|
| cold (first call, loads from disk into `_CACHE`) | 4.386s |
| warm (second call, cache hit) | 0.001s |

**~4.4s saved per candidate after the first** — this is the mechanism `--recipes` batch mode exploits.

**Batch parity + timing** (4-candidate `recipes.txt`, small tone/drive nudges around the same base recipe;
`D:/ai-music/tmp/am_upgrade_bench/phase1/recipes.txt`):

| candidate | OLD score/pass | NEW score/pass |
|---|---|---|
| 1 (baseline) | 85.6 / true | 85.6 / true |
| 2 (air 5) | 85.6 / true | 85.6 / true |
| 3 (exciter 5, maxdrive 1.6) | 85.4 / true | 85.4 / true |
| 4 (dyneq-hi 3, maxdrive 1.4) | 85.7 / false | 85.7 / false |

Per-candidate scores/pass **identical** old vs new. NEW batch's summary line correctly picked candidate 4
(`{"best": {...score 85.7...}, "n": 4}`) as the highest score even though it fails a gate (soft-score
optimizer picks by score, not gate pass — matches the documented "guardrails not targets" contract).

| | wall time (4 candidates) |
|---|---|
| OLD (4 sequential `master_try_old.py` calls) | 2m 7.99s |
| NEW (1 `--recipes` batch call) | 2m 11.61s |

**Net wash on this bench track (~3.6s slower, within run-to-run noise), not the win the isolated
VST-load number implies.** Root cause: `src.wav` is a ~3.7-minute track (10,656,000 samples @ 48kHz),
and the actual DSP pass through the plugin chain + two full-file `ffmpeg loudnorm` measure/finalize
passes per candidate dominate wall time (~30s/candidate) — the ~4.4s/candidate VST-load saving and the
removed subprocess/interpreter-startup overhead (~1-2s/candidate) are a small fraction of that. The
warm-cache mechanism is real and measured (see isolated test above) and the removed subprocess hops are
real, but on a track this long they don't move the needle on total wall-clock. Recorded honestly rather
than reshaped to match the plan's order-of-magnitude estimate — the estimate assumed VST load was a much
bigger share of the per-candidate cost than it measures out to be here. The win will matter more per
candidate on shorter tracks or in a long `--target N` multi-candidate search where the fixed savings
accumulate across more calls; it is NOT a regression (scores/gates unchanged, contract unchanged).

No score/gate regression: every OLD/NEW pair above matches exactly; no PASS flipped to FAIL or vice versa.

### Task 1.3 — Confirm `master_grade.perceptual()` subprocess is cheap after 1.1

No code change to `master_grade.py` (as expected — its own module-top imports are `numpy`/`soundfile`/
`master_measure`/`build_reference`, no torch). Timed `master_grade.py src_MASTERED.wav --stats
techno_ref_stats.json --perceptual --json`, daemon UP, by temporarily swapping the OLD `perceptual.py`
back into `Mastering/scripts/` (restored immediately after, verified byte-identical to the pre-swap file
via diff):

| | run1 | run2 | run3 | avg |
|---|---|---|---|---|
| BEFORE (old perceptual.py) | 17.29s | 12.84s | 16.82s | **15.65s** |
| AFTER (lazy perceptual.py) | 15.36s | 11.74s | 15.36s | **14.15s** |

~1.5s faster on average, consistent with (slightly under) the ~2.3s isolated Task 1.1 win — the
`--perceptual` grade call is dominated by `master_grade.grade()`'s own full-track DSP analysis
(`avg_shape`, `dynamics_stereo`, `noise_floor`, an `ffmpeg loudnorm` pass), so the torch-import removal
is a smaller fraction of this heavier call than it is of a bare `perceptual.py --cands`. Grade JSON output
unaffected (perceptual.py's return contract to `master_grade.perceptual()` is unchanged: `(pq, ce, sharp)`
tuple from the last JSON line). No further lazy-import needed in `master_grade.py`.

### Deviations from the phase file

- Task 1.1's VERIFY line says "kill the daemon when done" — per the manager's task instructions for this
  run, the daemon is left **running** at the end of the whole Phase 1 pass instead (later phases need it).
- Batch-mode `--out` handling (a base path vs an existing directory) was not explicitly specified beyond
  "or `--out` treated as a directory" — implemented: if `--out` is an existing directory, candidates land
  at `<dir>/_try_<i>.wav`; otherwise `--out` (or the default `<source dir>/_try`) is treated as a base
  path stem with `.wav` stripped if present, candidates at `<base>_<i>.wav`.
- Cleaned up the 8 batch-candidate `.wav` renders (old_batch_1-4, new_batch_1-4, ~511 MB) after confirming
  their scores matched — kept only the single-candidate `old_try.wav`/`new_try.wav` pair as the
  bit-identical audio proof, per "keep the rendered wavs referenced in BENCH_LOG."

### Files changed

- `Mastering/scripts/perceptual.py` — lazy `score_take` import (Task 1.1).
- `Mastering/scripts/master_try.py` — in-process render+grade via warm `_CACHE`, `--recipes` batch mode,
  explicit `--score-lufs` for scoring parity (Task 1.2). Output JSON contract (`score, worst, pass, recipe,
  out`) and `master_search.log` append format unchanged.
- `Mastering/scripts/master_grade.py` — unchanged (Task 1.3 confirmed no lazy-import fix needed).
