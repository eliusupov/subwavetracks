---
name: video-always-h265
description: "Standing rule — EVERY video deliverable (mix video, Shorts) is encoded H.265/HEVC, never H.264; check the encoder before shipping any video"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: b0d3b848-297a-4815-b5e8-fc427716fce7
---

**All shipped video must be encoded H.265 (HEVC), always — never H.264 for a deliverable** (user, 2026-06-29).

**Why:** YouTube tiers audio/quality by codec+resolution and H.265 is the project standard for the 4K masters; a stray libx264 final would ship below spec.

**How to apply:**
- Mix video: `libx265 -tag:v hvc1 -pix_fmt yuv420p10le` (compose-video / [[cover-idle-composite]]).
- Shorts 4K finish: `hevc_nvenc` (`shorts/upscale_4k.py` — already HEVC).
- `libx264` is fine ONLY for throwaway native intermediates (the loop QC pass, clip_to_short edit steps) that are re-encoded to HEVC before delivery — never for the file that ships.
- Before presenting/uploading any video, `ffprobe` it: `codec_name` must be `hevc`.
