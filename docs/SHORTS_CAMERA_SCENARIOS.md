# Shorts — Virtual Camerawork & Shot Scenarios

> How we make a recurring girl look **filmed** in a Short — the camera is *simulated in post* on a
> looping dance built from tiny Wan clips. Distilled from the Mira Vol-1 shorts build (2026-06-24),
> where we tuned a selfie camera move-by-move until it read as a real girl filming herself.
> Engine: `src/music_channel/shorts/camera.py`. Dance: `src/music_channel/shorts/build_dance.py`.
> Companion: `docs/SHORTS_ANIMATION_PLAYBOOK.md` (dance construction + finishing/4K). Skill: `animate-dance-short`.

**Core thesis:** the camera and the composition are ONE system. A great virtual camera is **content-
aware** — it reads *what the girl is doing* and frames accordingly — and its *pacing* mimics a real
operator. The same engine, re-tuned, gives different "ways she's filmed" (selfie, model shoot,
performance, candid). This doc is the generic model + per-scenario profiles.

---

## The virtual camera engine (generic, scenario-agnostic)

The camera is a **per-frame affine transform** applied in OpenCV to the (continuously playing) dance:
**dolly/zoom (scale), pan (x,y), roll/tilt (rotation)** + a constant **handheld tremor**, rendered on a
**2–3× oversampled frame** then center-cropped to 9:16 (`BORDER_REFLECT101` → never any black edge).
It is driven by signals read from the dance, not a fixed timeline.

**Five decisions, each content-aware:**

1. **WHEN (timing).** Reframes land on **pose-ends** — the moment she finishes a move and momentarily
   hangs. We know every move's frame boundaries because we build the dance from individual move clips.
   The camera *holds* during a move and *moves* on the pose-end. (Hint that cracked it: "zoom when
   she finishes a pose.")
2. **HOW OFTEN (frequency).** A **likelihood / restlessness model**, never a fixed cadence: at each
   pose-end the reframe *probability* grows the longer she's held an angle, is **boosted in a ~13%
   start/end padding** (open and close on an adjustment), gated by a **min-hold** (zooms never bunch),
   with an occasional **quick re-adjust** (she didn't love that angle). Tune via the `LIKELIHOOD` knob.
3. **WHAT framing (zoom amount/direction).** Chosen by the **pose she just did**: deep/big pose →
   pull to **full frame** (show it); shallow → **push in tight**; medium → mid. Plus alternating
   pan/tilt for handheld variation.
4. **DIRECTION vs her motion (loop-aware).** Each move is a **boomerang** (forward → pose, reverse →
   back). Zoom **IN rides the forward** motion; zoom **OUT rides the reverse**. Detect the turnaround
   (peak) by displacement so the camera moves *with* the body.
5. **MASK artifacts (snap-masking).** A bare boomerang **reversal** (cloth/hair flipping forward then
   back) reads as unnatural. Score each move's **reversal sharpness**, **weight the same zoom budget**
   toward the jarring turnarounds, and run a **push-in→pull-out that straddles the turnaround** so the
   camera is moving exactly when it flips → masks it. **Island-fill:** a moving turnaround left bare
   *between two masked moves* pops by contrast — mask it too (unless it's a calm move).

**Always-on:** sub-pixel smoothness (oversample), `BORDER_REFLECT` (no black), **loop-safe** (open and
close on full frame so the seam matches), handheld **tremor** (subtle micro-adjust so even held angles
feel alive — never freeze the camera over a still subject = "time stops").

### The knobs (in `camera.py`)
`LIKELIHOOD` (reframe probability/sec, builds with hold) · `MIN_HOLD` (min seconds before a reframe) ·
`PAD_BOOST` + padding fraction (start/end emphasis) · zoom targets (full=1.0, mid≈1.14, tight≈1.27) ·
tremor amplitudes · transition window (snappiness) · quick-re-adjust chance · snap-weight & island-fill
threshold. **These knobs are the per-scenario dial.**

### Hard rules (learned the hard way)
- **Camera must fit the composition.** A camera hang over a *frozen* subject = time stops (short 2's
  pose-freezes fought the zooms). Keep the subject in continuous motion; only the camera hangs.
- **Lead with the most dynamic clip** when the camera is lively; calm composition wants a calm camera.
- **Natural frequency, not a cadence.** Probability model + start/end padding + min-hold.
- **Loop-safe**: same framing (full) at first & last frame; the dance opens/closes on the same clip.
- **Mask, don't expose** jarring boomerang reversals.
- **Render the source at TRUE 9:16** so no crop is needed (see the animation playbook).

---

## Shot scenarios (profiles of the engine)

Each scenario is the same engine with different knob settings + framing rules. Pick the scenario from
the **ask** ("she's filming a selfie" vs "a photographer is shooting her" vs "she's performing").

### 1. SELFIE — "she's filming herself, hunting the angle"  *(validated)*
The girl holds the phone and searches for a good angle. The signature look of the Mira shorts.
- **Camera:** handheld **tremor ON** (clear, hand-held). Roll/tilt small (±~1.5°). Frequent dolly
  in/out (moving the phone closer/farther). Pan follows where she is.
- **Pacing:** settle on an angle **3–6 s**, then reframe; irregular; occasional quick re-adjust.
  ~6–10 reframes / 25–30 s. Higher likelihood in the first/last ~3–4 s (frame the open & close).
- **Zoom:** wide range (full ↔ tight), reaches **near-full frame ~30%** of the time. In on forward,
  out on reverse. Snap-mask the jarring flips.
- **Framing:** deep pose → full frame (show her); shallow → tight (intimate). She's the whole subject.
- **Dance:** continuous, dynamic (no freezes). Lead with the most dynamic clip.

### 2. MODEL SHOOT — "a photographer is framing her"
A composed, *operated* camera (tripod/gimbal feel), deliberate. She strikes poses; the camera captures.
- **Camera:** **tremor LOW** (steady; tiny breathing only). **No/!minimal roll.** Slow **dolly**
  pushes, not snappy zooms. Pan is smooth and intentional (re-centering on her line).
- **Pacing:** **slower, fewer reframes** — long holds (5–9 s) on a flattering frame; the reframe is a
  smooth push-in to *capture a pose she just struck*, hold, then a smooth pull-back for the next. Lower
  `LIKELIHOOD`, higher `MIN_HOLD`. Less start/end padding emphasis (it's measured throughout).
- **Zoom:** **more full-frame** (show the outfit/silhouette/pose); pushes are gentle and land on the
  pose peak (not the reverse). Tighter only to punctuate a strong pose.
- **Framing:** prioritize the *whole look* — full body / 3:4 of her — over intimate close-ups.
- **Dance:** more **held, deliberate poses** are OK here (the camera is steady, so a held pose +
  steady camera reads as "posing for a photographer," not time-stop — but keep micro-life via tremor).

### 3. PERFORMANCE / MUSIC-VIDEO — "she's dancing for the camera"
Energetic coverage of a performance; the camera is part of the energy.
- **Camera:** tremor low-moderate; **rhythmic** — moves can sync loosely to the **beat/accents** (use
  the track's BPM/onset, like we pick the hot section). Quicker dolly + more cuts-in-feel via zoom.
- **Pacing:** more frequent, **on-beat-ish** reframes; shorter holds; punchy. Higher `LIKELIHOOD`,
  lower `MIN_HOLD`. Drops/accents → a push-in or a snap to full.
- **Zoom:** punchy in/out riding the choreography; full frame on the big moves (show the body line),
  tight on footwork/face accents.
- **Framing:** alternate wide (the dance) and tight (expression) on the musical phrasing.
- **Dance:** the most dynamic clip leads; bigger motions; off-beat humanity still applies.

### 4. CANDID / VLOG — "someone's loosely filming her"
Imperfect, casual, human. The camera doesn't always frame her perfectly.
- **Camera:** **tremor HIGHER** (loose hand), more drift, occasional small **whip/over-shoot** then
  settle. Roll a touch more. Framing intentionally a little off-center sometimes.
- **Pacing:** lazy, irregular; longer holds with bigger drift; the reframes are casual corrections
  (re-centering after she moved) rather than deliberate compositions.
- **Zoom:** modest range; mostly medium; the "zoom" reads as the operator shifting, not deciding.
- **Framing:** loose medium; let her drift within frame and correct.

### 5. BEAUTY / CLOSE-UP — "intimate, slow"
Mostly tight on the face/upper body, slow and lingering.
- **Camera:** very steady, slow micro-drift; rare, slow pull-backs to reveal.
- **Pacing:** long holds; few reframes; each is a slow dolly.
- **Zoom:** stays tight; full-frame only as an occasional reveal.

---

## How to pick & apply
1. From the **ask**, choose the scenario (or blend).
2. Set the knobs per the profile above (start from `camera.py`'s SELFIE defaults; adjust LIKELIHOOD /
   MIN_HOLD / tremor / zoom range / full-frame bias).
3. Match the **dance composition** to it (camera must fit composition): energetic+continuous for
   selfie/performance; deliberate poses OK for model/beauty (steady camera).
4. Keep it **loop-safe** and **content-aware**; mask the boomerang snaps.

> Everything here is a *profile of one engine*. When a new "way she's filmed" comes up, describe the
> real operator's behavior (how steady, how often they reframe, what they zoom to) and translate that
> into the knobs — that's the whole method.
