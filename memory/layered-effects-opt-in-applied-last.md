---
name: layered-effects-opt-in-applied-last
description: "layered effects (CRT/scanlines/vignette/grain/overlay) are OPT-IN per request, NOT banned and NOT a default; deliverable defaults to the clean composite; when an effect IS requested it's applied as the FINAL pass — after the 4K upscale, baked once on the upscaled loop"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: ab22e76c-d799-4e58-93b6-734542f7ca40
---

**Layered effects are opt-in, not banned.** The default deliverable is the **clean composite** (no
CRT/scanlines/vignette/grain/color overlay/text baked by default). But effects are **available on
request** — when the user asks for one, apply it; don't refuse.

**Where in the flow they apply (the part the user cares about):** a requested layered effect is the
**FINAL pass** — *after* the 4K upscale, baked **once** on the upscaled master loop, just before the
stream-loop-to-length step (so a baked grid sits correctly over the looping motion, and the source
clips animate from the **clean** still → no double-application). For the mix video that's: native loop →
QC → 60 fps → 4K upscale → **(if requested) bake the effect here** → loop to length + mux audio. CRT
scanlines are the worked example (params match the cover, e.g. `_scanlines(gap=10, alpha=69, width=2)`
on a 3840-wide canvas, overlaid once on the 4K loop).

**Why:** the girl + music are the brand, so we don't garnish by default ([[dont-cover-the-cover-girl]]
still holds — don't obscure her unprompted). But the user clarified (2026-06-29) the earlier
"no layered effects" was NOT a ban — it meant "effects only when requested, and the flow/docs must say
**at which stage** they're applied." This supersedes the short-lived absolute-ban reading.

**How to apply:** keep the flow clean by default; expose the effect step as an explicit, on-request
final overlay. Wired into `compose-video` (§A 4b/finish), the `video-compositor` agent, and CLAUDE.md.
The `cover_art.py` framed/CRT functions (`--cover-style crt`, `--style boxart|vaporwave|win98`) remain
for manual use. Mira × City Pop Vol 1 = CRT baked on request (this video only; general default stays clean).
