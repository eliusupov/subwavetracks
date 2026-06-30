---
name: youtube-title-description-guidelines
description: "YouTube TITLE format + DESCRIPTION voice guidelines — title = girl's-mix branding; description must follow the tight _blurb_system rules; check before writing or shipping any video's metadata"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: b0d3b848-297a-4815-b5e8-fc427716fce7
---

**Title format = girl-fronted branding: `<Girl>'s Mix | <Genre(s)> | Vol <N>`** (user, 2026-06-29).
The girl's name leads (she is the brand), then the genre(s), then the volume. Example for Mira's City
Pop + Mallsoft Vol 1: **`Mira's Mix | City Pop/Mall Soft | Vol 1`** (genres joined with `/`). NOT the
old `{{theme}} | City Pop Mix | Vol {{volume}}` theme-led template.

**Description must follow `_blurb_system` (src/music_channel/lyrics_llm.py) — keep it TIGHT** (user
flagged an over-long, over-poetic blurb 2026-06-29). The rules, verbatim from the system prompt:
- **Two or three SHORT sentences**, lean shorter, no filler.
- Opens with a **quiet self-introduction** — "It's Mira." / "It's Mira — Vol 1 is finally out." — NOT
  a sign-off; she shows up calmly, no "Hey!"/exclamation/enthusiasm.
- One short **why-she-shared-THIS-mix** clause, personal + in-character (not generic "I made this for
  you"), with **exactly one emoji** (fits her per [[character-lora-pipeline]] emoji rules) at the END
  of that middle beat — never at the very end.
- A plain closing line, honest/simple, **NOT poetic — no metaphors** (no "neon smeared on wet glass",
  no feelings-settling/space-between-notes lyricism — that style is explicitly banned).
- No title/tracklist/hashtags/markdown in the blurb (metadata.py appends those).

**How to apply:** when the AGENT writes metadata in-session ([[agent-does-text-when-driving]]), write
the blurb to these rules directly — don't free-write a mood paragraph. A Mira example that passes:
*"It's Mira. I saved this one for the quiet evenings in — city pop to read to, or to just let the night
drift by 🌙 Stay as long as you like."*

**SHORTS are different — first-person INVITE, NOT the mix's third-person branding** (user, 2026-06-30;
don't freelance these — `metadata.py` is mix-only, so the agent hand-writes the Short `.youtube.md`;
full detail in the **`youtube-metadata`** skill's Shorts section). The Short is *her* talking to the
viewer ("come with me"), not a branded card:
- **Title:** FIRST-PERSON *feeling*/invite, **NO girl-name**, no `Vol N`, ≤1 emoji, must **fit HER
  personality** (not an activity description). **FRESH + UNIQUE every Short — never reuse a prior
  volume's or another Short's line** (`wish you were here 😊` / `come stay in with me 🌸` were Mira's
  *DnB Vol 1* lines, illustrative only). NOT `Mira — … #Shorts`.
- **Description = 4 blocks:** (1) a **scene from the clip** in her voice, ending by turning the camera to
  you; (2) the **invite** to the mix (in-character motive, no purple prose); (3) the **mix-link line**
  `▶ <Girl>'s Mix · <Genre(s)> · Vol N: <url>` (this line alone uses the mix's branded title); (4) the
  **hashtag line** (`#mira #mirasmix #<genre> … #shorts`). One emoji, hers. **No** `It's Mira.` intro /
  subscribe / support / tracklist (those are mix-only). Locked example:
  *"Found a quiet patch of beach all to myself today — figured I'd point the camera your way for a
  second. / Put my mix on and come sit with me; it's the one I made for afternoons that don't rush. /
  ▶ Mira's Mix · Liquid DnB · Vol 1: https://youtu.be/owMfgd3y3y0 / #mira #mirasmix #liquiddnb #dnb #shorts"*
- The Short's music is picked by [[pick-short-music]] (match the title/emoji to the segment's vibe);
  after upload, link Short → mix via Studio "Related video" ([[shorts-related-video-link]]).
