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
animated frame into the static mix video. See [[cover-idle-composite]] for the window-geometry +
loopify boomerang mechanics.
