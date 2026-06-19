---
name: youtube-upload
description: Upload a compiled mix video to YouTube via the Data API v3 (src/music_channel/youtube_upload.py), defaulting to private. Use when the user asks to upload/publish a finished mix video to YouTube, or to set up the one-time Google Cloud OAuth credentials needed for that.
---

# Upload a mix video to YouTube

`src/music_channel/youtube_upload.py` (runs under `.venv`) is PLAN.md Phase 7 — the last
step after `video.py` (compile) and `metadata.py` (title/description/tags). It does not
generate any text itself: it parses title/description/tags straight back out of
`metadata.py`'s `<video>.youtube.md` sidecar, so upload text can never drift from what the
user already reviewed there.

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
D:/ai-music/.venv/Scripts/python.exe src/music_channel/youtube_upload.py \
    --video output/<session>/videos/Liquid_DnB_Mix_Vol1_Full.mp4 \
    [--metadata <path>.youtube.md]   # defaults to <video>.youtube.md
    [--privacy private|unlisted|public]   # defaults to private
    [--category-id 10]                     # 10 = Music, the default
```

Prints the uploaded video ID and a `studio.youtube.com/video/<id>/edit` link.

## Notes

- **`--privacy` defaults to `private`** — don't change this default without the user
  explicitly asking; it's a standing instruction (they want to review before anything goes
  public).
- `metadata.py` must have already been run for this exact video (same `--out` path) so the
  `.youtube.md` sidecar exists — if it's missing, run that first, not this script with
  hand-written text.
- No "publish to public" helper exists yet — once the user approves a private upload, either
  add a small follow-up command or just point them at YouTube Studio directly.
- See the `youtube-upload-pipeline` memory for the full incident history (the one OAuth
  verification gotcha hit so far) and design notes.
