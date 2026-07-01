---
name: music-quality-gate
description: "AI music \"off\" is a generation problem; QC gate (Audiobox) + regenerate-until-pass, not mastering"
metadata: 
  node_type: memory
  type: project
  originSessionId: afa0e1a4-7247-4d4c-8db0-6492d9f16692
---

The user's complaint that AI music "sounds off" is a **generation-stage** problem
(artifacts, incoherent structure, unstable vocals) — **mastering cannot fix it**. The
chosen fix (2026-06-17): generate many → score → keep best / regenerate failures.

- `src/music_channel/quality.py` (runs in `.venv`) = the automated "listen and score" gate:
  **Meta Audiobox Aesthetics** (`pip install audiobox_aesthetics`, no-reference, MOS-correlated)
  PQ (production quality) + CE (enjoyment), plus waveform sanity. Gate `PQ_MIN=6.5`, `CE_MIN=5.0`.
- Calibration (VALIDATED with real takes): pro DnB **PQ 7.0–7.9 / CE 6.7–7.4**; SA3 instrumental
  **7.88/6.88 → PASS**; ACE-turbo vocal **8.13/7.47 → PASS**; ACE v1 stem **7.12/6.43 → PASS**;
  the BROKEN ACE-SFT render **~6.0/~3.7 → FAIL**; noise 4.76/2.06. So PQ6.5/CE5.0 cleanly separates
  good takes from broken ones — validated. (See [[ace-sft-vocal-settings]]: ACE must stay on turbo.)
- `run_full_generation.py` does generate→master→score→regenerate (`--max-attempts`, default 3),
  keeping the best take; finite budget so a never-passing profile still ships its best.
- This is reference-free. (A richer CLAP + reference-battery scorer lived in the deleted
  `profile_baker/score.py`; removed 2026-06-26 with the rest of the baker.)

**Scoring is SKIPPED in the pick-yourself flow (`--no-score`, user 2026-06-20).** The gate only
earns its compute in best-of-N (`--max-attempts`), where the scores DECIDE which take to keep. In
`--takes` keep-all mode the human picks the tracklist by ear, so the Audiobox pass gated nothing and
was wasted compute → `run_full_generation.py --no-score` skips it (no model load, no scores), and the
prepare flow (`run_full_flow.py --mode prepare`) now always passes it. `qc_report.md` still lists
every candidate tagged `kind` (instr/vocal), just without PQ/CE. Drop `--no-score` to bring scores
back. See [[full-flow-orchestrator]].

**Two PQ gates now (don't conflate them):** THIS one (`quality.py`, `PQ≥6.5/CE≥5.0`) is the *"not
broken"* floor used by the `--max-attempts` best-of-N. The newer **taste floor + autonomous good/bad
loop** is [[autonomous-quality-gate]] (`quality_gate.py`, per-genre `pq_floor` ~7.85, `run_full_generation
--target`): PQ is the ONLY metric that matched the user's ear (PMI/CE/CLAP/PAM/FAD all failed; **PMI is
dead as a gate — it inverted on the user's ear**). Use `--target` for the autonomous "keep only the good
ones" loop; the old `--max-attempts` + 6.5/5.0 stays the broken-take floor.

Mastering was only *enhanced* as polish (`master.py` PRE_CHAIN: gentle EQ + glue comp). The user
explicitly chose enhanced FFmpeg over Matchering.

**Step count is NOT a quality lever (measured 2026-06-17, both engines are distilled):** SA3
"medium" is BEST at 8 steps (PQ 7.88/CE 6.88) and DEGRADES with more (CE→6.50 at 40); ACE turbo
is flat (~8.1/7.3 across 8–50, noise). Don't raise steps for "quality" — it doesn't help and can
hurt. The genuine quality lever is **best-of-N** (more `--max-attempts`), which the orchestrator
already does. Related: [[ace-sft-vocal-settings]], [[two-engine-music-pipeline]].
