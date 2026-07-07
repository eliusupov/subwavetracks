---
name: show-prompt-before-generating
description: Always show the user the full prompt and get go-ahead BEFORE launching any generation (music/image/animation)
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 0c0624c1-a328-4774-8e7b-3612943ac2d3
---

**Scope: HAND-DRIVEN one-off gens only.** Before starting a hand-driven generation run
(animate_cover.py, art.py/gen_image.py, music, remix, etc.), **show the user the full, exact prompt
that will be used and let them confirm/redirect before launching** (user, 2026-06-20: "from now on
before we start i want to see the prompt").

> **EXCEPTION — the autonomous FULL_PROCESS flow SUPERSEDES this (user 2026-07-03: "its an autonomous
> flow… i am not supposed to talk here").** Inside `docs/FULL_PROCESS.md` the two human gates (track
> pick, final review) are the ONLY stops — stopping to ask "shall I launch?" violates that contract. The
> audit intent (see every run's command+flags) is met there **without a stop** by a `PreToolUse(Bash)`
> hook (`.claude/hooks/log-launch.ps1`) that auto-records every gen/render launch to
> `output/LAUNCH_LOG.md` on every launch. In that flow: just launch (GPU-check first), relay progress,
> stop only at the gates. See [[never-use-c-drive-nvme-only]]'s sibling doc-rules in FULL_PROCESS.

**Why:** generation costs minutes per run; the user wants to catch/redirect a wrong or weak prompt
before paying the render time, not after seeing the result.

**How to apply:** Quote the complete prompt string (and any non-default flags — frames/steps/quant/
loop/chain) in chat, then wait for a go-ahead rather than firing immediately. The
[[craft-motion-prompt]] skill already says to show the crafted prompt; this makes it a hard rule for
every engine. Relatedly the user wants live % + ETA while a run is going — see
[[feedback-monitor-updates]].
