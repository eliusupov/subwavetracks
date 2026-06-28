---
name: ask-for-clarification-on-specs
description: "user welcomes clarifying questions on ambiguous specs/tasks before executing — don't silently pick"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 351fdab8-62bb-4019-8ec6-988069c929bb
---

The user explicitly wants me to ASK for clarification on specs/tasks when something is genuinely ambiguous, rather than silently guessing an interpretation and running with it. This came up when a "sweep LoRA from 0.38 until 3 good songs" instruction was actually meant as "generate the WHOLE sweep across all LoRA configs with random seeds, THEN test/compare everything" — I stopped early at the first 3/3-good config instead. The underspecified parts (upper bound of the sweep, fixed-vs-random seeds, generate-all-then-test vs stop-at-first-good) were exactly the things worth a quick question before burning GPU.

**Why:** getting the spec right up front is cheaper than generating the wrong thing for hours; the user would rather answer a short question than discover a misread after the fact. Aligns with CLAUDE.md behavioral guideline #1 ("If something is unclear, stop. Name what's confusing. Ask.").

**How to apply:** for multi-hour / GPU-heavy / hard-to-reverse autonomous runs, surface the genuinely ambiguous spec points (ranges/bounds, stop conditions, which targets, fixed vs random) via AskUserQuestion BEFORE launching — even when the user has said "be autonomous." A pre-authorized run doesn't mean don't clarify; it means don't pester on trivia. Pair with [[show-prompt-before-generating]].
