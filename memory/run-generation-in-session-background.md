---
name: run-generation-in-session-background
description: Default = run generation here as an in-session background command (not the detached Task Scheduler path); clear the GPU if a run hangs
metadata: 
  node_type: memory
  type: feedback
  originSessionId: d1295840-f05e-4ba9-9446-c439705a7383
---

**Run generation HERE as an in-session background command by DEFAULT, not via the detached
Task Scheduler dispatch (user, 2026-06-20: "we can run in the background here, not in the
agent… running here should be the default").** When LM Studio has no model resident (`lms ps`
→ "No models are currently loaded", confirmed via `C:\Users\elius\.lmstudio\bin\lms.exe ps`),
the GPU is free, so a background `Bash`/tool command running `run_full_generation.py` does NOT
freeze and does NOT need the detach-to-survive-model-eviction dance. So for a prepare-style
candidate run, prefer:
`PYTHONUTF8=1 D:\ai-music\.venv\Scripts\python.exe src/music_channel/run_full_generation.py
--engine ace15 --takes 3 --no-score --out-dir output/<ts>/candidates` with `run_in_background:
true`, and monitor the `candidates/ace15/*.wav` count.

**Why this came up:** `run_full_flow.py --mode prepare`'s detached dispatch is BROKEN for this
repo's long path — `schtasks /tr` truncates at ~261 chars, so the `--params-file ...json`
argument lost its tail (`.jso`), python got a bad path and exited 1 with no log/output. The
in-session background run sidesteps schtasks entirely. (If a true detached run is ever needed,
fix the 261-char limit first — e.g. a short `.bat` wrapper or `schtasks /xml`.)

**How to apply:**
- Default to in-session `run_in_background: true` for generation; only reach for the detached
  Task Scheduler path when this session's own LM model IS resident and would be evicted.
- **Clear the GPU if a run hangs (user, 2026-06-20: "remember to clear the gpu if hung").**
  Distinguish a real hang from healthy work by GPU util, NOT file-count alone: healthy
  generation sits at ~80-100% `nvidia-smi` util; the VRAM-spill freeze shows ~0% util with VRAM
  pinned high and no progress. A stall WITH GPU busy is usually just a model reload or the vocal
  take's lyric-writing phase (LLM busy, no wavs yet) — NOT a hang. Only when util is ~0 AND no
  new file for many minutes: kill the stuck engine python PID (the multi-GB-working-set
  `.venv-ace15` process) to free VRAM, then re-run the take.

Related: [[lmstudio-gpu-management]], [[full-flow-orchestrator]], [[never-use-c-drive-nvme-only]].
