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

---

## Task 5.4 — stems vs optimized 2-buss (USER DECISION PENDING)

Data only — the user decides the default (auto-master.md stays opt-in stems until told otherwise).
Reuses the Phase 4 `--optimize` numbers (`BENCH_LOG_phase4.md`) for the 2-buss column; runs new for
this task: the techno stem path end-to-end (extraction + `stem_master.py`), plus a `--perceptual`
re-grade of every stem master in this doc (Task 5.1–5.3's runs graded WITHOUT `--perceptual`, so
sharpness was never checked there — see caveat (b)). GPU: daemon-only (~2.2/16.4 GB) before every
call, foreground, one job at a time.

**New artifacts:** `D:\ai-music\tmp\am_upgrade_bench\phase54\techno_stem_master.wav` (+`.grade.json`,
`techno_stem_run.log`) and cached stems at `D:\ai-music\tmp\am_upgrade_bench\phase54\techno_stems\`
(moved there from the default sibling location under the repo's `output/mastering-work/techno_21d0e3da/` —
`stem_master.py`'s stems-dir default lands next to the source, which is on C:; relocated post-hoc to
honor the D:-only rule. `output/mastering-work/techno_21d0e3da/master_search.log` is a **pre-existing,
not-mine** untracked file from a concurrent session sharing this bench source — left untouched).
DnB reuses Phase 5's existing `a_parallel.wav` (reduced-set, parallel-rendered — the track that
matches Phase 4's DnB bench file `liquid_dnb_1003445507`) under `D:\ai-music\tmp\am_upgrade_bench\phase5\`.

### Comparison table

| Track | Path | Wall time (extract / master) | Soft score | Gates | Landing LUFS |
|---|---|---|---|---|---|
| techno | 2-buss `--optimize --budget 14` | n/a / **25m55s**¹ (14 candidates; uncontaminated per-candidate ≈40s ⇒ ~9m20s solo-estimate) | **78.1** (at knee) | 19/20 PASS — BEST EFFORT → `PERCEPT/sharp` (2.257) | **−11.0** (knee) |
| techno | stems (reduced 5-stem, `--perceptual`) | **284s** (4m44s: ~71s load + 213s/5 stems) / **148s** (2m28s: 3 iters) = **432s (7m12s)** total | **72.2** | 19/20 PASS — BEST EFFORT → `PERCEPT/sharp` (2.299) | **−14.0** (floor, not swept) |
| DnB | 2-buss `--optimize --budget 14` | n/a / **16m39s** (12 candidates, clean solo run, ≈59s/render) | **81.6** (at knee) | 19/20 PASS — BEST EFFORT → `PERCEPT/sharp` (2.168) | **−9.0** (knee) |
| DnB | stems (reduced 5-stem, parallel, `--perceptual` re-grade) | **~292s** (4.9m: measured in Task 5.2's batch, ~60s load + 232s/5 stems) / **209s** (3m29s: 4 iters, `STEM_JOBS` default parallel pool) = **~501s (8m21s)** total | **73.0** | 19/20 PASS — NEEDS WORK → `PERCEPT/sharp` (2.254) | **−14.0** (floor, not swept) |

¹ Techno 2-buss `--optimize` wall-clock is the Phase-4-recorded number, contaminated by ~8 min of
concurrent overlap with another run that day (documented there, not re-run here per "reuse, don't
re-run"); the uncontaminated per-candidate rate (40s/candidate × 14) gives an apples-to-apples
solo estimate closer to the DnB row's per-render rate.

### Caveat (a) — the score gap is (almost entirely) the loudness lane

Stem masters land at the **−14 LUFS floor** (that's `stem_master.py`'s `--target-lufs` default — it
doesn't run the drive-coupled sweep); `--optimize` winners land at their **clean knee** (−11 techno /
−9 DnB), well past −14 on purpose (LOUD_AIM −6 pushes the soft score toward hot, braked only by the
crest detail-guardian). `master_grade.py --score`'s own `loss` breakdown makes the mechanism explicit:
both stem re-grades above report **`"loudness": 14.0`** as their single largest loss lane (bigger than
`perc/sharp`'s 10.0) — a flat, mechanical penalty for sitting at −14 rather than the −6 aim. Direct
confirmation: the 2-buss ladder's OWN first sweep rung (recipe unchanged, only `--lufs -14`) scored
**73.6 (techno)** / **73.0 (DnB)** in `BENCH_LOG_phase4.md`'s `optimize_search.log` — statistically
identical to the stem masters' 72.2 / 73.0 at the same −14 landing. So at matched loudness, stems and
the optimized 2-buss recipe score the same; essentially the whole 78.1−72.2=5.9 (techno) and
81.6−73.0=8.6 (DnB) point gap is the `--optimize` sweep buying extra loudness-lane score that the
stem path's fixed −14 target never reaches — not stems being tonally worse. (`stem_master.py` has no
`--sweep-lufs`; adding one is out of scope for this task.)

### Caveat (b) — sharpness: both paths fail the SAME gate, and the Phase 5 runs never checked it

**All four rows above fail `PERCEPT/sharp`** (sharp_p95 2.17–2.30 vs the ≤2.05 gate) — stems bought
NO sharpness win on either bench track. This matters because Task 5.1–5.3's own runs (`a_serial`,
`a_parallel`, `a_full`, `b_master` in the table above this section) were graded **without**
`--perceptual` — their "20/20 PASS" verdicts never measured sharpness at all (`pq`/`ce`/`sharp` are
`null` in every one of those `grade.json`s). Re-grading `a_parallel.wav` with `--perceptual` for this
task flips it to **19/20, `PERCEPT/sharp` FAIL** — the windowed-sharpness gate (Phase 3.5) genuinely
catches something the earlier Phase 5 bench never looked for. This is consistent with, not a
contradiction of, the documented auto-master rule (`.claude/agents/auto-master.md` "When the loop
returns BEST-EFFORT"): stems only fix `PERCEPT/sharp` when the harshness sits in the **vocal
sibilance band (5–9k)**, isolable on a vocal stem; both bench tracks are instrumental / the harshness
here is broadband, which the doc already calls a **generation-floor** problem stems can't reach. Real
numbers now back that documented exception instead of leaving it asserted.

### Summary (neutral — no default recommendation)

On these two (instrumental, broadband-harsh) bench tracks, the optimized 2-buss path outscores stems
by 5.9–8.6 points almost entirely because it sweeps past −14 LUFS to its clean knee — a move
`stem_master.py` doesn't currently make; at matched loudness the two paths grade the same. Neither
path clears `PERCEPT/sharp` here, so stems bought no sharpness win on this pair. Wall-clock is
comparable either way (stems ≈7–8.5 min end-to-end incl. extraction; 2-buss optimize ≈9–26 min
depending on contamination). Stems' documented strength — fixing vocal-sibilance sharpness in
isolation — is untested by this pair since both bench tracks are instrumental; that comparison is
still open.
