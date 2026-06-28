---
name: always-seedless-generation
description: ALWAYS generate seedless / fully random — never pin --seed on any music/image/animation run
metadata: 
  node_type: memory
  type: feedback
  originSessionId: b0d3b848-297a-4815-b5e8-fc427716fce7
---

**Every generation run is seedless — never pass `--seed`** (user, 2026-06-28, standing rule for
*anything*: music, image, animation). The scripts already default to random when `--seed` is omitted
(`ace15.py`: `seed = random.randint(0, 2**31-1)` when None; same pattern in art/animate). So the rule
is simply: leave `--seed` off.

**Why:** the user wants the natural variation of fresh random seeds every take — pinning a seed
collapses that and is the opposite of what they want (this came up while chasing the "music sounds
same" problem). They value real spread over a controlled-experiment seed match.

**How to apply:** omit `--seed` on `ace15.py` / `music.py` / `art.py` / `animate_cover.py` / any
generator and in every loop. For A/B comparisons (e.g. LoRA-scale tests), hold the *other* variables
constant and let the seed stay random — do NOT reintroduce a fixed seed to control the test. Related:
[[show-prompt-before-generating]], [[run-generation-in-session-background]].
