---
name: realism-pass-on-every-animation
description: "STANDING RULE — every time you analyze an animation, apply the motion-realism touch-up, then A/B vs the original and keep whichever is more realistic (recommend the original if the edit didn't beat it)"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: ab22e76c-d799-4e58-93b6-734542f7ca40
---

Every time you look at / analyze an animation clip, you MUST think through the motion principles
([[animation-principles-reference]] → `docs/ANIMATION_PRINCIPLES.md`) and **touch it up so it looks
realistic** (no-re-render retime: ease speed, gravity the drops, bounce/settle off the environment,
kill robotic dead-freezes/twitchy holds — `compose-video` §A.1).

**Why:** raw Wan/I2V motion is uniform, weightless, and ignores the environment; the touch-up is the
channel's default polish, not an optional extra.

**How to apply:** the realism PASS is mandatory; *shipping the edit* is not. After touching up, **A/B
the edited clip against the ORIGINAL and recommend the more realistic one.** If the touch-up didn't
help or made it worse, **say so and keep the original** (tell the user / the video-compositor agent).
The gate is "more realistic wins," and the user wants the explicit call from you. Standing rule given
2026-06-29 (during the Mira foot-stretch retime). Wired into `compose-video` §A.1 + `inspect-video`.
