---
name: pick-short-music
description: "A Short's music is PICKED (not random) before compositing — pick-short-music skill analyzes the mix's mastered tracklist for the ad-worthy track + catchiest beat-aligned hook; music drives the Short's length/loop-seam/vibe. Recall when building/finishing any Short."
metadata: 
  node_type: memory
  type: project
  originSessionId: b0d3b848-297a-4815-b5e8-fc427716fce7
---

**A YouTube Short is an AD/teaser for the mix, so its music is picked by analysis, never random**
(user, 2026-06-30). Skill **`pick-short-music`**: analyze the mix's **mastered tracklist** →
choose the most ad-worthy *track* (`analyze_tracklist.py`: catchy/representative/energetic, lead
genre — citypop hooks a scroller, mallsoft drones don't) + the catchiest *segment*
(`clip_to_short.best_section()` energy+onset, snapped to a downbeat). Reuses both existing tools —
no new script.

**Why:** music affects the composition — the Short's **length = the segment**, its **loop seam sits
on a downbeat**, and a calm clip wants a calmer segment. A **silent Short is NOT final**.

**How to apply:** run `pick-short-music` BEFORE [[compose-heroes-subtle-animatable]]/compose; hand its
`MUSIC_PICK.md` spec to the **video-compositor**, which composes the Short TO it then muxes — and only
**then** 4K-upscales the finished, music-locked Short ([[layered-effects-opt-in-applied-last]] /
"4K is the LAST step, on the finished deliverable only", user 2026-06-30). Metadata = the teaser
shape in [[youtube-title-description-guidelines]]. Vol 1 picks: vinyl←`04 glass escalator`,
back2←`25 cassette summer`.
