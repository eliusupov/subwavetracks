# Auto-Master Upgrade Plan — Overview (2026-07-08)

Goal: push the `auto-master` agent + its script stack closer to **true studio quality per song**
while making each track **materially faster** to master. Executed phase-by-phase by a lower model
(Sonnet); every task has exact file anchors, steps, and a VERIFY line. Phases are independently
shippable, in order.

## Current state (verified 2026-07-08 by reading every script — do NOT re-derive)

- `auto_master_loop.py` — 2-buss gate loop: start minimal → grade → nudge failing knob → PASS.
  Warm in-process VST cache (`_CACHE`). Starts from a FLAT `START` dict; the measured tilt
  baseline (`master_measure.py --ref`) is NOT wired in (STUDIO_MASTER_PLAN item **1d, still TODO**).
- `master_grade.py` — envelope gates + `--score` soft score (guardrails-not-targets; loudness
  aimed HOT at `LOUD_AIM −6`, braked by the crest guardian). It is **shape-blind** — gates on
  region averages; the curve-aware grader (STUDIO_MASTER_PLAN item **1c**) is still TODO. PQ/CE
  are diagnostics only (locked decision, do not re-gate).
- `master_try.py` — the single evaluator. Spawns `ozone_tune.py` as a subprocess (cold VST load
  EVERY candidate) + `master_grade.py` as a second subprocess. No batch mode.
- `perceptual.py` — Audiobox+mosqito+librosa; daemon mode exists. **BUG-shaped cost:** the module
  imports `music_channel.quality` (→ torch, ~10–30 s) at the TOP, before the client even checks
  whether the daemon is up — so every `--cands` call pays a torch import just to forward a path
  over a socket.
- `ozone_tune.py` — the rig. `render_file` finalize = flat gain **clamped to `ceiling − tp`**;
  post-Maximizer TP ≈ ceiling, so raising `--lufs` alone CANNOT make the render louder — the
  documented "sweep --lufs" only works when density/drive also rises. This is why sweeps stall.
- `adjust()` in `auto_master_loop.py` — still fixes a dull top with the blunt `--air` shelf +
  `--exciter`; the proven tilt knobs (`--brilliance`, `--lowpass`, `--toproll`) are only used by
  `master_measure.py` baselines and `stem_master.py`. STEREO/width and MONO/bass gates have **no
  wired fix** in the 2-buss loop (flags exist in ozone_tune: `--widen`, `--narrow-high`,
  `--mono-below`).
- `stem_master.py` — the proven quality winner (openness/23-23 verdict) but slow: full 12-stem
  ACE extraction (~99 s model load + ~38 s/stem ≈ 9 min), and `build_master` renders changed
  stems SERIALLY via subprocess.
- `ace15_extract.py` — one `src` positional per invocation → a batch of N tracks pays N model loads.
- `perceptual.py` sharpness is measured on ONE middle 45 s excerpt — harshness in intros/outros
  is invisible to the gate.
- Agent-level failure modes on record (auto-master.md SOFT GUARDRAILS): background-orphaned
  loops, 28-try air↔sharp oscillation grinds. These are preventable by scripting the ladder.

## The phases

| Phase | File | What | Wins |
|---|---|---|---|
| 1 | `PHASE_1_evaluator_speed.md` | Lazy torch import; in-process + batch `master_try` | Speed (~30–60 s/candidate), zero behavior change |
| 2 | `PHASE_2_loudness_sweep.md` | Correct, first-class `--sweep-lufs` (drive-coupled) | Correctness + speed of the default sweep |
| 3 | `PHASE_3_quality_gaps.md` | 1c curve-aware grader; 1d baseline start; tilt vocabulary + unwired gates in `adjust()`; multi-window sharpness | Quality |
| 4 | `PHASE_4_scripted_optimizer.md` | `auto_master_loop.py --optimize`: scripted ladder (density × sweep × targeted refinement, budget + deadlock rule) | Speed, reliability, cheap Sonnet agents |
| 5 | `PHASE_5_stems.md` | Parallel stem renders; reduced genre-aware stem set; batch extraction; stems-default decision (USER gate) | Quality path made fast |
| 6 | `PHASE_6_docs_cleanup.md` | Retire superseded scripts; sync every doc/skill/memory; final bench report | Hygiene |

Run order: 1 → 2 → 3 → 4 → 5 → 6. Phase 4 depends on 1–3. Phase 5 is independent of 2–4
(needs only Phase 1). Phase 6 is last.

## Hard rules for the executor (violating any of these = stop and ask)

1. **Never resurrect B1 / `dynamics_expand`** or any post-hoc LRA envelope ride. LRA is
   arrangement + not-over-limiting. (memory: mastering-b1-removed)
2. **PQ/CE stay diagnostics** — never gate or score them in the master. (proven inert 2026-07-03)
3. **No slice/excerpt-based evaluator as the DECIDER** — `master_try` full render + real
   perceptual grade is the single evaluator (the warm-session tuner was removed for this reason).
   Excerpting is allowed only where it already exists (sharpness windows, Phase 3.5 widens it).
4. **Guardrails, not targets** — new score lanes must cost ~nothing inside the commercial range;
   do not homogenize toward means. Do not change `SHARP_MAX`, PQ floors, or crest weights
   without the user.
5. **All intermediates on D:** (`D:\ai-music\tmp\...` or a `_work` dir next to the deliverable
   under `output/`); NEVER `C:\...\AppData` or the task scratchpad. Clean intermediates on finish.
6. **Foreground loops** — never detach a master loop and wait on a monitor.
7. **Extend existing scripts with flags — never create a parallel script** (the standing rule, now in
   `CLAUDE.md` § Hard rules). The one new file allowed in this plan is a test/bench helper.
8. **Venvs:** `MPY=D:/ai-music/.venv-matchering/Scripts/python.exe` runs everything under
   `src/music_channel/mastering/`; `.venv` = perceptual/Audiobox; `.venv-demucs` = demucs; `.venv-ace15`
   = extraction. Never cross-install.
9. Preserve output-format contracts: `master_try` JSON keys (`score, worst, pass, recipe, out`),
   `*.grade.json` shape, the `*** STUDIO-QUALITY PASS ***` verdict strings — the agent doc and
   orchestrator parse them.
10. After each phase: run that phase's VERIFY, then update the checkbox in this plan dir. Do not
    start the next phase on a failed VERIFY.

## Bench protocol (used by every phase's VERIFY)

- **Bench tracks:** techno → `output/mastering-work/techno_21d0e3da/src.wav` (exists, has a graded
  reference master next to it). DnB → pick ONE raw take FLAC from
  `output/*/candidates/ace15/liquid_dnb_*.flac` (glob; pick the first that exists and note which
  in the phase VERIFY file). If none exists, ask the user for a raw DnB take.
- **Bench dir:** `D:\ai-music\tmp\am_upgrade_bench\phase<N>\` for ALL renders/logs.
- **Record per run:** wall-clock (PowerShell `Measure-Command` or `time` in bash), final
  `--score`, gate PASS/FAIL list. Append to `docs/improver/auto-master-upgrade/BENCH_LOG.md`
  (create on first use; one table per phase, before/after rows).
- **Regression bar:** a phase may not lower the bench tracks' final score or flip a PASS gate to
  FAIL. Speed phases (1, 2, 4, 5) must show the claimed time reduction on at least one bench run.
- The perceptual daemon may be up or down during benches — record which, and compare
  like-with-like.

## Expected impact (order-of-magnitude, honest)

- Phase 1: each scored candidate drops from ~1.5–3 min to well under 1 min (no cold VST load,
  no torch import, no double subprocess); a 10-candidate optimize run saves ~10–20 min/track.
- Phase 2: the sweep stops silently rendering identical files; the knee is actually found.
- Phase 3: masters match the commercial CURVE (the muffle/tilt fix finally reaches the default
  2-buss path); harshness gate catches intro/outro spikes; width/mono gates become fixable.
- Phase 4: per-track agent time collapses to ~1 script call + a read; the grind/orphan failure
  modes become impossible in the default path.
- Phase 5: stem path from ~9 min extract + serial renders to ~4–5 min extract + parallel
  renders; batch of 8 saves ~13 min of repeated model loads. Enables the stems-by-default
  question to be answered with real numbers (user decides).
