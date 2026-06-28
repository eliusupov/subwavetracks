---
name: shorts-related-video-link
description: "How to put a TAPPABLE on-player link on a YouTube Short pointing to the full mix — the \"Related video\" setting, which is Studio-only (the Data API can't set it); end screens/cards don't work on Shorts"
metadata: 
  node_type: memory
  type: reference
  originSessionId: 5e2971b0-fd08-4143-a3c6-64ebda68cd82
---

To give a Short a clickable link to the full mix **on the player itself** (so viewers don't have to
read the description — Shorts barely show descriptions), use YouTube's **"Related video"** setting.
It renders a tappable link/banner on the Short that jumps to the chosen video.

**It is Studio-only — the Data API v3 cannot set it** (no parameter exists; our `youtube_upload.py`
`youtube.upload` scope can't touch it). So this is a manual once-per-Short step the user does:

- **Desktop:** YouTube Studio → Content → Shorts tab → click the Short → Details → **"Related
  video"** section → pick the full mix video → Save.
- **Phone (YT Studio app):** open the Short → Edit (pencil) → **Related video** → select the mix → Save.

Notes:
- **End screens and cards do NOT work on Shorts** — "Related video" is the *only* on-player link
  YouTube gives a Short. (For longer/full videos, end screens/cards are the equivalent.)
- A **pinned comment** with the link is a clickable backup, but it's a comment, not a banner.
- Keep the description link too (harmless desktop fallback), but it's not visible in the Shorts player.
- First applied to Mira's beach Short (`G_vKHFE2ZGc`) → link it to Vol 1 (`owMfgd3y3y0`). See
  [[youtube-upload-pipeline]] for live ids; the captioning workflow is the `caption-character-short` skill.
