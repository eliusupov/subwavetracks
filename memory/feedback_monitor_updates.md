---
name: feedback-monitor-updates
description: User wants constant milestone updates from the Monitor during long-running pipeline tasks
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 463ba874-d245-47a9-8a5f-78d79c9d7977
---

Always start a persistent Monitor after launching any long-running pipeline task (full-flow, remix, cover gen, image gen) and relay milestone updates to the user in chat as they arrive — don't just say "I'll notify you when it's done."

**Why:** User explicitly asked for constant updates and to see where they're at during multi-stage runs.

**How to apply:** After starting a background task, immediately arm a Monitor filtering for stage markers, errors, and completion lines. As notifications arrive, post a short human-readable summary to chat (e.g. "Stage 3 done — SDXL rendered 5 candidates, vision QC running now"). Don't batch silently — each milestone gets its own update.

**Report % AND time, not just "running" (user, 2026-06-20).** For diffusion/generation runs, parse the progress (e.g. the `N/50` denoise step from the tqdm line) and give the **percent complete + elapsed + ETA** (e.g. "62% — step 31/50, ~5.8 s/it, ~2 min left"). When asked for status, always include the numeric % and a time estimate; distinguish denoise-done vs the trailing VAE-decode/encode tail (mp4 not written until after decode). Keep monitoring actively rather than waiting blind for the completion notification.
