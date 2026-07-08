# Phase 5 Bench Log — Stems speedups (Tasks 5.1–5.3; 5.4 deferred to manager)

Date: 2026-07-08. Bench dir: `D:\ai-music\tmp\am_upgrade_bench\phase5\` (kept: per-track
`a/stems/`, `b/stems/`, the 4 referenced masters + grade.json + run logs; `.work` dirs deleted).
Bench tracks (copied from `output/nadia_vol1_dnb/candidates/ace15/`, each in its own subdir to
prove the per-source default stems dir):
- DnB A: `a/liquid_dnb_1003445507.flac` (stats: `dnb_ref_stats.json`) — 12/12 stems extracted
- DnB B: `b/liquid_dnb_1048437414.flac` — 5/5 reduced-set stems extracted (batch test)

GPU state: all extractions ran with only the shared perceptual daemon resident (~1.8 GB / 16.4 GB
free before each run). stem_master runs did NOT use `--perceptual` (PQ/CE/sharp = None in every
verdict), so the daemon was not in the grading loop — all four gate tables are pure-DSP grades,
like-with-like.

## Task 5.1 — Parallel per-stem renders (`build_master` Popen pool, `STEM_JOBS` override)

Same track (A), same cached stems, reduced default set (5 stems + residual = 6 render jobs in
iter 1; iters 2–4 re-render 1 changed stem each). Both runs: 4 iterations, PASS on iter 4.

| Run | STEM_JOBS | Wall time (whole run) | Verdict | Gate table |
|---|---|---|---|---|
| A serial | 1 | **309 s** | STUDIO-QUALITY PASS (iter 4) | 20/20 PASS |
| B parallel | default (pool 6 = min(6, cpu 16//2)) | **209 s** | STUDIO-QUALITY PASS (iter 4) | 20/20 PASS |

Gate tables **bit-identical** — every metric prints the same value in both runs (bass +17.1,
air −15.5, woody +10.6@951, sizzle +1.2, tp −2.7, LRA 9.4, crest 13.0, punch +3.7,
width −9.8, vocal −10.1). Iteration traces identical too (same FAIL/PASS per iter, same nudges).
Speedup 100 s (−32%); the parallelizable part is iter-1's 6 concurrent renders — later iters are
single-stem so unchanged, and fixed costs (demucs vocal-ratio, 4 grades) are common to both.

Fail-loud check (runnable, in-venv): a render forced to rc=3 raises
`RuntimeError: stem render FAILED for 'drums' (rc=3)` from `build_master` and the flags-cache
stays empty (entry only written after a successful render). Pool sizing: `STEM_JOBS=1` → 1;
unset → `min(jobs, max(2, cpu//2))`; 1 job → 1. All asserted OK.

## Task 5.2 — Genre-aware reduced default stem set

`--stats dnb_ref_stats.json` slug → reduced `[vocals, backing_vocals, drums, bass, synth]`;
explicit `--tracks` wins (both prints verified in logs). Track A, cached stems, `--no-extract`.

| Run | Stem set | Wall (master loop) | Verdict | Gate table |
|---|---|---|---|---|
| Full (explicit 12) | ALL_TRACKS — fit dropped 4 as silent (woodwinds −52.8, fx −52.3, strings −40.9, keyboard −43.5 dB), 8 kept | 242 s | STUDIO-QUALITY PASS (iter 4) | 20/20 PASS |
| Reduced (auto, dnb slug) | 5 tracks, all kept | 209 s | STUDIO-QUALITY PASS (iter 4) | 20/20 PASS |

**PASS-equivalent:** identical verdicts; metrics agree within 0.1 dB (pres −9.5 vs −9.4,
presence +0.7 vs +0.6, sizzle +1.3 vs +1.2; all others identical). Null test −141.7 vs
−142.5 dB — lossless reassembly holds for both subsets.

Extraction time, measured (per track, incl. one ~60 s model load):
- Reduced 5-stem: **~292 s ≈ 4.9 min** (track A's 5 stems in the batch: 40+41+44+49+58 = 232 s)
- Full 12-stem: **~624 s ≈ 10.4 min** (A's remaining 7: 46+49+43+47+44+44+59 = 332 s; + the 232 s + one load)
- **Saving ≈ 5.5 min/track on DnB**, with a grade-equivalent master.

## Task 5.3 — Batch extraction (one model load for N sources)

ONE call: `ace15_extract.py a/….flac b/….flac --tracks vocals backing_vocals drums bass synth`
(no `--out-dir` → per-source sibling `stems/`).

| Run | Model loads (log grep "loading XL base model") | Total wall | Notes |
|---|---|---|---|
| Batch (2 src × 5 stems) | **1** (ready in 53 s) | **554 s** | both `a/stems/` and `b/stems/` populated, 10/10 written |
| 2 single calls (same work) | 2 | ~614 s+ (554 + 1 extra load ≈ 60 s, + a second torch/process startup) | arithmetic from measured loads: 53/58/65/64 s across the session's 4 loads |

**Saving ≈ 60 s per additional source** on this hardware (plan estimated ~99 s/load; measured
loads ran 53–65 s today). Naming unchanged (`<src_stem>__<track>.flac`); single-src calls (3 run
this session for track A's remaining stems) behaved exactly as before — same default sibling
`stems/`, same logs, same outputs — backward compatible.

`stem_master --no-extract` post-batch sanity: ran clean on BOTH tracks (no "missing stems" exit):
- A: STUDIO-QUALITY PASS, 20/20 gates (runs above).
- B: STUDIO-QUALITY PASS, 20/20 gates, 216 s, 4 iters (bass +17.3, air −15.5, woody +4.3@848,
  crest 12.8, LRA 7.0, width −9.2, vocal −10.9, null test −148.3 dB).

Operational note: one mid-session single-source call (7 stems) hit a ~7 min stall between stems
(offload thrash after woodwinds; diffusion itself was progressing normally at 1.14 it/s when the
600 s timeout killed it). Re-running the remaining stems in two 3-stem calls completed normally
(205 s, 213 s). Not a code-change regression — the stall was inside ACE's offload context between
extractions; worth watching on long single-call track lists.

## Regression bar

No score lowered, no gate flipped: every run this session ended STUDIO-QUALITY PASS with 20/20
gates. Claimed time reductions shown above (5.1: −100 s/run; 5.2: −5.5 min extraction/track;
5.3: −~60 s/additional source).
