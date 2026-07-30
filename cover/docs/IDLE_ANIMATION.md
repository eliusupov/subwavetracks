# Idle cover animation — bringing the cover still alive for the video

How the chosen cover still becomes the **looping background of the full-mix video**. This is the
*near-idle* path (NOT Shorts dance — that's `docs/SHORTS_ANIMATION_PLAYBOOK.md`). Technical knobs for the
Wan render live in [`../../docs/ANIMATION.md`](../../docs/ANIMATION.md); this doc is the **choreography brief**:
what to animate and how much.

## Guiding principle — it's a music video, so it must feel alive, but barely

- **First frame = the static cover.** The video opens on exactly the cover still (one held frame),
  then everything breathes. Viewers should recognize the cover, then notice it's alive.
- **Near-static, but never frozen.** Small amplitude, *many* little motions — not one big move. Good
  **videography + choreography with what we have**: layer several subtle loops so the frame is always
  gently moving without any single motion drawing the eye. It's a mix backdrop, not a performance.
- **Motion is subtle→moderate ONLY** (Wan hard limit — aggressive distorts at the peak).
- **If a clip is bad / broken / off-character / doesn't fit → remake it.** Animations are cheap to
  reject; a broken loop poisons the whole video.

## How to choose the motions: ANALYZE THE IMAGE FIRST

There's no fixed motion list — **read the specific cover** and derive 2–3 short-to-medium animations
that *fit what's actually in frame*, plus a blink. Next time this runs automatically, the agent does
exactly this: look at the still, inventory what can plausibly move, pick motions that suit the pose +
the girl's personality/flirtiness level.

**Always include:**
- **Blink** — the easy, universal one. 1 every ~3–4 s, occasionally a double. Costs nothing, instantly
  reads as alive.

**Then derive from what's in the image, e.g.:**
- Holding a **book** → slow **page flip**, eyes drift down the page and back.
- **Bare foot / toes in frame** (e.g. crossed legs, socks) → **toe wiggle**, or a **foot point/flex**
  like a ballerina (extend → hold → relax back). *(These are examples to teach the pattern — the foot
  is just what `mira_crossed_7` happens to show; pick whatever the image actually gives you.)*
- Hair / loose fabric → faint **breeze sway**; chest → gentle **breathing** rise-fall.
- Eyes → occasional **gaze glance** off and back; per her flirtiness, a rare slow **blink/half-smile**.
- Ambient props (lamp glow, screen flicker, steam) → slow **flicker/drift** in the background only.

Each motion is its own subtle loop; the composite layers them (different periods so they don't sync).
Mostly looking-at-viewer/soft — this is idle, not a routine.

## Worked example — Mira Vol 1 cover (`mira_crossed_7`)

Reclining on the sofa, crossed legs, white knee-socks, reading. Derived near-idle set:
1. **Blink** (always).
2. **Page flip** — she turns a page, eyes follow down and back.
3. **Toe wiggle** — small toe movement in the socked foot.
4. **Foot point/flex** — ballerina-style extend → hold → relax (medium length; the showiest of the set,
   still subtle).

→ render each via `animate_cover.py` (Wan 2.2 TI2V-5B, subtle motion prompts), 4K-upscale, drop into
`<session>/animation/` for `build_idle_video.py` to layer + loop.

## Pipeline place

Cover frame (`cover_art.py`) → **idle animation (this doc)** → `build_idle_video.py` composites the
animated frame into the static mix video.

## Composite mechanics (`build_idle_video.py`, no GPU — pure ffmpeg)

Only the frame's **art window** moves; frame, tracklist, title, branding stay perfectly static.

- **Window geometry is fixed:** `win = (160, 160)`, size **2496×1840** (MARGIN+PAD=160, AR ≈1.357) on
  the 3840×2160 `framed_cover.png`. Build ONE continuous 2496×1840 window-track and overlay it at
  `overlay=160:160` for the whole video. Every segment uses the **identical** crop
  (`crop=2930:2160:910:0,scale=2496:1840`, keeping the RIGHT side) so there's no size "pop" between
  segments. Audio = the songs `acrossfade`d, `-shortest` trims video to audio.
- Delete the `_idle_work/` intermediate (~1.6 GB window track) after the encode.

### Idle schedule (Vol 1 reference set — wind + blink + gaze + wink)

- **Wind plays continuously** — boomerang loops (`loopify.py`: forward+reverse) so it eases back to
  rest with no end-snap. No static rests.
- **Both-eyes BLINK ~7/min** — hit it by playing **1–2 wind boomerangs between blinks** (avg 1.5
  winds ≈ 8.6 s/blink ≈ 7/min).
- **Gaze glance every ~45 s** (`GAZE_EVERY`) — eyes drift to the side, boomeranged so the gaze eases
  back to center. Loop is closed in POST, not by Wan; don't promise a specific side (Wan ignores
  left/right). Optional (`HAS_GAZE`) — old sessions fall back to wind+blink+wink.
- **One-eye flirty WINK every 3 min** (`WINK_EVERY`), replaces a beat.
- **Priority when two beats are due: wink > gaze > blink.**
- Clip roles: `wink_flirty_1p0s` = ONE-eye wink; `wink_flirty_1p0s_b` = BOTH-eyes blink;
  `eye_glance` = gaze. Wind + gaze are boomeranged; winks/blinks stay one-shot.

### Scanlines go LAST (win98/CRT covers)

The scanlines `cover_art.py` bakes into the still are for the **static thumbnail only**. In the video
the animated window sits ON the picture, so baked lines get hidden under motion AND a fixed grid under
a moving image shimmers/moirés. Correct order: (1) animate from the **clean SOURCE art**, not the
framed/scanlined cover; (2) composite into a frame whose picture is **un-scanlined**; (3) apply the
scanline pass (`gap=10 width=2`, picture rect) over the composited video as the FINAL step. Spec in
[`WIN98_PLAYER_COVER.md`](WIN98_PLAYER_COVER.md).

### Thumbnail

The 1-frame static start does **not** control the YouTube thumbnail — YT auto-samples ~1/4, 1/2, 3/4
through the video, never frame 0. Set a custom one:
`youtube_upload.py --thumbnail framed_cover.png` (best-effort; needs the verified channel).
