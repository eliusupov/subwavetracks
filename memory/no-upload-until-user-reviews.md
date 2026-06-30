---
name: no-upload-until-user-reviews
description: "Never upload (even private) until the user has seen the finished video and signed off; the flow stops at 'video built' for review + tuning"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: b0d3b848-297a-4815-b5e8-fc427716fce7
---

**Never run `youtube_upload` — not even `--privacy private` — until the user has seen the END PRODUCT and approved it.** The flow stops at "video built, here it is" and waits; uploading is a separate, explicitly-authorized step that comes only after the user reviews and we've tuned everything to their liking (user, 2026-06-29).

**Why:** the user wants to review and tune the whole product (cover, master, animation/idle video, metadata) before it ever reaches YouTube — a private upload still publishes to the platform and is premature while we're still iterating.

**How to apply:** in `run_full_flow.py --mode assemble` and any hand-built flow, treat upload as gated on explicit go-ahead AFTER showing the finished video. Build → master → metadata → compile video → **PRESENT for review → tune → only then upload**. Pass `--no-upload` (or just don't reach the upload step) until they say ship it. Overrides the "uploads default to private" convention's implied auto-upload. Related: [[show-prompt-before-generating]], [[youtube-upload-pipeline]].
