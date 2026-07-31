# Animated Covers — DepthFlow research + build plan (2026-06-21)

> **ARCHIVED — research only, never built.** The DepthFlow-vs-Wan bake-off this doc holds open was
> never run: the channel shipped on **Wan 2.2 I2V** (`docs/ANIMATION.md`, `animate_cover.py`) and the
> alive-cover flow is `create-cover-animation` + the animation agents. Kept for the parallax
> reasoning; **don't take build instructions from it.**

**Goal (user):** loops that fit a YouTube video — make the cover image look *animated* while staying
**"almost handcrafted quality"**. This is the channel's intended differentiator. User is willing to
use Google Colab / bigger models / cloud if it helps. GPU was busy during research (~2 h), so this is
research + concrete prep only; the visual bake-off (DepthFlow vs Wan) is **held until the GPU frees**.

Companion doc: `COVER_ANIMATION_FINDINGS.md` (the prior Wan-I2V investigation). This doc adds the
DepthFlow approach and the local/non-local decision.

---

## The core principle that came out of the research

The reason AI video reads as cheap/plastic is that I2V models **repaint every frame**, so hand-drawn
lines + cel-shading *wobble* ("boiling") and motion goes uncanny-smooth. 2026's premium look is
**restraint** ("micro-animations": blink, hair/cloth drift, slow parallax). So the guiding rule:

> **Prefer techniques that MOVE the existing artwork over techniques that RE-SYNTHESIZE it.**

This is also exactly what `COVER_ANIMATION_FINDINGS.md` proved the hard way: Wan only stays clean on
the single segment rendered straight from the cover; chaining melts the face by segment 3.

---

## DECISION MATRIX (local + non-local, fitted to this project)

| Goal | Tool | Why it fits |
|---|---|---|
| **Default for every video** (cheap, fast, never deforms, handcrafted) | **DepthFlow parallax** (local) | Warps the original art via a depth map — 0 pixel regen → 0 deformation, perfect loops, ~4 GB, seconds/clip, MIT-commercial |
| **Hero/featured covers** (more life) | DepthFlow **+ masked Wan cinemagraph** (local) | Frozen face + parallax depth + tiny masked motion (hair tips, cloth, blink, car steam) |
| **Quality ceiling, occasional** | **Wan 2.2 14B full-precision on RunPod A100/H100** (non-local) | 80 GB card runs 14B resident (no NF4/offload); ~$2-3 batches a whole volume. Best non-local fit — scriptable, unlike Colab |
| **Bigger model, ad-hoc** | **Wan 2.2 14B on Colab A100** (non-local) | Ready notebooks; ~7 min / 2 s 720p clip; A100 needs Pro+/credits. Good for one-off hero covers, breaks the automated detached flow |
| **Signature edge** | **Audio-reactive DepthFlow** (local) | Parallax depth/zoom pulses with the ACE-Step track — nobody else's lofi/DnB cover does this |

**Recommendation:** DepthFlow is the foundation (attacks the root problem instead of fighting it with
reroll lotteries; free, local, perfect loops, drops straight into the compose-video step). Wan / 14B / cloud become
*enhancements* for special covers. Audio-reactive is the unique moat to layer on once the base works.

Non-local pricing snapshot (2026): RunPod A100 80GB ~$2.17/hr, H100 ~$1.9-3.25/hr; Kling 3.0 API
~$0.10/s (anime-preservation leader); Runway $12-15/mo bundles Kling+Veo+Seedance. Cloud = best
quality-per-effort but recurring cost + content-policy risk (spicy anime covers) + breaks offline design.

---

## DepthFlow — fully reverse-engineered from the installed package (v1.0.0)

Installed into `D:\ai-music\.venv` (`pip install depthflow`, 2026-06-21). Standalone — **no ComfyUI**.
Built on the author's `shaderflow` GLSL engine (same author, Tremeschin). GPU: GLSL shader, ~4 GB,
8k@50fps on a 3060 → trivial on the 4080. **License: MIT (commercial) / AGPLv3.**

### Depth estimator (the quality lever)
- v1.0.0 ships **only Depth-Anything V1/V2** (`depthflow/estimators/anything.py`), CLI commands `da1`/`da2`,
  default **V2 / `small`**. (Marigold/DepthPro/ZoeDepth are NOT in this version.)
- Sizes: `small` / `base` / `large` / `giant`. **Giant V2 was never publicly released** (HF 401/404 —
  verified). **`large` is the best available** and was **downloaded** to the D: cache
  (`depth-anything/Depth-Anything-V2-Large-hf`, 1341 MB). Large has the sharpest boundaries of the three
  → cleaner character/hair edges, which is what matters for an illustration.
- Select in Python: `from depthflow.estimators.anything import DepthAnythingV2;
  scene.estimator = DepthAnythingV2(model=DepthAnythingV2.Model.Large)`.
- Caveat for anime: flat illustration gives Depth-Anything less to work with than a photo. Mitigations:
  (a) tune `state.height` modestly, (b) `state.inpaint.limit` paints/marks the stretchy regions,
  (c) for hero covers, hand-author or edit a depthmap and pass `scene.input(image=, depth=)`.

### The API (what we'll actually call)
`DepthScene` (subclass of `ShaderScene`). Override `update()`, set `self.state.*` per frame:

`DepthState` fields (`depthflow/state.py`):
- `height` (parallax intensity / peak surface height, default 0.20)
- `steady` (focal pivot depth), `focus` (depth where perspective change has no effect)
- `zoom` (camera zoom, 1.0 = full), `isometric` (parallel-ray factor), `dolly`
- `offset (x,y)` — the camera displacement that actually creates parallax
- `center (x,y)`, `origin (x,y)`, `sticky` (keep background fixed)
- Post-FX sub-states: `vignette`, `lens` (chromatic aberration), `blur` (depth-of-field),
  `inpaint`, `color` (saturation/contrast/brightness/sepia).

Time/loop (`shaderflow/scene.py`):
- `self.tau` = `(time/runtime) % 1.0` (0→1), `self.cycle` = `tau·2π`.
- **Seamless loop = write motion as `sin/cos(self.cycle)` (or `self.tau`-periodic) and set the export
  `time` == the loop period.** Over one period sin returns to its start → no seam, by construction.

Built-in presets (`depthflow/examples/presets.py`) — all loop on `self.cycle`:
`Vertical, Horizontal, Circle, Dolly, Orbital, Zoom, ZoomIn/Out(Smooth)`. e.g. Orbital:
`isometric=0.5·cos(cycle)+0.75; offset=(0.5·sin(cycle),0)` — a slow 3D orbit that returns home.

Render (`scene.main(...)`):
`scene = MyScene(backend="headless"); scene.input(image=PATH); scene.main(output=MP4, time=SECONDS,
fps=FPS, width=W, height=H, ssaa=1.5)`. Codec via `scene.ffmpeg.h264(preset=...)` / `.h265(...)`.
`ssaa` = supersampling AA (N² GPU cost; 1.5 is a good quality/speed point). Resolution auto-matches the
input image unless width/height given.

---

## Build plan (when GPU frees)

### Step 0 — visual bake-off (HELD, needs GPU)
Render on `output/covers/wai_test/29_12.png`:
- **A — DepthFlow**: `da2 large`, Orbital (or a subtle custom), ~8 s seamless loop, 4K, ssaa 1.5.
- **B — Wan 5B**: existing `animate_cover.py` 81-frame from-cover loop.
Eyeball A vs B → confirm parallax is the "handcrafted animated cover" the user pictures.
Run mode: user chose **Hold** for now; default GPU policy is in-session background (see memories).

### Step 1 — `cover_depth.py` (the generator)
Thin script under `.venv`: subclass `DepthScene`, subtle custom `update()` (gentle orbit + slow
breathing zoom), `estimator = DepthAnythingV2(Large)`, headless render to a seamless N-second loop at
4K, h265. Mirrors the project's `Wrote <path>` contract.

### Step 2 — audio-reactive variant (the moat)  [PARTLY BUILT]
Precompute an amplitude/RMS envelope from the mix WAV, normalize, and in `update()` index it by
`self.tau` to modulate `state.height`/`zoom`/`offset` — parallax that breathes with the music. Keep it
subtle (handcrafted, not a "visualizer").
- **DONE (2026-06-21):** `librosa 0.11.0` installed; `cover_depth.py` has `--audio` (RMS envelope,
  soundfile) AND `--beat-sync` (librosa `beat_track` → snap loop to whole beats so it tiles with the
  music, + per-beat decaying motion accent) + `--bpm` override (use known profile tempo, skip
  detection). CPU-smoke-tested; render pending GPU. Beat phase wraps exactly at the loop seam.

### Step 2b — GIRL-ONLY (selective) animation  [PARKED until user sees outputs]
Two local paths: (A) pure DepthFlow with a custom depthmap where only the girl has depth (car+bg
flat/far) + `steady` at bg depth + sticky bg → parallax displaces ONLY her, car/bg locked; needs a
segmenter (RMBG-2.0/BiRefNet via the installed `transformers`, or `pip install rembg`). (B) Wan I2V
full-frame + composite only the masked girl over the static original plate (more lifelike hair/blink,
mild boiling on her only). User: revisit after seeing first outputs.

### Step 3 — wire into the compose-video step
Add `--video-bg <mp4>`: swap `-loop 1 -i still.png` for `-stream_loop -1 -i bg.mp4`; the existing
`scale=...:increase,crop=...` chain already handles arbitrary input res, so it upscales the 720p/4K loop
to the 4K canvas with no other change. Tracklist/timestamp logic untouched.

### Step 4 (optional, hero) — masked Wan cinemagraph
Composite: DepthFlow parallax base + a Wan clip masked to hair/cloth/eyes only (face/body frozen via an
alpha mask, ffmpeg overlay). Highest effort, best "living illustration"; reserve for featured volumes.

---

## Open questions to resolve at build time
- Loop length sweet spot for a YouTube background under a 30-40 min mix (8 s? 12 s? longer to avoid
  obvious repetition?). Cheap to A/B since DepthFlow renders in seconds.
- DepthFlow `cadence`/anime-stepping: DepthFlow is smooth shader motion; if it reads too smooth, post-
  process with the existing RIFE/`_apply_cadence` ideas from `animate_cover.py`, or just keep motion slow.
- Depthmap quality on the channel's specific cover style (girl + JDM car) — may need per-cover `height`
  tuning or a hand-edited depthmap for hero covers.

## Sources
DepthFlow PyPI / GitHub (BrokenSource), brokensrc.dev→depth.tremeschin.com docs; Depth-Anything-V2
(arxiv 2406.09414) + DepthPro (arxiv 2410.02073) for estimator comparison; RunPod pricing; Kling/Runway
2026 API pricing; Creative Bloq 2026 digital-art trends; Apatero anime-animation guide. (Full URLs in the
chat transcript where this research was performed.)
