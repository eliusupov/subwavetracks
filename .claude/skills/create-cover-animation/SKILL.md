---
name: create-cover-animation
description: Build the channel's "alive cover" — animate ONLY the retro cover frame's art window (frame/tracklist stay static) with a continuous boomerang-wind idle + ~7 blinks/min + an occasional flirty wink. Generates 4–6 candidate Wan clips for the USER to pick, then loopifies + upscales + composites. Use when the user wants an animated/living cover, to animate Mira on a cover, or to add cover motion to a mix video. NOT plain still cover art (create-cover-art) and NOT the flat zoom+EQ look (that's baked into video.py).
---

# Create an alive cover (animated window over the static frame)

The retro `cover_art.py` frame with **only its art window animated** — the frame, tracklist, title
and branding stay perfectly static while the cover girl idles (wind, blinks, a flirty wink). The
USER picks the clips by eye (like picking songs), so this skill **generates candidates and stops
for their choice**, then assembles. Validated end-to-end 2026-06-22 on the Mira beach cover. Full
background: the `cover-idle-composite` + `cover-animation-wan` memories.

## Hard rules (user)

- **The user PICKS the animations** — generate **4–6 candidates per idle type** and let them choose
  (don't auto-select). Same as picking songs / cover stills.
- **The pipeline is non-blocking**: if the user hasn't picked yet, keep doing other work and the
  other parts; ask for the pick but continue. Build the parts separately.

## The four idle clips (roles)

Animate the SAME cover image into four short Wan loops (use `craft-motion-prompt`'s validated
presets — wind has the **"chest jiggles gently with the wind, eyes do NOT move"** cue):
- **Wind** (~2.5 s, boomerang) — hair + clothing sway + chest jiggle. Plays continuously.
- **Blink** (~1.0 s, one-shot) — both eyes, slow natural. ~7×/min.
- **Eye-movement / gaze glance** (~1.5 s, boomerang) — eyes drift slightly to the side; `loopify.py`
  reverses it so the gaze eases back to center (there-and-back glance). **Every ~45 s.** Loop closed
  by OUR boomerang, not by Wan — the same trick as wind. (Don't promise a specific side.)
- **Flirty wink** (~1.0 s, one-shot) — one eye, playful. Every ~3 min.

## Process

### 1. Generate candidates (Wan 2.2 5B) — for the user to PICK
`animate_cover.py` (`.venv`, base 5B @ 50 steps, see `cover-animation-wan` for VRAM/quant). Render
**4–6 variants of each idle** (random seeds) from the cover image; ~5–6 min/clip. Surface them
(filmstrips, since mp4s can't be viewed inline) and **stop for the user's pick**. Run detached/bg as
needed; relay progress. (Winks "work great at 1.0 s"; wind 2.5 s is comfortable on int8.)

### 2. Loopify (boomerang) — close the loop in POST, not at generation
Raw Wan clips don't close the loop (first-vs-last diff ~6.5 → a jarring end-snap). **`loopify.py
<in> <out>`** makes a forward+reverse pendulum loop (eases back to rest, no snap) in seconds of CPU
ffmpeg — far cheaper + more reliable than re-generating. Loopify the **wind** clips **and the
gaze-glance clip** (eyes drift out → the boomerang eases them back to center — exactly the "loop
back by encoding our own" the user asked for). Keep **winks/blinks one-shot** (a reversed wink/blink
reads wrong).

### 3. Upscale to 4K — `upscale-frames` skill
Each picked clip → 4K via the `upscale-frames` skill (`art.py --upscale-batch 2`, then reassemble +
delete frames). The cover frame is native 4K so the window content must be too.

### 4. Composite into the cover frame's window
Generate the framed cover once: `cover_art.py --art <cover_still> --title "<mix>" --volume N
--tagline "<GIRL> SOUND SERIES" --out framed_cover.png`. **Window geometry is fixed: overlay at
(160,160), size 2496×1840** (the art window). Build ONE continuous **window-track** and overlay it
there for the whole video; the frame stays static.
- **Crop every clip to the window AR keeping the RIGHT side** (`crop=2930:2160:910:0,scale=2496:1840`)
  — identical crop for EVERY segment so there's no size "pop".
- **Idle schedule** (the "final" version, user spec): wind plays continuously (boomerangs back-to-back,
  NO static rests); insert **1–2 wind boomerangs between facial beats**; the facial beat is normally a
  **blink** (~7/min), becomes a **gaze glance every ~45 s** (`GAZE_EVERY`), and a **flirty wink every
  3 min** (`WINK_EVERY`; wink wins if both are due); open on a **single static frame** (clean cover at
  t=0). The gaze clip is the 4K boomeranged `animation/eye_glance_4k.mp4` — `build_idle_video.py`
  builds it like wind and falls back to wind+blink+wink if the file is absent.
- Mux the crossfaded song audio (mirror `video.py`'s acrossfade); `-shortest` to the audio length.
Use the production builder **`build_idle_video.py`** (repo root, formalized from the
`output/anim_test/_framed_idle2.py` throwaway): points at a session (`framed_cover.png` +
`animation/*_4k.mp4` + `tracklist/*.wav`), encodes 4K H.265 (`libx265 -tag:v hvc1 -preset medium`,
matching `video.py`), deletes the `_idle_work/` intermediate after. Shipped on Vol 1 (`Suvebo62hRs`).

### 5. Thumbnail
The 1-frame static start does NOT control the YouTube thumbnail (YT samples ~¼/½/¾, never frame 0).
Set a **custom thumbnail = `framed_cover.png`**: `youtube_upload.py --thumbnail framed_cover.png`.

## Clean up intermediates at every stage (user rule)

These stages generate **gigabytes** of cache — delete it as you go, keep only deliverables:
- After upscaling, delete the extracted/upscaled **frame dirs** (a 60-frame clip ≈ 2.5 GB of PNGs).
- After compositing, delete the **window-track working dir** (per-segment clips, `window_track.mp4`,
  `rest.png`, `list.txt`) and the **stage logs**.
- Keep only: the final composited video, `framed_cover.png`, the source/4K idle clips, and the one
  builder script if a skill references it. (This session a single run left 2.8 GB of cache.)

## Notes
- No new venv — all `.venv` + ffmpeg.
- Clip role reminder: `wink_flirty_1p0s` = ONE-eye wink; `wink_flirty_1p0s_b` = BOTH-eyes blink;
  `eye_glance` = gaze glance (eyes drift to the side; boomeranged → eases back to center).
- Related skills: `craft-motion-prompt` (the prompts), `upscale-frames` (the 4K pass),
  `create-cover-art` (the still + frame), `character-scenarios` (generating the cover image itself).
