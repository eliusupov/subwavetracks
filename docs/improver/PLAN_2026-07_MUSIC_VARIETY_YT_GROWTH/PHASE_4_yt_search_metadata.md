# PHASE 4 — YouTube search-intent metadata (keyword-first titles, description SEO, tags, JP localization)

Status: DONE (2026-07-08) — keyword-first titles + usecase pools + JP localization + --dry-run
shipped and verified (no network/upload). Final title format:
`{{ display_name }} Mix — {{ usecase }} | {{ character }}'s Mix Vol {{ volume }}`
(un-migrated fallback: `{{ character }}'s Mix | {{ display_name }} | Vol {{ volume }}`).

## Goal
Every upload's title/description/tags carry real search intent (use-case keywords) while keeping
the girl brand; citypop uploads additionally get Japanese localized metadata. This is the highest-
leverage traffic fix: a small channel is found via Search + Suggested, and our current titles
(`Mira's Mix | Liquid Drum & Bass | Vol 5`) contain almost nothing a listener types.

## User decisions (binding)
- Keyword-first approved (2026-07-08): search keywords + use-case LEAD, brand kept after.
- Core brand unchanged otherwise; description stays first-person in HER voice.

## Why (research 2026-07)
- YouTube is the #2 search engine; music-mix viewers search use-case queries ("liquid dnb mix for
  studying", "night drive drum and bass", "city pop mix rainy night"). Titles matching search
  intent + seasonal/time-of-day phrasing capture recurring searches.
- CTR + retention are the two ranking signals; the title/thumbnail pair is the CTR unit (Phase 5
  handles thumbnails).
- The first 1-2 description lines are indexed + shown in search snippets.

## Tasks

### T1 — New title format
Format: `<Genre> Mix — <use-case phrase> | <Girl>'s Mix Vol <N>`
(e.g. `Liquid Drum & Bass Mix — late night focus | Mira's Mix Vol 5`).
1. Update `title_template` in every `config/genres/*.yaml`:
   `"{{ display_name }} Mix — {{ usecase }} | {{ character }}'s Mix Vol {{ volume }}"`.
   Citypop's old theme-led template is replaced too (the memory-documented girl-fronted format is
   hereby superseded by this user decision — update the memory, see T6).
2. Plumb `usecase` into `render_title` (`src/music_channel/metadata.py:94`): sample from the
   profile's new `usecase_pool` (T2) with the existing rng; keep `mood`/`theme` template vars
   working (other templates may still use them). Character name already flows via `--character`.
3. Fallback: if a profile has no `usecase_pool`, render the old brand-first form (no crash on
   un-migrated genres).
4. Title length guard: keep ≤ 70 chars where possible (truncation in search results) — prefer
   short use-case phrases.
5. Sync docs: `youtube-metadata` skill + `docs/FULL_PROCESS.md` Stage 6 wording.

### T2 — Per-genre use-case keyword pools (seasonal-aware)
1. Add `usecase_pool` to each genre yaml. Starting sets (refine with a WebSearch pass for current
   search phrasing before committing):
   - liquid_dnb (+atmospheric): `late night focus`, `study & deep work`, `night drive`,
     `running energy`, `rainy night chill`
   - progressive_techno (+melodic): `deep focus`, `coding & work flow`, `gaming session`,
     `night drive`
   - citypop: `summer night drive`, `rainy evening chill`, `late night lounge`, `retro chill`
   - citypop_mallsoft: `sleep & unwind`, `ambient study`, `liminal late night`
2. Seasonal rule (mirrors the existing `seasonal-alignment` memory for covers): when writing
   metadata, prefer the pool entry matching the real-world season/weather; the agent may adapt
   phrasing seasonally (e.g. "summer night drive" in July) — note this in the yaml comment and
   the `youtube-metadata` skill.

### T3 — Description first-line SEO, still in her voice
1. Edit the blurb voice rules the driving agent follows (fed via `metadata.py --blurb-file`) + the
   `youtube-metadata` skill: add ONE rule — the genre name (e.g. "liquid drum & bass") must
   appear naturally within the first two lines, in her voice, lowercase-casual is fine
   ("...put this liquid drum & bass mix on and...").
2. All existing voice rules stay binding (first-person, varied opener, literal plain sense, 2-3
   short sentences, one emoji mid-beat — see the `youtube-title-description-guidelines` memory).
   The keyword is woven in, never a bolted-on SEO sentence.

### T4 — Tags upgrade
In `build_tags` (`src/music_channel/metadata.py:119`):
1. Add the sampled use-case phrase combos: `"<genre> mix for <usecase>"`, `"music for <usecase>"`.
2. Year tag already exists (`{display} mix {year}`) — keep.
3. Keep the 25-entry `_dedup` cap; use-case tags go in AFTER genre seeds so genre tags never get
   crowded out.

### T5 — Japanese localization for citypop uploads
1. Extend `src/music_channel/youtube_upload.py` (extend, don't duplicate): add
   `--localize-ja-file <path>` taking a small file with a JP title line + JP description body;
   when set, add `localizations: {"ja": {"title":…, "description":…}}` to the request body and
   include `localizations` in `part=` plus `snippet.defaultLanguage: "en"`.
2. The driving agent writes the JP text at metadata time (agent-does-text rule): a natural JP
   title (`シティポップ ミックス — 夏の夜のドライブ | Miraのミックス Vol N` style, not machine-literal)
   + a short JP description with the same tracklist appended.
3. Document in the `youtube-upload` + `youtube-metadata` skills (citypop-only for now).
4. Verify: build the request body with a stub and print it (no network) — a `--dry-run` flag that
   prints the body JSON and exits is the cheap test hook if none exists.

### T6 — Doc/memory sync
- Update the `youtube-title-description-guidelines` memory file (user decision 2026-07-08:
  keyword-first title format supersedes the 2026-06-29 brand-first format) — its title-format
  section only; the description-voice rules stand.
- `docs/FULL_PROCESS.md` Stage 6 + `youtube-metadata` skill reflect the new format + usecase +
  JP localization steps.

## Verification
- `metadata.py` dry-run per genre (point it at an existing tracklist folder or a stub of renamed
  FLAC filenames): titles render keyword-first with a sampled use-case; description body untouched
  (agent-written); tags include use-case phrases within the 25 cap.
- `youtube_upload.py --dry-run` (new) shows a correct body with and without `--localize-ja-file`.
- No actual upload in this phase (no-upload-without-review rule).

## Success criteria
- Next volume's metadata is generated in the new format end-to-end with zero hand-patching.
- Citypop upload path supports ja localization behind one flag.
- Docs/skills/memory in sync; Status DONE with the final title format string pasted here.
