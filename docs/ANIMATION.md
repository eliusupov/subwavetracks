# Cover Animation — `src/music_channel/animate_cover.py`

Animate the cover still (the **girl in the image**, not the retro frame) into a **seamless
looping clip** for use as a moving video background. Status: **5B-Turbo RETIRED — too low-quality for
this project (user, 2026-06-20). The production engine is the NON-TURBO base 5B @ 50 steps.**
Quantization axis (bf16/int8/nf4) + chaining for >5 s loops are WIRED (`--int8`, `--resident`,
`--chain`). This file is the resume-here / everything-we-learned doc for the feature.

> **Render-time budget (autonomous runs, user 2026-06-29):** the whole idle/cover video animation =
> **1h total** across ALL renders, QC failures included (they are not re-rendered — see the no-re-roll
> rule below, so the budget must buy enough takes in ONE batch); **3 Shorts = 2h**. At ~9–10 min per
> 720p/81f/50-step clip that's only **~6 idle renders** — size motion count × takes × steps to fit
> (steps/frames are the speed lever; quant is not). Compute `budget ÷ per-clip-time = max renders`
> FIRST, then pick motion count × takes × steps to fit; when the budget is spent, stop and report
> BEST-EFFORT.

> **SALVAGE before writing a take off (no GPU).** A localized defect is usually cuttable — re-cut
> from the ORIGINAL take (not a prior cut, avoids a 2nd-gen re-encode), after frame-analyzing the
> suspect span so the cut removes the defect and keeps the beat. Worked case: `blink2_1` warped in
> the lead-in; **cutting the first 32 frames yielded a clean blink keeper**. Tooling:
> `.claude/skills/salvage-clip/SKILL.md` via the `animation-fixer` agent.

> **Every animation/idle clip = at least 3 takes (seedless), QC each, keep EVERY clean passer.** Wan
> seeds are a lottery — a single take often draws a dud, so buy the shots on goal UP FRONT. Per motion:
> `animate_cover.py --count 3` (one model load, 3 seeds, no RIFE); QC objective + REGIONAL motion
> score + playback (stills lie — for a named body part score THAT region: face crop for a blink,
> foot crop for a wiggle).

> **NO RE-ROLLS after the initial render batch (user policy, 2026-07-02).** One render pass, one QC
> pass, then salvage/repurpose only — `animation-fixer` never dispatches the GPU again. A FAIL with no
> salvage or repurpose path is simply dropped and reported; the slot stays empty. This SUPERSEDES the
> older "on QC fail, autonomously re-render until a keeper exists" rule — the budget above buys more
> takes in the first batch instead of an unbounded re-render loop. Binding text:
> `.claude/agents/animation-validator.md`, `.claude/agents/animation-fixer.md`.
> A clear failure mode still informs the NEXT hero's briefs (e.g. toes too small to articulate at that
> shot scale → pick a motion that reads at that scale), not a retry of this one.

> **VERDICT (user, 2026-06-20): the 5B-Turbo (4-step distill) is LOW QUALITY and NOT fit for this
> project — at ANY quant.** Quant is not the lever; the distill itself is the problem (so-so on subtle
> motion, bad on hands/turns/spins). **If turbo is ever used (fast drafts only), 8-bit (`--int8`) is
> its sweet-spot quant** — but for anything shipped, use the **base 5B @ 50 steps**. Test that next.

---

## Model

**Wan 2.2 TI2V-5B** (`Wan-AI/Wan2.2-TI2V-5B-Diffusers`), via diffusers `WanImageToVideoPipeline`.
- **Apache-2.0** → commercial use of outputs is fine (monetised channel). Chosen over the 14B
  A14B for fit/reliability on the 16 GB 4080.
- **Native max = 121 frames / ~5 s @ 24 fps.** Frame counts must be **4n+1** (VAE temporal
  compression 4): …49, 65, 81, 97, 113, **121**. Past ~121 the model wasn't trained → drift /
  repetition / morphing. **One clean generation caps at ~5 s.**
- `transformer.config.image_dim is None` on this model → **no CLIP image encoder** (the repo has
  none). So `encode_image` is never called; the `image=` / `last_image=` conditioning feeds the
  **VAE-latent** path (`[first, zeros…, last]`), not a CLIP branch. This is why I2V works with no
  image_encoder, and why `last_image=` is safe for loop-closing.

Runs under **`D:\ai-music\.venv`** (torch 2.7.1+cu126, diffusers 0.38 — already ship
`WanImageToVideoPipeline`; only `ftfy` + `imageio` + `imageio-ffmpeg` were added, no new venv).

---

## The PC-freeze fix (critical — do not regress)

The model is **~33 GB of weights on disk**: transformer **19 GB fp32**, text_encoder 11 GB bf16,
VAE 2.7 GB. Machine has **34 GB RAM / ~27 GB free**, 16 GB VRAM.

**Symptom:** "as soon as the script starts, C: hangs / PC freezes." `enable_model_cpu_offload`
loads *all* components into **system RAM** (~24 GB); the fp32 load peak tips past free RAM →
Windows swaps to the **C: pagefile** → whole machine stalls. (`cache_env` already pins HF cache +
TMP/TEMP to D:, but it **cannot** move the Windows pagefile — that's the one thing left on C:.)

**Fixes (all in place):**
1. **Pre-convert the transformer to bf16 on disk** — `src/music_channel/convert_wan_bf16.py` →
   `D:\ai-music\wan-bf16\transformer` (19 GB fp32 → **9.4 GB bf16**). bf16 is the precision Wan
   *runs inference in* anyway, so this is **lossless**, not quantization. One-time. `animate_cover`
   loads from there if present, else falls back to the fp32 repo.
2. **Two-phase load** in `animate()`: **(A)** load ONLY the text encoder
   (`from_pretrained(..., transformer=None, vae=None)` skips the rest), encode the prompt, **free
   it** (`del enc`). **(B)** then load the bf16 transformer + fp32 VAE and denoise with the
   precomputed `prompt_embeds`. → **RAM peak ~13 GB** instead of ~24 GB. No swap, no freeze.
3. **fp16/bf16 ≠ the fix.** The transformer+text-encoder were *already* 2-byte; the freeze was the
   **load peak of the 33 GB fp32 read**, not the resident dtype. fp16 saves only the VAE (and Wan
   VAE in fp16 → **black/NaN frames**, so keep VAE **fp32**).
4. **Pagefile-to-D:** optional belt-and-suspenders (Settings → System → Advanced → Performance →
   Virtual memory → C: none, D: system-managed, reboot). Not required now that peak is ~13 GB.

---

## VRAM / speed (16 GB 4080)

- **Resident transformer (`pipe.to("cuda")`)** is fast per step BUT at 720p runs with only
  **~130 MB VRAM free**, and **Windows has no `expandable_segments`**, so the allocator
  **fragments over many steps and OOMs mid-run** (survived 18 steps, died at step 20/50). Do not
  use resident at 720p.
- **`enable_model_cpu_offload()` is the safe path** — frees the transformer off-GPU between steps,
  so VRAM is refreshed each step → no fragmentation, **no OOM**. Slower (CPU↔GPU shuttle) but
  reliable. **This is the current default in `animate()`.** (Lower `--max-side` to get the faster
  resident path back if ever needed.)
- **VAE must be fp32 + `vae.enable_tiling()`** so the 720p × N-frame decode/encode fits 16 GB.

**Frame count is the dominant cost** (temporal attention ≈ O(frames²) + VRAM pressure), at 720p /
50 steps / offload:

| Frames | Duration @24fps | ~Step time | ~Total (50 steps) |
| ------ | --------------- | ---------- | ----------------- |
| 49     | 2.0 s           | ~8-10 s    | **~8 min**        |
| 81     | 3.4 s           | ~47 s      | **~40 min**       |
| 121    | 5.0 s           | (heavier)  | **~50-60 min**, near VRAM limit |

- **Steps drive QUALITY, not speed-of-frame:** **50 steps = sharp** (the quality bar — the loved
  "cover loop"); **18 steps = soft/degraded** on the **base** 5B (no distill to hold quality at low
  steps). The first "bad quality" render was **18 steps**, fixed by going back to 50.
- **TURBO STEP COUNT — stay at 4 (do NOT go up to 8):** counter-intuitively, **8 turbo steps
  INTRODUCE ARTIFACTS** (user verdict, 2026-06-20) — the Self-Forcing distill is tuned for its
  4-step schedule, and over-stepping it pushes the sampler off-distribution → visible artifacts, not
  more detail. **4 is the turbo sweet spot.** (More steps only helps the *non-distilled* base.)
- **Resolution:** `--max-side 704` = soft ("trash"); **`--max-side 1280` (720p, 1280×736) = sharp.**
  Use 1280. `_fit_dims` rounds to **mod-32** (Wan patchify).
- **720p IS THE PRODUCTION RESOLUTION (user, 2026-06-20) — do not drop below it.** Half-720
  (`--max-side 640` → **640×352**) was measured purely as a speed reference; it is **NOT shippable**
  (softens detail), but it's the fast iteration/preview res for prompt A/Bs.

**MEASURED base 5B @ 50 steps, NF4 resident, 121f (the production config) — 2026-06-20:**

| Render res (`--max-side`) | Dims | s/it | ~Total/clip (50 steps) | Use |
| ------------------------- | ---- | ---- | ---------------------- | --- |
| **1280 (full 720p)** | 1280×736 | **~18.7** | **~15.5 min** | ✅ **PRODUCTION** |
| 640 (half-720) | 640×352 | **~2.9** | **~2.5–3 min** | preview/prompt-A-B only |

  Half-720 is **~6× faster** per step — better than the 4× the pixel count alone implies, because the
  spatio-temporal attention term is O(tokens²) and tokens drop 4× at half-res. NF4-resident at full
  720p shows **no spill** (the only quant that fits 121f resident, see the quant table). Iterate
  prompts at 640, then render the chosen prompt once at 1280 for the keeper.

---

## `--gguf` / `--4bit` — a second 5B (GGUF), added 2026-06-23

`--gguf`/`--4bit` load an **additional** TI2V-5B alongside the bf16/bnb one: a **GGUF** transformer
from `QuantStack/Wan2.2-TI2V-5B-GGUF` in `D:\ai-music\wan-gguf\`. It's the **same TI2V-5B =
image-to-video** model, just a different quant (a GGUF k-quant, generally better fidelity-per-byte than
bitsandbytes). Loaded via `WanTransformer3DModel.from_single_file` +
`GGUFQuantizationConfig(compute_dtype=torch.bfloat16)`, with the architecture `config=` pointed at the
diffusers MODEL repo's `transformer` subfolder. The **UMT5 text encoder + fp32 VAE still come from the
diffusers repo** (the GGUF repo ships only the transformer), so the two-phase load and the rest of the
pipeline are unchanged. Requires the `gguf` pip package (0.19.0, installed in `.venv`).

- **`--gguf` → Q8_0** (`Wan2.2-TI2V-5B-Q8_0.gguf`, 5.4 GB, ~int8-class VRAM, near-lossless).
- **`--4bit` → Q4_K_M** (`Wan2.2-TI2V-5B-Q4_K_M.gguf`, 3.4 GB, ~nf4-class VRAM) — the **best Q4**
  (k-quant medium beats legacy Q4_0/Q4_1 and Q4_K_S). `--4bit` implies the GGUF engine on its own.
- Each follows the matching quant's placement/ceiling rules below (q8≈int8, q4≈nf4: resident by
  default; `--offload` for a full 121-frame clip). Don't combine with `--nf4`/`--int8`.
- Wired through both the foreground `animate()` and the detached `--dispatch`/`work()` path
  (`GGUF_DIR` + `GGUF_FILES={q8,q4}`; main() resolves `q4 if --4bit else q8 if --gguf else None`).
- Q8 load-verified on CPU (5.31B params, `from_single_file` parses the GGUF + config); a real render
  still goes through the GPU/detached flow (loading Wan evicts the resident LLM — never foreground it
  from a session whose own LM would be evicted).

## Quantization axis — `--nf4` / `--int8` / bf16 `--resident` (resident frame ceiling per quant)

The transformer's precision sets how much VRAM the **weights** eat, which sets how many **frames**
fit *resident* (all on GPU, no offload) at 720p. Going down in precision = smaller weights = more
frames = longer clips, at a fidelity cost. **bf16 is the quality ceiling** (the precision Wan does
inference in — fp32 adds nothing but 2× memory); int8 then NF4 are progressively lossy compressions
below it. All numbers below are **720p, 4-step turbo, fully resident**, anchored on the measured NF4
121-frame peak (~10 GB of activations on top of the weights; Wan uses flash-attention so activation
memory scales ~**linearly** with frame count, not quadratically):

**MEASURED resident, no-spill ceilings (2026-06-20, via Windows GPU perf counters — see method
below; nvidia-smi's memory query is GLITCHED on this box, returns overflow garbage).** The earlier
estimates were WRONG — int8 does NOT fit 121f; the bf16 "ceiling" was optimistic:

| Quant (`flag`) | Transformer | Quality | **No-spill resident ceiling** | Clip @24fps | Measured |
| -------------- | ----------- | ------- | ----------------------------- | ----------- | -------- |
| **bf16** (`--resident`, no quant flag) | ~10 GB | **best (ceiling)** | **~25–33 frames** | **~1.0–1.4 s** | ded ~15.3 GB / shared **flat 0.12 GB** / 1.35 s/it. **49f SPILLS** (1.2 GB shared, 4.88 s/it). |
| **int8** (`--int8`) | ~5 GB | ≈ NF4 (quant isn't the lever) | **~65 frames** | **~2.7 s** | 65f resident 4.25 s/it. **97f SPILLS** (135 s/it). **121f CRASHES** (CUDA "unknown error" = OOM at 395 MB free). |
| **NF4** (`--nf4`) | ~3 GB | most loss | **121 frames** | **5.0 s** | ✅ 121f resident ~13 GB peak, 9 s/it — **the ONLY quant that does a full 5 s clip resident**. |

- **The bf16 dedicated floor is pinned ~15 GB by the 10 GB weights + fp32 VAE decode — NOT by frame
  count** (25f vs 33f barely differ). Frames only move the *activation* peak; spill happens when that
  peak pushes total over **the ~15.5 GB WDDM soft-cap** (Windows starts spilling a process to shared
  RAM *before* 16 GB even with physical VRAM free). So for bf16 you keep frames low to stay under cap.
- **Spill detection (the real method):** **speed is the tell, not nvidia-smi** (glitched here). Light
  spill (~1 GB) barely changes s/it so it hides; heavy spill is obvious (int8 97f: 135 s/it vs 4 s/it).
  **Authoritative measure = Windows GPU perf counters:**
  `powershell -Command '(Get-Counter "\GPU Adapter Memory(*)\Shared Usage").CounterSamples | Measure-Object CookedValue -Sum'`
  (+ `Dedicated Usage`). **Shared that stays FLAT at ~0.1–0.15 GB during a render = desktop baseline
  (other apps), NOT our spill; shared that GROWS into GBs = real spill.** Sample repeatedly across a
  denoise step to catch the peak.
- **For a full 5 s resident clip, NF4 is the only single-gen option;** int8 (≤2.7 s) / bf16 (≤1.4 s)
  need `--chain` or CPU-offload to go longer. int8's "higher fidelity" buys little — user verdict:
  **int8 ≈ NF4 on quality**, the real quality lever is **turbo-vs-base + steps**, not the quant.
- **Placement is automatic by quant:** `--nf4` / `--int8` / `--resident` → `pipe.to("cuda")`
  (resident); plain bf16 with no flag → `enable_model_cpu_offload()` (the safe slow path). int8/NF4
  use bitsandbytes `BitsAndBytesConfig`; a quantized transformer can't be `.to()`-moved but diffusers
  leaves it on-GPU and `pipe.to("cuda")` just places the rest.
- **8-step note still applies** — these are all **4-step** turbo (8 steps add artifacts regardless of
  quant).

## Loops

- **first==last (`last_image = source frame`, the default `loop=True`):** motion departs from and
  **returns to** the source pose → natural there-and-back, endpoints pinned to the cover (best
  image integrity). **Best for SUBTLE / returning motion.** **Breaks for one-way gestures** (e.g.
  hand goes up and stays → end ≠ start → visible jump).
- **ping-pong (`--pingpong`):** generate a free forward clip, append it reversed → **guaranteed
  seamless**, **for one-way GESTURES**; reads as the gesture playing forward then back. Mirrors the
  motion. Free (no extra generation, just frame duplication). Also the easy way to ~double a loop's
  visible length.

## Anime cadence (`--cadence N`)

Anime *displays* ~24 fps but is animated **"on twos"** (12 unique fps) / **"on threes"** (8). That
stepped cadence is what makes motion read as anime; Wan's every-frame motion looks uncanny-smooth /
rotoscoped on an anime still. `--cadence 2` holds each frame for 2 display frames (same duration +
fps, 1/2 unique frames). Pure post-process, free.

**TRADEOFF (learned):** on-twos reads as anime but is, by definition, **less smooth/clean** than
the every-frame render. The **quality bar is `cover_loop.mp4`** (smooth) — the user finds its motion
"much cleaner." Its cleanliness comes from **three** things, not just cadence: **smooth (cadence 1,
24 unique fps) + more frames (81 / 3.4 s, so motion is gradual) + subtle motion** (breath/sway).
`cover_pose.mp4` looked choppier because it stacked the opposite of all three: cadence 2 + only 49
frames / 2 s + bigger lean/head motion. So for clean motion: **smooth (or a gentle cadence), ample
frames, subtle motion.** Match this recipe (at the turbo's 4 steps) to hit the `cover_loop` bar.

Ping-pong an *existing* clip with no re-render: `ffmpeg -i in.mp4 -filter_complex
"[0]split[a][b];[b]reverse,trim=start_frame=1,setpts=PTS-STARTPTS[r];[a][r]concat=n=2:v=1[v]"
-map "[v]" -c:v libx264 -pix_fmt yuv420p out.mp4` (concatenating two *independent* ping-ponged clips
only looks seamless because both share the same source first frame → ≈cover at every join; a small
re-synthesis jump remains — true seamless needs conditioned chaining).

---

## Motion learnings (what actually works)

- **Subtle motion ≫ big gestures.** Big motion → distortion. Keep it small.
- **Hands are the #1 distortion source.** Hand-to-face gestures (**hair-play, ear-tuck**) **broke
  the hands** every time. **Keep hands DOWN / out of frame** — added to `DEFAULT_NEG`
  (`raised arms, hands near face, touching face, touching hair, broken fingers, mangled hands`).
  Hands-down head/lean motion came out clean.
- **Left/right is unreliable** — the model ignores "left side of frame" (tucked on the wrong side).
  Re-rolling seeds is a coin-flip; don't promise a specific side.
- **Distinct multi-beat choreography does NOT read in one short clip.** Wan I2V blends "first X,
  then Y, then Z" into one *averaged* subtle motion (a 4-beat "lean-left+smile → back → look-right
  → back" came out as a generic head sway). **→ each distinct beat needs its OWN segment.** This is
  the strongest argument for chaining (below) — it's not just for length, it's how you get distinct
  actions to actually happen.
- **TURBO is WEAK on hard / large / hand motion (user verdict, 2026-06-20).** On the 4-step distill,
  **hand movements and any "hard"/big movement (turns, spins, gestures) are NOT good** — they distort
  or smear. The distill trades motion-fidelity for speed; it's best kept to **subtle** motion.
  **Subtle motion holds up; anything energetic degrades.** For motion that *must* be larger/cleaner,
  the **non-turbo base 5B @ 50 steps is the better engine** (below).
- **VERDICT — TURBO IS OUT (user, 2026-06-20):** the 5B-Turbo (4-step distill) is **low quality, NOT
  fit for this project at ANY quant.** "So-so, depends on motion" — decent on subtle, bad on
  hands/turns/spins. **Quant does not fix it** (it's the distill, not the precision). **The production
  engine is the non-turbo base 5B @ 50 steps.** → that's the next test, and the engine to wire into
  the flow. **8-bit (`--int8`) is the sweet-spot quant *for the turbo model*** if it's ever used for a
  throwaway fast draft — but nothing shipped should use turbo.

---

## The FROZEN clip — the #1 failure, and the amplitude floor

Moved here from the `craft-motion-prompt` skill 2026-07-31 (it's a model finding, not a procedure).
Canonical for both `.claude/skills/craft-motion-prompt/SKILL.md` and `.claude/agents/animation-scout.md`
— keep those two pointing here rather than restating it.

**The most common Wan failure isn't distortion, it's a clip that doesn't move at all**, and the cause
is almost always the *prompt*, not the seed: soft/hedged verbs on the beat ("performs one slow blink",
"gaze lifts gently") **plus** heavy "stay still / motionless / planted / barely moves" language stacked
ahead of and onto the very part that's supposed to move. Wan averages that into "hold the pose."
Confirmed repeatedly (2026-07-02: a blink/gaze brief worded this way never blinked in any frame). The
moved-vs-frozen diff is concrete:

- **Frozen:** "she performs one slow, soft blink, then her gaze lifts gently… her head, face, eyes stay
  still and motionless."  ← soft verb + the moving part locked.
- **Moves:** "she **clearly and visibly** closes her eyelids fully then opens them, once, and her gaze
  **noticeably drifts** to the window and holds there."  ← definite verb, lock only the parts that
  genuinely *don't* move (shoulders/hands/hips — **never** "face/eyes" when the beat is facial).

So: **definite verbs on the one beat; "slow" describes SPEED, not whether it happens; lock only the
still parts, front-loaded.**

### Amplitude floor — definite verbs are necessary but NOT sufficient

Measured on a 12-clip fresh batch (2026-07-04, Nadia Short heroes): **verb strength alone does not
un-freeze a beat — amplitude does.** Every *small facial/head/secondary* beat rendered effectively
frozen **despite already using definite verbs** ("clearly and visibly tilts", "clearly swinging"),
while every *whole-body/prop* beat moved. Post-settle frame-diff (frozen < 0.6, moves > 1.2):

| beat class | example | motion |
|---|---|---|
| ≤20° head-tilt / chin-dip / breath / single-braid-sway | studio head-tilt, chin-dip, breath+braid | **0.18–0.43 FROZEN** |
| hand travels to a prop | reaching/lifting a prop¹ | 0.9–1.2 moves |
| torso/whole-body weight-shift, lean | contrapposto, settle onto braced arm | **2.5–3.9 MOVES** |

¹ The measurement was taken on a mug lift→sip→lower, but **never brief a GRIPPED cup/mug/glass** — fine
two-hand grip around a small handled object is a known WAI/Wan hand-anatomy failure (confirmed 2026-07-05,
Nadia's `cover_v2_1.png`: a hand blended into the sweater cuff as a stump). Use a prop that needs no fine
grip — a page turn, a railing under a resting forearm, a phone held loosely flat. See
`.claude/agents/scenario-scout.md`.

Steps made no difference (frozen at both 30 and 50). A commanded "about 20 degrees" head cant rendered
as ~0°. **Wan 2.2 TI2V-5B systematically under-drives small-amplitude beats.** Rules:

- **Every motion must have a visible-amplitude CARRIER with NET DISPLACEMENT** — a whole-body/torso/limb
  move that ENDS somewhere different: a torso/shoulder turn that settles to a new angle (measured
  3.0–4.6, the most reliable), a weight-shift/lean (2.5–3.9), a hand traveling to a prop (mug lift,
  ~1.2), an arm settling to the hip (~0.75, weak). Command MORE amplitude than you want.
- ⚠️ **HEAD-ONLY beats under-drive worst of all** — a head-tilt froze, and a bigger "turn ~30° and back
  to camera" head-glance ALSO froze (0.2–0.6, twice), because a there-and-back nets ~zero displacement
  and Wan averages it out. **Don't use a returning head-turn as the carrier.** If you want a head beat,
  make it one-way (`--no-loop`, turn and HOLD the new angle) and ride it on a torso turn.
- **Micro-beats (blink, breath, braid/hair sway, small tilt, chin-dip, smile-easing-in) are UNRELIABLE
  as a standalone motion** — plan them only as *follow-through riding on a carrier* (breath + braid sway
  happen *because* she shifts her weight), never as the sole beat of a clip.
- **When the Stage-5 rule asks for "3 slow + 1 medium," the 3 "slow" ones still need carriers** — do NOT
  make them pure facial micro-beats, or you ship 1 mover + 3 frozen (exactly what happened here: 6 of 8
  motions froze). "Slow" = unhurried speed of a *real, visible* movement, not a tiny one.
- The subtle-to-moderate ceiling still holds (`.claude/agents/animation-scout.md`). Aim for the
  **visible middle** — above the frozen floor, below the distortion ceiling.

---

### Background shimmer / "boil" — the render fixes AND the finish fixes

A detailed static background crawls/flickers while the subject moves; busy backgrounds are far worse
than calm/dark ones. Fixes stack, in this order:

**At render time** (verified "way better" 2026-06-27, extended 2026-07-05):
1. **Pre-resize the init to EXACTLY 704×1280 with Lanczos** before `--image` — an uncontrolled internal
   downscale aliases fine detail into flicker; a raw 1080 input shimmers noticeably more.
2. **steps 30 → 50.**
3. **LEAD the prompt with an absolute background-freeze lock, BEFORE any motion words**, and drop CFG
   to **~5** (high CFG amplifies background regeneration): *"Static locked-off camera. The entire
   background is a single frozen still photograph that never changes, moves, ripples, shimmers, or
   flickers — completely still, sharp and stable the whole clip."* Then eye/identity locks, then the
   ONE motion. (Prompt text lives in `.claude/agents/animation-scout.md`.)
4. **Anti-background-motion negatives** (background moving/warping/boiling/shimmer/crawling textures).
5. **Pick calm backgrounds at render time** — the prompt alone cannot save a busy one.

**As a finish, no re-render** (measured on background frame-diff, see the gate below):
- **RIFE 24 → 60 fps already halves shimmer** — raw 24 fps clip 1.73 → 4K 60 fps loop **1.14**.
- **Temporal denoise kills the rest:** `ffmpeg -i clip.mp4 -vf "hqdn3d=1.5:1.5:8:8" …` — strong temporal
  (8:8), light spatial (1.5:1.5). Smooths frame-to-frame boil while preserving subject sharpness and the
  subtle motion; measured **1.73 → 1.16**, loop **1.14 → 1.02**. No ghosting on subtle motion. Cheap to
  re-mux: denoise the SHORT 4K loop, then stream-loop `-c:v copy` out to length.

**The quantitative gate** (a full-frame visual glance misses boil that this catches): sample ~16 frames,
compute mean absolute frame-to-frame diff over a **background mask** — exclude the central subject column,
roughly 30–80 % of width — at 320×568 grayscale. **PASS if background-diff < ~1.2**; above that it's
SHIMMER → denoise as above, or re-render with a calmer background. There is no longer a script for this
(`shimmer_qc.py` was unwired and deleted 2026-07-31, in git history); `animation-validator` judges boil by
eye, so re-implement the measurement (ffmpeg extract + PIL/numpy, ~20 lines) if a pool is borderline.

---

## Prompting (what we learned + ways to improve)

**Learned — what makes a motion prompt work:**
- **MOTION-FIRST prompt for the base 5B (I2V) — the image already locks content (2026-06-20).** Since
  the `--image` init conditions character/outfit/car/scene via the VAE-latent path, **re-describing
  the static scene wastes prompt budget and can fight the image.** A trimmed **motion-first** prompt
  (drop the "blonde / navy bodysuit / white car / garage" description, keep only the *motion* + a few
  identity-preservation cues like "same face and same outfit throughout, consistent character") is the
  better default for the base engine. A/B'd at half-720 (same seed/res/frames/steps, only the prompt
  changed): `output/animate_test/5b_base_nf4_half720/subtle1/` (full description) vs `…/subtle1_tuned/`
  (motion-first). **CAVEAT:** the detailed character description still earns its keep for **turns/spins**
  where the model must invent the **unseen back** — keep describing the back there. So: motion-first for
  subtle/front-facing motion; add back-of-character detail only when the clip shows the back.
- **Turbo runs NO CFG / NO negative prompt** → the positive prompt does *all* the steering. Be
  exhaustive; fold anti-distortion cues into the positive ("clean well-formed hands, undistorted
  face, anatomically correct") since there's no negative to lean on.
- **Describe the CHARACTER in detail** (hair colour/length/part, eyes, exact outfit + colours,
  accessories, the setting/car). This is the #1 accuracy lever — without it the model reinvents the
  outfit, especially when rendering her **back** during turns. (For our cover: long center-part
  blonde hair, amber eyes, navy+white racing bodysuit w/ high collar + cleavage cutout + white
  detached forearm sleeves, white JDM car, garage.)
- **Reinforce consistency**: "consistent character design, exact same hairstyle, same outfit" fights
  identity/outfit drift across the clip.
- **Motion must describe the RETURN for loops** ("turns 180° then turns back") — FLF only pins the
  two endpoints, it doesn't choreograph the path back.
- **"stays in the exact same spot, does not walk / move from position"** stops location drift during
  turns; **"camera and background stay perfectly still and locked"** keeps the bg static.
- **Subtle ≫ big** for quality; **keep hands down / out of frame** (hands = #1 distortion source).
- **Left/right is ignored** by the model — don't rely on a specific side.
- **Distinct multi-beat sequences don't render in one clip** (Wan blends them) → one clear action per
  clip, chain for sequences.
- **Base model (CFG) negatives:** the negative matters, BUT avoid motion-suppressing terms
  ("turning, big movement, turning around") when you *want* motion — use **anti-distortion-only**
  negatives. `--negative` overrides `DEFAULT_NEG` per run for exactly this.

**Ideas to improve prompts further (TODO / experiment):**
- **Auto-derive the character sheet via vision** — have the driving agent `Read` the cover PNG →
  blonde/amber/outfit/car description → auto-inject into every motion prompt. Removes the manual
  describe step and scales to any cover. **Highest-value automation for accuracy.**
- **LLM-authored motion prompts** — ✅ BUILT as the `craft-motion-prompt` skill
  (`.claude/skills/craft-motion-prompt/`): short idea → full motion-first prompt encoding all
  the learnings below (subtle>big, hands down, loop-return, frame-lock, anti-distortion in the
  positive, CFG-negative split). Same pattern as `craft-image-prompt`. Optional agent-vision (`Read`
  the cover PNG) character-sheet step folded in for turns/spins.
- **Describe the back explicitly** for turn tests ("from behind: same long blonde hair and the back
  of the navy/white bodysuit") to guide the unseen-side rendering.
- **Anchor the background** ("same garage, same white sports car behind her") to hold the bg.
- **Temporal/speed words** ("slowly, smoothly, gradually") to tune motion speed + smoothness.
- **Style anchors** ("modern anime, clean cel shading, crisp line art") to hold the aesthetic.
- **Motion-magnitude calibration** — explicit "small/subtle" vs "one full/complete" to dial amount.
- **Per-motion negative presets** (base model) — a subtle preset vs a turn/spin preset.

## 8-15 s final loops = chaining — WIRED (`--chain N`)

**Built (2026-06-20):** `animate(..., chain=N)` / `--chain N` loads the pipe ONCE and renders N
back-to-back segments, each `image=` the **previous segment's last frame**; the **final** segment
sets `last_image=cover` to close the loop; frames are concatenated with the **1 duplicate seam frame
dropped** per join. `chain=1` is unchanged single-clip behaviour. Pair with `--resident`/`--int8`/
`--nf4` (resident, no per-segment offload reload). **Use to push bf16 past its ~2.5 s resident
ceiling** (e.g. `--resident --frames 49 --chain 3` ≈ 6 s of bf16-quality). Identity can drift across
segments (each re-generates from a generated frame) — fewer/longer segments = fewer seams = less
drift, so prefer the largest `--frames` that fits over more segments.

One generation caps at ~5 s, so a longer final = **stitched segments**:
- **seg 1** conditioned on **frame A** (start/cover pose) → ends pose B
- **seg 2** conditioned on **seg-1's last frame (B)** → ends pose C
- **seg 3** conditioned on **C**, with **`last_image = A`** → returns to start
- concat → seamless **10 s (2 seg) / 15 s (3 seg)** loop, **distinct motion per segment**.
- **Joins are seamless** because each segment starts from the *actual* last frame of the previous;
  Wan re-synthesizes that first frame (≈, not pixel-identical) so **trim the 1 duplicate frame** at
  each seam (invisible with subtle motion + on-twos). **Drift stays small over 2-3 segments**
  because each segment re-anchors to a real frame.
- **Cost makes the turbo mandatory:** 3 × 121-frame segments at base-5B/50-steps ≈ **hours**; at
  4-step **turbo** ≈ **~15-25 min total**.
- Other length options: **ping-pong** a 5 s clip → ~10 s (mirrored, free); **repeat** the 5 s loop
  (the cover plays for the whole song regardless, so a clean 3-5 s loop on repeat is standard).
- **TODO:** write a `chain_loop()` routine (render seg → grab last frame → next seg → final seg
  with `last_image=A` → concat + seam-trim).

---

## Speed models being evaluated (testing all)

| Config | Model | Steps | Status / setup |
| ------ | ----- | ----- | -------------- |
| **5B base** | have it | 50 | ✅ **THE PRODUCTION ENGINE** (user verdict 2026-06-20); quality bar. Next: run the 4-motion test here. |
| **5B Turbo** | `quanhaol/Wan2.2-TI2V-5B-Turbo` — 4-step Self-Forcing distill of *our* 5B | **4** | ⛔ **RETIRED — too low-quality for this project (user, 2026-06-20); UNWIRED, code deleted 2026-07-31.** It was once wired (a `--turbo` flag + a `convert_wan_turbo.py` converter → `D:\ai-music\wan-turbo\transformer`) and *fast*, but quality is so-so/bad on real motion — the earlier "4-step ≈ 50-step" was wrong on quality. Both the flag and the converter are gone; git history has them. Not for anything shipped. |
| **14B base** | `Wan-AI/Wan2.2-I2V-A14B-Diffusers` (dual high/low-noise expert, 2× ~14B) | ~40–50 + CFG | ✅ **WIRED** (`--arch 14b`, `animate_14b()`). On disk (118 GB). NF4 each + CPU offload. **But motion-limited on 16 GB — see "14B reality" below.** |
| **14B Turbo** | 14B base + `lightx2v/Wan2.2-Lightning` `A14B-4steps-lora-rank64-Seko-V1` (high+low LoRAs, on disk, 2.3 GB) | **4** | ✅ **WIRED** (`--arch 14b --lightning`, LoRA applied per expert via `load_lora_adapter`). Fast but **near-static** (distill kills motion, same as 5B turbo). |

### 14B reality on a 16 GB GPU (measured 2026-06-20 — READ THIS before using `--arch 14b`)

The A14B is **two ~14B experts** (high-noise `transformer` + low-noise `transformer_2`, switch at
`boundary_ratio`). Wired in `animate_14b()`: both experts quantized + `enable_model_cpu_offload`
(only the active expert sits on the GPU; bnb-quant + offload **works**, and `--lightning` applies the
4-step LoRA per expert). **But the hardware verdict is harsh:**

- **16-bit (bf16) is IMPOSSIBLE here.** One bf16 expert = ~28 GB > 16 GB VRAM (won't fit even one with
  offload); both = ~56 GB > 34 GB RAM (can't even load). **Only NF4 (~7 GB/expert) and int8 (~14 GB,
  already tight) fit.** (bf16 only worked on the *5B* because that's ONE ~10 GB transformer.)
- **Frame ceiling is brutal:** 25f clean (13.8 GB ded / 0.12 shared / 18.9 s/it), **49f spills HARD
  (111 s/it)**, **121f = catastrophic** (15.5 GB VRAM + **13.3 GB spilled to system RAM**, a single
  step >15 min, free RAM → 6 GB = near the **C: pagefile freeze** line). GPU stays 100% (computing,
  not hung) — just PCIe-thrashing.
- **So the 14B CANNOT do the 5B's 5 s (121f) length at usable speed on 16 GB.** Est. at 121f: turbo
  (4 steps) ~1–1.5 hr/clip; **base (40–50 steps) ~12–17 hr/clip** — impractical. It's frame-locked to
  ~1 s (25f) clips here. **The 5B is the only engine that fits a real 5 s clip.**
- **CFG ~doubles activation memory** (the base batches cond+uncond) → the base spills *more* / fits
  *fewer* frames than the turbo at the same count. This is why `--offload` exists (below).
- **Net:** the 14B's only edge on 16 GB is *per-frame* quality at ~1 s clips, NOT motion length. For a
  moving cover loop, the **5B base @ 50 steps** (fits 121f / 5 s) remains the engine.

### `--offload` (2026-06-20) — graceful spill for the BASE at full length
Forces `enable_model_cpu_offload` even with `--int8`/`--nf4`. The resident path (`pipe.to("cuda")`)
**OOM-CRASHES** when the working set exceeds VRAM (int8 5B at 121f crashed; the base's CFG makes it
worse); offload **spills to system RAM gracefully instead** (slow, but completes). Use for the **5B
base (CFG) at full 121f**. The 5B is small (~5 GB int8 weights, one transformer), so the activation
spill won't threaten a RAM freeze the way the 14B's two experts do.

### GOAL (user): try ALL engines at their BEST settings + optimizations, minimal quality sacrifice

| Engine | Best steps | Fits 5 s (121f) on 16 GB? | Verdict (2026-06-20) |
| ------ | ---------- | ------------------------- | -------------------- |
| **Base 5B** | 50 | ✅ yes (int8+`--offload`, spills gracefully; or bf16+offload) | **THE engine** — only one that does a real 5 s clip with motion |
| 5B-Turbo | 4 | yes (NF4 resident) | ⛔ retired — distill kills motion |
| 14B base | 40–50 | ❌ ~12–17 hr/clip (impractical, see "14B reality") | motion-limited to ~1 s on 16 GB |
| 14B-Turbo | 4 | ❌ ~1–1.5 hr/clip + near-static | distill kills motion AND frame-locked |

- **RIFE = model-agnostic**, applies to every engine (smoothness + render fewer frames → speed).
- **TeaCache** only helps the many-step engines (5B base, 14B base), not the 4-step distills. Still TODO.
- **The "14B = best quality" plan was wrong on 16 GB hardware:** the A14B's two ~14B experts can't fit a
  5 s clip's activations alongside themselves, so it's frame-locked to ~1 s and the LoRA ecosystem
  (anime/RealismBoost, A14B-only) is moot for our use. **The 5B base @ 50 steps won** — it fits 5 s and
  actually moves. The anime LoRAs (`D:\ai-music\lora\anime`, A14B-only) stay unused for now.
- **Plan order:** ✅ 5B-Turbo (retired) → ✅ 14B base+turbo wired & tested (motion-limited, see above)
  → **now: 5B base @ 50 steps, int8 + `--offload`, full 121f = the real quality test / production run.**
- **Anime LoRA — DOWNLOADED & staged** at `D:\ai-music\lora\anime\`:
  `wan2.2_i2v_animestyle_v2_high.safetensors` + `..._low.safetensors` (Civitai "Anime Style [WAN 2.2
  I2V]" v2.0, **A14B**, 153 MB each). It ships as **separate high-noise + low-noise** files → apply
  high→`transformer` (high-noise expert), low→`transformer_2` (low-noise expert) on the **14B** only
  (won't load on the 5B). **`CIVITAI_API_KEY` is in `.env`** (gitignored) for pulling more (download:
  `curl -H "Authorization: Bearer $KEY" https://civitai.com/api/download/models/<versionId>`). Still
  TODO: a **RealismBoost / hand-fix** LoRA (find its Civitai id) — directly targets our broken-hands.

---

## Quality control (deferred — "option 1" chosen first)

- **Option 1 (prevention, chosen):** subtle/returning motion, hands down, enough steps (50 / real
  distill), strong negatives, 720p. This is the cheap, effective lever.
- **Option 2 (QC loop, later):** have the driving agent `Read` **sampled animation frames** for
  anatomy/defects (esp. any frame with a hand up) + a **Laplacian
  sharpness** gate + a **frame-0 identity-consistency** check → score the take → **best-of-N +
  regenerate** failures (the same pattern as the music `quality_gate.py` gate). + optional Real-ESRGAN
  sharpen of kept frames *after* QC. Build around whichever engine wins (base vs turbo) — don't wire
  QC to an engine we might swap.

---

## CLI (`animate_cover.py`)

```
--image <png>     cover still to animate (raw / pre-upscale ideally)
--out <mp4>
--prompt "..."    motion description (default = subtle living-portrait)
--seed N
--max-side N      long-side render res (default 1280 = 720p; lower = faster/softer)
--frames N        4n+1 (49/65/81/121…); default 65 (animate_cover.NUM_FRAMES, user 2026-06-29)
--steps N         denoise steps (default 50 = quality bar; turbo uses 4 — do NOT raise to 8, artifacts)
--nf4             4-bit quant (~3 GB) → 121 frames resident; most loss
--int8            8-bit quant (~5 GB) → ~121 frames resident; higher fidelity than nf4 (sweet spot for 5 s)
--resident        force unquantized bf16 onto GPU (best quality, only ~49-61 frames) — pair with --chain
--offload         force CPU offload even with --int8/--nf4 (spills gracefully vs OOM-crash) — for BASE @ 121f
--chain N         N stitched segments (each from prev last frame; final loops to cover) for >5 s loops
--arch 5b|14b     5b = TI2V-5B single transformer (default); 14b = I2V-A14B dual-expert (NF4/int8 + offload)
--lightning       14b only: 4-step distill LoRA per expert (the "14B turbo"); else base ~40-50 steps + CFG
--cadence N       1=smooth, 2='on twos' (anime), 3='on threes'
--pingpong        mirror-loop (for one-way gestures); else first==last loop
--no-loop         open-ended forward clip
--dispatch        run detached via Task Scheduler (evict LLM → animate → reload), like gen_image.py
```

Test outputs live in `output/animate_test/`. Good references: `cover_loop.mp4` (subtle, 50-step,
first==last) and `cover_hair_720_50_anime.mp4` (on-twos). Feed the **raw pre-upscale** cover when
wiring into the flow (Wan renders ≤720p, so the x4 upscale is wasted before video).

---

## Optimizations

### RIFE frame interpolation — INSTALLED & working (model-agnostic; speed + smoothness)
**The big win:** frames are the dominant render cost, so **render FEWER frames (fast) → RIFE
-interpolate up to smooth 24 fps**. Hits speed AND the "cover_loop smoothness" bar at once, and works
on **any** engine (base 5B / turbo / 14B). Also smooths/lengthens any existing clip with **no
diffusion re-render**.
- **Binary:** `D:\ai-music\tools\rife-ncnn-vulkan-20221029-windows\rife-ncnn-vulkan.exe` (Vulkan,
  no Python deps; **confirmed running on the 4080 SUPER**, fp16). Models include **`rife-anime`**
  (anime-optimised — use for our content) and **`rife-v4.6`** (best general, supports arbitrary
  target frame count via `-n`).
- **Usage:** extract frames → `rife-ncnn-vulkan.exe -i in_dir -o out_dir -m rife-anime -n <target>`
  → re-encode. Verified: cover_loop 81→161 frames @48 fps, interpolated frame clean (no ghosting).
- **Two modes:** (a) keep duration, **double fps** (smoother playback); (b) **render fewer + fill**
  (e.g. gen 25 frames, RIFE→49 @24 fps = ~2× generation speedup at the same smoothness). Mode (b) is
  the speed play. **Wired as `--interpolate N`** (`rife_interpolate()` in `animate_cover.py`: extract
  → RIFE → re-encode at fps×N, same duration). **Default model `rife-v4.6`** — `rife-anime` ONLY does
  2× and **errors if passed `-n`** (it has no arbitrary-target support), so the wired `--interpolate`
  (which uses `-n`) must use `rife-v4.6`; use `rife-anime` only for manual pure-2× passes.
- ffmpeg `minterpolate` is a zero-install lower-quality fallback.
- **Model choice (tested on `cover_loop`):** `rife-anime` is anime-tuned (holds line-art edges / flat
  colors better) but only does **power-of-2** (24→48→96); **`rife-v4.6`** does **arbitrary `-n`**
  targets (exact 60/120 fps). So use `rife-anime` for clean 2×/4× and `rife-v4.6` when you need an
  exact odd fps. Comparison clips in `output/animate_test/`: `cover_loop_anime_2x_48fps.mp4`,
  `..._anime_4x_96fps.mp4`, `cover_loop_60fps.mp4`, `cover_loop_120fps.mp4` (all 3.375 s, same content).
- **`YouTube caps at 60 fps`** (HD/4K) → **60 fps is the shippable target** (and most displays are
  60 Hz); 120 fps is experiment-only. Practical sweet spot: **48-60 fps** via `rife-anime` 2× (48) or
  `rife-v4.6` (60). Pick the default once the user eyeballs the comparison.
- **TeaCache** (training-free caching) — ~1.5-2.2× free speedup on the BASE 5B 50-step renders, no
  retrain, conservative threshold = no visible quality loss. Stacks with everything. (`welltop-cn/
  ComfyUI-TeaCache`, `wan22-cache-infer` claims up to 3× with TeaCache+FBCache.)
- **Wan 2.2 LoRAs (anime style + RealismBoost/hand-fix)** — anime-style + a "RealismBoost / Detail
  Enhancer" LoRA *trained to fix face & HAND artifacts* (our broken-hands problem). **CAVEAT:** these
  are almost all trained for the **A14B** (the "Low/High Noise" naming), **likely NOT loadable on the
  TI2V-5B** (single transformer). So the **LoRA ecosystem is a real argument for the 14B path**; the
  5B's edge is being light + the turbo. Verify 5B compatibility before relying on any.
- **DLSS 3 Frame Generation / Optical Flow Accelerator (the 4080 SUPER is Ada → has OFA hardware).**
  The dedicated **Optical Flow Accelerator** that powers DLSS-FG could interpolate frames in hardware,
  potentially faster than RIFE on the CUDA cores. **Research needed:** DLSS-FG itself is a *real-time
  game-engine* API (Streamline SDK), NOT an offline video-file tool — but the underlying OFA is
  exposed via NVIDIA's **Optical Flow SDK**, and some interpolators can target it. Investigate whether
  the OFA is usable for offline mp4 frame-gen (vs CUDA RIFE) as a faster interpolation backend. Don't
  build yet — research first.

## int8 base-5B @ 49f — VERIFIED (2026-06-20)

Ran the **base 5B @ 50 steps, int8, 49 frames** (the fast-iteration config) on two covers with the
`craft-motion-prompt` subtle living-portrait prompt. **Both clean: no distortion, face/identity/outfit
stable, seamless first==last loop.** Even an in-frame **clasped-hands** cover held up (hands "clasped
and still" + anti-distortion positive cues — no melt). int8 49f stays **resident, no spill/crash**.

- **Aspect drives cost more than expected:** **16:9 1280×736 ≈ 5.8 s/it → ~5 min/clip**; square
  **1280×1280 ≈ 12 s/it → ~10 min/clip**. Square has ~1.7× the pixels and attention is O(tokens²), so
  square is ~2× slower. **Production 16:9 is the cheaper aspect** — good.
- **CFG cost confirmed:** base @ CFG 5 is ~2× the s/it of the no-CFG turbo (two forward passes/step).
  Don't chase CFG=1 to claw it back (off-distribution on the undistilled base — see CFG note).
- **Motion came out SUBTLE** on the default subtle prompt — quality-safe but gentle; may need a slightly
  stronger (still hands-down) motion description if "barely alive" isn't enough.
- **WINK works (user: "wink was great") on the DEFAULT loop at int8 49f** — a "one single slow playful
  wink, smoothly closing and reopening one eye" prompt. It renders as a (both-eye) blink-down-and-up, and
  despite mid-clip stills showing eyes closed it plays clean and loops fine — **NO `--pingpong` needed**.
  **LESSON: judge motion/loop from the actual clip, NOT sampled stills** (stills made it look like a
  loop-jump; playback was great). Subtle, slow, hands-clasped facial gestures are a reliable lane.
- Outputs: `output/animate_test/int8_49f_alive/{0_5_alive.mp4 (square), cover_v3_alive.mp4 (16:9),
  cover_v3_sway.mp4, cover_v3_wink.mp4 (✅ good), cover_v3_sway15.mp4 (15° tilt test)}`.
- **`--no-loop` for visible one-way motion:** the first==last loop AVERAGES a tilt back down to ~nothing
  (a 15° "head sway" with loop on barely moved). For motion you can actually SEE, use `--no-loop` (head
  turns and stays); re-close to a seamless loop later with `--pingpong`. Tested at 30°: `cover_v3_sway30_noloop.mp4`.
- **CHAINING VERIFIED on int8 (2026-06-20):** `--chain 2` at 61f/seg → log "chain seg 1/2 +61 → seg 2/2
  +61 (total 121)", 1 seam frame dropped → **121f / 5.04s** single mp4, final seg closes loop to cover.
  ~13 min for 2 segments (pipe loads once, ~6 min/seg denoise). **int8 chain math: chain 2 ≈ 5s, chain 3
  ≈ 7.5s** (each seg ≤61f stays int8-resident). Output `output/animate_test/int8_49f_alive/29_13_alive_chain2.mp4`.

## LivePortrait trial — PAUSED mid-setup (resume here)

Trialing **LivePortrait** (KwaiVGI/LivePortrait) as the *subtle face-life* tool (blink, expression,
small head/shoulder motion — NOT full body; that stays Wan). It's **driven by a driving video /
motion template**, not a text prompt. Confirmed via research it officially supports cartoon/anime/
artistic portraits, but the stock **insightface detector is trained on real faces and often fails
to detect anime faces** — that's the make-or-break to test first.

**State when paused (2026-06-20):**
- `git clone --depth 1 https://github.com/KwaiVGI/LivePortrait.git` into `D:\ai-music\` — kicked off,
  **verify it completed** (`ls D:\ai-music\LivePortrait`) on resume.
- Isolated venv `D:\ai-music\.venv-liveportrait` (from `.venv`'s py 3.11.9) — **NOT yet created**
  (the create command was interrupted). Use a separate venv, never cross-install (torch pins differ).
- Test source image chosen: `output/covers/wai_test/0_5.png` (clearest front-facing anime face).

**Remaining steps:** create `.venv-liveportrait` → install torch (cu124+) + `pip install -r
requirements.txt` (watch insightface build + onnxruntime-gpu/CUDA match on Windows) → `hf download
KwaiVGI/LivePortrait --local-dir pretrained_weights` → `python inference.py -s <0_5.png> -d
assets/examples/driving/d0.mp4` → eyeball the `_concat.mp4`. If insightface can't find the anime
face, the finding is "stock LivePortrait needs a swapped anime-face detector (e.g. via ComfyUI
nodes)" — note it and stop.

## Not yet done
- **Pick the winner** of the current quant sweep: int8 single 5 s clip vs bf16 chained ~6 s — the
  user reviews `output/animate_test/{int8_full,bf16_chain}/` and decides quality-vs-length.
- Same 4-motion test on **base 5B @ 50 steps** (NF4 to make 121 frames viable) as the quality bar,
  then **14B** (A14B base + Lightning 4-step LoRAs + anime LoRA) for the likely best-quality path.
- Wire `animate()` into `run_full_flow.py` at the **raw cover** stage; teach the compose-video
  step to loop the MP4 instead of a still image.
- QC loop (option 2) once the engine is locked.

Done: 5B-Turbo converted + validated (`--turbo`); quantization axis (`--nf4`/`--int8`/bf16
`--resident`) + resident frame ceilings; **chaining (`--chain N`)** for >5 s loops; 8-step-artifacts
finding (stay at 4).
