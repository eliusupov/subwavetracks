---
name: youtube-metadata
description: "Generate YouTube title + description + Tags-box keywords for a SubWaveTracks upload — the full MIX video (metadata.py: tracklist + timestamps + hashtags, girl-fronted title) OR a SHORT (teaser/ad metadata, hand-written to the Shorts guideline since metadata.py is mix-only). Use to write a title, description, hashtags, or tags for any finished mix video or Short before upload."
disable-model-invocation: false
---

# Generate YouTube title/description/tags for a mix video

`src/music_channel/metadata.py` writes a single `<out>.youtube.md` file (title,
description, tracklist, hashtags, Tags-box keywords) for a compiled mix —
Module D / PLAN.md Phase 5. It is read-only with respect to the video: it never
re-encodes anything, it only derives text from the same WAV files (and the same
`--crossfade`) you already gave `video.py`.

## When to use

The user has (or is about to have) a compiled mix video and wants the YouTube upload
text: title, description with a tracklist + timestamps, hashtags, and/or the Tags box
content. Not for the cover image (that's `create-cover-art`) and not for actually
uploading (no upload automation exists yet — this only produces the text).

## How it works

- **Title — KEYWORD-FIRST (user decision 2026-07-08, supersedes the old brand-first format)**:
  search use-case leads, girl brand kept after. Format: `<Genre> Mix — <use-case phrase> |
  <Girl>'s Mix Vol <N>` (e.g. `Liquid Drum & Bass Mix — late night focus | Mira's Mix Vol 5`).
  Jinja2-templated from the primary track's profile `title_template`
  (`"{{ display_name }} Mix — {{ usecase }} | {{ character }}'s Mix Vol {{ volume }}"`), filling
  in one sampled `usecase` from the profile's `usecase_pool` (`config/genres/*.yaml`) with the
  existing rng — `mood`/`theme` still fill for templates that use them. Deterministic per seed, no
  LLM involved. **A profile with no `usecase_pool` falls back to the old girl-first template**
  (`"{{ character }}'s Mix | {{ display_name }} | Vol {{ volume }}"` — `OLD_BRAND_FIRST_TEMPLATE`
  in `metadata.py`) so an un-migrated genre never crashes on `{{ usecase }}`. A soft length warning
  prints if the rendered title exceeds ~70 chars (search-result truncation) — prefer short
  use-case phrases. **Seasonal rule**: when writing metadata, the agent may prefer/adapt the pool
  entry matching the real-world season/time-of-day (check today's date — the same seasonal rule the
  covers follow, `docs/FULL_PROCESS.md`)
  instead of leaving it to a pure random pick.
- **Tracklist + timestamps** — imports `video.py`'s own private helpers
  (`_duration`, `_ffprobe`, `_fmt`, `_title`, `CROSSFADE_SEC`) instead of
  recomputing the crossfade math, so the timestamps here can never drift from the
  actual rendered video. **`--crossfade` must match what you passed `video.py` for
  this exact mix** — if you don't remember it, check the existing
  `<out>.tracklist.md` sidecar or just don't pass `--crossfade` (default matches
  `video.py`'s own default).
- **Hashtags vs. Tags box** — these are two different YouTube mechanisms and this
  script generates both, deliberately differently: a profile's `hashtags:` field (or
  auto-slugged `display_name`/`moods` if it doesn't have one) becomes the inline
  `#hashtags` line in the description; a separate, broader `build_tags()` keyword list
  (genre, mood/theme phrases, BPM, **and now the sampled use-case phrase** — `"<genre> mix
  for <usecase>"` / `"music for <usecase>"`, appended AFTER the genre seeds so those never get
  crowded out of the 25-tag cap) is meant for **manual paste into YouTube Studio's
  Tags field** — there's no API for that field without an authenticated upload, which
  isn't built yet.
- **`--character <name>` — the girls are the brand.** Pass the featured cover girl
  (e.g. `--character mira`) and her personal hashtags from `characters/<name>.md`'s
  profile block (`mira` → `#mira #mirasmix` + her personality-fit tags) are **prepended
  ahead of** the genre hashtags, so the girl leads the tag list and her tags survive the
  12-tag cap. `run_full_flow.py --character <name>` passes this through automatically.
  Each girl has her own tags; see the `create-character` skill / `CHARACTER_PLAYBOOK.md`.
  Her personal tags are **genre-neutral** (brand + mood); the *genre* supplies genre tags,
  so a girl who fronts multiple genres never carries a wrong-genre tag.
- **`--genre <name>` — force the genre source** (e.g. `--genre citypop`). Loads that profile
  directly as the metadata source, skipping per-track detection. Use when filenames don't carry
  a resolvable `[profile_seed]` (curated/renamed tracklists, bare-UUID tracks, or a rebranded
  genre whose old profile name no longer has a config). `build_tags` is genre-aware: DnB-specific
  SEO phrases (`dnb mix`, `drum and bass mix`, `… bpm dnb`) appear **only** when the genre display
  reads as DnB — City Pop etc. get clean genre tags.
- **Per-track profile lookup** (when `--genre` is omitted) — parses the `[profile_seed]` suffix
  embedded in mastered/named filenames (e.g. `Inner Bloom [liquid_dnb_more_melody_898518331].wav`)
  and loads each distinct profile via `profiles.load_genre` to aggregate moods/themes/
  hashtags across a mixed-profile session. Tracks must already be **mastered and
  named** (this is normally the last step before/after `video.py`).
- **Intro blurb — the only LLM call.** Everything above is deterministic; the
  description intro paragraph asks the local LLM. Default model is qwopus
  (`--llm qwopus`), with `--llm gemma` or `--llm none` (skip the call, use a templated
  one-liner) as fallbacks. Loaded then unloaded around that one call, same discipline
  as every other LLM caller in this project. **2-3 short sentences**
  (`lyrics_llm._blurb_system`) — short overall, but the middle beat below was added 2026-06-22.
  **Blurb voice rules (locked 2026-06-22, learned from Mira Vol 1):**
  - **Keep it tight — 2-3 short sentences, lean toward shorter.** The user trimmed the Vol 1 draft
    by hand; don't pad. Each beat is one short clause, no filler.
  - **Opening move VARIES per mix, character-specific, never a fixed template (2026-07-02, user
    correction — "It's Mira"/"It's Nadia" every single time reads cringy and repetitive).** A flat
    self-naming is ONE option, not the default — just as often she skips her name and launches
    straight into the thought, or opens with a small in-character aside. Write an opener that sounds
    like the way *this specific girl* would actually start talking, not a DJ-intro formula.
  - Whatever the opener, it stays **understated, not performative**. NOT `"Hey, it's Mira!"` — she
    doesn't announce herself, she just shows up, quietly, in whatever way fits her mood this time.
  - **The opener must make LITERAL, PLAIN sense on first read (2026-07-02, user correction).**
    "Varied" does NOT mean vague or metaphorical — a real girl's actual words about a real,
    ordinary thing (the mix, finishing it, posting it, how long it took), not an abstraction
    standing in for those. Nadia Vol 1's first pass shipped `"Took me long enough to actually
    finish a room the way I hear it in my head"` — moody-sounding but doesn't concretely mean
    anything (what room? finish how?) — exactly what to avoid. Fixed to `"Vol 1's out, finally —
    took longer than I meant it to."`
  - **Why she chose to upload THIS mix (added 2026-06-22, user ask).** In character, her *personal*
    reason for putting this particular mix out / sharing it — tied to her personality, NOT a generic
    "I made this for you". This is distinct from "what it's for": it faces *her* (her motive for
    sharing), not the listener's use-case. Keep it to one short clause — don't over-explain or pin it
    to the volume number. (Mira: making a mix is how she says the thing she won't say out loud — so
    uploading one is her quietly letting people hear it.)
  - **The genre name appears naturally within the FIRST TWO LINES (T3, 2026-07-08 — search-intent
    fix)**, in her voice, lowercase-casual is fine (`"...put this liquid drum & bass mix on and..."`).
    It's her mentioning what she's playing, not an SEO tag — woven in, **never a bolted-on standalone
    sentence**. All the voice rules above still apply; the keyword is folded into the existing beats,
    not an extra one.
  - Closing beat: honest and simple, warm, direct, a little introspective — like a close friend
    sharing something she loves.
  - **No purple prose**: no metaphors about bodies, feelings settling, space between notes,
    or anything that reads like a lyric (first-pass LLM output for Vol 1 was
    `"I kept the bass warm and the spaces between notes wide so you could finally feel what's been settling under your ribs. 🌊"` — exactly what to avoid).
  - Emoji: one per blurb, inferred by the LLM from her personality — **can vary between volumes**.
    Should fit *her* (warm, soft, calm), not the music genre — Mira Vol 1 = 🌸. Not 🌊 or anything
    genre-coded.
  - **Emoji placement (changed 2026-06-22, user hand-edit):** the emoji sits at the **end of the
    why-she-shared beat (the middle sentence)**, NOT at the very end of the blurb. The closing line
    comes *after* the emoji and ends on a **plain period** — the blurb no longer ends on the emoji.
  - **Locked reference — Mira, Vol 1 (the user's hand-finalized blurb; match this register):**
    `It's Mira — Vol. 1 is finally out. I almost kept this one to myself — but a mix is how I say the things I don't say out loud 🌸 Put it on for the late nights when you'd rather feel something than explain it.`
- **Support note — every video, every time, as two separate lines.** Right after the
  blurb: `metadata.SUBSCRIBE_NOTE` ("Subscribe if you enjoyed!") then a blank
  line then `metadata.SUPPORT_NOTE` ("Support the channel: https://ko-fi.com/subwavetracks",
  URL in `metadata.KOFI_URL`) — **two separate paragraphs, not one combined sentence**
  (the user explicitly corrected an earlier single-line version 2026-06-18: "this is how
  a good description looks like" with them on separate lines). Neither is LLM-generated
  or configurable per-run — exact same two lines, same order, on every mix going forward.
  The full fixed structure after the blurb, always in this order: blank line →
  `SUBSCRIBE_NOTE` → blank line → `SUPPORT_NOTE` → blank line → `Tracklist:` block →
  `_Total: ..._` → hashtags line. Don't collapse or reorder these — match this structure
  exactly for consistency across every video.
- **No AI-content disclaimer** — decided 2026-06-17 not to include one: YouTube's
  "Altered or synthetic content" rule targets realistic/deceptive synthetic media (deepfakes,
  fabricated real people/events), not stylized AI music or illustrated art, and other
  AI-music channels don't disclose either. See the `channel-brand-identity` memory. The
  separate YouTube Studio upload toggle of the same name still exists as a manual option if
  ever wanted, but isn't used by default and this script can't reach it either way.

## Pinned comment (Phase 5 T3)

Alongside the title/description/tags, draft a **`pinned_comment:` block** — one short line in her
voice + a question that invites replies (comments are an engagement signal), e.g. asking which track
to extend next volume. Same voice rules as the description blurb (understated, not performative,
plain-sense). Example: `Which track should I stretch into a full one next volume? 🌸`. The user pastes
this as the pinned comment after publish — the API has no endpoint for pinning a comment, so this is
report-back text, not something `metadata.py`/`youtube_upload.py` writes to a file automatically.

## Playlists for this upload (Phase 5 T2)

Map the mix's genre + character to the `--playlists` value passed to `youtube_upload.py`: her series
playlist (`<Girl>'s <Genre> Mixes`), a matching use-case playlist if the rendered title's `usecase`
fits one (`Music for Late Night Focus` / `Night Drive Mixes` / `Study & Deep Work Mixes`), and the
bare-genre playlist (`Liquid Drum & Bass Mixes` / `City Pop Mixes` / `Melodic Techno Mixes`). See the
`youtube-upload` skill's Playlists section for the find-or-create mechanics + the one-time OAuth
re-consent this needs.

## Japanese localization (citypop uploads, T5)

Citypop mixes may ship a JP-localized title + description alongside the English metadata.
`metadata.py` itself stays English-only (`snippet.defaultLanguage: "en"`); the driving agent
writes a small extra file with the JP text at metadata time (agent-does-text rule — a natural JP
title/description, not a machine translation), then passes it to `youtube_upload.py
--localize-ja-file <path>`, which adds `localizations.ja` to the upload request. File format:
first line = JP title, a blank line, then the JP description body (can include a JP tracklist).
Example JP title style: `シティポップ ミックス — 夏の夜のドライブ | Miraのミックス Vol N` (natural
JP phrasing, not a literal word-for-word translation of the EN title). See the `youtube-upload`
skill for the flag + the `--dry-run` verification path (prints the request body JSON, no upload).

## Run it

```bash
# Same track list (+ play order) and --crossfade you gave video.py, plus its --out path.
D:/ai-music/.venv/Scripts/python.exe src/music_channel/metadata.py \
    --out output/<session>/videos/Liquid_DnB_Mix_Vol3.mp4 \
    --volume 3 \
    "output/<session>/sa3/Track A [liquid_dnb_898518331].wav" \
    "output/<session>/ace15/Track B [liquid_dnb_vocal_31308859].wav" \
    ...
# --volume N (REQUIRED)   the volume number this mix is part of -> title's "... | Vol N"
#                         (not "Volume N" -- the user corrected this 2026-06-18)
# --crossfade 0.25        match video.py's value for this mix (default already matches)
# --seed N                pin the mood/theme/blurb pick (default: stable hash of --out's filename)
# --llm qwopus|qwopus_fallback|gemma|none default qwopus (mythos-nano); qwopus_fallback is gemma,
#                         gemma is the lighter non-reasoning fallback, none skips the blurb call
```

Writes `<out>.youtube.md` (same stem as the mp4, `.youtube.md` suffix) with `# Title`,
`# Description` (blurb, `Tracklist:`, total, hashtags line), and a final
`# Tags` section to copy into YouTube Studio.

## Gotchas

- **qwopus is a reasoning model — it ALWAYS burns part of its budget "thinking" before
  any visible answer**, even for a one-line intro. Measured 900-1200 `reasoning_tokens`
  for tasks as small as a single track title. `lyrics_llm.py`'s generator functions
  (including `generate_description_blurb`) budget `max_tokens=2500` for exactly this
  reason — if you ever see `"blurb fallback (empty completion...)"` in the output, the
  model hit `finish_reason: "length"` with its entire budget spent reasoning and zero
  content; the fix is more `max_tokens`, not a longer timeout (generation itself runs
  ~75 tok/s, so even a 2500-token budget only costs a few seconds). Neither a
  `/no_think` prompt directive nor `chat_template_kwargs: {"enable_thinking": false}`
  suppressed this on the model in this project — don't waste time retrying those.
- A small fraction of `(seed, prompt)` pairs hit a genuinely pathological reasoning
  loop — confirmed one case where the SAME seed deterministically burned 4096+
  reasoning tokens and never reached `finish_reason: "stop"`. This isn't fixable by
  raising `max_tokens` further (it's not a budget problem, the chain just doesn't
  terminate for that draw) — if you see the blurb fallback message, just rerun with
  a different `--seed`; a fresh sampling draw reliably escapes it.
- If a track's filename doesn't match the `Name [profile_seed].wav` pattern (e.g. it
  hasn't been through `name_tracks.py` yet), its profile can't be resolved and it's
  skipped for moods/themes/hashtags purposes — `_title()` still uses its display name
  for the tracklist line, but make sure tracks are named first for full metadata.
- The script always goes through LM Studio's load → generate → unload cycle unless
  `--llm none`; don't run it back-to-back with another LLM-using step (lyrics, naming)
  without letting each unload first — they all compete for the same 16 GB VRAM.
  `load_model()` checks `/v1/models` first and skips the reload if the model's
  already resident (saves ~15-20s), so calling it redundantly is cheap, not free.

## Shorts (teaser) metadata — different from a mix; hand-written to the guideline

A Short is an **ad/teaser for the mix**, not a standalone release, so `metadata.py` does NOT apply
(no tracklist, no `Vol N` title, no LLM blurb). The **agent writes the Short's `.youtube.md` directly**
(all project text is agent-written — `CLAUDE.md`) to the rules below, then `youtube_upload.py` reads it (same
`# Title` / `# Description` / `# Tags` sidecar format, same `<video>.youtube.md` stem). See
See the canonical format above; the Short-specific shape:

- **Title — FIRST-PERSON feeling/invite, NO girl-name, fit to HER personality** (user, 2026-06-30). A
  short, warm *feeling* in her own voice — a "wish you were here" beat — NOT an activity description and
  NOT a branded card. It must sound like *her*: for Mira (calm/warm/quietly inviting) → `wish you were
  here 😊` / `come stay in with me 🌸` (both were Mira's **DnB Vol 1** lines — illustrative only).
  **Write a FRESH, UNIQUE title for every Short — never reuse a prior volume's or another Short's line**
  (user, 2026-06-30). A livelier girl gets a livelier line. Match the emoji + tone to the character
  (her sheet, `characters/<name>.md`). **Do NOT** use her name or the mix's `<Girl>'s Mix | … | Vol N` format
  (mix-only). Short, ≤1 emoji, never performative.
- **Description — first-person diary→invite, warmer than the tight mix blurb. Four blocks:**
  1. **A scene from the clip** — what she's doing, casual + in-character, ending with turning the camera
     to you: *"Spent the afternoon digging through my records — figured I'd put one on and turn the
     camera your way for a second."*
  2. **The invite to the mix** — *"Come sit with me a while; the full mix is the one I saved for evenings
     that don't rush."* (in-character motive, not a generic CTA; no purple prose).
  3. **The mix-link line** — `▶ <Girl>'s Mix · <Genre(s)> · Vol N: <full-mix URL>` (this line DOES use the
     mix's real branded title — only the Short's *title + prose* are first-person).
  4. **The hashtag line.**
  No `It's Mira.` self-intro (that's the mix blurb), no `SUBSCRIBE_NOTE`/`SUPPORT_NOTE`/`Tracklist:`
  (mix-only). One emoji, hers. Locked example (Liquid DnB Short):
  *"Found a quiet patch of beach all to myself today — figured I'd point the camera your way for a
  second. / Put my mix on and come sit with me; it's the one I made for afternoons that don't rush. /
  ▶ Mira's Mix · Liquid DnB · Vol 1: https://youtu.be/owMfgd3y3y0 / #mira #mirasmix #liquiddnb #dnb #shorts"*
- **Hashtags (block 4)** — her personal tags FIRST (`#mira #mirasmix`), then 2–4 genre/season tags, then
  `#shorts` (e.g. `#mira #mirasmix #citypop #シティポップ #shorts`).
- **`# Tags` box** — girl + genre + `shorts` + a few SEO genre phrases (`city pop, citypop, city pop mix,
  シティポップ, mira, aesthetic, shorts`). Genre-aware like the mix (no DnB phrases on a City Pop Short).
- **The music the Short rides is picked by `.claude/skills/pick-short-music/SKILL.md`** — the teaser hook should match the
  segment's vibe (a summer-tape segment → a summer-leaning title/emoji).
- **After upload: link the Short → the full mix** via Studio's "Related video" — manual, the Data API
  can't set it (`.claude/skills/youtube-upload/SKILL.md`).

## Reporting back to the user

- Show the title and the first couple of description lines so they can sanity-check
  tone before pasting into YouTube.
- Point out the path to `<out>.youtube.md`.
