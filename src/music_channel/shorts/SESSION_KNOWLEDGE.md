# Shorts build — session knowledge & decision log

The full journey of building Mira's Vol-1 shorts (2026-06-24), captured because the *reasoning* is the
valuable part. This is a distilled decision log (not the raw chat transcript — export that from the
Claude Code CLI if you need it verbatim). Ordered roughly as discovered.

## The problem & strategy
- Rendering Wan video is **expensive**; clips are tiny (~2.7 s, 65 frames). Strategy: **manufacture
  length + life by editing** clips we already have, not by generating more.
- Raw Wan motion is ~**8.9 px/s** (near-still) on purpose (fast motion = Wan artifacts). The clips
  **don't loop** (first ≠ last frame).

## Making the dance (composition)
- **Interpolate to 96 fps BEFORE speeding up** — dense frames are what keep sped motion smooth. THE
  key trick. **blend** mode for slow clips; **mci** for fast clips (blend *ghosts* on fast motion —
  visible blur when a fast move is lingered on; we hit this on the dynamic `_1` clip).
- **Move model:** ease-in (smooths the seam from the previous move) → slow bloom OUT → **accelerating
  SHARP thrust IN → hard stop ("hit")**. The sharp finish reads as *powerful*; decelerating into the
  pose felt floaty/weak. Forward ≠ reverse (mirror-symmetry is a robotic tell).
- **A move's peak frame is traversed TWICE** (out + reverse) → trimming N frames off a peak removes 2N
  frames of motion. (Verified trimming `_1`.)
- **Off-beat humanity:** move durations off the beat grid + a "lazy" variant of each move → she drifts
  against the beat and recovers. Not a metronome.
- **Bigger, fuller motions; fewer of them.** Density tuned by the **wind-up speed (`BM`)**, NOT global
  speed. Ladder: busy=BM3.5 … 30%-fewer≈BM1.75 (sweet spot) … 40%≈BM1.2 (drags). User dialed 20–30%.
- **Phrasing:** establish → build → peak (pose-holds on phrase boundaries) → resolve home. Curated
  ("my-call") beat seeded-random.
- **Lead with ONE strong clip + sparse accents > blending everything.** The single-clip `_0` short was
  already great; for short 3 `_2` (most dynamic) leads. Decide per the **ask** + per-clip analysis.
- **Analyze clips rigorously, never by eye** — eyeballing 6 keyframes MIS-RANKED all three clips; only
  per-frame displacement-from-rest (range + extreme frame) + activity got it right. Cut each clip's
  moves at *its own* extreme; assign roles by shape (plateau→establish/poses, monotonic→build deeps,
  there-and-back→explosive accent).
- **All 3 clips of a set share frame 0** (same base image) → cuts at a move's home are **seamless
  match-cuts**. A loop must **open & close on the same clip** (short 2 broke until we did this).
- **Don't design with global speed-up** (flattens accel/decel contrast, shrinks holds). `--speed` is a
  post effect only; tested 1×–100×, stays artifact-free (clean frames, just loops faster).

## Output / finishing
- **RENDER THE SOURCE AT TRUE 9:16** (720×1280 / 1080×1920). The clips were 864×1280 = 27:40, 144 px
  too wide → forced a crop/blur/bars choice. The big avoidable lesson.
- For existing wrong-aspect clips: **crop to 9:16** (full-screen, may clip a wide raised hand — check
  the widest pose) chosen over blur-fill / black-bars. Content-aware crop (anime-face cascade) got
  0 hits → not useful here.
- **Finish at 4K vertical (2160×3840)** — YouTube tiers encode quality by resolution, so 4K plays
  cleaner *even from an upscaled source*. **Real-ESRGAN x4 (anime6b) beats Lanczos** (crisper linework).
- **4K upscale is PIPED / in-memory** (`upscale_4k.py`, 2026-06-24) — decode mp4 in-process → upscale
  each frame group (model loaded once) → **pipe raw frames straight to ffmpeg's NVENC HEVC encoder +
  source audio**. Replaced the extract→PNG→`art.py --upscale-batch`→reassemble→delete flow: **the GPU
  was idle waiting on 4K PNG encode/read-back** (disk I/O, not the upscale, was the bottleneck). No
  temp frames left at all. **NVENC is load-bearing:** software libx265 can't encode 4K as fast as the
  upscaler produces frames, so ffmpeg buffered the raw frames in **system RAM** (~9 GB RSS) — *that*
  was the spill, NOT VRAM. NVENC's hardware encoder drains the pipe in real-time → ffmpeg RAM stays
  **bounded** (≈0.8 GB on short clips; a longer one plateaus at a steady few GB, ~8 GB on the 33 s short — not libx265's runaway). `BATCH=2` mandatory (`BATCH=3` = more in-flight frames = more system RAM).
- 60 fps output (build moves at `-r 60` or it just duplicates). Masters → `output/mira_vol1/shorts/`.

## The virtual camera (the big arc — see docs/SHORTS_CAMERA_SCENARIOS.md for the model)
Tuned move-by-move until it read like a real girl filming herself:
1. **Sub-pixel handheld drift** — do the camera move on a 2× oversample then downscale, or a `crop`
   pan **stair-steps** (robotic). Slow sine periods = a held hand.
2. **Tried fixed-keyframe handheld** (snap + hang). Good, but felt mechanical.
3. **"Snappy with accel; sometimes hang on a non-zoom"** → smoothstep eased moves + hangs with a
   **micro-tremor** so holds feel like she's adjusting, not frozen.
4. **3D handheld** — added **roll/tilt** (rotate on a big oversample, trim the rotation border so no
   black corners) + dolly + pan. True pitch/yaw (perspective) can't be keyframed cleanly in ffmpeg →
   roll+dolly+pan covers it.
5. **"Too much zoom; show full frame ~30%; variable speed"** → an **excursion amount E** gating
   zoom/pan/tilt: E≈0 (full frame, steady) ~30% of the time, rises during moves; slow-deep + fast-
   shallow excursions = variable speed. Full-frame moments are clean (no pan/tilt where there's no
   margin).
6. **CONTENT-AWARE** (the breakthrough): reframe **on pose-ends** ("zoom when she finishes a pose"),
   framing **by the pose's depth** (deep→full, shallow→tight). Camera holds during the move.
7. **"Every 4th is robotic; natural frequency"** → a **likelihood / restlessness model**: reframe
   *probability* grows the longer she's held; **start/end ~13% padding** boost (open & close active);
   **min-hold** gate; occasional **quick re-adjust**. Knob = `LIKELIHOOD` (NOT a hardcoded count).
8. **Loop-aware zoom** (her idea): each move is a boomerang → **zoom IN rides the forward motion, OUT
   rides the reverse**. Detect the turnaround by displacement.
9. **Snap-masking** (her idea): a bare boomerang **reversal** (cloth flips forward then back) looks
   unnatural. Score reversal sharpness per move, **weight the same zoom budget** toward jarring
   turnarounds, run a push-in→pull-out that **straddles the turnaround** to mask it. **Island-fill:**
   a moving turnaround left bare *between two masked moves* pops by contrast → mask it (calm moves
   excepted). This caught the 0:11 shirt-flip on short 3.

## The universal rules (what generalizes)
- **Camera & composition are one system; the camera must FIT the composition.** Never hang a still
  camera over a frozen subject (time stops).
- **Content-aware:** read what she's doing (pose timing, depth, motion direction, reversal) → frame
  from that.
- **Natural pacing via a likelihood model**, not a cadence; bias the start/end.
- **Loop-safe; mask artifacts; sub-pixel smooth; no black.**
- **The same engine + different knobs = different "ways she's filmed"** (selfie/model/performance/…).

## Working method
Iterate one variable at a time; render comparison ladders; the **user picks by eye** (px/s targets
were a guide, not the decision). Lock, then capture (this doc + playbooks + scripts + skill + memory).
