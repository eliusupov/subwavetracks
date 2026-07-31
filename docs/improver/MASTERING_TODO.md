# Mastering — What's Left To Do (session 2026-07-03)

Quick reference for picking this back up. The **full build log + design detail** lives in
`docs/mastering/STUDIO_MASTER_PLAN.md`. This file is
just the **remaining work**, ranked by value. **2026-07-08: 1c/1d (below) + evaluator speed +
`--optimize` + stem speedups all shipped — see `docs/improver/auto-master-upgrade/` (PLAN_OVERVIEW.md
+ per-phase BENCH_LOG*.md) for the full record.

## What already got built this session (context, done)
- **Shape-match mastering** — masters now match the tonal SHAPE of real commercial masters (360-track
  techno reference), not just band averages. Fixed the muffle (openness bell + steep low-pass tilt).
- **Full density toolkit** wired into `ozone_tune.py` (opt-in): `--comp` (multiband glue), `--tape`
  (saturation), `--clip` (soft-clip), `--widen` (Imager), `--unlimiter`, `--narrow-high`.
- **Studio loudness** — clean −11 with the density chain (crest ~11, punchy, not crushed).
- **Smart optimizer** — `master_grade.py --score` (0-100 + `worst`) + **`master_try.py` (full render + real
  perceptual grade) = the single evaluator** (warm-session live-tuner removed 2026-07-03). `auto-master.md` OPTIMIZE LOOP is the DEFAULT path.
- **GUARDRAILS not targets** — tone/width/punch cost NOTHING inside the real-master range (each song stays
  unique), penalized only OUTSIDE it. **Loudness** aimed HOT (LOUD_AIM −6, no genre cap) → as loud as detail
  allows; braked by the **CREST detail-guardian** (crest vs the genre's COMMERCIAL mean, convex). Lands at the
  loud-vs-detail KNEE (static → −10). **Density** (comp/tape/clip) is the incentivized loud path (verified vs brute limit).
  (The multi-metric-vs-own-source guardian + `DETAIL_LOSS_MAX` were TESTED then REMOVED 2026-07-03 — over-braked → too quiet.)
- **PQ & CE removed from the master grader (2026-07-03)** — generation traits, inert to mastering (proven: static
  PQ 8.18→8.17; iron head-to-head with/without the PQ lane = identical winner). Diagnostics only; sole perceptual
  lane = **sharpness**. Per-genre PQ floor stays at the GENERATION gate (`quality_gate.py`), not the master.
- All 4 genres on real references; per-stem tilt in `stem_master.py`.

---

## LEFT TO DO — ranked by value

### 1. USE the system — IN PROGRESS (2026-07-03: mastering the nadia_vol1_techno album, 16 tracks)
- [x] Ran the OPTIMIZE LOOP end-to-end per track via the `auto-master` agent (**NO B1** — removed 2026-07-03;
      master_try optimize + loudness sweep → finalize). **Album re-mastered no-B1 at each song's own knee**
      (−14 is the FLOOR not a cap; knees landed −10.0…−14.3), verified no-pump, swapped into `tracklist/`
      (pumped versions backed up to `tracklist_b1pumped/`).
- [ ] **Decide the `03 static` deliverable**: promote a chosen master (RELEASE −11 stem-tone is the
      current best, `output/nadia_vol1_techno/master/compare/03_static_RELEASE.wav`) into the tracklist,
      or re-run the optimize loop on it first. Deliver **lossless FLAC/WAV 24-bit** for Bandcamp.
- [x] **Per-genre references — DONE (2026-07-03):** all 4 genres now on real commercial tracks — techno
      n=360, DnB n=199 (Liquicity), city pop n=43 (remaster-only), pendulum n=12. `build_reference.py` now
      takes MULTIPLE folders, a `--filter` (path substring, e.g. remaster), errors cleanly on 0 files, and
      is HANG-PROOF (ffmpeg `-nostdin`+timeout + a poll-watchdog collector that abandons a corrupt file
      after a 90s stall). ⚠️ Liquicity/city-pop FLACs are messy (embedded art, some corrupt) — the PC-safe
      recipe is: **sequential ffmpeg pre-strip (re-encode, drops art + skips corrupt) → build with --jobs 4**,
      NOT `build_reference` straight on the raw folder (that swarmed 16 workers + hung the PC). Script lived at
      `scratchpad/dnb_safe_build.sh` — re-create if needed for another messy folder.
- [ ] **Roll the optimize loop out per genre** (references now exist): run it on a real track of each and confirm.

### 2. Generation dynamics — ⛔ REVERSED 2026-07-03 (B1 REMOVED, it pumped the batch)
> **This whole section is superseded.** B1 (`dynamics_expand`) was wired default, then found to PUMP the
> level: keyed on the energy percentile it can't tell a musical BUILD from a low section, so it flattened
> builds → broke **9 of 16** techno masters (the "LRA 2.7 → 4.9" it reported was hit by carving holes). It
> was **removed from both master paths**; `dynamics_expand.py` itself was deleted 2026-07-31 (in git history). LRA is NOT
> fixable in post — get it from the ARRANGEMENT (dynamic takes / the `structure:` arc) + not over-limiting
> (master −14, not a −11 loud-war). A flat take = regenerate. See `docs/MASTERING_PLAYBOOK.md`. The
> prototyping notes below are kept only as the record of what was tried.

AI tracks are dynamically FLAT (LRA ~2.7 vs commercial ~5.6). Correction to earlier note: **AUTOMATION can
add macro-dynamics** (compression can't, but riding levels per section can). Two approaches prototyped on
`03 static`:
- **B1 = macro VOLUME automation** (detect energy envelope → downward-expand the quiet sections). **WORKS,
  all genres, CPU-only: LRA 2.7 → 4.9.** ✅ THE fix. `scratchpad/dynamics_proto.py`.
- **B2 = stem re-arrangement** (duck drums/perc in breakdowns → sparse). Reconstruction is lossless via
  `stem_master.fit_stems` (null −144 dB), BUT **adds nothing on ELECTRONIC** — ACE stem separation fails on
  synth/techno (the beat lives in the residual, not the named stems). B2 only helps VOCAL/ACOUSTIC (city pop).
- [x] ~~**B1 built + wired DEFAULT (2026-07-03)**~~ — **REMOVED the same day (2026-07-03), later
      call:** the envelope-percentile downward expansion can't tell a musical BUILD from a low
      section, so it flattened builds and pumped the level (broke 9/16 techno masters). The
      `--dynamics-stats` flag no longer exists (`master_tracklist.py` records the removal;
      `docs/MASTERING_PLAYBOOK.md` § macro-dynamics). Macro-dynamics come from the arrangement + not
      over-limiting. Kept below as the audit trail of what was tried: `dynamics_expand.py` — adaptive (expands toward the genre
      `lra` stat, no-op if already dynamic, bidirectional tune so it lands ON target, gentle max-ratio 0.8,
      length-preserving). Wired into `master_tracklist.py` (`--dynamics-stats`) and `run_full_flow --mode
      assemble` (resolves genre → passes it AUTOMATICALLY = default-on). Proven on the techno album: 6/16
      already-dynamic → passthrough, 9 lifted to ~5.6, iron (LRA 1.0) = generation floor. Works all genres, vocal or instr.
- **[x] LOUDNESS-PUSH BUG FIXED (2026-07-03):** `master_grade.py --score` was scoring loudness against the
      RENDER target (via `--target-lufs`) → satisfied at −11 → the optimizer never pushed. Now a separate
      `--score-lufs` (default `LOUD_AIM −6`) is the soft aim, decoupled from the render level → the score
      rewards louder until the detail guardian brakes. The agent must SWEEP the render `--lufs` and keep the
      top score (−11 is a FLOOR, not a target). Verified: static's score peaks at −10, not −11.

### 3. Vocal reference (mostly handled now)
- **City pop** reference is inherently **vocal** (city pop is a vocal genre) — so it already IS the vocal
  target. Just generate city pop as vocal to match.
- **DnB (Liquicity)** is a **blend** of vocal + instrumental — we run it as ONE reference on purpose (the
  vocal *balance* is handled separately by the demucs `vocal_ratio` gate; the tonal midrange diff is modest;
  our volumes are ~half-and-half so the blend matches the volume average).
- [ ] ONLY IF masters come out mid-off: split a genre into `<genre>_vocal_ref` / `<genre>_instr_ref` by
      demucs-classifying the reference tracks; the master already detects per-track vocal-ness to pick. Not needed yet.

### 4. Section-aware / time-windowed processing
- Correction to earlier framing: section-aware **TONE** = low value (sections tonally similar). Section-aware
  **DYNAMICS** = HIGH value and IS #2's B1 (the volume automation). So #2 covers the useful half of this.
- Section-aware TONE (different EQ per section) remains deferred — the adaptive plugins (Dynamic EQ,
  multiband comp, Stabilizer) already do most of it seam-free.

### 5. Nice-to-haves
- [x] Warm session speed — DONE (auto-master-upgrade Phase 1): in-process `master_try` (warm VST
      `_CACHE`, no cold plugin reload) + lazy `perceptual.py` torch import. Detail →
      `docs/improver/auto-master-upgrade/BENCH_LOG.md`.
- [ ] A "Mixea-style" preset (hyped: bright hot top + presence + dense + loud) as an OPT-IN alt to the
      accurate/pro default — user chose pro, but keep the recipe available (`03_static_MIXEAMATCH.wav` proved it).
- [ ] Retire/merge the old `master_score.py` — checked 2026-07-08 (Phase 6): `auto_master.py` still
      imports it directly (`from master_score import score as dsp_score`, the heavy-escalation path) —
      NOT orphaned, left in place.

### Also done 2026-07-08 (auto-master-upgrade, not tracked above)
- [x] **1c** — curve-aware `SHAPE/tilt` grader lane (Phase 3.1).
- [x] **1d** — `auto_master_loop.py` baseline start from the measured tilt-match (Phase 3.2).
- [x] `--sweep-lufs` made drive-coupled — the old sweep silently no-op'd (Phase 2).
- [x] `auto_master_loop.py --optimize` — scripted density × sweep × refinement ladder, budget +
      deadlock guard, now the per-track default (Phase 4).
- [x] Stem path: parallel per-stem renders, genre-aware reduced stem set, batch extraction
      (Phase 5.1–5.3).
- [x] **5.4 DECIDED 2026-07-10 (supersedes the "user pending" note this line used to carry): stems
      are the DEFAULT for VOCAL tracks**, opt-in for instrumentals (matched-loudness bench showed no
      gain on instrumental broadband-harsh tracks). Live in `.claude/agents/auto-master.md` +
      `docs/mastering/README.md`.
