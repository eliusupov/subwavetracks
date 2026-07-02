---
name: clip-to-short-dance-pipeline
description: Turn ONE tiny Wan clip into a full-length alive dancing YouTube Short by editing (not re-generating); clip_to_short.py + animate-dance-short skill + docs/SHORTS_ANIMATION_PLAYBOOK.md
metadata: 
  node_type: memory
  type: project
  originSessionId: aae205f3-bb71-4723-9294-8796bd764043
---

Turn one short, expensive Wan clip (~2.7s, ~65 frames) into a 15–60s YouTube Short where the
character reads as genuinely **dancing** — manufactured by editing, since Wan render is costly.
Locked 2026-06-24 on Mira (`selfie8_07_0`), "my-call @30%", 60fps.

- **Tool:** `src/music_channel/clip_to_short.py` (pure ffmpeg/ffprobe + librosa, CPU). Defaults
  reproduce the locked file: 15s, 60fps, density 30, mycall phrasing, 1.0×, pushin camera, 864×1280.
- **Skill:** `animate-dance-short`. **Full doc (every number + why):** `docs/SHORTS_ANIMATION_PLAYBOOK.md`.

**Why:** the channel will make many Shorts and re-rendering Wan is the expensive path; this squeezes
length + life out of clips we already have. The techniques are reusable beyond dance (idle, sway,
gesture) — the playbook is the channel's short-form motion toolbox.

**Construction workflow (canonical, 2026-06-24):** a short is built to an ASK, not generically.
(1) **Intake FIRST — ASK the user** (AskUserQuestion): the ask/goal of the short, what the girl
does, which clip gets priority, motion amount (% more/less), and per-clip knobs — **count**
(use more/less ~%), **depth** (deeper/shallower ~%, peak as fraction of the clip's extreme),
**speed** (quicker/slower = windup divisor), **emphasis** (explosive-OUTWARD = fast bloom + gentle
return, vs default sharp-INWARD = slow bloom + sharp thrust), **holds** (snappy vs long pose).
(2) **Analyze every clip RIGOROUSLY, never by eye** — measure displacement-from-rest (range +
extreme frame) + per-frame speed (shape: monotonic/there-and-back/plateau). Eyeballing keyframes
MIS-RANKS clips (proved it). Cut each clip's moves at ITS OWN extreme; assign roles by shape
(plateau→establish/poses, monotonic→build deeps, there-and-back→explosive accents).
(3) **Blending is NOT automatically better** — default to the priority clip alone (single-_0 was
amazing); add a clip only if it EARNS its place (motion the lead lacks + fits the ask); lead
dominates, others are accents; punchy clips only in high-energy sections (never drop a punch into a
calm passage — the "sharp at 0:05" bug); each move must FLOW from the previous (that flow = reads as
dancing). All clips share frame 0 → cuts at home are seamless match-cuts.

**How to apply:** the five locked ideas — (1) **interpolate to 96fps BEFORE speeding up**
(`minterpolate=blend`, the frame bank that keeps fast motion smooth; mci warps, avoid); (2) move =
ease-in → slow bloom OUT → **accelerating SHARP thrust IN → hard stop** (the sharp finish = powerful,
not floaty; forward ≠ reverse); (3) **off-beat humanity** (durations off the beat grid + "lazy" move
variants so she drifts/recovers, never a metronome); (4) **bigger/fewer motions**, tune count via the
**wind-up speed `--density`** (30%≈BM 1.75 sweet spot), NOT global speed; (5) camera = **sub-pixel
handheld drift** (oversample 2× so it glides, not stair-steps) + slow 5% push-in. **Never design with
global speed-up** (flattens accel/decel contrast, shrinks holds) — `--speed` is a post-effect only;
tested 1×–100× stays artifact-free (clean frames, just loops faster). Output **60fps** (Shorts allow
up to 60; real because base is 96fps — build moves at `-r 60`, not 30-then-60). Work 864×1280,
**upscale to 1080×1920 on the final**. Audio: `--audio-start auto` picks the hottest section (RMS +
onset density). Let the user pick by eye (render a density/speed ladder). librosa halves DnB BPM
(86→172 real). TODO: intercut the 2 other raw clips of the same image; extend to full length; upscale.

**Finishing + hard-won learnings (2026-06-24):**
- **RENDER WAN AT TRUE 9:16** (720×1280 or 1080×1920). The Mira clips were 864×1280 = 27:40 (0.675),
  NOT 9:16 (0.5625) — 144px too wide → forced an ugly crop/blur/black-bars choice. Future clips:
  render at 9:16 so no cropping is ever needed. CHECK render res before a batch.
- For existing wrong-aspect clips → **crop to 9:16** (`crop=720:1280:(iw-720)/2:0`, full-screen, may
  clip a wide raised hand — check widest pose) chosen over blur-fill/black-bars. Content-aware crop
  (anime-face cascade) got 0 hits on this footage → not useful.
- **Finish at 4K vertical 2160×3840**: YouTube tiers encode quality by resolution → 4K plays cleaner
  even from upscaled low-res source. **Real-ESRGAN x4 (anime6b) beats Lanczos** (crisper linework).
  Use the **PIPED** `src/music_channel/shorts/upscale_4k.py` (2026-06-24): decode mp4 in-process →
  upscale each frame group (model loaded once) → **pipe raw frames straight to ffmpeg's NVENC HEVC
  encoder + source audio** — NO PNG round-trip, NO temp frames left (the old extract→PNG→`art.py
  --upscale-batch`→reassemble→delete flow left the GPU idle waiting on 4K PNG encode; disk I/O was the
  bottleneck). NVENC encodes 4K in real-time so ffmpeg's RAM stays **bounded** instead of running away in **system RAM** (sw
  libx265 couldn't keep up → ~9 GB RSS — that was the spill, NOT VRAM). `BATCH=2` mandatory (`BATCH=3`
  = more in-flight frames = more system RAM). Masters →
  `output/mira_vol1/shorts/mira_short_NN_4k.mp4`. See [[image-gen-model-upgrade]] for the upscaler.
- **A move's peak is traversed twice** (windup out + thrust in) → cutting N frames off a peak removes
  2N frames of motion.
- **mci vs blend interpolation:** blend ghosts on FAST clips (visible blur when a fast move is
  lingered on); use `mci:mc_mode=aobmc:vsbmc=1` for high-motion clips, blend for slow ones.
- **Lead with ONE strong clip + sparse accents > blending everything** (final short = _0 lead + _2
  accents, dropped _1; the single-clip short was already great).
- Shorts 1 done (4K, song 10 "current"); shorts 2 (selfie7_04) + 3 (selfie11_05) pending user review,
  songs proposed 2→"01 horizon", 3→"12 prism".

**Virtual camera (content-aware, 2026-06-24)** — the camera is simulated in post (per-frame OpenCV
affine: dolly/pan/roll + handheld tremor on oversampled frame → crop 9:16). Driven by the dance, not a
timeline: reframe ON POSE-ENDS; frequency by a LIKELIHOOD/restlessness model (prob grows with hold,
start/end ~13% padding, min-hold gate, occasional quick re-adjust — knob not hardcoded count); framing
by pose DEPTH (deep→full, shallow→tight); LOOP-AWARE zoom (in on forward / out on reverse of each
boomerang move); SNAP-MASKING (score reversal sharpness, weight same zoom budget onto jarring
turnarounds, push-in→pull-out straddling the turn to mask cloth-flips; island-fill bare turnarounds
between masked moves). Universal rule: CAMERA MUST FIT COMPOSITION (never hang a still camera over a
frozen subject = time stops). Same engine + different knobs = different SHOT SCENARIOS (selfie/model/
performance/candid/beauty). **Code:** `src/music_channel/shorts/` (build_dance.py, camera.py,
upscale_4k.py, README, SESSION_KNOWLEDGE.md). **Docs:** `docs/SHORTS_CAMERA_SCENARIOS.md` (camera engine +
scenarios) + `docs/SHORTS_ANIMATION_PLAYBOOK.md` (dance + 4K finish).

Related: [[cover-animation-wan]] (generate the clip — render at 9:16!), [[animated-cover-zoom-eq]]
(the flat-zoom+EQ look baked into video.py), [[cover-idle-composite]] (alive cover frame),
[[clean-intermediate-cache]], [[update-context-files-after-verified-work]].
