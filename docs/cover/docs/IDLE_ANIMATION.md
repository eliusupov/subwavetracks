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
- **If a clip is bad / broken / off-character / doesn't fit → DROP it** (salvage by trim/stitch
  first if it's a near-miss). A broken loop poisons the whole video — but **animations are NOT cheap
  to reject**: that stills-era line was the exact regression logged in
  `.claude/agents/animation-fixer.md`. **No re-rolls after the initial render batch** (user policy
  2026-07-02) — Wan is seedless and a re-render costs ~10 min of the 2 h budget.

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

## Validated idle motion prompts (VALIDATED 2026-06-22 — use these verbatim)

Moved here from the `craft-motion-prompt` skill 2026-07-31; that skill and
`.claude/skills/create-cover-animation/SKILL.md` point here. Use these exact prompt shapes:

- **Wind / "alive"** — *"A gentle breeze drifts through the scene: her hair and the fabric of her
  clothing sway slightly and slowly, and **her chest jiggles gently with the wind**. She stays
  completely still and does not move from her position; her pose and body do not change; **her eyes do
  NOT move and her face does not change** — only her hair, clothes and chest move. Fixed locked camera,
  stable composition, no camera motion."* (chest jiggle replaced the old "breathes slowly"; eyes/face
  MUST be locked out — they drifted otherwise.)
- **Blink (both eyes)** — *"She blinks slowly and naturally with both eyes, then her eyes stay open. She
  stays completely still; body, head and pose do not change; only her eyelids move. Soft natural
  expression, fixed locked camera, no other movement."* — validated for the **1 s / 25f cover-idle**; on
  a longer Short beat (65f) this soft wording renders frozen — strengthen to a definite verb ("her
  eyelids **clearly and visibly** close fully then open, once") per the anti-frozen rule in
  `docs/ANIMATION.md` § The FROZEN clip.
- **Flirty wink (one eye)** — *"She gives a single slow, flirty wink: one eye closes slowly and
  playfully, holds a beat, then opens, with a soft flirty smile. Only her eyelid moves; body, head and
  pose do not change. Alluring, playful, fixed locked camera, no other movement."*
- **Eye-movement / gaze glance (boomeranged)** — *"She slowly shifts her gaze to the side, her eyes
  drifting gently and naturally as if glancing at something nearby, while her head, body, pose and
  expression stay completely still. Only her eyes move — her face, head, hair and shoulders do not
  change. Slow, subtle, smooth eye movement, fixed locked camera, no other movement."* This is the one
  facial beat that is ALSO boomerang-looped: the raw Wan clip drifts the eyes to one side and
  `loopify.py` reverses it so the gaze eases back to center (a there-and-back glance, no snap) — same
  trick as wind, **not** a re-generation to close the loop. **Don't promise a specific side** (Wan
  ignores left/right — let it pick). Renders well at **~1.5 s (37f)**.

Winks/blinks render best at **1.0 s (25f)**, wind and the gaze glance at **~1.5–2.5 s**. **Wind and the
gaze glance are boomerang-looped** (`loopify.py`) so they ease back to rest; **winks/blinks stay
one-shot** (a reversed wink/blink reads wrong). All are **upscaled in post**
(`.claude/skills/upscale-frames/SKILL.md`) — don't try to make Wan close the loop. Generate **4–6
variants** so the user can pick.

**Flirtiness scales to her sheet.** The flirty wink + soft gaze glance are the **subtle** end (right for
a calm "comfort" girl like Mira); a bolder girl could justify a more playful look-back or a teasing
over-the-shoulder beat. Never push past her documented `### Flirtiness` level in `docs/characters/<name>.md`,
and keep the hard motion constraints (hands down, subtle ≫ big, locked frame) regardless — flirtiness
lives in the *gaze/smile*, not in big gestures.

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
- **60 fps / 10-bit, same standard as `compose-video` §A:** each short segment is RIFE'd 24→60
  (`interpolate.py`) *before* the concat — never interpolate the full-length window track — and the
  delivery encode is `libx265 -tag:v hvc1 -pix_fmt yuv420p10le -r 60 -g 120`.
- Delete the `_idle_work/` intermediate (~1.6 GB window track) after the encode — by hand; the script
  does not clean up.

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

**Baking the pass on a full-frame 4K loop** (the `compose-video` §A step 4c stage — on request only,
after the 4K upscale and before the stream-loop to length, so the grid sits over the looping motion and
the source clips, which animated from the clean still, aren't double-affected):

```python
# bake a 4K scanline texture once, matching COVER.png's _scanlines(gap,alpha,width)
import sys; sys.path.insert(0,"src"); from PIL import Image; from music_channel.cover_art import _scanlines
ov=Image.new("RGBA",(3840,2160),(0,0,0,0)); _scanlines(ov, gap=10, alpha=69, width=2); ov.save("scan4k.png")
```
```bash
ffmpeg -i loop_4k.mp4 -i scan4k.png -filter_complex overlay=0:0 \
  -c:v libx265 -tag:v hvc1 -preset medium -pix_fmt yuv420p10le -r 60 -an loop_4k_fx.mp4
```

Same shape works for any other layered effect (vignette, grain, colour overlay) — one overlay pass, at
that one stage. Skip entirely for a clean deliverable (the default).

### Thumbnail

The 1-frame static start does **not** control the YouTube thumbnail — YT auto-samples ~1/4, 1/2, 3/4
through the video, never frame 0. Set a custom one:
`youtube_upload.py --thumbnail framed_cover.png` (best-effort; needs the verified channel).
