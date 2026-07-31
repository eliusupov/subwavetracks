# Channel brand identity

Locked 2026-06-17. Don't re-derive.

## Name / handle

- Display brand: **`SUB WAVE TRACKS`** — three separate words, all-caps.
- Handle: `@subwavetracks`. Gmail: `subwavetracks@gmail.com`.
- Baked into `cover_art.py`'s `BRAND_NAME` and `branding.py`'s `--brand` default.
- Never revert to `SUBWAVETRACKS` (one word) or the old placeholder `LIQUID DNB` anywhere brand text renders. The user explicitly corrected the squashed form — only handle/email squash.

## Assets — `src/music_channel/branding.py`

One-time channel-identity assets, reusing `cover_art.py`'s palette/fonts.

- `--kind avatar` → 1024×1024 monogram (default text `SWT`).
- `--kind banner` → 2560×1440, text inside YouTube's 1546×423 cross-device-safe centered zone.
- `--style house` (cream/ink/red/cyan badge, matches the retro box-art frame) vs `--style sunset` (purple→orange synthwave gradient + horizon grid + chrome text).
- Chosen: **house avatar + sunset banner** (house stays legible at ~26px; sunset is richer on the banner canvas). Canonical copies: `assets/branding/avatar.png`, `assets/branding/banner.png`.
- Re-run `branding.py` after any palette/font change in `cover_art.py`.

Channel "About" text: `assets/branding/channel_description.txt` — one-time, channel-level. Distinct from `metadata.py`'s per-video text.

## Ko-fi

- URL: `https://ko-fi.com/subwavetracks` (replaced an initial Buy Me a Coffee plan).
- Description: `assets/branding/kofi_description.txt` (mission framing — "best and most pleasant AI music out there"). Profile pic = `assets/branding/kofi_avatar.png` (copy of the chosen avatar).
- Also linked at the bottom of `assets/branding/channel_description.txt`.

## Brand intro overlay — the animated wordmark (mix videos only)

`src/music_channel/brand_intro.py`. The semi-transparent, beat-synced `SUB WAVE TRACKS` wordmark burned
over the FIRST ~12 s of a finished mix video — the **one overlay allowed** on an otherwise-static mix
(`CLAUDE.md`). Shorts never get it. Applied **LAST, after the 4K encode**; the ffmpeg apply commands +
where it sits in the flow live in `.claude/skills/compose-video/SKILL.md` step 6.

- **Sting spec:** 10–12 s total, fade-in ~0.8 s, fade-out ~2.2 s, rendered at the video's native res + fps.
- **Visibility is CONSTANT, the beat only adds sparkle.** The wordmark is steadily visible the whole
  ~12 s (fade-in → hold → one clean fade-out); glitch/glow/split ride on top and must **never gate base
  visibility**.
- **Regression guard (locked 2026-07-07 after a fix):** base opacity ~0.70 held steady, a constant dark
  shadow for contrast over bright cover areas, and a minimum RGB-split/glow floor — **all independent of
  the beat**. The original bug was visibility riding the beat envelope, so a quiet bar (~3 s in) washed
  the cream text out over a bright background and it read as "faded then came back." If a render looks
  like it fades or flickers mid-intro, that floor regressed.
- **Style: `chroma_glitch`** (RGB-split + beat slice-glitch + scanlines; user pick 2026-07-07). It is
  also `brand_intro.py`'s `--styles` DEFAULT, so a no-flag run emits only the accepted overlay.
  **Rejected — don't re-propose:** `chroma_bloom`, `chroma_shake`, and the earlier
  `clean`/`neon`/`outline`/`underline` set (the user rejected neon outright) — they stay reachable
  only by naming them explicitly in `--styles`.
- **Prebuilt assets:** `assets/branding/intro/chroma_glitch_1080p.mov` and `chroma_glitch_4k.mov`
  (ProRes 4444, alpha). They're beat-keyed to *lost myself* and fine as a generic fallback; re-render per
  video for true beat-lock with `brand_intro.py --styles chroma_glitch --no-preview --res WxH`. **Run it
  in `.venv-baker`** — it needs librosa for the onset/beat envelope. `--no-preview` = production run,
  emitting ONLY the ProRes-4444 alpha `.mov`; without it you also get `<style>_preview.mp4` (the overlay
  burned over the cover + audio, for review).
- First shipped on the *lost myself* single (Nadia, `liquid_dnb_male_pendulum`) —
  `output/singles/lost myself/`.

## Fixed description lines (every video)

`metadata.py` unconditionally inserts these right after the intro blurb, as **two separate paragraphs** — not LLM-generated, not per-run configurable:

```
Subscribe if you enjoyed the vibe!

Support the channel: https://ko-fi.com/subwavetracks
```

(`SUBSCRIBE_NOTE` / `SUPPORT_NOTE`. The user rejected a single combined line — they must stay split.) The blurb itself is 1–2 sentences, not 2–4 — the description was too long.

The full fixed structure after the blurb, always in this order: blank line → `SUBSCRIBE_NOTE` → blank
line → `SUPPORT_NOTE` → blank line → `Tracklist:` block → `_Total: ..._` → hashtags line. Don't collapse
or reorder these.

## Description blurb voice (the mix intro paragraph)

The agent writes this and feeds it in via `metadata.py --blurb-file` (all project text is agent-written
— `CLAUDE.md`). Rules locked 2026-06-22, learned from Mira Vol 1; moved here from the
`youtube-metadata` skill 2026-07-31, which points at this section.

- **Keep it tight — 2–3 short sentences, lean toward shorter.** The user trimmed the Vol 1 draft by
  hand; don't pad. Each beat is one short clause, no filler.
- **The opening move VARIES per mix, character-specific, never a fixed template** (2026-07-02, user
  correction — "It's Mira"/"It's Nadia" every single time reads cringy and repetitive). A flat
  self-naming is ONE option, not the default — just as often she skips her name and launches straight
  into the thought, or opens with a small in-character aside. Write an opener that sounds like the way
  *this specific girl* would actually start talking, not a DJ-intro formula.
- Whatever the opener, it stays **understated, not performative**. NOT `"Hey, it's Mira!"` — she doesn't
  announce herself, she just shows up, quietly, in whatever way fits her mood this time.
- **The opener must make LITERAL, PLAIN sense on first read** (2026-07-02, user correction). "Varied"
  does NOT mean vague or metaphorical — a real girl's actual words about a real, ordinary thing (the
  mix, finishing it, posting it, how long it took), not an abstraction standing in for those. Nadia Vol
  1's first pass shipped `"Took me long enough to actually finish a room the way I hear it in my head"`
  — moody-sounding but doesn't concretely mean anything (what room? finish how?) — exactly what to
  avoid. Fixed to `"Vol 1's out, finally — took longer than I meant it to."`
- **Why she chose to upload THIS mix** (added 2026-06-22, user ask). In character, her *personal* reason
  for putting this particular mix out — tied to her personality, NOT a generic "I made this for you".
  Distinct from "what it's for": it faces *her* (her motive for sharing), not the listener's use-case.
  One short clause; don't over-explain or pin it to the volume number. (Mira: making a mix is how she
  says the thing she won't say out loud — so uploading one is her quietly letting people hear it.)
- **The genre name appears naturally within the FIRST TWO LINES** (T3, 2026-07-08 — search-intent fix),
  in her voice, lowercase-casual is fine (`"...put this liquid drum & bass mix on and..."`). It's her
  mentioning what she's playing, not an SEO tag — woven into the existing beats, **never a bolted-on
  standalone sentence**.
- Closing beat: honest and simple, warm, direct, a little introspective — like a close friend sharing
  something she loves.
- **No purple prose**: no metaphors about bodies, feelings settling, space between notes, or anything
  that reads like a lyric (a rejected first pass: `"I kept the bass warm and the spaces between notes
  wide so you could finally feel what's been settling under your ribs. 🌊"`).
- **Emoji:** one per blurb, fitting *her* (warm, soft, calm), not the music genre — Mira Vol 1 = 🌸, not
  🌊 or anything genre-coded. It **can vary between volumes**.
- **Emoji placement** (changed 2026-06-22, user hand-edit): the emoji sits at the **end of the
  why-she-shared beat (the middle sentence)**, NOT at the very end. The closing line comes *after* the
  emoji and ends on a **plain period**.
- ⚠️ **RECURRING MISTAKE — the blurb is FIRST-PERSON, in her voice.** It has been written third-person
  ("Mira shares…") more than once. **Explicitly re-check the person before finalizing ANY volume.** Note
  the split: the **TITLE stays third-person** (`<Girl>'s Mix Vol N`); only the description BODY is her
  speaking.
- **Blurb contains prose only** — no title, no tracklist, no hashtags, no markdown. `metadata.py`
  appends the tracklist/timestamps/hashtags itself; duplicating them in the blurb doubles them up.
- **Locked reference — Mira, Vol 1** (the user's hand-finalized blurb; match this register):
  `It's Mira — Vol. 1 is finally out. I almost kept this one to myself — but a mix is how I say the things I don't say out loud 🌸 Put it on for the late nights when you'd rather feel something than explain it.`

**Pinned comment** (same voice rules): one short line in her voice + a question that invites replies
(comments are an engagement signal), e.g. `Which track should I stretch into a full one next volume? 🌸`.
The API can't pin a comment — report the text back for the user to paste after publish.

Full mechanics: the `youtube-metadata` skill. Cover-frame template that consumes the brand text: `docs/ENGINE_NOTES.md` + `docs/cover/`.
