---
name: compose-heroes-subtle-animatable
description: "user rule: cover/Short hero scenes must be SUBTLE + uncluttered (not bombastic) — because they get Wan-animated and busy backgrounds shimmer; one focal prop + DoF + muted palette + always name clothing color. BUT subtle≠timid: the COVER hero stays CATCHY/confident (Vol-1-DnB bar: relaxed sexy lounging pose, clean low-freq bg, negative space)"
metadata:
  node_type: memory
  type: feedback
  originSessionId: b0d3b848-297a-4815-b5e8-fc427716fce7
---

**USER RULE (2026-06-28): hero scenes that get animated must be SUBTLE and UNCLUTTERED — "no
bombastic, no cluttered scenarios."** Applies to the idle cover + the Short clip stills.

**Why:** every hero gets **Wan-animated** (idle cover writing/blink; Short clips), and Wan 2.2 is
720p + subtle-motion-only — **busy, high-frequency backgrounds shimmer/warp** the moment the frame
moves (the [[i2v-animation-prompting]] anti-shimmer fight). The first Mira-vaporwave CRT-desk pool
was a wall of scanline CRTs + book stacks + cables → an animation trap. Bombastic/garish also just
isn't on-brand for a calm girl like Mira.

**How to apply (generation AND selection):**
- One focal prop, **not** a bank (single CRT, not a wall); `depth of field` + `simple background`
  (low-frequency backdrop holds still); tighter crop (`upper body`) so the subject fills the frame.
- **Muted over neon-blasting** — drop literal `vaporwave`/`neon` tags if they pull garish; CRT +
  muted pink/cyan still reads the genre. Subtle = also more Mira (soft warm light, cozy).
- Three things must stay **stable** for the idle motion: prominent face (blink), one hand+prop (the
  action), background that doesn't move.
- **Always name the clothing COLOR** — Mira's `bwtgirl` LoRA defaults to green ([[character-lora-pipeline]]).
- Docs: `docs/ENGINE_NOTES.md` → "Compose for animatability"; `cover/IMAGE_SELECTION_RUBRIC.md`
  composition axis penalizes cluttered/bombastic. Cover res 1920×1080, Shorts 1080×1920, hidiffusion
  above 720 ([[vaporwave-volume-flow-locked]]).

**SUBTLE ≠ TIMID — the cover hero must also be CATCHY (2026-06-28).** Clean/uncluttered is about the
BACKGROUND (animatability); it does NOT mean a stiff cropped bust or a half-hearted look. The user's
bar for a catchy cover = the shipped **Mira Vol 1 DnB cover** (`output/mira_vol1_dnb/cover/framed_cover.png`):
**confident relaxed full/¾-body lounging pose + inviting gaze, lean INTO sexy (Vol 1 is
cleavage-forward and ships), ONE warm prop, clean low-frequency backdrop, negative space off to one
side** for the frame's tracklist. The cover leans to her catchy/confident end; her documented dial
governs the idle/Short clips. The 2026-06-28 off-shoulder batch failed BOTH ways at once — busy/bright
bg (un-animatable) AND stiff cropped bust ("not sexy enough"). Synthesis = Vol-1 pose/sexy + dim clean
single-prop background. Detail in [[dont-cover-the-cover-girl]] + the rubric's "Catchy-cover reference".
