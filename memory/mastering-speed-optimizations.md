---
name: mastering-speed-optimizations
description: "auto-master flow speedups (2026-07-03) — warm VST cache, shared grade decode, skip demucs on instrumental, fixed loudnorm finalize; all proven zero-quality-loss"
metadata: 
  node_type: memory
  type: project
  originSessionId: e1097c75-6fab-4629-8144-2a24a6f27d28
---

2026-07-03: the auto-master loop took ~1 hr on some tracks. Scanned the whole flow and shipped four
**zero-quality-loss** speedups (each verified before landing). **Why:** per candidate it made ~10
full-track passes over the audio AND cold-loaded every Ozone/RX VST3 from disk every time.

1. **Warm VST cache (biggest).** `auto_master_loop.py` used to spawn `ozone_tune.py` as a fresh
   subprocess per candidate → all plugins reloaded from disk each iteration. Now it `import ozone_tune`
   and calls the new **`ozone_tune.render_file(p, cache)`** with a module-level persistent `_CACHE`, so
   the VSTs load ONCE and stay warm across every candidate (same infra `master_session.py` already used).
   **Proven bit-identical** (cold vs warm render of the same recipe after the cache was used by a
   different recipe = 0.0 max sample diff). `configure_chain` already resets always-on plugin enables
   each call, so warm reuse is safe — no `.reset()` needed.

2. **One shared decode in `grade()`.** `master_grade.grade()` read the file 5× (`avg_shape` + `dsp` +
   `noise_floor` + `dynamics_stereo` + ffmpeg loudnorm). The four numpy analyzers now take an optional
   pre-read `xsr=(array,sr)`; `grade()` does one `sf.read` and passes it to all four (ffmpeg loudnorm
   still separate — needs the path). Backward-compatible (path-only callers still read themselves).
   Verified all four return identical values either way.

3. **`--instrumental` skips demucs.** `auto_master_loop.py --instrumental` short-circuits the pre-loop
   `vocal_ratio()` demucs model load (mastering can't move the ratio and the vocal gate is skipped
   anyway). Documented in `auto-master.md`'s THE LOOP block — the agent passes it for techno/instrumental
   genres. Opt-in, safe default (unchanged if omitted).

4. **Fixed the `ozone_tune` loudnorm finalize (was task #25 / the confirmed overshoot bug).** The old
   finalize used `loudnorm ... TP=-1 ... linear=true` which re-lifted the Maximizer-limited peak and
   OVERSHOT the ceiling (up to +2.8 dBTP at extremes; `--ceiling` had no effect on final TP). Now it
   measures loudness+true-peak and applies a **single transparent flat gain** clamped so TP can't exceed
   `p["ceiling"]`: `gain = min(lufs - measured_I, ceil - measured_TP)`. Verified: hits −14 exactly when
   headroom allows; on a hot target it caps TP at −1.00 and lands quieter (extra loudness must come from
   `--maxdrive` pre-limiting, not from re-lifting). This removes the need for the post-hoc −0.2 dB trim
   the last batch needed.

5. **Perceptual DAEMON — one resident Audiobox for the whole batch (2026-07-03, added when parallel
   agents clogged the GPU).** The ONLY GPU use in mastering is the perceptual grade (`master_grade
   --perceptual` / `master_try` → `perceptual.py` loads Meta Audiobox). Every grading call spawned its
   OWN subprocess that reloaded the model, so N parallel auto-master agents = N model copies fighting for
   VRAM (16 agents ≈ 10.5 GB, "always waiting for GPU"). Fix: added a `--serve` mode to `perceptual.py` —
   the PARENT session runs ONE resident model (`perceptual.py --serve`, listens 127.0.0.1:8765, GPU work
   serialized behind a threading lock); the normal `--cands` path now **transparently routes to the daemon**
   (socket client) when it's up, and **falls back to a local in-process load** when it isn't. So NO caller
   changed (master_grade/master_try/auto_master_loop untouched) — they still shell `perceptual.py --cands
   … --json`. Verified: with the daemon up, GPU held ONE model (~1.8 GB) under 9 concurrent agents vs 10.5 GB
   before; a client call routed through it in ~6 s (vs ~30 s local load); 3 concurrent clients all returned
   valid scores. Start it before a batch, kill it after. **Batch cap stays 8 at once** (CPU-bound above that, and
   the daemon's single-model eval queue backs up) — the daemon just lets those 8 run WITHOUT the VRAM clog /
   repeated model loads (auto-master.md batch section documents it).

**Dropped:** `--sharp-only` (perceptual already runs once per candidate; the daemon is the better fix — it
keeps PQ/CE diagnostics AND removes the load cost) and ternary `--lufs` sweep (the gate loop uses a fixed
target; the optimize loop's sweep is agent-driven, no grid to replace).

Extends [[objective-master-grader-loop]] + [[stem-mastering-path]]. Files touched: `ozone_tune.py`
(render_file + finalize), `auto_master_loop.py` (warm cache + --instrumental), `master_grade.py`,
`master_measure.py`, `build_reference.py` (shared-decode `xsr` params), `auto-master.md` (doc).

## 2026-07-08 UPDATE — auto-master-upgrade Phases 1 & 5 (see `docs/improver/auto-master-upgrade/`)
More zero-quality-loss speed, same discipline (each proven bit-identical/score-identical before landing):
- **`master_try.py` now in-process** (Phase 1.2): imports `ozone_tune`/`master_grade` directly instead
  of shelling two subprocesses, reusing the same warm `_CACHE` as `auto_master_loop.py`. Added
  `--recipes FILE` batch mode (one process, N candidates, `{"best":…,"n":N}` summary). Proven
  bit-identical audio + identical scores old vs new. Net per-candidate win is real but small on a
  ~3.7-min track (VST-load savings are a small slice of full-file DSP+loudnorm time) — it matters most
  across a long `--target`/`--optimize` candidate search where the fixed savings accumulate.
- **`perceptual.py` lazy torch import** (Phase 1.1): moved the `music_channel.quality` import out of
  module-top into `score_one()` — a daemon-up `--cands` call no longer pays a torch import just to
  forward a path over the socket. ~2.3s faster/call measured (daemon up).
- **Stem path (Phase 5.1–5.3):** `stem_master.py`'s per-stem renders now run in a **parallel pool**
  (`STEM_JOBS` env, default `min(jobs, max(2,cpu//2))`) — ~309s→~209s on the bench pair, bit-identical
  gate tables. Default stem set is now **genre-aware REDUCED** on DnB/techno (5 stems:
  vocals/backing_vocals/drums/bass/synth vs the full 12) — ~10.4min→~4.9min extraction, PASS-equivalent
  grades. **Batch extraction:** `ace15_extract.py src1 src2 … --tracks …` in ONE call loads the model
  ONCE for N sources (~60s saved per additional source) — `stem_master.py --no-extract` then reads each
  source's own cache.
