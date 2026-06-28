---
name: auto-master-agent
description: "autonomous per-song mastering — the auto-master Claude Code agent + auto_master.py engine; iterate→judge(perceptual)→escalate→shortlist→human ear-pick; the \"ears\" stack that lets an LLM approximate hearing"
metadata: 
  node_type: memory
  type: project
  originSessionId: 2d15db0e-0a80-4453-8b86-f1fbee0f8e2d
---

2026-06-25: Built the **autonomous mastering path** alongside the by-ear one ([[mastering-by-ear-system]]). Hands-off: iterate candidates → JUDGE perceptually → self-escalate into specialist plugins → emit a **diverse shortlist + recommendation**; a HUMAN makes the final ear-pick (hybrid, minimal-touch). Built because hand-mastering took ~30 rounds and FFT metrics couldn't judge what ears judged.

- **Agent:** `.claude/agents/auto-master.md` (Claude Code subagent). **Engine:** `Mastering/scripts/auto_master.py` (`.venv-matchering`): tail-trim → demucs detect/fix → greedy minimal-touch base-knob search (shaper/dyneq/transient) → plugin escalation per residual issue → score all → diverse shortlist (light/med/firm + composite-best) → spectrogram PNGs + `auto_report.md`.

- **The "ears" stack (an LLM can't hear a waveform — these approximate it; human still picks):**
  - **Audiobox PQ/CE** (`.venv`, reuse `quality.score_take`) — learned MOS quality. BLIND SPOT: rates a buried-vocal mix highly (judges production, not balance).
  - **mosqito sharpness acum** (`.venv`, `sharpness_din_perseg`) — PERCEIVED brightness/harshness; fixes the FFT `harsh` UNDER-READ. use `sharp_p95`.
  - **CLAP** (`.venv-baker`, reuse `clap_util`) — smoothness/muddy + ref-sim. SOFT/coarse; its `vocal_clarity` is NOISY → don't trust for vocal balance.
  - **demucs vocal-ratio** (`.venv-demucs`, `demucs_tool.py`) — AUTHORITATIVE buried-vocal detector AND the FIX (stem-rebalance: separate vocal, boost, remix → new source). The one tool that beats "EQ can't lift a buried vocal." **Validated: pendulum_639610892 ratio −13.2 dB BURIED → rebalance +8 dB → −4.8 dB ok** (the defect 30 rounds of EQ couldn't fix).
  - **INSTRUMENTALS handled** (don't false-lift a nonexistent vocal): classify by a RATIO WINDOW + voiced-frac, NOT ratio<−8 alone. Liftable buried vocal = ratio −7..−18 AND voiced; ratio < −18 OR non-voiced ⇒ INSTRUMENTAL (no lift; too-buried = regenerate territory). `voiced_frac` = FFT-autocorr pitched-frame fraction of the vocal stem (normalized stem inflates faint bleed, so ratio is the primary gate, voiced the secondary). Explicit `--instrumental` flag skips vocal detect/lift when known (profile instrumental/kind=instr). For instrumentals, take 2 = a firmer/gentler alternative (no nolift A/B). Validated: real vocal −13/voiced0.90→BURIED; vocal-removed −28.6→INSTRUMENTAL.
  - **spectrogram PNG** (`.venv`, `spectrogram.py`) — the agent's literal VISION (Read the PNG): harsh 2–12k bands, boom, the tail, pumping, vocal formants. Best no-ears workaround.
  - Composite ranking blends DSP cost (`master_score.py`) + sharpness + Audiobox + CLAP. No single proxy decides.
  - **Default = 2 takes** (`--keep 2`, user pref): take 1 = the RECOMMENDATION (best composite, = hand r30 for pendulum); take 2 = the **NO-LIFT A/B** (hear the demucs vocal-lift's effect directly). If the track wasn't buried, take 2 = a firmer/gentler alternative instead. Escalation specialists compete on merit / available on request, not padded in.

- **ozone_tune.py escalation flags (Part B, headless VST3):** `--exciter` (dull), `--lowendfocus` (boom), `--deess-rx` (sibilance), `--dereverb`, `--declip`, `--impact` (punch). Map = `Mastering/knowledge/PLUGIN_TOOLBOX.md`. **DROPPED: Ozone Master Rebalance** (only `mrebal_gain` headless, no Vocals/Bass/Drums target → use demucs instead) + **Match EQ** (needs a GUI snapshot). **Unlimiter** not installed.

- **Env:** new **`.venv-demucs`** (torch cu124 + demucs htdemucs, GPU). Added **mosqito + matplotlib** to `.venv`. Scorers run SEQUENTIALLY cross-venv (GPU under 16 GB). House −14 LUFS / −1 dBTP.

- **Constraint workaround:** a subagent can't prompt the user → the MAIN thread asks startup Qs + does the final ear-pick + plays candidates; the agent does the autonomous middle and returns shortlist + recommended pick + honest flags (e.g. "vocal lifted +8 dB", "harsh floor → regenerate").
