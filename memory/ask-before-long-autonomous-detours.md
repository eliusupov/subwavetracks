---
name: ask-before-long-autonomous-detours
description: "Check in with the user before big pivots, rebuilds, or long GPU runs — don't rabbit-hole autonomously"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 8c1496e5-acb2-4916-8e4b-7ef7717d4ac5
---

Before committing to a consequential decision, a dataset/pipeline REBUILD, or a long (~1hr+) GPU
run, PAUSE and ask the user — don't autonomously chain hours of work + retries.

**Why:** During the liquid_dnb_v3 dataset build the user said "next time ask me" (2026-07-04)
after I unilaterally: switched annotate to vad_filter (wrong — killed vocal detection), tore down
and rebuilt the whole vocal pass, re-subsampled, and burned a long stretch fighting launch
infra. Each was defensible alone, but stacking them without checking in wasted time and money.

**How to apply:** Surface the decision + tradeoff + recommendation, then let the user choose (an
[[ask-for-clarification-on-specs]]-style checkpoint). Fine to proceed WITHOUT asking on the
already-agreed task and reversible steps; ASK on: reversing a prior decision, throwing away
completed work to redo it, or kicking off a multi-hour run. Report a surprising finding (e.g.
"vad drops melodic vocals") and get direction rather than acting on it solo.
