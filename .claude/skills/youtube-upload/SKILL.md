---
name: youtube-upload
description: Upload any video to YouTube via the Data API v3 (src/music_channel/youtube_upload.py) — both full mix videos AND vertical Shorts — defaulting to private. Use when the user asks to upload/publish a finished video or Short to YouTube, or to set up the one-time Google Cloud OAuth credentials. For writing a Short's in-character caption first, see caption-character-short; for a full mix's title/description, see youtube-metadata.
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
    [--synthetic-media]                 # disclose altered/synthetic content ON (default OFF — see below)
```

Prints the uploaded video ID and a `studio.youtube.com/video/<id>/edit` link. Use
`PYTHONUNBUFFERED=1` so upload `%` progress lands in the log (block-buffered stdout otherwise looks
dead — never relaunch a buffered upload off a "no process" check; it duplicates).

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

The script sets `status.containsSyntheticMedia` on every upload. **Default = `False`** (off): our
anime art + AI-*produced* music falls under YouTube's **animation/clearly-unrealistic +
production-tool exemptions** (the disclosure is only required for *realistic* synthetic media that
could mislead) — policy-correct, not a false "non-AI" claim. Pass **`--synthetic-media`** to set it
`True` for the rare realistic case (photoreal AI humans, an AI voice imitating a real person).

## Thumbnails

- **Full mixes:** pass `--thumbnail <framed_cover.png>` (the reliable way to control the thumbnail —
  YouTube's auto-pick samples ~¼/½/¾ through, never frame 0). `_prepare_thumbnail()` auto-downscales
  to a compliant **1280×720 lossless PNG** (≤2 MB; WebP is rejected; 4K gives no displayed gain).
  `run_full_flow._finish` always passes this.
- **Shorts:** **skip `--thumbnail`.** The thumbnail isn't shown in the vertical swipe feed (only on
  the grid/search), and the current `_prepare_thumbnail` forces 16:9 which would **squash a vertical
  frame**. If a Short thumbnail is ever wanted, it needs a vertical/square path (not built yet).

## After upload — manual Studio steps the API can't do

Our OAuth scope is **`youtube.upload` only** — it can insert + set a thumbnail, but **cannot
`videos.update`/`videos.delete`**. So these are manual (tell the user):
- **Editing a caption/metadata after upload = RE-UPLOAD** (edit the sidecar, re-run → new video id),
  then delete the old id in Studio. There's no in-place edit via this scope.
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
