---
name: keep-all-passing-takes
description: "\"Picking a keeper\" among multiple animation takes of the SAME motion means every take that PASSES QC becomes a keeper, used together in the Short — not picking the single best-scoring pass and discarding the rest. Delete only happens on a genuine QC FAIL."
metadata:
  node_type: memory
  type: feedback
  originSessionId: f4bb8449-c0d0-403d-b487-bc4630b548db
---

When an animation motion is rendered with `--count 2` or `--count 3` (a cheap safety margin, per
`animation-validator.md`) and more than one take clears the QC gates (motion, identity, no
distortion, clean hands), **all of the passing takes are keepers** — hand every one of them forward
to compositing, use them together in the Short. Do not rank them and discard all but the top scorer;
ranking exists to decide ordering/which is primary, never to decide which passing take gets thrown
away.

**Why:** 2026-07-05 — while re-rendering Nadia Vol 1's S1/S2 Shorts heroes and video cover, I treated
"pick the keeper" as "pick the single best of 3 takes, delete the other two" for every batch (diner,
bench, cover_idle) — the same habit that's correct for STILL images (seedless, instant, cheap to
reroll, so discarding non-winners is fine) but wrong for animation clips (each take is an expensive
GPU render that cannot be reproduced — Wan I2V is seedless like the image side). Several of the
deleted takes had never actually been confirmed to FAIL QC — I discarded them purely for not being
the top-ranked one. The user caught it: "picking a keeper means picking all the animations that are
good for that short and using them!! all of them into the short... delete should only happen if it
didn't pass QC." This compounds with [[never-delete-rendered-clips]] (never delete a rendered clip)
and clarifies the exact selection semantics that make that rule actually followable: a clip is safe
from deletion unless it has a documented QC FAIL verdict, full stop — "not the best one" is not a
FAIL.

**How to apply:** in `animation-validator.md`'s per-take verdict step, every PASS take is a keeper.
`animation-fixer.md` interpolates every keeper (not just one) and never deletes a PASS take.
`video-compositor` / `compose-video` already assumed working from "all the keepers" plural — the fix
was upstream, at the point where takes get narrowed down before compositing ever sees them. Same
logic applies to whole SUPERSEDED SCENARIOS (e.g. swapping barre for diner): the old scenario's
clips didn't fail QC, they were just the wrong creative direction — they should be archived/moved
aside, not deleted, in case they're wanted later.

Related: [[never-delete-rendered-clips]] (the deletion rule this clarifies), [[animation-qc-loop]]
(the budget/QC-loop context this selection step lives inside).
