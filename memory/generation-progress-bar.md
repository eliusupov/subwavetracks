---
name: generation-progress-bar
description: Render an ASCII progress bar in chat for generation status updates
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 0c0624c1-a328-4774-8e7b-3612943ac2d3
---

When reporting status of a long generation (animate_cover.py, art, music, etc.), render an
**ASCII progress bar in chat** — not just a percent in prose (user, 2026-06-20: "I want a
progress bar here for generations").

**Why:** the user wants an at-a-glance visual of how far along a run is, refreshed on each
status check.

**How to apply:** compute percent from the denoise step count (e.g. for a chained run, total
steps = steps × chain; current = completed segments × steps + current step). Render a filled
bar like `[████████░░░░░░░░] 53%` plus the numeric detail (seg N/M, step k/steps) and an ETA.
Distinguish the denoise phase from the trailing VAE-decode/stitch tail (mp4 isn't written until
after decode) — show the bar at 100% denoise + a "decode tail" note rather than implying it's done.
Builds on [[feedback-monitor-updates]] (report % + time, relay milestones live).
