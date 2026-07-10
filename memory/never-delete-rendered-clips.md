---
name: never-delete-rendered-clips
description: "NEVER delete a rendered .mp4 animation clip, ever — not scratch, not a losing take, not a superseded scenario's clip, not a source/RIFE'd/upscaled version. Only loose scratch frames/PNGs/logs get deleted. Confirmed violated 2026-07-05 despite already being documented."
metadata:
  node_type: memory
  type: feedback
  originSessionId: f4bb8449-c0d0-403d-b487-bc4630b548db
---

**Rule: delete scratch, NEVER a rendered .mp4 clip — no exceptions, ever.** This applies at EVERY
stage, not just post-ship compose housekeeping: picking an animation keeper among takes, swapping
out a scenario for a fresh one, any "cleanup" pass. A rendered clip (Wan I2V take, RIFE'd 60fps
version, 4K-upscaled version) is expensive (real GPU minutes) and — like image generation — Wan
I2V is **seedless**, so a deleted clip cannot be reproduced. Deleting it is not just wasteful, it's
often irreversible.

**Why this is written AGAIN:** this exact rule already existed (below, the original 2026-06
incident) and was STILL violated 2026-07-05 — losing animation takes (diner/bench/cover_idle) and
whole superseded-scenario clips (`s1_barre_*.mp4`, `s2_syrniki_*.mp4`) were deleted while "picking a
keeper," carrying over the STILL-IMAGE convention (delete every candidate except the winner, since a
still is cheap/instant/seedless to reroll) onto animations, where it's wrong — a still and a clip
have completely different regeneration costs and only the still is fine to discard. The user caught
it after the fact: "why did we delete so many animations? some of them were great!" No recovery was
possible.

**How to apply:** when an animation batch produces N takes and one is picked as the keeper, **keep
all N** — rename or symlink the keeper, don't delete the others. When a scenario gets swapped out
for a fresh one, **keep the old scenario's rendered clips too** (move them to an `archive/` or
`superseded/` subfolder if the pool needs to look clean, don't `rm` them). If disk space is a real
concern, ASK the user before deleting any clip — never default to silent deletion. Stills/PNGs stay
governed by the normal seedless-pool convention (discard losers freely); only clips get this
protection.

---

### Original incident (2026-06, compose/Short-build stage)
During a Nadia Vol.1 "studio" Short build, the compose agent upscaled 3 unique keeper clips to 4K
(RIFE 60fps + Real-ESRGAN 4K, one GPU pass each) and then, per the skill's old "delete … upscaled
temps" housekeeping line, deleted those upscaled intermediates after shipping. Two turns later the
user asked for a different composition (different schedule/pingpong treatment) using the exact same
3 source clips — requiring the RIFE + Real-ESRGAN passes to be re-run from scratch on GPU for
identical output, purely because the first pass didn't keep its own intermediates. Separately, a
real incident already existed where clips were mysteriously vanishing from
`output/<session>/shorts/anim/`, which forced keeping a second protected copy in
`D:\ai-music\tmp\studio_safe\` — the same failure mode (a "cleanup" step, automated or not, eating a
clip nobody meant to lose) from a different angle.

Related: [[clean-intermediate-cache]] (that memory is about non-clip intermediates — frames,
window-tracks, logs — this one carves out clips as the exception).
