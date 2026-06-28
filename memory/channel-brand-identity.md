---
name: channel-brand-identity
description: "Finalized YouTube channel brand — name \"SUB WAVE TRACKS\", handle @subwavetracks, avatar/banner via branding.py, channel description text"
metadata: 
  node_type: memory
  type: project
  originSessionId: afa0e1a4-7247-4d4c-8db0-6492d9f16692
---

Channel name/handle finalized (2026-06-17): **"SUB WAVE TRACKS"** is the display brand text
(three separate words, all-caps stylization) — handle is `@subwavetracks` (no spaces, all
lowercase, as handles require), Gmail is `subwavetracks@gmail.com`. This is now baked into
both `cover_art.py`'s `BRAND_NAME` constant and `branding.py`'s `--brand` CLI default.

**Why:** the user first gave the handle/email form, so an early draft used "SUBWAVETRACKS"
(one word, squashed); they then explicitly corrected it — the display brand keeps the three
words separate, only the handle/email squash them.
**How to apply:** don't revert to "SUBWAVETRACKS" (one word) or the earlier placeholder
"LIQUID DNB" anywhere brand text is rendered.

**`src/music_channel/branding.py` (new module)** generates the one-time channel-identity
assets, reusing `cover_art.py`'s palette/fonts/helpers for visual consistency across the
avatar, banner, and every video's cover frame:
- `--kind avatar` → 1024×1024 monogram (default text `SWT`).
- `--kind banner` → 2560×1440, text centered inside YouTube's 1546×423 cross-device-safe
  zone (only this centered region is guaranteed visible on every device).
- `--style house` (cream/ink/red/cyan circle badge / rule-line banner, matches the retro
  box-art cover frame look) vs. `--style sunset` (purple-to-orange synthwave gradient +
  horizon grid + chrome-gradient text, more vaporwave/outrun).
All four generated to `assets/branding/{avatar,banner}_{house,sunset}.png`. **User chose
house avatar + sunset banner** (house reads more legibly at the tiny sizes YouTube shrinks
avatars to, ~26px in places; sunset is more visually rich for the banner's larger canvas) —
copied to the canonical `assets/branding/avatar.png` / `banner.png`. Re-run `branding.py`
to regenerate after any palette/font change in `cover_art.py`.

A one-time YouTube channel "About" description was drafted to
`assets/branding/channel_description.txt`. This is distinct from `metadata.py` (per-video
YouTube title/description/tags) — don't confuse the one-time channel-level text with the
per-mix metadata.

**AI-content disclaimer removed everywhere (2026-06-17):** the user pointed out other
AI-music channels don't disclose, which prompted checking YouTube's actual "Altered or
synthetic content" policy — it targets realistic/deceptive synthetic media (deepfakes,
fabricated real people/events), not stylized AI music or illustrated art, so it doesn't
apply here. Removed: `metadata.py`'s `DISCLAIMER` constant, the `[AI Generated]` title
suffix (`DEFAULT_TITLE_TEMPLATE` + `liquid_dnb.yaml`'s `title_template`), and the
`aigeneratedmusic`/`ai generated music` hashtag+tag — regenerated the already-shipped
`Vol1`/`Vol2` `.youtube.md` files to match. **Why:** not a platform requirement for this
content type, and matches genre convention. **How to apply:** don't reintroduce an
AI-disclosure line anywhere (cover frame, channel description, video metadata) unless the
user asks again. The separate YouTube Studio "Altered or synthetic content" upload toggle
is unrelated platform UI, still available manually if ever wanted.

A **Ko-fi** support page was also set up alongside the channel: `https://ko-fi.com/subwavetracks`
(switched from an initial Buy Me a Coffee plan once the user created the Ko-fi page instead —
the description text itself never named a platform brand, so it carried over unchanged).
Description drafted to `assets/branding/kofi_description.txt` (mission-statement framing —
"best and most pleasant AI music out there" — per the user's wording), profile pic reuses the
same chosen avatar (`assets/branding/avatar.png`, copied to `assets/branding/kofi_avatar.png`).
The Ko-fi URL is also linked from the bottom of `assets/branding/channel_description.txt`.

**Ko-fi link + subscribe note baked into every video's description (2026-06-18):**
`metadata.py` unconditionally inserts two fixed lines right after the intro blurb in every
generated `.youtube.md`, **as separate paragraphs** (`SUBSCRIBE_NOTE` "Subscribe if you
enjoyed the vibe!", blank line, `SUPPORT_NOTE` "Support the channel: https://ko-fi.com/
subwavetracks" — the user corrected an initial single-combined-line version, "this is how
a good description looks like" with them split apart). Neither is LLM-generated or
configurable per-run — same two lines, same order, every video. At the same time the LLM
blurb itself was shortened from 2-4 sentences to 1-2 (`lyrics_llm.BLURB_SYSTEM`) — the user
said the description overall was too long. See the `youtube-metadata` skill for the full
mechanics/exact structure.

See [[retro-cover-art-frame]] for the cover-frame template this brand text feeds into.
