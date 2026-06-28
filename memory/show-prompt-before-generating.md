---
name: show-prompt-before-generating
description: Always show the user the full prompt and get go-ahead BEFORE launching any generation (music/image/animation)
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 0c0624c1-a328-4774-8e7b-3612943ac2d3
---

Before starting ANY generation run (animate_cover.py, art.py/gen_image.py, music, remix, etc.),
**show the user the full, exact prompt that will be used and let them confirm/redirect before
launching** (user, 2026-06-20: "from now on before we start i want to see the prompt").

**Why:** generation costs minutes per run; the user wants to catch/redirect a wrong or weak prompt
before paying the render time, not after seeing the result.

**How to apply:** Quote the complete prompt string (and any non-default flags — frames/steps/quant/
loop/chain) in chat, then wait for a go-ahead rather than firing immediately. The
[[craft-motion-prompt]] skill already says to show the crafted prompt; this makes it a hard rule for
every engine. Relatedly the user wants live % + ETA while a run is going — see
[[feedback-monitor-updates]].
