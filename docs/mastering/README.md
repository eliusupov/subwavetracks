# Mastering

The channel's music-mastering system — knowledge, scripts, and the skill, all in one place.
Built 2026-06-25 from a full day of hands-on testing. **Workflow (current): mastering is
AUTONOMOUS and objective** — the `auto-master` agent optimizes each track against
`master_grade.py`'s commercial-master envelope (stems by default on VOCAL tracks, 2026-07-10), and
`master_tracklist.py` is the mandatory batch pre-video gate. The original manual-by-ear workflow
this file was written around is **retired**; the by-ear knowledge below is still the reference for
*why* each move exists.

## What's here
The knowledge base lives in this folder (`docs/mastering/`); the scripts it documents live in
`src/music_channel/mastering/`; per-song bench scratch goes to `output/mastering-work/` (on the D:
output junction — never commit it).
```
docs/mastering/                 (this folder — knowledge base)
  README.md              this file
  DNB_TARGETS.md         DnB loudness + tonal-balance curve + chain order + mono-low-end rule
  TUNING_PROCESS.md      the by-ear method: knob/band map, question loop, bisection, mono check
  LESSONS.md             everything we learned (why generic fails, polish-not-repair, AI vs human)
  ADVANCED_TECHNIQUES.md M/S mastering, multiband, parallel comp, stereo imaging, Ozone deep-dives
  PLUGIN_TOOLBOX.md      escalation: issue -> specialist Ozone/RX plugin (+ chain position)
  STUDIO_MASTER_PLAN.md  the 2026-07-03 studio-quality/release system on top of this playbook

src/music_channel/mastering/    (the scripts)
    master_measure.py   MEASURE a track -> auto-derive a baseline (gets ~80% there)
    ozone_tune.py       the tunable RIG: every band + punch + loudness + escalation plugins as flags
    ref_curve.npy       the DnB target curve (avg of Maduk Colours/Company + Flite Kairos)
    # --- OBJECTIVE autonomous stack: master with NO ears, NO per-track reference (2026-06-26) ---
    build_reference.py  LEARN the envelope (tonal/harsh/dynamics/noise/punch/width) from a folder of masters
    learn_vocal_balance.py  demucs the corpus -> learn the vocal-to-backing ratio -> merge into *_stats.json
    master_grade.py     the STOP CONDITION: PASS/FAIL vs the envelope (+ vocal/punch/stereo gates) + sharpness (PQ/CE = diagnostics only, NOT gated — generation traits, inert to mastering; 2026-07-03)
    auto_master_loop.py the LOOP (2-buss): minimal -> grade -> nudge the failing knob w/ the right specialist -> studio PASS
    stem_master.py      STEM path (studio; DEFAULT for vocal tracks, opt-in for instrumentals): ACE-extract every stem -> fix each in isolation -> reassemble (lossless) -> glue -> grade
    dnb_ref_stats.json          envelope from the v2-LoRA's 20 modern training tracks (+ vocal_ratio/punch/width/noise)
    dnb_ref_stats_pendulum.json envelope from the LOSSLESS Pendulum In Silico album (auto-picked for pendulum)
    # --- older auto-master engine (escalation path: demucs + specialist plugins + shortlist) ---
    auto_master.py      ENGINE: iterate -> judge (perceptual) -> escalate -> diverse shortlist + report
    master_score.py     DSP cost (harsh/crest/airdev/tonedev) for minimal-touch ranking
    perceptual.py       .venv: Audiobox PQ/CE + mosqito sharpness + librosa punch/brightness
    clap_score.py       .venv-baker: CLAP smoothness/vocal-clarity/muddy + reference similarity
    demucs_tool.py      .venv-demucs: vocal-ratio DETECTOR + stem-rebalance FIX (buried/forward vocal)
    spectrogram.py      .venv: labeled mel PNG so the agent can SEE the audio (harsh band marked)

output/mastering-work/          (bench scratch — per-song intermediates, candidates, logs; not committed)
```

## Path
- **Autonomous + OBJECTIVE (no ears, no per-track reference)** — the `auto-master` agent runs
  `auto_master_loop.py`: start minimal -> grade vs the learned envelope -> nudge the failing knob with the
  RIGHT specialist tool -> until `master_grade.py` says **STUDIO PASS**, then **finalize itself**. It masters
  EVERY dimension a real engineer judges: tonal balance, harshness, dynamics, mono, **vocal-to-backing balance**
  (demucs pre-seat), **transient punch**, **stereo width**, + **sharpness** (PQ/CE printed as diagnostics, not gated) — driving the full
  Ozone/RX rig: dull-top -> `--air` then `--exciter` (harmonic rebuild) brightening to a **per-song ceiling**,
  soft-transient -> `--impact`, loose-sub -> `--lowendfocus`, forward-vocal -> demucs, rough-source -> RX
  `--declip`/`--denoise` (auto). The envelope (`*_stats.json`, learned ONCE per genre by `build_reference.py`
  + `learn_vocal_balance.py`) IS the reference — zero input song. Escalate to `auto_master.py` only when the
  loop can't pass. Truths it encodes: DnB bass +14..+20 is CORRECT; woody 1-4k to +7.5 is NORMAL; punch/stereo/
  sub are already commercial-grade (measure-first — only the dull-top needed fixing). See `.claude/agents/auto-master.md`.
- **Autonomous + STEM (studio; DEFAULT for VOCAL tracks since 2026-07-10, opt-in for instrumentals)** — `stem_master.py` for the highest-quality master: ACE-Step's
  native `extract` splits the track into every stem, each is fixed **in isolation** (de-ess the vocal
  without dulling cymbals, mono the sub at the source, punch the drums without pumping bass, tame the
  synth sweep alone), then reassembled **losslessly** (a `residual = source − Σ stems` stem guarantees
  `Σ stems + residual ≡ source`) and glued. Same `master_grade.py` stop-condition; the loop routes each
  failing gate to the stem that OWNS its frequency. Extraction uses a genre-aware reduced stem set on
  DnB/techno (~5 min; full 12-track set on citypop/unknown, ~9 min) and is cached; per-stem renders
  run in a parallel pool. Verified 23/23 on the pendulum track (22/23 in one pass). **DEFAULT for VOCAL
  tracks (2026-07-10)** — the caller passes vocal/instr per track; INSTRUMENTAL tracks default to the
  2-buss `--optimize` loop, with stems opt-in there for "studio quality" (2026-07-08 bench: on
  instrumental broadband-harsh tracks, stems score the same as the optimized 2-buss path at matched
  loudness — see `docs/improver/auto-master-upgrade/BENCH_LOG_phase5.md`).

## 2026-07-08 upgrade (speed + quality)
`master_grade.py` is curve-aware (`SHAPE/tilt` vs the genre curve); `auto_master_loop.py --optimize`
(density x drive-coupled `--sweep-lufs` x refinement, one call, budget-capped) is the per-track
default and ends with a clean pass (cleanliness outranks score -- de-harsh the winner, ship the
cleanest reachable render); stem extraction is parallel + reduced-set + batchable across tracks,
and the stem path sweeps loudness on the final buss by default (`--no-sweep` opts out). Full record:
`docs/improver/auto-master-upgrade/` (`PLAN_OVERVIEW.md` + per-phase `BENCH_LOG*.md`).

## The flow (per song)
1. **Baseline** — `master_measure.py "track.wav" --render "track_BASELINE.wav"`
   (measures the track, prints its tonal fingerprint vs the DnB reference, renders a
   sane starting master).
2. **Tune by ear** — `ozone_tune.py` with per-band flags; one change per round, listen,
   adjust. Drive it with a few plain-language questions and infer the bands (see
   TUNING_PROCESS.md). Use bisection when a knob reverses.
3. **Lock** — save the winner as `<track>_MASTERED.wav`, record the final flags, delete
   the intermediate rounds.

## Environment
```bash
MPY=D:/ai-music/.venv-matchering/Scripts/python.exe   # has pedalboard + matchering + soundfile + numpy
```
Ozone Advanced 12 VST3s live at `C:/Program Files/Common Files/VST3/iZotope/` and are hosted
**headless** via `pedalboard` (no DAW/standalone needed).

## How this relates to the rest of the pipeline
- This is the **hands-on, per-song** mastering for tracks chosen for a mix.
- The older `src/music_channel/master_tracklist.py` (multiband dynamic de-resonance, −12
  LUFS, automatic) is the **batch pre-video gate**. This system supersedes it for
  pick-and-master volumes, but the de-resonance tool remains the best *automatic* option.
- A take that won't tune well is a **generation** problem — fix the profile prompt
  (`craft-music-prompt`) or regenerate; mastering can't repair it.
