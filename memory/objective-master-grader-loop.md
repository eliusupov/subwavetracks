---
name: objective-master-grader-loop
description: autonomous REAL-mastering — master_grade.py scorecard (vs commercial envelope: balance/clean/dynamics/mono/perceptual + vocal-balance/punch/stereo) + auto_master_loop.py loop with per-song brightness ceiling, specialist auto-fixes (exciter/impact/low-end-focus) + RX source-cleanup; no ear-pick
metadata: 
  node_type: memory
  type: project
  originSessionId: 93c1bb35-41ac-42ce-b40a-33746b7aae99
---

2026-06-26: Built the **objective, autonomous studio-quality mastering system** so the user no longer
hand-masters (50-round by-ear sessions are dead). The missing piece was an OBJECTIVE definition of
"done" that needs no ears. Three new scripts in `Mastering/scripts/`:

- **`master_grade.py`** — the STOP CONDITION / scorecard. Grades a wav PASS/FAIL per gate + the fix
  for each fail. "Studio-quality" = *statistically within the envelope of real commercial masters*,
  NOT hand-guessed thresholds. Gates: LEVELS (−14 LUFS, TP ≤ −1), BALANCE (each region within the
  commercial corpus range), CLEAN (full-range resonance ≤ what real masters carry), DYNAMICS (LRA/
  crest), MONO (no low cancellation), PERCEPT (Audiobox PQ ≥ 7.8 / CE ≥ 7.0 + mosqito sharp ≤ 2.05,
  via `perceptual.py`). Returns structured regions/harsh/metrics so the loop reads values numerically.
  `--perceptual` self-runs the perceptual stack; `--stats <file>` picks the envelope.
- **`build_reference.py`** — LEARNS the envelope from a folder of commercial masters →
  `dnb_ref_stats.json` (+ `dnb_ref_curve.npy`). Loudness NOT learned (commercial is hot ~−6.85 LUFS;
  we deliver −14); SHAPE/dynamics/harshness ARE (loudness-independent). `--subset heavy` for the
  Pendulum-like subset.
- **`auto_master_loop.py`** — the AUTONOMOUS LOOP: start MINIMAL (limit + light shaper + loudness) →
  render (ozone_tune) → grade vs envelope → nudge ONLY the failing knob → repeat until PASS →
  confirm perceptual on the winner. No ears. **Proven: pendulum_1409339570 → studio PASS in 2 iters,
  final recipe just `--bass -1.5`.**

**KEY DATA-DRIVEN FINDINGS (envelope of 20 commercial DnB masters; the YouTube/LoRA training set):**
- **DnB bass = +14.4 dB over mid (range +11.2..+17.6).** Massive bass is CORRECT — never flatten it.
  The old liquid `ref_curve.npy` was genre-wrong (flagged DnB bass as "+15dB excess"); don't match it.
- **The woody/low-mid "stick on wood" knock up to +7.5 dB is NORMAL** (drum body) — real masters carry
  mean +4.7. Our agonized-over +2.5 knock was never a defect. Don't chase it to zero.
- bite ≤ +3.3, sizzle ≤ +4.3, LRA 4.9–18.5, crest 7.7–12.2 (at hot commercial levels; we're more
  dynamic at −14). Only a band ABOVE corpus+margin is a real defect.
- **YouTube-ref CAVEAT:** the 20-ref `dnb_ref_stats.json` is lossy → trust bass/mid balance + woody/bite
  + dynamics; AIR/top unreliable (lossy rolloff), AIR gated one-sided (not-too-dull).
- **PENDULUM LOSSLESS ENVELOPE — DONE (2026-06-26):** `dnb_ref_stats_pendulum.json` built from the real
  **In Silico (2008)** album (n=12 FLAC) — the genre-exact, trustworthy reference for
  `liquid_dnb_male_pendulum`. vs the YouTube set: bass HIGHER (+17 mean, up to **+19.8**), presence
  brighter (−8.2), **air now TRUSTWORTHY −15.1 [−17.9..−12.6]**, harsh ceilings TIGHTER (woody ≤6,
  airharsh ≤1.1 — lossless has no codec junk). `auto_master_loop.py` AUTO-PICKS it when "pendulum" is in
  the source name; agent/grader pass `--stats dnb_ref_stats_pendulum.json` for pendulum, else the general
  one. The locked pendulum_1409339570 master PASSES the real Pendulum envelope 19/19 (bass +19.6 now
  comfortably inside [12.5..21.8], no longer the tight gate it was vs the YouTube set). Insight: against
  real Pendulum our master is slightly DARK on top (air −18.2 vs mean −15.1) — a touch more air would
  match better (it still passes). Build a liquid envelope the same way from the atmospheric/liquid FLAC corpus.

**The `auto-master` agent was RETRAINED** (`.claude/agents/auto-master.md`): it now masters to an
objective grader PASS and FINALIZES itself — no human ear-pick. Primary path = run `auto_master_loop.py`
→ verify `master_grade.py --perceptual` → PASS → finalize (WAV+FLAC+MP3+notes). BEST-EFFORT only when a
generation-floor gate (PERCEPT/LRA) can't be EQ-fixed → regenerate. Demucs (`--gain -N` seat / `+N`
lift) is the escalation for a vocal the grader doesn't gate. Supersedes the old "shortlist + human
ear-pick" flow. See [[mastering-by-ear-system]] (the manual path), [[auto-master-agent]] (the old engine).
The full-range harshness scan in `master_measure.py` ([[mastering-by-ear-system]]) feeds the CLEAN gate.

**REAL-MASTERING EXTENSION (2026-06-26, same session) — the loop now masters EVERY dimension a real engineer
judges, objective + per-song + source-robust:**
- **Envelope rebuilt from the v2-LoRA's ACTUAL 20 modern training tracks** (`D:\ai-music\tuner-workspace\dataset`:
  Maduk/Hybrid Minds/Camo&Krooked/Grafix/Technimatic…) — NOT the classic "Drum & Bass Essentials" comp (wrong era,
  user caught it). General `dnb_ref_stats.json` now also carries `vocal_ratio`, `punch`, `width`, `width_hi`,
  `noise` (build_reference preserves vocal_ratio across rebuilds). **YouTube-quality is FINE**: 8–14 kHz air
  survives lossy (codec brickwall ~16–20 kHz); the lossless **Maduk "Satellites"** anchor confirmed corpus air
  −14.2 ≈ −14.4. Deep fix for the dull-top = **retrain the LoRA on lossless** (it learned dull tops from lossy data).
- **Vocal-balance gate (BALANCE/vocal):** `learn_vocal_balance.py` (demucs, .venv-demucs) learned vocal-to-backing
  ratio mean −9.8 [−17.3..−4.1]. Loop **pre-seats** a too-forward vocal (demucs rebalance — mastering can't move
  it); cross-genre fallback to general stats for pendulum. `master_grade --vocal`. All 14 Mira vocals already in range.
- **Air now lossless-anchored & MEAN-PULLED** (was one-sided not-too-dull): floor = genre air mean − `AIR_DULL_MARGIN`
  (1.5) so the loop **brightens dull AI output toward the genre**. **PER-SONG brightness ceiling:** brighten via
  `--air` (clamp 6, +2/step) → `--exciter` (clamp 6, +2/step); STOP when EITHER airharsh hits its cap (back off a
  step) OR the tools max out → accept the song's clean top as **"PASS (air at song ceiling)"**. User A/B-approved
  the brighter result (pendulum −18.2→−16.3). This is the "every song is unique / only if it fits the music" rule.
- **Specialist auto-fixes wired into the loop** (all were already flags in `ozone_tune.py`, just undriven):
  dull-top→`--exciter` (harmonic HF REBUILD, beats an EQ shelf), soft-transient→`--impact`, loose-sub→`--lowendfocus`.
  New gates **PUNCH/transient** + **STEREO/width** (corpus-learned via `dynamics_stereo()`).
- **Source-robustness:** pre-loop detector auto-engages RX `--declip` (>0.1% clipped) / `--denoise` (egregious hiss
  vs corpus) so a ROUGH source still lands clean. No-op on clean ACE output.
- **MEASURE-FIRST held:** diagnosed punch/stereo/sub vs corpus — our masters are ALREADY commercial-grade on all
  three (crest +14 is the −14 LUFS target, not soft; punch +2.7–4.7, width in range). Only the **dull-top** was a
  real gap. So those gates are robustness CHECKS that pass on good tracks (no over-processing) — same discipline that
  found hiss was a non-issue (kept info-only). Honest boundary: a broken *take* (PERCEPT/CE floor) still → regenerate.

## The "ears" stack + auto_master.py engine (absorbed from the former auto-master-agent memory, 2026-07-02)

An LLM can't hear a waveform — these proxies approximate it (agent: `.claude/agents/auto-master.md`;
engine: `Mastering/scripts/auto_master.py`, `.venv-matchering`; built 2026-06-25, retrained to the
objective-grader flow above):
- **Audiobox PQ/CE** (`.venv`, reuse `quality.score_take`) — learned MOS. BLIND SPOT: rates a
  buried-vocal mix highly (judges production, not balance).
- **mosqito sharpness acum** (`.venv`, `sharpness_din_perseg`, use `sharp_p95`) — PERCEIVED
  brightness/harshness; fixes the FFT `harsh` under-read.
- **CLAP** (`.venv-baker`, `clap_util`) — smoothness/muddy + ref-sim. Soft/coarse; its `vocal_clarity`
  is NOISY — don't trust for vocal balance.
- **demucs vocal-ratio** (`.venv-demucs`, `demucs_tool.py`) — AUTHORITATIVE buried-vocal detector AND
  the FIX (stem-rebalance: separate → boost → remix). Validated: pendulum_639610892 −13.2 dB buried →
  +8 dB → −4.8 ok. **Instrumental classification = ratio WINDOW + voiced-frac, not ratio alone:**
  liftable = ratio −7..−18 AND voiced; ratio < −18 OR non-voiced ⇒ INSTRUMENTAL (no lift; too-buried =
  regenerate territory). `--instrumental` skips detect when known.
- **spectrogram PNG** (`.venv`, `spectrogram.py`) — the agent's literal VISION (Read the PNG): harsh
  bands, boom, tail, pumping, vocal formants.
- Composite ranking blends DSP cost (`master_score.py`) + sharpness + Audiobox + CLAP; no single proxy
  decides. Default `--keep 2`: take 1 = recommendation, take 2 = no-lift A/B (or firmer/gentler alt).
- **ozone_tune.py escalation flags** (headless VST3): `--exciter` (dull), `--lowendfocus` (boom),
  `--deess-rx`, `--dereverb`, `--declip`, `--impact`. Map = `Mastering/knowledge/PLUGIN_TOOLBOX.md`.
  DROPPED: Ozone Master Rebalance (no per-stem target headless → demucs instead) + Match EQ (needs GUI
  snapshot); Unlimiter not installed.
- **Env:** `.venv-demucs` (torch cu124 + htdemucs, GPU); mosqito + matplotlib in `.venv`. Scorers run
  SEQUENTIALLY cross-venv (16 GB). House −14 LUFS / −1 dBTP.
- A subagent can't prompt the user → the MAIN thread asks startup Qs + plays candidates; the agent does
  the autonomous middle.

## 2026-07-03 UPDATE — this system got a big layer on top (see [[studio-master-shape-match-plan]])
The grader/loop/ears above still stand, but the state-of-the-art moved. Corrections + additions:
- **Shape-MATCH, not just gates:** `master_grade.py --score` = continuous **soft 0-100 objective + `worst`**;
  the `auto-master` agent now OPTIMIZES it (best version) instead of stopping at first PASS. **`master_try.py`
  (full render + real perceptual grade) is the SINGLE evaluator** — the warm-session live-tuner was built then
  REMOVED 2026-07-03 (no quality edge at full song, ctrl.json daemon hung). Tilt-match fixes the muffle (`--brilliance` bell + `--lowpass`).
- **Loudness is NO LONGER fixed −14:** release/Bandcamp = **−11**, loudness NOT hard-capped — a **crest
  guardian** finds each song's "good loud". Density toolkit now WIRED (was undriven): `--comp` (Ozone
  Dynamics multiband), `--tape` (Vintage Tape), `--clip` (soft-clip), `--widen` (Imager), **`--unlimiter`
  (NOW installed + wired — the old "not installed" note is stale)**, `--narrow-high` (width focus).
- **Techno reference = 360 Progressive Collection masters** (`techno_ref_stats.json`); air/exciter caps raised 6→10.
- Reference-curve MATCH is done via our averaged curve (the old "Match EQ dropped" is moot — we match the curve directly).
- **PQ & CE DROPPED from the master grader (2026-07-03, user call).** Both are Audiobox *generation* traits, INERT to
  mastering — PROVEN: on static PQ went 8.18→8.17 across the whole master; an iron loudness head-to-head scoring
  every recipe with vs without the PQ lane returned the **IDENTICAL winner** (PQ is ~constant across recipes → it
  can't steer; the **crest brake** does). So the master no longer GATES or SCORES PQ/CE (the historical `PERCEPT PQ≥7.8
  / CE≥7.0` gate + the `perc/pq`/`perc/ce` score lanes are GONE). They're still measured + printed as **diagnostics**.
  The lone perceptual driver at the master is **mosqito sharpness** (`perc/sharp`, the harshness lane mastering steers).
  The per-genre PQ floor stays where it belongs — the **generation** gate (`quality_gate.py`), on the RAW take. The
  master's job = "sounds like a real commercial master" (curve-match + crest + sharpness + guardrails), not PQ. Reason
  it matters: a take that BARELY cleared the gen floor (raw 7.95) reads ~0.05–0.07 lower as a loud master — re-gating the
  master at the gen floor would FALSE-REJECT it for the price of loudness. `master_grade.py`, `auto-master.md` synced.
- Full detail: `Mastering/STUDIO_MASTER_PLAN.md`; remaining work: `docs/improver/MASTERING_TODO.md`.

## 2026-07-08 UPDATE — auto-master-upgrade Phases 2-4 shipped (`docs/improver/auto-master-upgrade/`)
Closed the two TODO gaps from the 2026-07-03 update above (1c curve-aware grader, 1d baseline start)
and made loudness sweeping actually work:
- **`--sweep-lufs` is now drive-coupled (Phase 2)** — the old sweep was a NO-OP past the first rung:
  `ozone_tune.render_file`'s finalize gain clamps to `ceiling − TP`, and since the Maximizer already
  parks TP at the ceiling, raising `--lufs` alone couldn't move the render (confirmed: requesting −10
  vs −14 both measured −14.8). Now each rung bumps `--maxdrive` (≤2 corrections to land within ~0.7 dB)
  before scoring — proven on the techno bench: the sweep found a real knee at −11 (score 89.9) that the
  naive −14 floor (86.0) never reached.
- **`master_grade.py` is curve-aware (Phase 3.1, closes 1c)** — `SHAPE/tilt` hard gate + `shape_open`/
  `shape_top`/`xtop` soft-score lanes score deviation from `*_ref_curve.npy` directly (not just region
  averages), catching the muffle+fizz tilt the old averaged gates hid.
- **`auto_master_loop.py --ref`/`--no-baseline` (Phase 3.2, closes 1d)** — starts from
  `master_measure.derive_baseline()` (the measured tilt-match) instead of a flat `START` dict; techno
  reached PASS in 1 iter instead of 2 with no other change.
- **Multi-window sharpness (Phase 3.5)** — `perceptual.py` now measures sharpness on ≤3 windows
  (start/middle/end) instead of one middle 45s excerpt, `sharp_p95` = max across windows — catches
  intro/outro harshness spikes the old single-window gate was blind to (a real, previously-hidden
  behavior change, flagged not silently shipped — `SHARP_MAX` itself was NOT moved).
- **Width/mono gates wired (Phase 3.4)** — `STEREO/width`→`widen`/`narrow_high`, `MONO/bass`→
  `mono_below`, both fire/ramp/clamp in `adjust()` (previously flags existed in `ozone_tune.py` but
  nothing in the loop drove them).
- **`auto_master_loop.py --optimize` (Phase 4) is now the per-track DEFAULT** — see the `auto-master`
  agent's T5. ONE call scripts the whole ladder that used to be a hand-driven grind (density ×
  drive-coupled sweep × targeted refinement, budget + deadlock guard) — +4.5 to +8.6 score points over
  the old plain −14 loop on the two benches, structurally eliminates the documented grind/orphan agent
  failure modes. Full numbers: `docs/improver/auto-master-upgrade/BENCH_LOG.md` +
  `BENCH_LOG_phase2/3/4.md`.
- **CLEAN PASS (user decision 2026-07-08: "make the song sound the best it can, and clean, regardless
  of generation"):** `--optimize` now ends with a bounded de-harsh stage (`--clean-budget`, default 6)
  — while the winner fails `PERCEPT/sharp` or any `CLEAN/*` gate, targeted spectral nudges (new
  `PERCEPT/sharp` branch in `_nudge`: dyneq-hi → lowpass ladder floor 14500 → brilliance/air down;
  NEVER density/maxdrive) on a copy of the recipe; a CLEAN candidate outranks a higher-scoring dirty
  one (density-ladder selection keys on `(clean_ok, score)`); last resort = the winner one rung
  quieter; if nothing gets clean, the LOWEST-SHARP render ships as BEST-EFFORT with a note.
  "Regenerate" is now ADVICE attached to the verdict, never an early surrender — the agent no longer
  stops at "generation floor, don't master it". grade.json `optimize.clean_pass` = `{tried,
  achieved_clean, final_sharp}`.
