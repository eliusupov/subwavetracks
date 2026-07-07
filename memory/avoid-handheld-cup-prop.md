---
name: avoid-handheld-cup-prop
description: Never make a held cup/mug/glass the focal prop in a character render — hands mangle around it
metadata: 
  node_type: memory
  type: feedback
  originSessionId: f4bb8449-c0d0-403d-b487-bc4630b548db
---

Don't prompt a character render (still or animated) around a **held** cup/mug/glass as the focal
prop or focal motion. Confirmed 2026-07-05 on Nadia's video cover (`cover_v2_1.png`, "Black Coffee
at the Window"): one hand disappeared/blended into the sweater cuff around the mug, reading as a
mangled stump — a WAI/Wan hand-anatomy failure mode specific to fine two-hand grip around a small
handled object.

**Why:** hands are already the model's weakest anatomy; asking it to also resolve a second hand
gripping a small prop (mug handle, glass stem) compounds the failure. Steam-rising-from-a-drink was
previously listed as a *good* animatable carrier ([[i2v-animation-prompting]] / scenario-scout) —
it isn't, because the failure shows up in the base still before animation even starts.

**How to apply:** when a scene wants a drink/cozy prop, keep it resting on a table/sill/lap (not
gripped), or swap the focal motion entirely — hair/fabric/curtain drift in a breeze, rain sliding
down a window, a page turning, a railing under a resting forearm, a phone held loosely flat. Applies
to `scenario-scout` briefs, `craft-image-prompt`/`character-scenarios` prompts, and
`make-cover-for-distribution`. Negate `cup, mug, glass, holding a drink` in the `--negative` when a
prior render drifted onto one.
