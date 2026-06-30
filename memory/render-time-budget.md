---
name: render-time-budget
description: "Wall-clock render budgets for autonomous runs: the idle/cover video = 1h TOTAL across all Wan renders (incl. QC fails/re-rolls); 3 Shorts = 2h TOTAL. Factor this into motion count, takes, steps/frames."
metadata: 
  node_type: memory
  type: feedback
  originSessionId: b0d3b848-297a-4815-b5e8-fc427716fce7
---

**Hard wall-clock budgets for future (overnight/autonomous) animation runs (user, 2026-06-29):**
- **Idle / cover video animation = 1 hour TOTAL** — counting *every* Wan render, including takes that fail QC and re-rolls.
- **3 Shorts = 2 hours TOTAL** (~40 min/Short).

**Why:** the pipeline runs unattended overnight; "keep rendering until a keeper" ([[autonomous-rerender-on-qc-fail]]) must be capped by wall-clock, not by an unbounded take count, or one stubborn motion eats the whole night.

**The math to factor (≈ per-clip cost at the current recipe):** a 720p / 81-frame / 50-step 5B clip ≈ **~9–10 min** (load + denoise + decode; `--count` amortizes the load to ~8.5 min/take within a batch). So:
- **1h idle ⇒ ~6 Wan renders total** (across all motions × takes × retries). 4 idle beats × 3 takes = 12 ≈ 2h → **OVER**. Fit it: **fewer motions** (e.g. 2 motions × 3 takes = 6), or **cheaper clips**.
- **2h / 3 Shorts ⇒ ~12 renders, ~4 per Short.**

**Levers to fit the budget (factor these when planning, don't just cut quality):**
- **Fewer steps / frames** — step time dominates; 30–40 steps or fewer frames renders faster (more takes fit). Quant (nf4/int8/Q8) does NOT change speed at 720p, only VRAM — so quant is not a budget lever ([[i2v-animation-prompting]]).
- **Draft cheap → finalize the keeper expensive:** sweep takes with a fast/distill pass (FastWan 4–6 steps ≈ ~1 min/clip) for QC, then re-render only the chosen keeper at full steps. Best way to honor the 3-takes rule ([[animation-three-takes-keep-best]]) inside 1h.
- **Prioritize motions** that read at the shot scale (skip doomed beats per [[autonomous-rerender-on-qc-fail]]).

**Apply everywhere:** when designing an animation set or an autonomous driver, compute `budget ÷ per-clip-time = max renders` FIRST, then choose motion count + takes + steps to fit. A future autonomous loop enforces it with a wall-clock guard (stop + return best-effort at the cap). [[cover-idle-composite]] [[show-prompt-before-generating]]
