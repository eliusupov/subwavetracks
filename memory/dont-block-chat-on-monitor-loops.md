---
name: dont-block-chat-on-monitor-loops
description: run long commands in background and keep talking; never block the chat on wait/until-loops
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 1144d78a-b15d-4b20-a00c-04b9848882a9
---

Run long-running shells (renders, downloads, installs) in the **background** and **keep the conversation interactive** — do NOT block the chat with `until …; do sleep …; done` monitor loops waiting for completion.

**Why:** the user wants to keep talking/steering while jobs run; blocking wait-loops freeze the conversation and waste turns. The harness auto-notifies when a backgrounded job finishes, so polling is unnecessary.

**How to apply:** launch with `run_in_background: true` (or `… > logfile 2>&1 &`), report what's running + ETA, then return control to the user. Check status with a single quick non-blocking read when asked or when notified — never a sleep/until loop. Relates to [[run-generation-in-session-background]] and [[feedback_monitor_updates]].
