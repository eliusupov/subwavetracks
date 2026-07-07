---
name: video-static-only
description: "Full mix videos must always be static — no zoom, no EQ, no effects; those are Shorts-only"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 9b3a78e2-1096-4c6b-b92e-400418bcee67
---

Full mix videos compiled with `video.py` must be **completely static** — no zoom, no EQ overlay, no animated effects.

**Why:** Effects (zoom, EQ strip, animations) are for Shorts only. A mix video is a listening experience; adding motion/overlays was wrong.

**How to apply:** Never pass `--zoom` or any effect flags to `video.py` for a full mix video. The correct command is just `video.py --image cover.png --out video.mp4 tracks...` with no extra flags. EQ overlay has been removed from the code entirely; zoom is `--zoom` opt-in only (default OFF).

**ONE documented exception (2026-07-07): the brand intro overlay** — a semi-transparent beat-synced
`SUB WAVE TRACKS` sting over the first ~12 s, standard on every MIX video, applied LAST after 4K. That
is the only allowed overlay; everything else here still holds. See [[brand-intro-overlay]].
