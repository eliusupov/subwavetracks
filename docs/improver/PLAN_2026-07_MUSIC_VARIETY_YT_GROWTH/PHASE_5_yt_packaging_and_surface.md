# PHASE 5 — Packaging (CTR) + channel surface (playlists, end screens, chapters)

Status: DONE (2026-07-08) — code + docs landed; OAuth re-consent to the full `youtube` scope done
(user, same day) and the live playlist round-trip verified (created playlist, added 4ZyVj533Fmk,
confirmed via API — note ~seconds of read-after-write lag on playlistItems.list — deleted playlist).
Remaining user step: check Test & Compare eligibility in Studio at next upload.
Depends on: Phase 4 (titles/metadata land first so packaging tests measure the new baseline).

## Goal
Raise CTR within brand rules (thumbnail A/B of clean girl renders) and build the session-time
surface a music channel lives on: playlists, end screens, working chapters.

## Brand constraints (binding)
- The thumbnail IS the clean full girl image — NO text, badges, scrims, overlays on her, ever
  (`dont-cover-the-cover-girl` memory). Variation comes from DIFFERENT RENDERS, not decoration.
- Read her character sheet (`docs/characters/<name>.md`) before any render; use
  `gen_image.py --engine wai --character <name>` (her locked recipe), never bare `art.py`.

## Tasks

### T1 — Thumbnail A/B via YouTube Studio "Test & Compare"
1. Write the per-volume procedure into `docs/FULL_PROCESS.md` Stage 6 (a short subsection):
   - At cover-selection time (the existing 4-candidate pool loop,
     `cover-image-selection-loop` memory), keep the TOP 3 candidates instead of only the winner —
     they become the A/B variants (zero extra GPU cost; the pool already exists).
   - Variant guidance: the 3 should differ on ONE axis each where possible — framing closeness
     (face-forward vs full scene), expression, background color contrast (thumb readability at
     postage-stamp size; bright-vs-dark separation wins clicks).
   - After upload, in Studio → video → Thumbnail → "Test & compare", load all 3; let it run to a
     verdict (YouTube needs ~2 weeks of impressions); record the winner + axis in `GROWTH_LOG.md`
     (Phase 6).
   - API cannot do this — it is a manual Studio step on the user's review pass; the agent's job is
     to STAGE the 3 files (e.g. `output/<ts>/thumbs/thumb_a.png|thumb_b.png|thumb_c.png`, each
     under YouTube's 2 MB thumbnail cap — downscale the 4K girl render to 1280×720 with ffmpeg).
2. One-time: verify the channel is eligible for Test & Compare (Studio → feature availability);
   if not, fall back to sequential thumbnail swaps logged per-volume (same log, weaker signal).

### T2 — Playlists (auto-add every upload)
1. Check the OAuth token scope first: `token.json` was minted for upload
   (`youtube.upload` scope does NOT cover playlist writes — playlists need
   `https://www.googleapis.com/auth/youtube`). If scope is missing, document the one-time
   re-consent step (delete `token.json`, broaden the scope constant in
   `src/music_channel/youtube_upload.py`, re-run auth) and DO IT with the user present (browser
   consent is interactive; suggest `! python src/music_channel/youtube_upload.py --auth-only` or
   the equivalent existing entry point).
2. Extend `youtube_upload.py` (no new script): `--playlists "<name1>,<name2>"` — for each name,
   find-or-create the playlist (`playlists.list(mine=true)` → `playlists.insert`), then
   `playlistItems.insert` the uploaded video. Playlists created public with a keyword description.
3. Playlist scheme (create as uploads happen, not all upfront):
   - Per girl+genre series: `Mira's Liquid DnB Mixes` (series = repeat-viewer signal),
   - Per use-case: `Music for Late Night Focus`, `Night Drive Mixes`, `Study & Deep Work Mixes`,
   - Per genre: `Liquid Drum & Bass Mixes`, `City Pop Mixes`, `Melodic Techno Mixes`.
   Map each genre → its playlists in the `youtube-metadata` skill so the agent passes the right
   `--playlists` value per upload.
4. Verify with one real (private) video already on the channel: add it to a test playlist, confirm
   in Studio, then delete the test playlist.

### T3 — End screens + cards + pinned comment (manual Studio checklist)
The API cannot set end screens/cards. Add a short "after publish" checklist to
`docs/FULL_PROCESS.md` Stage 6:
1. End screen (last 20s): 1 element → "Best for viewer" video (or the previous volume) + 1 element
   → the girl's series playlist. The outro of our mix videos is static cover — no layout conflict.
2. Card at ~40% duration → the series playlist.
3. Pinned comment in her voice: one line + a question that invites replies (comments are an
   engagement signal), e.g. asking which track to extend next volume. The agent drafts it with the
   metadata (add to the `youtube-metadata` skill output as a `pinned_comment:` block); the user
   pastes it on publish.

### T4 — Verify chapters render
1. Check `metadata.py` tracklist output: YouTube chapters require the FIRST timestamp to be
   `00:00` and ≥3 chapters. Inspect `build_tracklist` (`src/music_channel/metadata.py:110`) output
   on a real session folder; confirm format `MM:SS <name>` starting at `00:00`.
2. If it already complies (likely), just confirm on one published video that chapter segments
   appear on the progress bar; if not, fix the first-timestamp offset in `build_tracklist`.

## Verification
- 3 staged thumbnail variants exist for the next volume, each ≤2 MB, 1280×720.
- One test playlist round-trip via the extended `youtube_upload.py` succeeds.
- FULL_PROCESS Stage 6 contains the Test & Compare + end-screen/pin checklist.
- A published video shows working chapters.

## Success criteria
- Next volume ships with: 3 A/B thumbnails staged, auto-added to ≥2 playlists, checklist done,
  chapters live. CTR + verdicts start accumulating in `GROWTH_LOG.md`.
