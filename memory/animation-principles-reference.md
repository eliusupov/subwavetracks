---
name: animation-principles-reference
description: "docs/ANIMATION_PRINCIPLES.md = the motion-craft reference (easing, weight, moving holds, gravity) + the retime/timewarp method to humanize an I2V clip without re-rendering"
metadata: 
  node_type: memory
  type: reference
  originSessionId: ab22e76c-d799-4e58-93b6-734542f7ca40
---

**`docs/ANIMATION_PRINCIPLES.md`** is the channel's motion-realism reference (researched 2026-06-29
after the Mira foot-stretch retime). Read it before humanizing any rendered clip or writing a motion
prompt. Core: real motion is **never constant speed** — it accelerates/decelerates (easing), arcs,
follows through, and **never fully freezes**.

Key load-bearing bits for our work:
- **Moving holds** — never hold a dead/frozen frame: it reads lifeless AND makes frame-interpolation
  invent ghost wobble between identical frames. Drift through 2–3 real frames at the pose instead.
- **Gravity ≠ ease-both** — a dropping limb *accelerates* (ease-in on RAW frames) then *cushions* on
  landing; do NOT arc-length-flatten a gravity phase (that's what made our drop look constant-speed).
- **The retime method** (no re-render): measure region motion → phase it by physical cause → one
  continuous source-time schedule → arc-length the controlled phases, raw the gravity ones →
  synthesize by blending bracketing source frames → loop rest-to-rest via pingpong symmetry → 60fps
  H.265. Lives in the `compose-video` §A.1 humanization pass.

Referenced from CLAUDE.md, the `animate-character` skill, and `compose-video` §A.1. Relates to
[[i2v-animation-prompting]], [[cover-idle-composite]], [[clip-to-short-dance-pipeline]].
