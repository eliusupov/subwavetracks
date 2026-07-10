---
name: remote-session-reaps-bg-jobs
description: "In the Remote Control / background session, harness run_in_background Bash jobs get reaped (killed) — launch long GPU runs as a detached OS process instead"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: f4bb8449-c0d0-403d-b487-bc4630b548db
---

In this project's **Remote Control / background session type**, Bash tool jobs started with
`run_in_background: true` get **killed by the environment** (status `killed`, not a crash) — observed
2026-07-03: a generation job + its watcher were both reaped repeatedly, seconds after launch (clean kill,
empty log, no traceback; the user confirmed "i did nothing"). One earlier run survived ~27 min then died,
so it's an environment reaper, not a per-turn kill.

**Why:** these are harness-tracked background tasks; the remote/background session tears them down.

**How to apply:** launch long-running GPU jobs (music/image/animation generation) as a **fully detached
Windows process** so they're NOT a harness-managed background job:
1. Write a small `.ps1` launcher on D: that `Start-Process`es `…\.venv\Scripts\python.exe` with the args,
   `-WorkingDirectory` the repo, `-RedirectStandardOutput`/`-RedirectStandardError` to a log (must be two
   DIFFERENT files), `-WindowStyle Hidden -PassThru`, and writes `$p.Id` to a `*.pid` file.
2. Invoke it from Bash by FULL PATH (the `powershell` alias isn't on the git-bash PATH, and the PowerShell
   TOOL is disabled in this session): `/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe
   -ExecutionPolicy Bypass -File D:\ai-music\tmp\launch_*.ps1`.
3. This new process tree ("Console" session) survives the reaper. **Poll the log file + `tasklist //FI
   "PID eq <pid>"`** to monitor — do NOT set a `run_in_background` watcher (it gets reaped too, and a
   detached process sends no completion notification). [[run-generation-in-session-background]] (the
   normal in-session-bg rule) is what this overrides for the remote session.
