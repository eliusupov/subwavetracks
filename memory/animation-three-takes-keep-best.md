---
name: animation-three-takes-keep-best
description: "Future animation runs: render 3 takes per motion, QC, keep the best; if NONE pass, keep rendering more takes until one does — never ship a single-take clip"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: b0d3b848-297a-4815-b5e8-fc427716fce7
---

**Every animation/idle clip = at least 3 takes (seedless), QC them, keep the best ONE.** If none of the 3 pass QC, **keep rendering more takes until a keeper exists** — do not settle for the least-bad of a failing batch (user, 2026-06-29). Applies to FUTURE runs (the first Mira City Pop idle run used single takes per the user's "not this run").

**Why:** Wan seeds are a lottery (same prompt + different seed → very different motion/quality), so a single take often draws a dud. Three takes gives a real pick; "keep rendering until a keeper" enforces a quality floor instead of shipping whatever rendered.

**Budget-bounded:** 3 takes is the target, but the whole idle/cover animation has a **1h wall-clock budget** (3 Shorts = 2h) — see [[render-time-budget]]. If 3 takes × the motion count won't fit, reduce motions, reduce steps/frames, or draft takes on a fast distill pass and finalize only the keeper at full steps. Never blow the budget to hit "3 takes."

**How to apply:** per motion, `animate_cover.py --count 3` (one model load, 3 seeds, no RIFE), then QC each (objective motion score + the user's playback — see [[i2v-animation-prompting]]; still-frames alone don't catch motion) and keep the best. If 0/3 pass, render another `--count 3` and repeat until one passes. Only the keeper gets interpolated/loopified and used. This is the project's QC step for clips (QC lives inside the `animate-character` skill, not a standalone skill). Related: [[cover-idle-composite]], [[show-prompt-before-generating]].
