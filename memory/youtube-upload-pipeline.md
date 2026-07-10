---
name: youtube-upload-pipeline
description: "youtube_upload.py — OAuth2 Data API v3 upload script (private by default), one-time Google Cloud setup walkthrough, and the OAuth-Testing-mode + unverified-channel-length-limit gotchas hit during Volume 1's upload (2026-06-18)"
metadata: 
  node_type: memory
  type: project
  originSessionId: 217568e9-0c12-45ba-888a-1d427c1db5d6
---

PLAN.md Phase 7 closed out (2026-06-18): `src/music_channel/youtube_upload.py` uploads a
compiled mix to YouTube via the Data API v3. Lives in `.venv` (`google-api-python-client`,
`google-auth-httplib2`, `google-auth-oauthlib` installed there — no conflicts with the
existing torch/numpy pins, confirmed via `pip install --dry-run` first per project convention).

**Custom thumbnail — NOW PART OF THE FLOW (2026-06-22).** Always set the framed cover as the
custom thumbnail (YouTube samples ~1/4,1/2,3/4 through the video, NEVER frame 0, so an opening
static frame is NOT used). `youtube_upload.py --thumbnail <img>` → `thumbnails().set()` after the
insert; `run_full_flow._finish` now ALWAYS passes `--thumbnail <framed_cover>`. Best-effort: a
thumbnail failure is caught + logged, never loses the uploaded video. Needs a verified channel.

**`youtube_upload._prepare_thumbnail()` auto-makes it compliant** — so it can't fail the limits
again. The hard-won YouTube thumbnail rules:
- **2 MB cap.** A 4K `framed_cover.png` is ~5–6 MB → `thumbnails().set` fails `Media larger than:
  2097152`.
- **Formats: JPG / PNG / GIF / BMP only. WebP is REJECTED** (`HTTP 400 Media type 'image/webp' is
  not supported`, even at 458 KB).
- **CHOSEN STANDARD (CHANGED 2026-06-29, user): upload the thumbnail at NATIVE / 4K resolution,
  never pre-downscale to 720.** `_prepare_thumbnail` now **passes the source through unchanged** if
  it's a JPG/PNG already under 2 MB; only if it's too big (or a rejected format) does it re-encode a
  **full-res JPEG**, dropping quality (95→75) until it fits, with a half-size fallback as last resort.
  A 3840×2160 cover JPEG fits ~1.65 MB at q92. (Technical caveat: YouTube only SERVES up to 1280×720,
  so it stores/downscales the 4K anyway — but full-res upload is now the project standard regardless.)
  ⚠️ The OLD behavior (always downscale to a 1280×720 lossless PNG, `*_yt720.png`) was REPLACED.
- To fix an ALREADY-uploaded video's thumbnail WITHOUT re-uploading: reuse `get_credentials()` +
  `build("youtube","v3")` + `thumbnails().set(videoId=…, media_body=MediaFileUpload(jpg))` (the
  `youtube.upload` scope permits the thumbnail set, just NOT `videos.list/update` — see scope note).
- **SCOPE LIMIT (re-confirmed 2026-06-29):** `youtube.upload` can insert a video + set its thumbnail
  but **CANNOT edit an existing video's title/description/tags** (`videos.update` → 403 "insufficient
  authentication scopes"). Fixing the snippet of an already-uploaded video needs `youtube.force-ssl`
  (a one-time browser re-consent) — OR fix the two fields in Studio. So get the `.youtube.md` RIGHT
  before upload; back-filling text post-upload is not possible at the current scope.

**Audience / COPPA (2026-06-22):** `videos.insert` body now sets `status.selfDeclaredMadeForKids:
False` → every upload auto-declares **"Not made for kids"** (no manual Studio audience step). Can't
back-fill an existing video via API (needs `videos.update` = broader scope than `youtube.upload`);
set those in Studio. See [[cover-idle-composite]].

**Altered/synthetic-content disclosure (2026-06-24, flipped 2026-07-08 — Phase 6 T1):** `videos.insert`
body sets `status.containsSyntheticMedia` (the API field for YouTube's AI/altered-content disclosure,
added by the API 2024-10-30). **Default = `True`** on every upload — re-verified against YouTube's
official GenAI disclosure help page (support.google.com/youtube/answer/14328491), whose own examples
table lists **"AI generated music" as requiring disclosure as a standalone item**, independent of the
realistic-video examples (e.g. a real tennis match). Our anime cover art is unrealistic and exempt on
its own, but the AI-produced music on every track is not, so the upload as a whole discloses. The
original 2026-06-24 reasoning (animation/production-tool exemption covers everything) was **wrong**
and is superseded — do not revert to it. `--no-synthetic-media` flips it `False` only for an upload
with zero AI-generated audio (doesn't happen on this channel today).
Same back-fill limit as COPPA: existing videos need `videos.update` (broader scope than `youtube.upload`)
→ set in Studio for already-uploaded ones; this only auto-applies to NEW uploads.

## How it works

- `get_credentials()` — standard installed-app OAuth2 flow. First run: `InstalledAppFlow
  .from_client_secrets_file(client_secret.json).run_local_server(port=0)` opens the user's
  browser for one-time consent; the resulting `Credentials` are cached to `token.json`
  (`creds.to_json()`). Later runs reuse `token.json`; if it's expired but has a refresh
  token, refresh silently; if refresh itself fails (see Testing-mode note below), fall
  through to a fresh `run_local_server` flow rather than crashing.
- `parse_metadata()` — reads title/description/tags straight back out of `metadata.py`'s
  `<video>.youtube.md` sidecar (regex-splits on `^# (.+)$` headings) instead of taking them
  as separate flags, **so upload text can never drift from what `metadata.py` already
  generated and the user already reviewed**. Looks up the `Tags` block by prefix-match
  (`startswith("Tags")`) rather than the exact heading string, so minor wording tweaks in
  `metadata.py`'s heading don't silently break parsing.
- `upload()` — `videos.insert(part="snippet,status", ...)` with `MediaFileUpload(...,
  resumable=True)`, looping `request.next_chunk()` and printing progress — needed since mix
  videos are 250-350MB+.
- **`--privacy` defaults to `private`** — matches the user's standing instruction ("be sure
  the video is private, i need to review") from when Volume 1 was first being planned. Don't
  change this default without them explicitly asking.
- `client_secret.json` and `token.json` live at the **repo root** (`.gitignore` already had
  `client_secret*.json`/`token.json` patterns from the original PLAN.md scaffolding, before
  this script existed) — both contain credentials, never commit them. A stray
  `YOUTUBE_CLIENT_SECRET` placeholder in `.env` predates this script and is unused/dead; the
  real flow is the downloaded JSON file, not env vars.

## One-time Google Cloud setup (the user does this part — needs their own Google account)

1. console.cloud.google.com → create/select a project.
2. APIs & Services → Library → enable "YouTube Data API v3" (no billing account needed —
   this API is free, gated only by a 10,000 units/day quota, ~6 uploads/day at ~1600
   units/upload; see PLAN.md's "YouTube quota note").
3. APIs & Services → OAuth consent screen → User type **External** → add the user's own
   Google account (the one that owns `@subwavetracks`) under **Test users** → leave
   Publishing status at "Testing" (no need to verify/publish for personal single-channel use).
4. APIs & Services → Credentials → Create Credentials → OAuth client ID → Application type
   **must be "Desktop app"** (Web application would need a pre-registered redirect URI and
   break the local-server consent flow) → Download JSON → save as `client_secret.json` at
   the repo root.

## Gotchas actually hit during Volume 1's first upload (2026-06-18)

- **"Access blocked: subwavetracks has not completed the Google verification process"** —
  hit on the very first consent attempt. Root cause: the Google account used to sign in to
  the consent popup wasn't yet on the OAuth consent screen's **Test users** list. While the
  app is in "Testing" publishing status, *only* listed test users can complete consent —
  everyone else (including the developer's own account, if not explicitly added) gets this
  exact error. Fix: OAuth consent screen → Test users → add that exact account → Save, then
  retry. **How to apply:** if this error reappears (e.g. a different Google account, or a
  fresh project), check the test-user list before assuming anything else is broken.
- **Testing-mode refresh tokens expire after ~7 days** — not yet hit, but expected; the
  script's `get_credentials()` already handles it by catching the refresh failure and
  re-launching the browser flow, no manual `token.json` cleanup needed when it happens.
- Pasting the downloaded `client_secret.json` contents directly into chat (rather than just
  giving the file path) worked fine here since it's a Desktop-app client — those secrets
  aren't truly confidential per OAuth's native-app spec (RFC 8252), real protection is the
  consent screen + test-user gate, not secrecy of this value. Still, default to handing over
  a path next time rather than pasting credential contents.
- **First upload (`m0RuEl1J2Cs`) was rejected as "too big"** — the `videos.insert` API call
  itself succeeded (full resumable upload, 200 response with a video id), but the *channel*
  wasn't phone-verified yet, and unverified YouTube channels are capped at videos ≤15 minutes
  (Volume 1 is 42:01). The rejection only surfaces after YouTube's backend processing, not at
  the API-call level — `videos.insert` returning successfully is **not** proof the video will
  actually publish/process; for a >15min video, also confirm the channel is phone-verified
  (Studio → Settings → Channel → Feature eligibility) *before* uploading, not after. Fixed by
  the user verifying their account, then **re-running the exact same upload command** — this
  creates a brand-new video id (re-upload is always a fresh `insert`, never an update to the
  old one). The old stuck/rejected video isn't auto-deleted; `youtube.upload` scope can't read
  or delete it either (`videos.list`/`videos.delete` need a broader scope than `youtube.upload`
  alone — confirmed via a 403 "insufficient authentication scopes" probing this), so leftover
  rejected uploads need a manual delete in Studio if the user wants them gone.

## Result

First real upload attempt: Volume 1 (`Liquid_DnB_Mix_Vol1_Full.mp4`, 42:01, cover from
[[retro-cover-art-frame]]) → video id `m0RuEl1J2Cs` — **rejected post-upload, channel wasn't
verified** (see gotcha above). After the user verified their channel, re-ran the same upload
→ **`iJSY4hHJEvs`**, privacy=private.

**Re-uploaded 2026-06-18** after reworking Volume 1's cover art (right-side crop instead of
center, see [[image-gen-model-upgrade]]) and bumping video output to 2560×1440 → new video id
`CTlh_dCV59g`, privacy=private. The user said they'd delete the old `iJSY4hHJEvs` themselves
later. `m0RuEl1J2Cs` is the earlier dead/stuck one.

**Vol 1 REMADE 2026-06-20** (new pick-your-own tracklist via [[full-flow-orchestrator]] —
12 hand-picked tracks, sunbeam-led custom order, reused cover `cover_v3_v1_u0v_4_enhanced.png`,
flex-start tracklist + bottom footer + baseline-aligned numbers per [[retro-cover-art-frame]]).
Then re-cut: trimmed nocturne -12s and rebuilt GPU-FREE (cover=PIL, video=ffmpeg, metadata
`--llm none` so no QWOPUS load — the reviewed blurb was preserved by restoring it into the
youtube.md after, since `--llm none` writes a generic fallback blurb). Live Vol 1 was
`NvWhiKOvEOI` (private, 34:07).

**Vol 1 RE-UPLOADED at 4K 2026-06-21** — the user reported the 1440p upload "crushed" the WAV
audio; the fix is uploading at **4K (3840×2160)** because YouTube tiers audio quality by video
resolution (4K → high-bitrate Opus tier, vs the ~126k AAC tier for ≤1440p). Rebuilt GPU-free:
`cover_art.py` now renders the frame **natively at 4K** (`RENDER_SCALE=2`, see
[[retro-cover-art-frame]]) from the same 5376×3072 inner art; `video.py` defaults to 4K (see
[[video-stage-art-and-compile]]); nocturne got **+2s trailing silence** (`apad=pad_dur=2`) per
the user, so total is now **34:12** and the frame/metadata timestamps were regenerated to match
(metadata `--llm none` + blurb restore). **Current/live Vol 1 = `B8rLP5-55r4`** (private,
3840×2160, 34:12; user deletes the old one + flips public from their phone). Stale private
uploads still needing a MANUAL Studio delete (the `youtube.upload` scope can't): `NvWhiKOvEOI`
(the 1440p crushed-audio one this replaced), `I5coDMkqJb0` (pre-nocturne-trim Vol 1),
`ZgKWu_2P1Ds` (accidental DUPLICATE, see lesson below), `Pme0S8T7fwU` (botched old-layout build),
and the older `CTlh_dCV59g`/`iJSY4hHJEvs`/`m0RuEl1J2Cs`.

**Vol 1 ANIMATED + REMADE 2026-06-22** — full new Mira Vol 1: 14 hand-picked tracks (mostly
male `pendulum`/`chester` Pendulum-style forks + a couple instr/female), named one-word via
[[lmstudio-models-and-baker-llm]], reframed cover (`MIRA SOUND SERIES` tagline), and an **ANIMATED
idle cover** video (wind continuous + ~7 blinks/min + flirty wink/3min, static open) built by the
formalized `build_idle_video.py` (from the `_framed_idle2.py` throwaway, see [[cover-idle-composite]]).
**4K 3840×2160 H.265/HEVC** (matched `video.py`'s `libx265 -tag:v hvc1 -preset medium`, ~realtime
encode since mostly-static → 541 MB / 34:50). Tags were swapped from the dark Pendulum auto-tags to
on-brand calm liquid tags before upload (edit the `.youtube.md` sidecar). **Current/live Vol 1 =
`Suvebo62hRs`** (private). The user **renamed the previous `B8rLP5-55r4` to "Vol 0"** (so it's kept,
not a dupe). Custom thumbnail set via the 1280×720-JPEG downscale path (gotcha above).

**Vol 1 RE-MASTERED + RE-UPLOADED 2026-06-22** — applied the now-mandatory PRE-VIDEO mastering pass
(`HPF → limiter → loudnorm`, replacing the originals in `tracklist/`; see
[[mastering-removed-from-pipeline]]) to all 14 tracks, then rebuilt the SAME animated idle cover via
`build_idle_video.py` (only the audio changed — cover/animation/metadata were untouched on disk) and
re-uploaded. Title updated to **"Mira's Mix | Liquid Drum & Bass | Vol 1"** and a new Mira-voice
description blurb (edited straight into the `.youtube.md` sidecar). **Current/live Vol 1 =
`clNL4cGPL40`** (private, 4K 3840×2160 H.265, 34:50, 567 MB). The previous `Suvebo62hRs` is now a
stale dupe to delete in Studio. NOTE the **first upload attempt that day failed exit 1 with a
0-byte log** (block-buffered stdout never flushed before the error) — it errored BEFORE any `%`
progress printed, so it created NO video; the retry with `PYTHONUNBUFFERED=1` ran clean and printed
progress + the id. Reinforces the lesson below: empty log + exit ≠ a partial upload here *because*
no progress lines appeared, but always confirm before assuming.

**Vol 1 RE-MASTERED (de-resonance) + RE-UPLOADED PUBLIC 2026-06-23** — re-mastered all 14 tracks
with the NEW `master_tracklist.py` (multiband dynamic de-resonance + measured tone + −12 LUFS, the
ACE/SA3 sweeping-screech fix; replaced the weak HPF→limiter→loudnorm one-liner — see
[[mastering-removed-from-pipeline]]). Masters rendered to `tracklist_eq/` (originals in `tracklist/`
left untouched per user rule). `02 resonance` trimmed −8s + 3s fade → total now **34:41** (was 34:50),
so tracklist timestamps were recomputed and written into a new `.youtube.md` sidecar. Rebuilt the SAME
animated idle cover via `build_idle_video.py --songs tracklist_eq --out video/SubWaveTracks_Vol1_fixed.mp4`
(added optional `--songs`/`--out` args so it can read mastered copies without touching originals;
~38 min libx265 4K encode, 565 MB). **Uploaded PUBLIC** (user explicitly overrode the default-private
rule). **Current/live Vol 1 = `owMfgd3y3y0`** (PUBLIC, 4K 3840×2160 H.265, 34:41, custom thumbnail).
The previous `clNL4cGPL40` + `Suvebo62hRs` are now stale dupes to delete in Studio.

**LESSON — don't launch a second upload off a `wmic`/`tasklist` "no process" check
(2026-06-20).** A background `youtube_upload.py` (397 MB resumable, ~2 min) was still uploading,
but two `wmic process` checks returned 0 matches and its tee/output log was 0 bytes (Python
block-buffers stdout to a file), so it LOOKED dead — relaunching it created the duplicate
`ZgKWu_2P1Ds`. A resumable upload in flight will not always show up in a single process scan.
**How to apply:** to know if a harness background command is still running, WAIT for its
completion notification (or `Read` its `.output` after a real delay) — never infer "it's done"
from one negative `wmic`/`tasklist` + an empty buffered log, and never start a duplicate
outward-facing action (upload/post) on that inference. Run uploads with `PYTHONUNBUFFERED=1` so
progress actually lands in the log.
