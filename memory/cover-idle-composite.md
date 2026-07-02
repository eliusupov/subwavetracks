---
name: cover-idle-composite
description: "Alive-cover technique for videos — animate ONLY the retro frame's art window (frame/tracklist static) with a continuous boomerang-wind idle + blinks + occasional flirty wink; loopify.py boomerang; cover_art --tagline; custom YT thumbnail"
metadata:
  node_type: memory
  type: project
  originSessionId: 58c5c7c0-6373-4bad-b43f-a2e008a98cdb
---

The channel's **"alive cover"** for a video = the retro `cover_art.py` frame with **only its art
window animated** (frame, tracklist, title, branding stay perfectly static). **SHIPPED on Mira
Vol 1 2026-06-22** (`Suvebo62hRs`, see [[youtube-upload-pipeline]]). Now FORMALIZED into
**`src/music_channel/build_idle_video.py`** from the `output/anim_test/_framed_idle2.py` throwaway —
points at a session: `framed_cover.png` + the session's 4K idle clips (`animation/*_4k.mp4`) +
`tracklist/*.wav`. **Encodes to the channel standard 4K 3840×2160 H.265** (`libx265 -tag:v hvc1
-preset medium`, matching `video.py`); mostly-static frame ⇒ x265 runs ~realtime (~560 MB / 35 min),
NOT the hours a full-motion 4K medium encode would take. Reuses the existing 4K clips — no new Wan
gen. Delete the `_idle_work/` intermediate (~1.6 GB window track) after.

**How it composites (no GPU, pure ffmpeg):**
- Generate the framed cover once: `cover_art.py --art <still> --title ... --volume N --tagline
  "<GIRL> SOUND SERIES" --out framed_cover.png` (3840x2160). Window geometry is fixed:
  **win = (160, 160) size 2496x1840** (MARGIN+PAD=160; WIN 2496x1840; AR ~1.357).
- Build ONE continuous **window-track** (2496x1840) and overlay it at `overlay=160:160` over the
  static cover for the whole video. Each clip is cropped to the window AR keeping the RIGHT side
  (`crop=2930:2160:910:0,scale=2496:1840`) — identical crop for EVERY segment so there's no size
  "pop" between segments. The cover's own window content is fully covered (irrelevant).
- Audio = the songs `acrossfade`d (mirror video.py); `-shortest` trims video to audio length.

**The idle schedule (user spec, 2026-06-22), "final optimization" version:**
- **Wind plays continuously** — `wind_rand_1/2` clips, each a **boomerang loop** (forward+reverse,
  see [[cover-animation-wan]] / `loopify.py`) so it eases back to rest with no end-snap. No static
  rests in the final version (an earlier version held 2-3s static between loops).
- **Both-eyes BLINK ~7/min** — the `wink_flirty_1p0s_b` clip (the 2-eye one). Hit 7/min by playing
  **1-2 wind boomerangs between blinks** (avg 1.5 winds ≈ 8.6s/blink ≈ 7/min).
- **EYE-MOVEMENT / GAZE GLANCE every ~45 s** (`GAZE_EVERY`, user-added 2026-06-22) — the
  `eye_glance_4k` clip: eyes drift slightly to the side, then **our boomerang** (`loopify.py`, like
  wind) reverses it so the gaze eases back to center (there-and-back, no snap). This was the explicit
  "slightly moves her eyes and loop back via encoding our own from that" ask — loop closed in POST,
  not by Wan. Don't promise a specific side (Wan ignores left/right). **OPTIONAL** in
  `build_idle_video.py` (`HAS_GAZE = GAZE.exists()`) → old sessions fall back to wind+blink+wink.
- **One-eye FLIRTY WINK every 3 min** (`WINK_EVERY`) — the `wink_flirty_1p0s` clip, replaces a beat.
  **Priority when two beats are due: wink > gaze > blink.**
- Opens on a **single static frame** (clean cover at t=0) — but see thumbnail note below.
- Clip role reminder: `wink_flirty_1p0s` = ONE-eye flirty wink; `wink_flirty_1p0s_b` = BOTH-eyes
  blink (the regenerated seed-2000 one); `eye_glance` = gaze glance (boomeranged). Wind + gaze are
  boomeranged; winks/blinks stay one-shot. Prompt presets live in the `craft-motion-prompt` skill.

**THUMBNAIL — the 1-frame static start does NOT control the YT thumbnail** (YouTube auto-samples
~1/4,1/2,3/4 through the video, never frame 0). Use a **custom thumbnail = `framed_cover.png`**:
`youtube_upload.py --thumbnail framed_cover.png` (added 2026-06-22, calls `thumbnails().set()`
after upload, best-effort; needs the verified channel). See [[youtube-upload-pipeline]].

**Tagline = the GIRL names the series:** `cover_art.py --tagline "MIRA SOUND SERIES"` (param added
2026-06-22; default stays the generic constant so other genres/girls set their own). Convention
documented in the create-character skill + [[character-lora-pipeline]].

**Choreography brief (user, 2026-06-29) — `cover/docs/IDLE_ANIMATION.md`:** the idle motion set is
**not fixed** (the Vol 1 wind+blink+wink+gaze was specific to that still). For each new cover,
**ANALYZE THE IMAGE** and derive 2–3 short-to-medium motions that fit what's actually in frame, **+ a
blink always** (the easy universal one). E.g. `mira_crossed_7` (reclining, reading, socked foot) →
blink + page-flip + toe-wiggle + foot point/flex (ballerina extend-hold-relax). Principle: **opens on
the static cover for 1 frame, then the whole thing is alive but NEAR-STATIC** — small amplitude, MANY
little layered motions (good videography/choreography with what we have), because it's a music-mix
backdrop. Motion subtle→moderate only. **Bad/broken/off-character clip → remake it.** When this is
automated, the agent reads the still and invents the fitting motions itself.

**Render-time budget (user, 2026-06-29):** the whole idle/cover animation set = **1h TOTAL** of Wan
render across ALL takes incl. QC fails (~6 clips at ~10 min); 3 Shorts get a separate 2h budget. Size
motion count × takes × steps to fit. See [[render-time-budget]].

**Scanlines go LAST, after the animation (user, 2026-06-29) — win98/CRT covers:** the CRT scanlines
`cover_art.py` bakes into the still's picture are for the **static thumbnail only**. In the VIDEO the
animated window is overlaid ON the picture, so baked scanlines get hidden under the motion AND a fixed
line grid under a moving image shimmers/moirés. Correct order: (1) **animate from the SOURCE art**
(clean `mira_crossed_7.png`, NOT the framed/scanlined cover); (2) composite the animated window into a
frame whose **picture is un-scanlined** (add a `cover_art.py` toggle to skip the picture scanline pass
for the video-bg frame); (3) **apply the scanline pass over the composited video as the FINAL step**
(same `gap=10 width=2` coarse pass on the picture rect) so the girl moves UNDER consistent lines. Part
of remaining `build_idle_video.py` work; spec in `cover/docs/WIN98_PLAYER_COVER.md`. [[win98-now-playing-highlight]] [[video-static-only]]

Related: [[cover-animation-wan]] (boomerang/loopify rationale + "breathes slowly" prompt rule),
[[retro-cover-art-frame]] (the frame geometry), [[animated-cover-zoom-eq]] (the OTHER alive-cover
path — flat zoom + EQ baked into video.py; this windowed-idle is a distinct, richer approach).
