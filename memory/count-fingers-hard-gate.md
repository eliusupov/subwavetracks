---
name: count-fingers-hard-gate
description: "Every visible hand in a character render must be zoom-cropped and finger-counted before it's approved — a hard QC gate, not a glance"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: f4bb8449-c0d0-403d-b487-bc4630b548db
---

When judging any rendered character image (cover, Short hero, distribution cover, or an animated
clip's frames), **zoom-crop every visible hand and count fingers explicitly** — 5 per hand, no
fusion, no missing, no extra. This is a hard technical gate, not a pass-at-a-glance check.

**Why:** confirmed 2026-07-05 — a record-shop Short hero (`s2_recordshop_v4_1.png`) read as clean
at normal viewing/thumbnail scale (identity correct, pose correct, prop correct) but the hand
gripping the vinyl record had fused/extra fingers on zoom crop. The defect was invisible until
cropped in tight. A full-image read is not enough whenever a hand is doing anything more than
hanging loose at the model's side — holding/gripping/touching an object, resting on a surface,
or interacting with hair/fabric.

**How to apply:** before locking any candidate with an active hand, crop just that hand region and
inspect it at zoom (e.g. a quick PIL crop-and-resize) — don't rely on the full-frame read. Applies
everywhere images get judged: `image-validator`, `animation-validator`, `cover/IMAGE_SELECTION_RUBRIC.md`'s
technical gate, and any inline judging done directly in a session. See also
[[avoid-handheld-cup-prop]] for the specific case of hands gripping small props, which this gate
generalizes.
