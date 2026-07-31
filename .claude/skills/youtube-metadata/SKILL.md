---
name: youtube-metadata
description: "Generate YouTube title + description + tags for an upload — full MIX video (metadata.py: tracklist, timestamps, hashtags) OR a SHORT (hand-written teaser/ad metadata; metadata.py is mix-only). Use before uploading any finished mix video or Short."
disable-model-invocation: false
---

# Generate YouTube title/description/tags

`src/music_channel/metadata.py` writes a single `<out>.youtube.md` file (title, description,
tracklist, hashtags, Tags-box keywords) for a compiled **mix**. It's read-only with respect to the
video: it never re-encodes anything, it only derives text from the same audio files (and the same
`--crossfade`) you already gave the video step. Not for the cover image (`create-cover-art`) and not
for the upload itself (`youtube-upload`).

## Mix metadata — how it works

- **Title — KEYWORD-FIRST** (user decision 2026-07-08, supersedes the old brand-first format): search
  use-case leads, girl brand kept after. Format `<Genre> Mix — <use-case phrase> | <Girl>'s Mix Vol <N>`
  (e.g. `Liquid Drum & Bass Mix — late night focus | Mira's Mix Vol 5`). Jinja2-templated from the
  primary track's profile `title_template`, filling one sampled `usecase` from the profile's
  `usecase_pool` (`config/genres/*.yaml`) with the existing rng; `mood`/`theme` still fill for templates
  that use them. Deterministic per seed. **A profile with no `usecase_pool` falls back to the old
  girl-first template** (`OLD_BRAND_FIRST_TEMPLATE` in `metadata.py`) so an un-migrated genre never
  crashes on `{{ usecase }}`. A soft warning prints past ~70 chars (search-result truncation) — prefer
  short use-case phrases. **Seasonal rule:** prefer/adapt the pool entry matching the real-world
  season/time-of-day (check today's date — same rule the covers follow, `docs/FULL_PROCESS.md`) rather
  than leaving it to a pure random pick.
- **Tracklist + timestamps** — imports `video.py`'s own private helpers (`_duration`, `_ffprobe`,
  `_fmt`, `_title`, `CROSSFADE_SEC`) instead of recomputing the crossfade math, so timestamps can't
  drift from the rendered video. **`--crossfade` must match what the video step used for this exact
  mix** — if unsure, check the `<out>.tracklist.md` sidecar or just omit the flag (default matches).
- **Hashtags vs. Tags box** — two different YouTube mechanisms, generated deliberately differently. A
  profile's `hashtags:` field (or auto-slugged `display_name`/`moods`) becomes the inline `#hashtags`
  line in the description; a separate broader `build_tags()` keyword list (genre, mood/theme phrases,
  BPM, **and the sampled use-case phrase** — `"<genre> mix for <usecase>"` / `"music for <usecase>"`,
  appended AFTER the genre seeds so those survive the 25-tag cap) is for **manual paste into YouTube
  Studio's Tags field**.
- **`--character <name>` — the girls are the brand.** Her personal hashtags from `docs/characters/<name>.md`
  (`mira` → `#mira #mirasmix` + personality-fit tags) are **prepended ahead of** the genre hashtags, so
  she leads and her tags survive the 12-tag cap. `run_full_flow.py --character <name>` passes this
  through. Her tags are **genre-neutral** (brand + mood) so a girl fronting multiple genres never
  carries a wrong-genre tag.
- **`--genre <name>` — force the genre source** (e.g. `--genre citypop`). Loads that profile directly,
  skipping per-track detection. Use when filenames don't carry a resolvable `[profile_seed]` (curated/
  renamed tracklists, bare-UUID tracks, or a rebranded genre). `build_tags` is genre-aware: DnB-specific
  SEO phrases (`dnb mix`, `drum and bass mix`, `… bpm dnb`) appear **only** when the genre reads as DnB.
- **Per-track profile lookup** (when `--genre` is omitted) — parses the `[profile_seed]` suffix in
  mastered/named filenames (`Inner Bloom [liquid_dnb_more_melody_898518331].flac`) and loads each
  distinct profile via `profiles.load_genre` to aggregate moods/themes/hashtags across a mixed-profile
  session. Tracks must already be **mastered and named**.
- **Intro blurb — the agent writes it** (no local text LLM; `CLAUDE.md`) and passes it in with
  `--blurb-file <path>`. **Voice rules, the locked Mira Vol 1 reference blurb, and the pinned-comment
  rule → `docs/BRAND.md` § Description blurb voice.** In short: 2–3 tight sentences, understated and
  literal, a varied character-specific opener (never a fixed "It's <name>"), her personal reason for
  sharing this mix, the genre name woven naturally into the first two lines, one emoji at the end of the
  middle beat, no purple prose.
- **Support note — every video, every time, as two separate lines.** `metadata.SUBSCRIBE_NOTE` then a
  blank line then `metadata.SUPPORT_NOTE` (`metadata.KOFI_URL`) — **two paragraphs, not one combined
  sentence** (user correction 2026-06-18). Neither is configurable per-run. Exact fixed structure after
  the blurb → `docs/BRAND.md` § Fixed description lines.
- **Synthetic-media disclosure defaults ON** at upload (2026-07-08 — YouTube lists AI-generated music as
  requiring it); it's an upload-request flag, not description text, so `metadata.py` doesn't touch it.
  See `.claude/skills/youtube-upload/SKILL.md` (`--no-synthetic-media` to opt out).

## Playlists for this upload

Map the mix's genre + character to the `--playlists` value passed to `youtube_upload.py`: her series
playlist (`<Girl>'s <Genre> Mixes`), a matching use-case playlist if the rendered title's `usecase` fits
one (`Music for Late Night Focus` / `Night Drive Mixes` / `Study & Deep Work Mixes`), and the bare-genre
playlist (`Liquid Drum & Bass Mixes` / `City Pop Mixes` / `Melodic Techno Mixes`). Find-or-create
mechanics + the one-time OAuth re-consent → `.claude/skills/youtube-upload/SKILL.md` § Playlists.

## Japanese localization (citypop uploads)

Citypop mixes may ship a JP-localized title + description alongside the English metadata. `metadata.py`
stays English-only (`snippet.defaultLanguage: "en"`); the agent writes a small extra file with the JP
text (a natural JP title/description, not a machine translation), then passes it to `youtube_upload.py
--localize-ja-file <path>`, which adds `localizations.ja` to the request. Format: first line = JP title,
blank line, then the JP description body (may include a JP tracklist). Style example:
`シティポップ ミックス — 夏の夜のドライブ | Miraのミックス Vol N`. Flag + the `--dry-run` verification path
(prints the request body JSON, no upload) → `.claude/skills/youtube-upload/SKILL.md`.

## Run it

```bash
# Same track list (+ play order) and --crossfade you gave the video step, plus its --out path.
D:/ai-music/.venv/Scripts/python.exe src/music_channel/metadata.py \
    --out output/<session>/videos/Liquid_DnB_Mix_Vol3.mp4 \
    --volume 3 \
    --character mira \
    --blurb-file D:/ai-music/tmp/blurb.txt \
    "output/<session>/tracklist/Track A [liquid_dnb_898518331].flac" \
    "output/<session>/tracklist/Track B [liquid_dnb_vocal_31308859].flac"
# --volume N (REQUIRED)   the volume number -> title's "... | Vol N" (not "Volume N")
# --blurb-file PATH       the agent-written intro blurb (docs/BRAND.md voice rules)
# --crossfade 0.25        match the video step's value (default already matches)
# --seed N                pin the mood/theme/usecase pick (default: stable hash of --out's filename)
# --title-theme TEXT      override the sampled theme in the title template
# --character NAME        prepend her hashtags   # --genre NAME  force the genre source
```

Writes `<out>.youtube.md` (same stem as the mp4) with `# Title`, `# Description` (blurb, `Tracklist:`,
total, hashtags line), and a final `# Tags` section to copy into YouTube Studio.

## Gotchas

- If a track's filename doesn't match the `Name [profile_seed].flac` pattern (e.g. it hasn't been
  through `name_tracks.py`), its profile can't be resolved and it's skipped for moods/themes/hashtags —
  `_title()` still uses its display name for the tracklist line, but name tracks first for full metadata.
- Timestamps come from the *actual* audio durations, so run this against the same mastered files the
  video was built from — not the raw candidates.

## Shorts (teaser) metadata — different from a mix

A Short is an **ad/teaser for the mix**, not a standalone release, so `metadata.py` does NOT apply (no
tracklist, no `Vol N` title, no blurb). The **agent writes the Short's `.youtube.md` by hand** in the
same `# Title` / `# Description` / `# Tags` sidecar format, next to the mp4.

**The voice, the title rule, the frame-sampling step, and the worked template are owned by
`.claude/skills/caption-character-short/SKILL.md`** — use it. What differs from a mix, structurally:

- **Title** — short, first-person, in HER voice: it's **her** mix + a soft **invite** to hear it, with
  her emoji. **Never** the mix's `<Girl>'s Mix | … | Vol N` format. Write a FRESH line per Short — never
  reuse a prior volume's (user, 2026-06-30).
- **Description — four blocks:** (1) a scene from the clip, in character, ending by turning the camera
  to you; (2) the invite to the mix (in-character motive, not a generic CTA); (3) the mix-link line
  `▶ <Girl>'s Mix · <Genre(s)> · Vol N: https://youtu.be/<id>` — this line DOES use the mix's real
  branded title; (4) the hashtag line. **No `SUBSCRIBE_NOTE`/`SUPPORT_NOTE`/`Tracklist:`** (mix-only)
  and no self-intro.
- **Hashtags** — hers FIRST (`#mira #mirasmix`), then 2–4 genre/season tags, then `#shorts`; **~3–5
  total** (>15 makes YouTube ignore all of them).
- **`# Tags` box** — girl + genre + `shorts` + 1–2 scene words. Tight (~5–8); tags are a minor signal
  for Shorts. Genre-aware like the mix (no DnB phrases on a City Pop Short).
- **The music the Short rides is picked by `.claude/skills/pick-short-music/SKILL.md`** — match the
  teaser's title/emoji to that segment's vibe.
- **After upload: link the Short → the full mix** via Studio's "Related video" — manual, the Data API
  can't set it (`.claude/skills/youtube-upload/SKILL.md`).

## Reporting back to the user

- Show the title and the first couple of description lines so they can sanity-check tone.
- Point out the path to `<out>.youtube.md`.
