---
name: youtube-upload
description: Upload any video to YouTube via Data API v3 (youtube_upload.py) — full mixes AND vertical Shorts, default private. Use to publish a finished video/Short, or set up the one-time Google OAuth credentials. Caption a Short first via caption-character-short; full-mix title/description via youtube-metadata.
disable-model-invocation: false
---

# Upload a video to YouTube (full mixes + Shorts)

`src/music_channel/youtube_upload.py` (runs under `.venv`) uploads via the Data API v3. It does
not generate any text itself: it parses title/description/tags straight out of a
`<video>.youtube.md` sidecar (headings `# Title`, `# Description`, `# Tags`), so upload text can
never drift from what the user reviewed. The sidecar comes from `metadata.py` for a full mix, or
is hand-written for a one-off Short (see the `caption-character-short` skill, which builds it).

**Same script for both** a full mix and a Short — the only thing that makes a video a "Short" is
the *file itself* (see below), not an upload flag.

## One-time setup (the user must do this part — needs their own Google account in a browser)

This can't be automated; walk the user through it if `client_secret.json` doesn't exist yet
at the repo root:

1. console.cloud.google.com → create/select a project.
2. APIs & Services → Library → enable "YouTube Data API v3" (free; quota-gated only, no
   billing account needed — ~1600 units/upload, 10,000/day default quota).
3. APIs & Services → OAuth consent screen → User type **External** → add the user's own
   Google account (the one that owns the channel) under **Test users** → leave Publishing
   status at "Testing".
4. APIs & Services → Credentials → Create Credentials → OAuth client ID → Application type
   **must be "Desktop app"** (not "Web application" — that needs a pre-registered redirect
   URI and breaks the local-server consent flow this script uses) → Download JSON → save as
   `client_secret.json` at the repo root (already gitignored, alongside `token.json`).

First run after that opens the user's browser once for consent; the token is cached to
`token.json` so later runs skip the browser (until the ~7-day Testing-mode expiry, at which
point the script reopens the browser automatically — no manual fix needed).

**If consent fails with "Access blocked: ... has not completed the Google verification
process"** — the signing-in Google account isn't on the Test users list yet (or the save
didn't take). Have the user add it there and retry; this isn't a code/script problem.

## Run it

```bash
PYTHONUNBUFFERED=1 D:/ai-music/.venv/Scripts/python.exe src/music_channel/youtube_upload.py \
    --video output/<session>/videos/<file>.mp4 \
    [--metadata <path>.youtube.md]      # defaults to <video>.youtube.md
    [--privacy private|unlisted|public] # defaults to private
    [--category-id 10]                  # 10 = Music, the default
    [--thumbnail <img.png>]             # full mixes only (see Thumbnails); skip for Shorts
    [--no-synthetic-media]               # disclose altered/synthetic content OFF (default ON — see below)
    [--localize-ja-file <path>]         # citypop JP localization (see below); adds localizations.ja
    [--playlists "<name1>,<name2>"]     # find-or-create + add this upload (Phase 5 T2, see below)
    [--dry-run]                         # print the request body JSON and exit -- no auth, no network, no upload
```

Prints the uploaded video ID and a `studio.youtube.com/video/<id>/edit` link. Use
`PYTHONUNBUFFERED=1` so upload `%` progress lands in the log (block-buffered stdout otherwise looks
dead — never relaunch a buffered upload off a "no process" check; it duplicates).

## Japanese localization (citypop, T5 2026-07-08)

`--localize-ja-file <path>` adds `localizations: {"ja": {"title": ..., "description": ...}}` to the
upload request body (+ `snippet.defaultLanguage: "en"`, `part=` gains `localizations`). The file:
first line = JP title, a blank line, then the JP description body — the driving agent writes this
text at metadata time (agent-does-text rule, natural JP phrasing, not a machine translation), same
as it writes the EN blurb. English metadata is unaffected; this is additive. Citypop-only for now
(other genres have no JP audience angle yet). Build the file with the `youtube-metadata` skill's
localization section, then pass it here.

## `--dry-run` — verify without uploading

`--dry-run` builds the exact request body (`build_body()`) and prints it as JSON, then exits —
**no `get_credentials()` call, no network, no upload**. Use it to sanity-check a title/description/
tags/localization combination before spending an actual upload, or as the test hook for any change
to this script's request-building logic. Still needs the `.youtube.md` sidecar (and
`--localize-ja-file` if testing that path) but never touches `client_secret.json`/`token.json` or
the video file's bytes.

## Playlists (Phase 5 T2 — auto-add every upload, the session-time surface)

`--playlists "<name1>,<name2>"` find-or-creates each named playlist (`playlists.list(mine=true)` →
`playlists.insert` if not found, created **public** with a keyword description) then
`playlistItems.insert`s the just-uploaded video into it. Best-effort per playlist name — one failure
doesn't lose the upload (prints "add it manually in Studio" and moves on).

**Needs the full `youtube` OAuth scope**, not the original `youtube.upload`-only scope (`SCOPES` in
`youtube_upload.py`, broadened Phase 5 2026-07-08) — playlist writes 403 on an upload-only token.
**One-time re-consent if `token.json` predates this change:** delete it and re-run any real upload
(a `--dry-run` never calls `get_credentials()` so it won't trigger the browser) — `rm token.json`
then the normal upload command reopens the consent screen once, caches the new-scope token, and every
run after is silent again.

Playlist scheme (`youtube-metadata` skill maps genre → the right names to pass):
per girl+genre series (`Mira's Liquid DnB Mixes`), per use-case (`Music for Late Night Focus`, `Night
Drive Mixes`, `Study & Deep Work Mixes`), per genre (`Liquid Drum & Bass Mixes`, `City Pop Mixes`,
`Melodic Techno Mixes`). See `docs/FULL_PROCESS.md` Stage 6 for the full checklist (end
screens/cards/pinned comment are manual Studio steps the API still can't do).

## Shorts vs full mixes — what makes a Short a Short

**There is NO API flag for "this is a Short."** YouTube auto-classifies from the *file alone*:
**vertical/square aspect + duration ≤ 3 min** → Short (our shorts are 2160×3840 / ≤~33s, so they
qualify). Classification happens **during processing and can lag** — let it finish before assuming
it failed (verified 2026-06-24: a qualifying upload showed as a regular video at first, then became
a Short on its own).
- **`#Shorts` in the title does NOT force it** (tried, no effect) and just clutters the title —
  don't add it. Rely on the file meeting the criteria.
- If a qualifying video *still* won't classify after processing, the only remaining lever is
  re-encoding **H.265→H.264** (last resort).
- A Short's **caption** (in-character, scene-inferred title/description/emoji) is built by the
  `caption-character-short` skill, which writes the `.youtube.md` sidecar this script then reads.

## Altered/synthetic-content disclosure (`containsSyntheticMedia`)

The script sets `status.containsSyntheticMedia` on every upload. **Default = `True`** (on, flipped
2026-07-08, Phase 6 T1): re-verified against YouTube's official GenAI disclosure help page
(support.google.com/youtube/answer/14328491) — its own examples table lists **"AI generated music"**
as requiring disclosure as a standalone item, separate from the realistic-video examples (a real
tennis match, etc). Our anime cover art is unrealistic and would be exempt on its own, but the
AI-produced music on every track is not, so every upload discloses. (The earlier reasoning — that
the animation/production-tool exemption covered the whole upload — was wrong and is superseded.)
Pass **`--no-synthetic-media`** only for an upload with zero AI-generated audio (doesn't happen on
this channel today).

## Thumbnails

- **Full mixes:** pass `--thumbnail <framed_cover.png>` (the reliable way to control the thumbnail —
  YouTube's auto-pick samples ~¼/½/¾ through, never frame 0). `_prepare_thumbnail()` uploads at **NATIVE/4K
  resolution** (standard since 2026-06-29 — never pre-downscale to 720): passes a JPG/PNG through
  unchanged if <=2 MB, else re-encodes a full-res JPEG dropping quality until it fits (WebP rejected).
  `run_full_flow._finish` always passes this.
- **Shorts:** **skip `--thumbnail`.** The thumbnail isn't shown in the vertical swipe feed (only on
  the grid/search), and the current `_prepare_thumbnail` forces 16:9 which would **squash a vertical
  frame**. If a Short thumbnail is ever wanted, it needs a vertical/square path (not built yet).

## After upload — manual Studio steps the API can't do

The script itself only calls `videos.insert`, `thumbnails.set`, and (Phase 5 T2)
`playlists.list`/`insert`/`playlistItems.insert` — it never calls `videos.update`/`videos.delete`
(the OAuth scope was broadened to full `youtube` for playlist writes, but the code has no update/
delete path, so this remains a code limitation, not a scope one). So these are manual (tell the user):
- **Editing a caption/metadata after upload = RE-UPLOAD** (edit the sidecar, re-run → new video id),
  then delete the old id in Studio. There's no in-place edit via this script.
- **Thumbnail A/B via "Test and compare"** — Studio → the video → Thumbnail panel → load the 3 staged
  variants (`docs/FULL_PROCESS.md` Stage 6 T1); YouTube needs ~2 weeks of impressions to a verdict.
- **End screens, cards, pinned comment** — set per `docs/FULL_PROCESS.md` Stage 6 T3 checklist; the
  agent hands the user a drafted `pinned_comment:` (see `youtube-metadata` skill) to paste.
- **Shorts: set "Related video" → the full mix** for a tappable on-player link (Studio → Content →
  Shorts → the Short → Details → Related video). API can't set it; end screens/cards don't work on
  Shorts. See the `shorts-related-video-link` memory.
- **Flip to public**, delete stale dupes, and back-fill `containsSyntheticMedia`/COPPA on
  already-uploaded videos — all Studio-side.

## Notes

- **`--privacy` defaults to `private`** — don't change this default without the user
  explicitly asking; it's a standing instruction (they want to review before anything goes
  public).
- **Sidecar source:** full mix → `metadata.py` (run it first for this exact `--out` path);
  one-off Short → hand-written via `caption-character-short`. If the `.youtube.md` is missing, make
  it that way — don't pass hand-written text to this script (it only reads the sidecar).
- **>15 min videos need a phone-verified channel** or YouTube rejects them *post-processing* (the
  `insert` call still returns a video id) — verify the channel before a long upload, not after.
- See the `youtube-upload-pipeline` memory for the full incident history (OAuth verification gotcha,
  buffered-upload duplicate lesson, thumbnail rules) and design notes.
