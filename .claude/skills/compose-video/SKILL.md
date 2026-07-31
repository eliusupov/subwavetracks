---
name: compose-video
description: "Composite the MIX VIDEO (idle cover, 4K) and SHORTS (9:16, 60fps) from QC-passed clips + audio. Use after inspect-video passes. NOT QC (inspect-video); NOT salvage (salvage-clip); NOT rendering (animation-scout/fixer)."
disable-model-invocation: false
---

# Compose the videos (decide + assemble)

The compositor for **both** deliverables. Two jobs each: **DECIDE the composition** (which clip plays
when, per our guidelines) and **ASSEMBLE** it. Delegate the heavy mechanics to the owning tool — this
skill is the decision layer + the full-frame mix-video assembly.

## Inputs
- **Keeper clips** — every clip that passed `inspect-video`, **as-rendered OR after `salvage-clip`**
  (a trimmed/stitched clip that re-inspected to PASS is a keeper). Only PASS clips compose, never a FAIL.
- **Mastered tracklist** `output/<session>/tracklist/*.flac` (mix; legacy `.wav` also read) / the chosen track (Short).
- **The cover** (plain `COVER.png`) for the mix video.

---

## A. THE MIX VIDEO — full-frame idle cover
Full mix videos are **static** except the girl's idle (`CLAUDE.md`).

**The method: build ONE master idle loop, QC it once, then repeat it for the whole runtime.** Don't
author a 74-minute randomized schedule — that's wasteful and hard to QC. Compose a single short loop
from all the keepers, prove it's clean, then loop that one segment to fill the mix length.

**1. Build the master idle loop** (choreography + the validated idle motion set →
`docs/cover/docs/IDLE_ANIMATION.md`; the motion set is NOT fixed — read what the keepers do; the cover should
be **alive but near-static**):
- **Frame 1 = the cover photo** — the loop opens on the static cover still (`COVER.png`), then eases
  into motion, so the video starts on the clean hero.
- Concat the keepers into one seamless segment: base idle (boomerang-looped, `docs/ANIMATION.md`/
  `loopify.py`, no end-snap) with the one-shot beats (blink, foot/leg beat) sequenced in. **Make the
  loop seamless** (first frame ≈ last → it repeats with no pop): pingpong/boomerang or a short
  crossfade at the seam.
- Keep it a sensible length (tens of seconds, not the full mix) — long enough not to feel obviously
  repetitive, short enough to QC frame-by-frame.
- **ALWAYS run the realism pass — then keep whichever is better (standing rule, user 2026-06-29).**
  Raw Wan output plays too uniform/linear, peaks too fast, freezes dead, and ignores the environment.
  **Retime it with `python src/music_channel/shorts/retime_turn.py IN.mp4 OUT.mp4`** — the default for
  any one-way/reversible gesture needing a pingpong return; it does the whole arc-length/easing/
  bounce-settle method in one call, so never hand-roll an `ffmpeg -vf reverse` concat for time. **Then
  A/B the touched-up version against the ORIGINAL and ship the more realistic one** — if the touch-up
  didn't help, **say so and keep the original**. The pass is mandatory; *shipping* the edit is not — the
  gate is "more realistic wins." Reused source frames + interp add **no new distortion** (no re-render),
  but verify identity/face held with a frame strip anyway.
  **Craft reference — easing curves, weight, moving holds, gravity, and the 7-step retime method the
  script automates → `docs/ANIMATION_PRINCIPLES.md` (§7 the method, §2/§4/§5 the physics).**

**2. Composite full-frame — AT NATIVE RES FIRST.** Plain cover ⇒ **no window**; the whole frame IS the
girl (the windowed sub-rect overlay path was removed 2026-07-31). **Do NOT upscale yet** — build the master
loop at the keepers' own 720p, then: QC (3) → 60 fps (4) → 4K upscale (5) → *effect only if asked* (6) →
loop to length + audio (7) → brand intro (8). Upscaling is the expensive pass; it runs once, on the
short loop, only after it passes QC — never on the full-length video. **Default = the clean composite**
(no CRT/scanlines/vignette/overlay); layered effects are **opt-in** at step 6 (`CLAUDE.md`).

**3. QC THE MASTER LOOP — before looping or upscaling** (cheap to fix here, expensive after). Run
`inspect-video` on the single native loop vs the ask: motion present + reads, **no seam pop** at the
loop point (first frame ≈ last), opens on the cover still. Fix at native and re-QC until it PASSES.
**Only a PASS proceeds.** (Recompose-on-fail orchestration is the `video-compositor` agent's job.)

**4. NORMALIZE TO 60 FPS — once, on the QC-passed native loop.** **YouTube serves up to 60 fps — every
shipped video targets 60.** Do it HERE: *after* QC (never interpolate a loop that'll be re-composed) and
*before* the 4K upscale (looping to full length later keeps 60 fps for free with `-c:v copy`; never RIFE
the 74-min video). The helper **no-ops if already ≥60** (the realism retime emits 60), and RIFE-v4.6
hits the non-integer 24→60 exactly. **Capped at 60** — never deliver more.
```bash
python src/music_channel/interpolate.py master_loop.mp4 --fps 60 --intermediate   # --intermediate = mid-pipeline
```
**Shorts (§B) are already 60 fps** inside `clip_to_short.py` — no extra step there; keep `--fps ≤ 60`.

**5. Upscale the LOOP to native 4K — MANDATORY Real-ESRGAN, never a plain resize.** (Only on a
PASSED, 60 fps loop.) **Upscale the short master loop — NOT the full-length video**; it's identical
every repeat, so upscale it ONCE via the **`upscale-frames` skill** (`shorts/upscale_4k.py`,
Real-ESRGAN x4, anime6b). **A bare `ffmpeg scale=…:flags=lanczos` resize is NOT an acceptable substitute
for the deliverable** (right pixel count, 720p detail — shipped once by mistake 2026-07-02, the user
caught the softness; `docs/FULL_PROCESS.md` Stage 4). **Fill the frame, no crop:** Wan 720p is
1280×704 = 1.82:1 — scale straight to `3840:2160` (a ~2% stretch is invisible) rather than crop-to-fill
or letterbox. **Default = clean** (the 4K loop IS the finished video stream). NVENC/decode traps →
`docs/SHORTS_ANIMATION_PLAYBOOK.md` § Finishing an existing (wrong-aspect) clip → 9:16 4K master.

**6. (ON REQUEST ONLY) bake a layered effect — LAST, once, on the 4K loop.** CRT/scanlines, vignette,
grain, colour overlay are **opt-in, not a default and not banned** — apply one only when asked, and
**this is the stage**: a single overlay pass on the upscaled loop, after 5 and before the stream-loop (7).
Skip it for a clean deliverable (`CLAUDE.md`). **Bake recipe + why this stage →
`docs/cover/docs/IDLE_ANIMATION.md` § Scanlines go LAST.**

**7. Loop the 4K loop to length + audio** — one pass: `-stream_loop -1` with **`-c:v copy`** (already
H.265 60 fps, no 74-min re-encode) + the mastered audio crossfaded per the recipe below
(0.25 s equal-power crossfade, `-shortest`, timestamp loop) — don't re-derive it. Only the audio is
encoded (AAC 320k). Final = native 4K H.265 + AAC 320k @ 60 fps.

**8. Brand intro overlay — STANDARD on every mix video (NOT Shorts).** Burn the semi-transparent,
beat-synced `SUB WAVE TRACKS` wordmark over the FIRST ~12 s of the finished video (`brand_intro.py`,
default style `chroma_glitch`). Apply it **LAST, after the encode (step 7)** — same "effects come last"
rule as 6. **Spec, the constant-visibility regression guard, the rejected styles, and how to re-render
the alpha overlay per track → `docs/BRAND.md` § Brand intro overlay.** Short video → one pass;
long mix → overlay+re-encode only the ~15 s head, then `concat`-copy the untouched tail so you never
re-encode the full runtime:
```bash
# overlay onto the first ~12s of the finished 4K H.265 (short video / single: one pass)
ffmpeg -y -i final_4k.mp4 -i assets/branding/intro/chroma_glitch_4k.mov \
  -filter_complex "[0:v][1:v]overlay=0:0:eof_action=pass[v]" -map "[v]" -map 0:a \
  -c:v libx265 -tag:v hvc1 -preset medium -pix_fmt yuv420p10le -c:a copy final_4k_branded.mp4
```

---

## B. THE SHORTS (×3) — true 9:16
**Decide** per the Shorts guidelines, then **delegate to the `animate-dance-short` skill /
`clip_to_short.py`** (`.venv`, edit-not-re-render) — do NOT re-implement the editor here.
The end-to-end Shorts runbook (hero pool rules, scenario briefs, animate, caption, upload) is
**`docs/SHORTS_PROCESS.md`** — run it verbatim; this section is only the compositing decisions.

- **Decide:** which keeper hero, the motion treatment (dance for DnB; gentle/ambient for City Pop —
  writing/sway/look-up/CRT-flicker, NOT wind-up/thrust), which music section, and density.
- **Scenarios are CHARACTER-driven, NOT the video's genre/theme** — a Short scenario only has to fit the
  girl (her hobbies / everyday life, from `docs/characters/<name>.md`). Heroes are **fresh vertical gens**,
  rendered at 1080×1920 + HiDiffusion and downscaled to 720×1280 for Wan; 4 candidates per scenario.
  Full hero rules (season, SFW negative, token budget, green-clothes trap, `image-validator` gate) →
  `docs/SHORTS_PROCESS.md` Stage 2.
- **Music FIRST — it drives the comp** (`.claude/skills/pick-short-music/SKILL.md`): before building,
  run **`pick-short-music`** on the mix's **mastered tracklist** → the ad-worthy track + its beat-aligned
  hook (a Short is a teaser for the mix). Compose the Short **TO** that segment — **length = `dur_s`**,
  **loop seam on a downbeat**, vibe-matched — then mux it. A silent Short is NOT final.
- **Build:** `clip_to_short.py` interpolate→ease/sharp moves, off-beat humanization, 60 fps; render Wan
  at **TRUE 9:16**. QC the Short's motion at 720p first.
- **⭐ UPSCALE THE UNIQUE SOURCE CLIPS, THEN COMPOSE — never upscale the composed/extended timeline**
  (user 2026-07-04). 4K runs on the **CLIPS**, not the finished runtime:
  1. Take the QC-passed **unique keeper clips** (each ~65 frames at 704×1280).
  2. Per clip, ONCE: RIFE to 60 fps (`interpolate.py`) + Real-ESRGAN to 4K (`shorts/upscale_4k.py
     IN.mp4 OUT.mp4`, NVENC, anime6b). **A ~65-frame clip never truncates.**
  3. THEN compose the runtime from the **already-4K clips**: stretch/cut/tile/loop to `dur_s` on the
     beat grid and mux the picked music in one ffmpeg pass (`-c:v copy` where possible). That composed
     4K output **IS** the deliverable; there is NO separate "upscale the finished Short" pass.
  - **Holds for BOTH shapes** — a single clip looped to fill AND a **multi-clip CUT** (7 clips ≈ 455
    unique frames vs a 960-frame composed 16 s timeline — **upscale the 455, not the 960**). "Non-
    repeating runtime" is NOT a license to upscale the composed timeline: decompose it first. Only a
    genuinely continuous single render gets upscaled whole — rare.
  - **Why (wasted ESRGAN passes + `cv2.VideoCapture` silently truncating an HEVC timeline at ~456/960
    frames, no error), the H.264 transcode workaround and the mandatory `ffprobe -count_frames` check →
    `docs/SHORTS_ANIMATION_PLAYBOOK.md` § Finishing an existing (wrong-aspect) clip → 9:16 4K master.**
  - Motion design detail → `docs/SHORTS_ANIMATION_PLAYBOOK.md`, `docs/SHORTS_CAMERA_SCENARIOS.md`.
- Budget: **3 Shorts = 2h total** of clip render.

---

## Both: finish
- **Always H.265, 60 fps** — mix → `libx265 -tag:v hvc1 -pix_fmt yuv420p10le -r 60 -g 120`;
  Shorts 4K → `hevc_nvenc`. `libx264` only for throwaway native intermediates, never the delivered file.
  `ffprobe` the output (`codec_name=hevc`, `r_frame_rate=60/1`) before presenting.
  Gotcha: **libx265 has no `-tune stillimage`** (x264-only), so that still-image optimization is not
  available on the shipping path; libx265 also encodes slower than x264 — budget for it.
- **Layered effects = clean by default, opt-in on request** (`CLAUDE.md`) — the deliverable defaults to
  the clean composite; **never draw anything on top of the girl's picture** (no title text, no VOL badge,
  no gradient scrim, no vignette — see `.claude/skills/create-cover-art/SKILL.md`). But effects are
  **available when the user asks**: apply them at **step 6**, never refuse. The flow's job is to say
  *where* a requested effect goes, not to ban it.
- **`BUILD_LOG.md`** in the video/ (or shorts/) folder — tracks/durations, clips used + schedule roles,
  exact commands, output file, effect params, issues. Mandatory; it's how we re-render.
- **Housekeeping:** delete the idle track + loose scratch frames/PNGs only. **NEVER delete a rendered
  clip** (source keepers, RIFE'd 60fps versions, or 4K-upscaled .mp4s) — they cost real GPU time and Wan
  is seedless, so a lost take is unreproducible (`.claude/agents/animation-fixer.md`); keep the final mp4
  + BUILD_LOG + `.youtube.md` + every source/intermediate clip.
- **Do NOT upload** — present for review (`docs/FULL_PROCESS.md`).

Deep reference: `docs/cover/docs/IDLE_ANIMATION.md` (choreography + validated idle prompts + scanlines-last),
`docs/ANIMATION_PRINCIPLES.md` (realism/retime), `docs/BRAND.md` (brand intro), `docs/SHORTS_PROCESS.md`
(Shorts runbook), `animate-dance-short` (Short editor), `docs/ANIMATION.md`.
