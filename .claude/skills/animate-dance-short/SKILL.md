---
name: animate-dance-short
description: Turn ONE short Wan clip into a full-length dancing Short by editing, not re-rendering (clip_to_short.py). Use to stretch a tiny clip to 15-60s. NOT generating the clip (animation-scout / animation-fixer); NOT the cover frame (create-cover-animation).
disable-model-invocation: false
---

# Clip → alive dancing Short

Manufacture length and life out of a clip we already have. One tiny Wan clip (~2.7 s, ~65 frames)
becomes a 15–60 s Short where the character reads as **genuinely dancing** — believable, seamless,
human, on the music. Locked 2026-06-24 on Mira (`selfie8_07_0`), "my-call @30%", 60 fps.

**Read `docs/SHORTS_ANIMATION_PLAYBOOK.md` first** — it holds every technique, number, and the *why*.
Tool: `src/music_channel/clip_to_short.py`. Pure ffmpeg/ffprobe + librosa (for the audio pick); CPU.

## One command (reproduces the locked recipe)

```bash
PY=D:/ai-music/.venv/Scripts/python.exe
$PY src/music_channel/clip_to_short.py \
    --clip output/.../selfie8_07_0.mp4 \
    --track "output/.../10 current [...].wav" \
    --out  output/.../mira_dance_short.mp4
```

Defaults = the locked file: 15 s, **60 fps**, density **30**, **mycall** phrasing, **1.0×**,
**pushin** camera, 864×1280. ⚠️ **864×1280 is the 27:40 SOURCE aspect of the legacy Wan clips, NOT
9:16** — it is the default only so an existing clip is neither cropped nor stretched. For a
true-9:16 deliverable pass **`--width 720 --height 1280`**: the camera pass cover-CROPS
(`force_original_aspect_ratio=increase` + `crop`), so the wide source is centre-cropped, never
squashed (check the widest pose for a clipped hand). Knobs: `--duration --fps --density
{0,20,25,30,40} --sequence {mycall,random} --seed --speed --camera {pushin,drift,none} --drift-px
--push-in --interp-mode {blend,mci} --audio-start {auto,SEC} --keep-work`.

## The five ideas that make it work (don't break these)

1. **Interpolate BEFORE you speed up.** Raw clip → 96 fps (`minterpolate`) is the frame bank that
   keeps fast motion smooth. **Mode follows the CLIP's motion** (`--interp-mode`, playbook rule):
   slow clip → `blend` (the default, safe on Wan, never warps); fast/dynamic clip → `mci` (sharper —
   blend ghosts a double image on fast motion, most visible when a fast move is then lingered on).
2. **Move = ease-in → slow bloom OUT → accelerating SHARP thrust IN → hard stop ("hit").** The
   *sharp finish* (velocity peaks right before the end) is what makes motion read as powerful, not
   floaty. The ease-in smooths the seam from the previous move. Forward ≠ reverse (no robotic mirror).
3. **Off-beat humanity:** durations off the beat grid + "lazy" move variants sprinkled in → she
   drifts against the beat and recovers, like a real dancer. Never a metronome.
4. **Bigger, fuller motions; fewer of them.** Use deep moves (B/C/D), no tiny twitches. Tune count
   with the **wind-up speed (`--density`)**, NOT a global speed change. 30 % was the sweet spot.
5. **Camera = held hand:** sub-pixel drift (oversample 2× so it glides, never stair-steps) + a slow
   5 % push-in (energy + hides loop repetition).

## Construct a short: ASK FIRST (intake)

A short is built to an **ask**, not assembled generically. Before touching ffmpeg, ask the user
(use `AskUserQuestion`) and write the answers down — they drive every later choice:

1. **What is the ask / goal of the short?** (e.g. "she dances", "she idles seductively", "she
   waves hi") — this is the north star; every clip/motion decision serves it.
2. **What does the girl DO?** the motion vibe (energetic dance, slow sway, playful) and any beats
   it must hit.
3. **Which clip(s) get PRIORITY?** the lead clip that carries the short (others become accents).
4. **How much motion — more or less, roughly what %?** (density; see the `--density` ladder).
5. **Per-clip tuning** (the knobs, in the user's own language):
   - **count** — use this clip *more / less*, ~what %?
   - **depth** — *deeper / shallower*, ~what %? (peak as a fraction of that clip's measured extreme)
   - **speed** — *quicker / slower*? (wind-up divisor)
   - **emphasis** — *explosive-outward* (fast bloom out + gentle return) **or** *sharp-inward*
     (slow bloom + sharp thrust in — the default)? Different clips suit different emphasis.
6. **Length**, and **single-clip or blended?**

Re-ask/adjust these as the user gives polish notes ("go 30% less deep on _1", "_2 quicker and 70%
less", "the move at 0:23 should be deeper, fast but smooth") — that vocabulary maps 1:1 to the knobs.

## Analyze the clips FIRST — rigorously, never by eye

**Eyeballing a few keyframes mis-ranks clips** (we proved it: the clip that *looked* "subtle" was
actually the most dynamic). Measure every candidate clip before assigning any move:

- **Displacement-from-rest** (mean abs pixel diff of each frame vs frame 0) → the clip's **RANGE**
  (max) and its **natural extreme frame** (the argmax — where the pose is biggest).
- **Per-frame speed** (frame-to-frame diff / optical flow) → where motion is fast vs slow, total activity.
- **Shape:** *monotonic* (extreme at the very end), *there-and-back* (peaks mid-clip then returns),
  or *plateau* (hits the extreme then holds).

Then: **cut each clip's moves at ITS OWN extreme** (not a shared frame number), and assign roles by
shape — *plateau* → calm establish + held poses; *monotonic* → build/peak deeps; *there-and-back* →
short explosive accents. (The displacement script lives in `docs/SHORTS_ANIMATION_PLAYBOOK.md`.)

## Blending: one clip, or several?

**Blending is NOT automatically better.** The single-clip `short_mycall_30_60fps` (one clip, `_0`)
was excellent. Decide deliberately:

- **Default to the priority clip alone** if its motion carries the ask. Add another clip only if it
  *earns its place*: it supplies motion the lead lacks AND fits the ask.
- **Lead dominates; others are accents** (e.g. `_0` lead ~14 moves, `_2` quick ×3, `_1` explosive ×1).
- **Match clip character to role** via the analysis (plateau/monotonic/there-and-back).
- **Place punchy/dynamic clips only in high-energy sections** — never drop a punch into a calm
  passage (that was the "sharp at 0:05" mistake; the move must flow from the previous one).
- **All clips share frame 0** (same base image) → cuts at a move's home/hit point are **seamless
  match-cuts**. Exploit that to intercut freely.
- **Judge each clip individually AND as part of the whole.**

## Virtual camera (content-aware) — `src/music_channel/shorts/camera.py`

The camera is *simulated in post* (per-frame OpenCV affine: dolly/pan/roll + handheld tremor on an
oversampled frame → crop 9:16). It's **content-aware**, driven by the dance, not a fixed timeline:
- **WHEN:** reframe on **pose-ends** (when she finishes a move). **HOW OFTEN:** a **likelihood /
  restlessness** model (probability grows with hold time; start/end ~13% padding boost; min-hold gate;
  occasional quick re-adjust) — tune `LIKELIHOOD`, never a hardcoded count.
- **WHAT:** framing by the pose's **depth** (deep→full frame, shallow→tight). **DIRECTION:** loop-aware
  — zoom **in on the forward** motion, **out on the reverse** (each move is a boomerang).
- **MASK:** snap-masking — score each move's boomerang **reversal**, weight the same zoom budget onto
  the jarring ones, and run a push-in→pull-out **straddling the turnaround** to hide the flip;
  island-fill bare turnarounds between masked moves.
- The same engine + different knobs = different **shot scenarios** (selfie / model shoot / performance
  / candid / beauty) — **see `docs/SHORTS_CAMERA_SCENARIOS.md`.** Pick the scenario from the ask.

## Hard rules

- **Don't design with global speed-up** — it flattens the accel/decel contrast and shrinks the pose
  holds. Speed lives *inside* the moves (per-segment ramps). `--speed` is an optional post-effect only.
- **Output 60 fps for YouTube** (Shorts support up to 60; our 96 fps base makes it real, not dupes).
- **RENDER THE SOURCE AT TRUE 9:16** (720×1280 or 1080×1920) so it drops straight into a Short —
  full-screen, no crop. 864×1280 is **27:40, NOT 9:16** (144 px too wide) and forces an ugly
  crop/blur/bars choice. Check render res before generating a batch. For *existing* wrong-aspect
  clips: **crop to 9:16** (`crop=720:1280:(iw-720)/2:0`; full-screen, may clip a wide raised hand —
  check the widest pose) — chosen over blur-fill/black-bars.
- **Finish at 4K vertical (2160×3840):** YouTube tiers encode quality by resolution, so 4K plays
  back cleaner even from an upscaled source. **Real-ESRGAN x4** (anime6b) beats Lanczos. Use the
  **piped** `src/music_channel/shorts/upscale_4k.py` (decode mp4 in-process → upscale → pipe raw
  frames to ffmpeg's NVENC HEVC encoder + source audio; **no PNG round-trip, no temp frames** — the
  old frame-file flow left the GPU idle waiting on 4K PNG encode). NVENC keeps the pipe drained so
  ffmpeg's RAM stays **bounded** rather than buffering raw 4K frames unbounded in **system RAM** (sw libx265 couldn't keep up → ~9 GB RSS; the
  spill was system memory, not VRAM). `BATCH=2` mandatory. Masters go
  to `output/mira_vol1/shorts/mira_short_NN_4k.mp4`.
- **Trimming a move's peak removes 2× the frames** (the peak is traversed out AND back) — keep that
  in mind when a user says "cut N frames off the end."
- **Let the user pick by eye.** Render a comparison ladder (densities / speeds / phrasings) and let
  them choose; optical-flow px/s targets are a guide, not the decision.
- **Clean intermediates** — the script self-cleans its `*_work/` dir (standing user rule).

## Process

1. **Intake** — ask the questions above; record the ask, priority clip, motion %, per-clip knobs.
2. **Analyze** every candidate clip rigorously (displacement + speed + shape). Pick per-clip peaks.
3. **Decide blending** — single priority clip, or lead + earned accents (per the guidelines).
4. **Build.** Single-clip → `clip_to_short.py` (defaults reproduce the locked recipe; sweep
   `--density` / `--sequence` / `--audio-start` as the ask needs). Multi-clip → cut each clip's
   moves at its own extreme with the per-clip knobs (depth/speed/emphasis/count), sequence by
   phrasing (establish → build → peak → resolve home), one continuous camera over the whole.
5. **Make it loop** (if it's a looping Short): end on the shared home frame and use the loop-safe
   camera (one-cycle breathing zoom + drift periods dividing the length). Verify first-vs-last frame
   diff < ~3.
6. **Show + iterate.** mp4s can't preview inline — point the user at the files; take polish notes in
   the knob vocabulary and re-tune the specific move(s). Then upscale to 1080×1920 for upload.

## Related

- `animation-scout` + `animation-fixer` (generate the clip itself, Wan), `craft-motion-prompt` (the Wan motion prompt),
  `upscale-frames` (the 1080p/4K pass), `youtube-metadata` / `youtube-upload` (publish).
