---
name: dont-cover-the-cover-girl
description: "Never draw text/badges/scrims/vignettes on top of the cover girl's image on any cover or thumbnail"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: f53fcfb4-db1e-46d6-a7cd-5df8db95fbe7
---

On covers and thumbnails, **never put anything on top of the girl's picture** — no title text, no VOL badge, no gradient scrim, no vignette over her art. Eye-catch comes from the surrounding chrome (glows, frame, color punch), never from covering her. (User, 2026-06-28, on the win98 cover `thumb` flair.)

**Why:** the cover girl IS the brand (see [[character-lora-pipeline]], [[channel-brand-identity]]) — obscuring her defeats the whole strategy.

**How to apply:** keep any frame glow/keyline OUTSIDE the picture box; relocate or drop big-title/badge thumbnail elements rather than overlaying her. In `cover_art.py --style win98`, the `thumb` flair is therefore color-punch-only (no overlays); `_win98_flair` draws the picture glow on an expanded box outside the art.
