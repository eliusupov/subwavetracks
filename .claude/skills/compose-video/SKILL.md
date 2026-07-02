---
name: compose-video
description: The video compositor — from the QC-passed/salvaged keeper clips + mastered audio, DECIDE how to composite and then assemble any video deliverable per our guidelines: the full MIX VIDEO (full-frame idle cover, realism-touched-up motion, loop to mix length, crossfaded audio, 60 fps, 4K H.265, clean by default — layered effects only on request, applied LAST after the 4K upscale) AND the SHORTS (true 9:16, the clip_to_short toolbox, 60 fps, finish 4K). Use after clips pass inspect-video, to build the final videos. NOT QC (inspect-video); NOT salvage (salvage-clip); NOT the render itself (animation-scout / animation-fixer).
---

# Compose the videos (decide + assemble)

The compositor for **both** deliverables. Two jobs each: **DECIDE the composition** (which clip plays
when, per our guidelines) and **ASSEMBLE** it. Delegate the heavy mechanics to the owning tool — this
skill is the decision layer + the full-frame mix-video assembly.

## Inputs
- **Keeper clips** — every clip that passed `inspect-video`, **as-rendered OR after `salvage-clip`**
  (a trimmed/stitched clip that re-inspected to PASS is a keeper). Only PASS clips compose, never a FAIL.
- **Mastered tracklist** `output/<session>/tracklist/*.wav` (mix) / the chosen track (Short).
- **The cover** (plain `COVER.png`) for the mix video.

---

## A. THE MIX VIDEO — full-frame idle cover
Full mix videos are **static** except the girl's idle ([[video-static-only]]).

**The method: build ONE master idle loop, QC it once, then repeat it for the whole runtime.** Don't
author a 74-minute randomized schedule — that's wasteful and hard to QC. Compose a single short loop
from all the keepers, prove it's clean, then loop that one segment to fill the mix length.

**1. Build the master idle loop** ([[cover-idle-composite]] — motion set is NOT fixed; read what the
keepers do; the cover should be **alive but near-static**):
- **Frame 1 = the cover photo** — the loop opens on the static cover still (`COVER.png`), then eases
  into motion, so the video starts on the clean hero.
- Concat the keepers into one seamless segment: base idle (boomerang-looped, [[cover-animation-wan]]/
  `loopify.py`, no end-snap) with the one-shot beats (blink, foot/leg beat) sequenced in. **Make the
  loop seamless** (first frame ≈ last → it repeats with no pop): pingpong/boomerang or a short
  crossfade at the seam.
- Keep it a sensible length (tens of seconds, not the full mix) — long enough not to feel obviously
  repetitive, short enough to QC frame-by-frame.
- **ALWAYS run the realism pass — then keep whichever is better (standing rule, user 2026-06-29).**
  Every time you look at / analyze an animation clip, think through the motion principles
  (`docs/ANIMATION_PRINCIPLES.md`) and **touch it up toward realistic human motion**. Raw Wan output
  plays too uniform/linear, peaks too fast, freezes dead, and ignores the environment. Retime it to a
  real physical curve (see the method below). **Then A/B the touched-up version against the ORIGINAL
  and ship the more realistic one** — if the touch-up didn't help or made it worse, **say so and keep
  the original** (tell the user / note it for the compositor). The pass is mandatory; *shipping* the
  edit is not — the gate is "more realistic wins."
  - **Retiming a beat realistically — the frame-index-remap method (proven 2026-06-29, foot-stretch).**
    The robust, fully-controllable way to humanize a beat is to **re-sequence the clip's OWN frames by an
    eased index map** (decode → reorder → re-encode → `minterpolate` to 60fps), not fragile `setpts`
    expressions. Steps:
    1. **Measure the motion profile first** — region-cropped frame-diff (crop to the moving part, e.g.
       the feet; a global mean can't see a local beat). Find the rest pose, the apex, and where the
       source's own speed peaks. **Don't eyeball it.**
    2. **Design a smooth POSITION curve, map it to frames by arc-length.** Build one continuous
       `p(t)` = how-far-through-the-pose over output time (0=rest…1=apex), then look up the source frame
       for each `p` via arc-length (invert the cumulative frame-diff = *equal motion per step*). The
       arc-length map is a **pose lookup**, so the realism lives entirely in `p(t)` — and the source's
       own speed spikes can't ride through your easing (a snap survived a smootherstep until arc-length: 8.1→4.7).
    3. **Shape `p(t)` to the real physics, ASYMMETRICALLY — the cause picks the curve.** A
       stretch-and-release is NOT a symmetric boomerang: short clean rest → **organic eased reach**
       (slow-in/slow-out, single-peak speed — not a flat plateau) → **brief** hold → **accelerating
       gravity fall at FULL speed into the impact** (`p = 1−t²`; ~2–4× faster than the rise; do NOT fake
       a cushion before impact). Muscles ease; gravity accelerates.
    4. **Interact with the environment — bounce/settle off what it hits.** The surface decelerates the
       limb, it doesn't vanish into a soft stop: model the landing as **damped bounces off the couch**
       (decaying gravity parabolas `h·4t(1-t)`, e.g. heights 0.10 → 0.035) → settle. That follow-through
       is the weight tell. **Clean short holds beat twitchy "moving holds"** — a micro-oscillation drift
       at rest/apex reads robotic; a brief still hold (the gesture carries the life) reads clean.
    5. **Synthesize + loop.** Render each output frame by blending the two bracketing source frames
       (fast phases downsample → crisp; slow phases → tiny clean blend) at 60 fps — this *is* the
       interp, and avoids the ghost-wobble a blind `minterpolate` invents between near-identical frames.
       Loop rest→rest (pingpong symmetry: `frame i == frame N−i`), QC the seam diff + region profile.
    Reused source frames + interp introduce **no new distortion** (no re-render) — verify identity/face
    still held with a frame strip anyway. **Full craft reference (easing curves, weight, moving holds,
    gravity, the method steps) → `docs/ANIMATION_PRINCIPLES.md`.**

**2. Full-frame composite — AT NATIVE RES FIRST** (plain cover ⇒ **no window**; the whole frame IS the
girl — not a sub-rect overlay, that's the windowed `compile-video` path). **Do NOT upscale yet.** Build
the single master loop at the keepers' own resolution (720p), QC it (4a) → **interpolate to 60 fps (4a.5)**
→ upscale **the loop** to 4K (4b) → **(only if an effect was requested) bake it LAST on the 4K loop (4c)**
→ loop the 4K segment to length + mux audio (5). Upscaling is the expensive pass — do it once on the
short loop, only after it passes QC, never on the full-length video.
**Default = the clean composite** (no CRT/scanlines/vignette/overlay); layered effects are **opt-in**
and applied at 4c — see [[layered-effects-opt-in-applied-last]].

**4a. QC THE MASTER LOOP — before looping or upscaling** (cheap to fix here, expensive after). Run
`inspect-video` on the single native loop vs the ask: motion present + reads, **no seam pop** at the
loop point (first frame ≈ last), opens on the cover still. Fix the loop at native and re-QC until it
PASSES. **Only a PASS proceeds.** (The recompose-on-fail / best-of-3-takes orchestration is the
`video-compositor` agent's job — this skill just composes + gates.)

**4a.5. NORMALIZE TO 60 FPS — once, on the QC-passed native loop** (`src/music_channel/interpolate.py`,
RIFE-v4.6, torch-free). **YouTube serves up to 60 fps — every shipped video targets 60.** Do it HERE:
*after* QC (never interpolate a loop that'll be re-composed) and *before* the 4K upscale (interpolate the
few-second native loop once — looping it to the full mix length later keeps 60 fps for free with
`-c:v copy`; never RIFE the 74-min video). The realism retime (§A.1) already emits 60 fps, and the helper
**no-ops if the loop is already ≥60**, so this is safe whether the loop came from retimed beats (already
60) or raw 24 fps keepers (gets brought up). RIFE-v4.6 hits the non-integer 24→60 (×2.5) exactly; it's
**capped at 60** (never deliver more).
```bash
python src/music_channel/interpolate.py master_loop.mp4 --fps 60 --intermediate   # H.265 if it's the delivered file; --intermediate for mid-pipeline
```
**Shorts (§B) are already 60 fps** inside `clip_to_short.py` (`--fps 60`, 96 fps minterpolate frame bank) —
no extra step there; just keep `--fps ≤ 60`.

**4b. Upscale the LOOP to native 4K — MANDATORY Real-ESRGAN, never a plain resize.** (Only on a
PASSED, 60 fps loop.) **Upscale the short master loop — NOT the full-length video.** Upscaling 74 min
to 4K is enormously wasteful; the loop is identical every repeat, so upscale the few-second loop ONCE
to native 4K via the **`upscale-frames` skill** (`shorts/upscale_4k.py`, Real-ESRGAN x4, anime6b model —
genuinely adds per-frame detail) or its manual frame-loop fallback. **A bare `ffmpeg scale=…:flags=lanczos`
resize is NOT an acceptable substitute for the deliverable** — it's simple pixel interpolation with zero
AI sharpening, so a 1280×704 Wan render stretched to 3840×2160 this way LOOKS 4K (right pixel count) but
carries only 720p-native detail, smoothed. This shipped once (2026-07-02, Nadia Vol.1) and the user caught
it from the visible softness — always run the loop through `upscale-frames` before the final encode.
**Fill the frame, no crop:** if the loop's aspect ≠ 16:9 (Wan 720p = 1280×704 = 1.82:1), scale straight to
`3840:2160` (a ~2% stretch is invisible and fills the screen with zero crop/bars) rather than crop-to-fill
or letterbox — this framing choice is fine; it's the *upscale method*, not the aspect handling, that must
be Real-ESRGAN. **Default = clean** (the 4K loop IS the finished video stream — no effect baked).

**4c. (ON REQUEST ONLY) bake a layered effect — LAST, once, on the 4K loop.** Layered effects (CRT/
scanlines, vignette, grain, color overlay) are **opt-in, not a default and not banned** — apply one only
when the user asks, and **this is the stage**: a single overlay pass on the upscaled loop, *after* 4b and
*before* the stream-loop (5), so a baked grid sits correctly over the looping motion and the source clips
(which animated from the **clean** still) aren't double-affected. Example (CRT, params matching the cover):
```python
# bake a 4K scanline texture once, matching COVER.png's _scanlines(gap,alpha,width)
import sys; sys.path.insert(0,"src"); from PIL import Image; from music_channel.cover_art import _scanlines
ov=Image.new("RGBA",(3840,2160),(0,0,0,0)); _scanlines(ov, gap=10, alpha=69, width=2); ov.save("scan4k.png")
```
```bash
ffmpeg -i loop_4k.mp4 -i scan4k.png -filter_complex overlay=0:0 \
  -c:v libx265 -tag:v hvc1 -preset medium -pix_fmt yuv420p10le -r 60 -an loop_4k_fx.mp4
```
Skip this step entirely for a clean deliverable. See [[layered-effects-opt-in-applied-last]].

**5. Loop the finished 4K loop to length + audio** — repeat the clean 4K loop to the mix length and mux
the audio in ONE pass: `-stream_loop -1` the loop with **`-c:v copy`** (already H.265 60 fps — no 74-min
re-encode) + the mastered audio crossfaded per the `compile-video` recipe (0.25 s equal-power crossfade,
`-shortest`, timestamp loop). Don't re-derive it. The video stream is copied, only the audio is encoded
(AAC 320k) → the expensive 4K work was the one short upscale, not the full runtime. Final = native 4K
H.265 + AAC 320k @ 60 fps.

---

## B. THE SHORTS (×3) — true 9:16
**Decide** per the Shorts guidelines, then **delegate to the `animate-dance-short` skill /
`clip_to_short.py`** (`.venv`, edit-not-re-render) — do NOT re-implement the editor here.
- **Decide:** which keeper hero, the motion treatment (dance for DnB; gentle/ambient for City Pop —
  writing/sway/look-up/CRT-flicker, NOT wind-up/thrust), which music section, and density. Heroes are
  **fresh vertical gens** (1080×1920), separate from the cover pool ([[shorts-images-separate-from-cover]]).
- **Scenarios are CHARACTER-driven, NOT the video's genre/theme** — a Short scenario only has to fit
  the girl (her hobbies / everyday life / just-at-home, from her `characters/<name>.md` pastimes),
  independent of the volume's genre and cover. The mix's music just plays over her being herself.
- **Hero pool = 4 candidates per scenario** ([[cover-image-selection-loop]] — `--count 4`, seedless),
  then pick the best of the 4 to animate; re-roll a fresh 4 only if none fit.
- **Render heroes ONLY at 1080 vertical + HiDiffusion, then downscale to 720 vertical for Wan**
  ([[image-gen-1080-hidiffusion]]) — `gen_image.py --engine wai --character <name> --render-res
  1080x1920 --hidiffusion --count 4`; the chosen hero is downscaled to **720×1280** (Lanczos) as the
  `animate_cover.py --image` input (Wan's 9:16 spec). No low-res draft pool.
- **ALWAYS name every clothing color** — the LoRA defaults clothes to GREEN; an unnamed (or
  weakly-named) garment renders green ([[character-lora-pipeline]]).
- **Match the CURRENT season** ([[seasonal-alignment]]) — check today's date, theme the scene +
  wardrobe + light to it (summer = bright/airy/light clothes/greenery; no snow/turtlenecks in summer);
  put the season IN the prompt or WAI drifts off-season. SFW always ([[wai-sfw-negative]]).
- **Music FIRST — it drives the comp** ([[pick-short-music]]): before building, run the
  **`pick-short-music`** skill on the mix's **mastered tracklist** → the ad-worthy track + its
  beat-aligned hook segment (a Short is a teaser for the mix). Compose the Short **TO** that segment —
  **length = `dur_s`**, **loop seam on a downbeat**, vibe-matched — then mux it. A silent Short is NOT
  final.
- **Build:** `clip_to_short.py` interpolate→ease/sharp moves, off-beat humanization, 60 fps; render Wan
  at **TRUE 9:16**. **Edit, interpolate to 60 fps, mux the picked music, and QC the Short at 720p first;
  upscale to 4K only the FINISHED, QC-passed Short** — `shorts/upscale_4k.py` (NVENC) is the LAST step,
  once, on the locked deliverable (never a candidate/reject — same rule as the mix loop at 4b). Detail →
  `docs/SHORTS_ANIMATION_PLAYBOOK.md`, `docs/SHORTS_CAMERA_SCENARIOS.md`.
  - **"The finished Short" = the SHORT SOURCE CLIP(S), not the extended runtime** (confirmed bug,
    2026-07-02 — a Short built from ONE ~2.7s keeper looped ~6× to fill a 16s runtime got upscaled as
    the full 16s/960-frame timeline, running Real-ESRGAN over the same handful of unique frames 6
    times and stalling the GPU for nothing). Apply the **exact same rule as 4b**: if the Short's
    runtime is a single clip (or a few distinct clips) *repeated/looped* to reach `dur_s`, RIFE +
    Real-ESRGAN-upscale the short unique clip(s) ONCE at native length, THEN loop/tile the
    already-upscaled 4K clip to fill the runtime, THEN mux the music — never upscale a
    pre-extended/pre-looped timeline. Only upscale the genuinely full extended timeline when the
    content is truly non-repeating across the whole runtime (e.g. a dance Short's distinct
    beat-by-beat edits from `clip_to_short.py`, where no span is a literal repeat of another).
- Budget: **3 Shorts = 2h total** of clip render ([[render-time-budget]]).

---

## Both: finish
- **Always H.265, 60 fps** ([[video-always-h265]]) — every shipped video encodes HEVC (mix → `libx265
  -tag:v hvc1`; Shorts 4K → `hevc_nvenc`) **at 60 fps** (YouTube's max; mix loop normalized via
  `interpolate.py`/RIFE, Shorts already 60). `libx264` only for throwaway native intermediates, never
  the delivered file. `ffprobe` the output (`codec_name=hevc`, `r_frame_rate=60/1`) before presenting.
- **Layered effects = clean by default, opt-in on request** ([[layered-effects-opt-in-applied-last]]) —
  the deliverable defaults to the **clean composite** (no CRT/scanlines/vignette/grain/overlay baked
  unprompted; don't garnish the brand — [[dont-cover-the-cover-girl]]). But effects are **available when
  the user asks**: apply them at **step 4c** (the final overlay on the 4K loop), never refuse. The flow's
  job is to say *where* a requested effect goes, not to ban it.
- **`BUILD_LOG.md`** in the video/ (or shorts/) folder — tracks/durations, clips used + schedule roles,
  exact commands, output file, CRT params, issues. Mandatory; it's how we re-render.
- **Housekeeping:** delete the idle track, upscaled temps, scratch frames; keep the final mp4 + BUILD_LOG
  + `.youtube.md` + source clips.
- **Do NOT upload** — present for review ([[no-upload-until-user-reviews]]).

Deep reference: [[cover-idle-composite]] (choreography + scanlines-last), `compile-video` (mix audio/encode
mechanics + path traps), `animate-dance-short` (Short editor), `docs/ANIMATION.md`.
