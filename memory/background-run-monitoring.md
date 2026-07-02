---
name: background-run-monitoring
description: "Run long jobs in background and keep chatting; relay milestone updates live with an ASCII progress bar + % + ETA; never block the chat on a sleep/until wait-loop"
metadata:
  type: feedback
---

(Consolidates the former `dont-block-chat-on-monitor-loops`, `feedback_monitor_updates`, and
`generation-progress-bar` memories, 2026-07-02.)

**Never block the chat on a wait-loop.** Launch long-running shells (renders, downloads, installs)
with `run_in_background: true` (or `… > log 2>&1 &`), report what's running + ETA, and return control
to the user. The harness auto-notifies on completion — no `until …; do sleep …; done` polling.

**Relay milestone updates live** (user wants constant progress during multi-stage pipelines): after
starting a background task, watch for stage markers/errors/completion and post a short human-readable
summary per milestone ("Stage 3 done — SDXL rendered 5 candidates, vision QC running now"). Don't
batch silently.

**Report % AND time, not just "running" (user, 2026-06-20):** parse progress (e.g. the `N/50` tqdm
denoise step) and give percent + elapsed + ETA. **Render an ASCII progress bar in chat** on each
status check — `[████████░░░░░░░░] 53%` plus numeric detail (seg N/M, step k/steps) and ETA. For a
chained run, total steps = steps × chain. Distinguish denoise-done from the trailing VAE-decode/stitch
tail (the mp4 isn't written until after decode) — show 100% denoise + a "decode tail" note rather than
implying done.

Related: [[run-generation-in-session-background]], [[gpu-job-serialization]], [[show-prompt-before-generating]].
