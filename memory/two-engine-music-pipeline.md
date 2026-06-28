---
name: two-engine-music-pipeline
description: The pipeline runs two generation engines (SA3 instrumental + ACE-Step 1.5 vocals) behind one orchestrator
metadata: 
  node_type: memory
  type: project
  originSessionId: 87ac274e-b112-4aaa-9582-9db73af1b7e5
---

The pipeline runs TWO music engines behind one orchestrator, driven by the same
`config/genres/*.yaml` profiles, with naming always run (mastering was removed). Engines
live in separate venvs (conflicting deps → orchestrator shells out per engine):
- **SA3** `.venv` — instrumental (`music.py`).
- **ACE-Step 1.5** `.venv-ace15` — sung vocals (`ace15.py`, `pt` backend). See [[ace15-pt-backend-unparks-vocals]].

Shared `profiles.py` holds the dependency-light prompt logic so it imports under both
venvs. `run_full_generation.py --engine sa3,ace15|all --profile X`. Output split per
engine: `output/<ts>/<engine>/`. Lyrics for the vocal engine come from `lyrics_llm`
(Gemma/LM Studio); profiles can override with a fixed `vocal.lyrics`.

**YuE and ACE-Step v1 were REMOVED 2026-06-20** in a disk cleanup (the user keeps only
the engines actually in use). Deleted: the `.venv-yue` / `.venv-ace` venvs; the YuE models
(`yue-models`, `YuE-exllamav2`) and ACE-v1 checkpoints; the scripts `yue.py`, `vocals.py`,
`stems.py`, `align.py`, `mix.py`, `select_vocal.py`; and `lyrics_llm.generate_song_lyrics`
(the dense-lyrics helper only YuE used). The abandoned DiffRhythm2 experiment was deleted
too. ACE-Step 1.5 is the only vocal engine now.
