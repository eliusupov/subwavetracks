---
name: youtube-title-description-guidelines
description: "YouTube TITLE format + DESCRIPTION voice guidelines — title = girl's-mix branding; description must follow the tight _blurb_system rules; check before writing or shipping any video's metadata"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: b0d3b848-297a-4815-b5e8-fc427716fce7
---

**Recurring mistake to actively guard against:** the mix DESCRIPTION has been written in third-person
branding copy (about her) more than once despite this rule being documented since 2026-06-22 — most
recently on Nadia Vol 1 (2026-07-02), caught only because the user flagged it before upload. **Before
finalizing ANY new volume's description, explicitly re-check this file (or the `youtube-metadata`
skill) and confirm the opening line is first-person, in HER voice** — don't default to describing
her/the mix from outside. The TITLE stays third-person branding (that part is correct and
unrelated) — it's specifically the description body that must switch to her voice.

**Second correction, same day (2026-07-02): the opener must NOT be a fixed "It's <Girl>." template
every time** — the user called this cringy once it's the same line on every volume. The self-intro
is now just ONE option among several, character-specific and varied per mix: a flat self-naming
sometimes, other times she skips her name and launches straight into the thought or the reason
she's sharing this mix, or opens with a small in-character aside. Judge it fresh each volume against
*this girl's* actual voice — don't reach for the "It's <Name>" crutch by default. Both
`lyrics_llm._blurb_system` (the LLM path) and this memory/the `youtube-metadata` skill were updated
2026-07-02 to say this explicitly.

**Third correction, same day (2026-07-02): "varied" opener still must make LITERAL, PLAIN sense.**
Nadia Vol 1's first redo shipped `"Took me long enough to actually finish a room the way I hear it
in my head"` — moody-sounding but not concretely meaningful (what room? finish how?). A varied
opener is still a real person saying a real, ordinary thing (the mix, finishing it, posting it, how
long it took) — not an abstraction standing in for those. Fixed to `"Vol 1's out, finally — took
longer than I meant it to."` Don't let "avoid the fixed template" turn into "reach for a vague
metaphor" — that's the opposite failure mode, equally bad.

**Title format = KEYWORD-FIRST (user, 2026-07-08 — supersedes the 2026-06-29 brand-first format
below): `<Genre> Mix — <use-case phrase> | <Girl>'s Mix Vol <N>`.** Search intent/use-case now
LEADS, girl brand kept after (small channels are found via Search + Suggested, driven by use-case
keywords — study/night drive/work — not brand terms). Example: `Liquid Drum & Bass Mix — late night
focus | Mira's Mix Vol 5`. Implementation: `render_title` (`src/music_channel/metadata.py`) samples
one `usecase_pool` entry per profile (`config/genres/*.yaml`, e.g. liquid_dnb = `late night focus`,
`study & deep work`, `night drive`, `running energy`, `rainy night chill`); apply the **seasonal
rule** — prefer/adapt the pool entry matching the real-world season/time-of-day (mirrors
[[seasonal-alignment]] for covers) rather than a pure random pick. A profile with no `usecase_pool`
falls back to the OLD girl-fronted format (`<Girl>'s Mix | <Genre(s)> | Vol <N>`, e.g. `Mira's Mix |
City Pop/Mall Soft | Vol 1`, genres joined with `/`) — this is now only the fallback for an
un-migrated genre, not the default. Keep the rendered title ≤~70 chars where possible (search-result
truncation) — prefer short use-case phrases over long ones.

**Description must follow `_blurb_system` (src/music_channel/lyrics_llm.py) — keep it TIGHT** (user
flagged an over-long, over-poetic blurb 2026-06-29). The rules, verbatim from the system prompt:
- **Two or three SHORT sentences**, lean shorter, no filler.
- Opens the way *this specific girl* would actually talk — varied per mix, NOT a fixed "It's <Girl>."
  template every time (see the two corrections above). Must read as plain, literal sense, not a vague
  mood-metaphor. She shows up calmly either way, no "Hey!"/exclamation/enthusiasm.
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
