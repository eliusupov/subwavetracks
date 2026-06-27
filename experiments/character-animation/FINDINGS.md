# Character Animation — Full Findings

Complete knowledge dump from the exploration to animate a recurring character girl (Mira) in
**anime / WAI-Illustrious style** on an **RTX 4080 SUPER (16 GB)** + **34 GB RAM**, no paid APIs.
Two goals emerged: (1) bring a still "alive" (breathe / stretch / bounce), and (2) **drive her with
a motion video** (dance). This is the reasoning behind the code parked on this branch.

---

## TL;DR — the validated recipe

> **ComfyUI + Wan 2.2 5B Fun Control (GGUF Q8) + DWPose(no-bbox) + FK retarget + render /32 + Real-ESRGAN upscale.**

- The **5B Fun Control** is the sweet spot for 16 GB: near-lossless at Q8 (~5.4 GB), fits with
  headroom (~8 GB peak at 480p), holds **anime + the exact character** because it's
  *image-conditioned*.
- **DWPose with NO person-detector** is the only thing that reads an **anime** pose.
- **FK retargeting** (keep the character's bone lengths, transfer only the driver's joint angles)
  is mandatory for video-driven motion — a naive scale retarget crunches her proportions.
- Render width/height **must be divisible by 32**.
- **Image quality** is mostly **render resolution + upscale**, not a bigger model.

---

## 1. The core constraint that shaped everything

Mira's identity lives in an **SDXL (WAI-Illustrious) LoRA**. The good *video* models are a different
architecture, so **her SDXL LoRA cannot be used on any video model** (would need retraining). That
forces one of two routes for "her, as video":
- **(A) I2V / control from a WAI render** — generate her still with her SDXL LoRA, then animate that
  still with a video model that *preserves the input image*. ← what works.
- **(B) Train a new character LoRA on the video model itself** (e.g. a Wan LoRA) — deferred; the
  "native T2V of her" endgame, ~half a day to set up.

WAI = Illustrious = an SDXL fine-tune. There is **no good SDXL-native video model** (see §3), so the
WAI look only reaches video via route A (image-conditioned) or route B (retrain).

---

## 2. Models / approaches tried — verdicts

| Approach | Fits 16 GB? | Anime? | Keeps HER? | Verdict |
|---|---|---|---|---|
| **Wan 2.2 5B I2V** (animate a still) | ✅ easy | ✅ (from the still) | ✅ | Works. Clean for *gentle* motion; "noise" only on aggressive asks. |
| **Wan 2.2 5B Fun Control** (pose-driven) | ✅ (~8 GB) | ✅ | ✅ ⭐ | **Best for preserving a specific character.** Validated path. |
| AnimateDiff-SDXL (beta adapter) | ✅ | ✅ (her LoRA) | ✅ identity | ❌ Motion is a **slideshow** — the SDXL beta motion module is too weak. Dead end. |
| AnimateDiff-SD1.5 (Lightning/v3) | ✅ | ✅-ish | ❌ | Good motion BUT SD1.5 → **can't load her SDXL LoRA**. Wrong style. Dead end. |
| Hotshot-XL | ✅ | meh | — | SDXL-native T2V but 1-sec, weak motion, abandoned (xAI acquired). Dead end. |
| VACE 1.3B | ✅ | ❌ renders **realistic** | ❌ | Too weak to hold the anime reference. |
| VACE 14B (GGUF) **in diffusers** | ❌ thrash | — | — | Transformer + video activations overflow 16 GB; `sequential_cpu_offload` is **incompatible with GGUF** (KeyError). |
| Wan 2.2 Fun Control **14B** | ❌ thrash (dual-expert) | — | — | Same overflow. Not worth it on 16 GB. |
| **Wan 2.2 Animate 14B** (ComfyUI) | ✅ (~15.4 GB via ComfyUI offload) | ✅ | ❌ **loses identity/color/dims** | RUNS on 16 GB, does full dance + hands + face, BUT it's a **replacement** model → re-synthesizes the character, pulls toward the driver. Wrong tool for *preserving* a specific anime character. |

**Key cross-cutting lessons**
- **Diffusion has no "temperature."** Variation levers = seed (lottery), CFG (adherence), steps.
- **A smaller model at high quant beats a bigger model at very low quant.** 5B Q8 > 14B Q2. Q4_K_M
  is the practical floor; Q2 is too lossy.
- **ComfyUI > our diffusers scripts for big video models** — native block / T5-CPU offload makes the
  14B *fit* where diffusers `model_cpu_offload` thrashed and `sequential_cpu_offload` crashed on GGUF.
  This is the single biggest infra lesson: use ComfyUI for the heavy control/animate models.

---

## 3. Pose detection (the anime wall — SOLVED)

- **OpenPose returns 0 poses on anime** (trained on real photos; the person-detector doesn't see an
  anime character). **DWPose with the yolox person-detector also returns 0** for the same reason.
- ✅ **Fix: run the pose ESTIMATOR with no bbox detector** (`DwposeDetector.from_pretrained(...,
  det_filename=None)`) so it uses the whole image as the person region. Got **15/18 keypoints** on a
  seated anime girl. This is *the* unlock. (`detect_pose.py`, `dwpose_nobbox.py`.)
- DWPose returns keypoints in **pixels of the input image** → normalize by the image W/H.
- Occluded limbs (an arm in front, off-frame legs) come back missing — handle as `None`, don't draw.

---

## 4. Retargeting (video-driven) — FK, not scale

- **Naive retarget (root-align + single torso scale) CRUNCHES the character** — it imposes the
  *driver's* limb proportions onto her ("dimensions are off"). This was a real failure.
- ✅ **FK retarget**: build a bone tree from the neck hub; for each bone use the **driver's
  direction** but the **character's own bone length** (measured from her detected pose). Reconstruct
  from a fixed neck root → her proportions are preserved, only the *angles* transfer.
  (`motion_transfer.py`.)
- Keep the **root (neck) fixed** across frames so she stays in place (frame doesn't wander).
- **Hands jumble** on full arm motion (hands are the #1 distortion zone, like eyes). Fix: `--arm-damp`
  blends the arm bones toward the character's *rest* pose → hands stay still while body/legs dance.
  (The "proper" fix is feeding hand keypoints, but DWPose on a fast-moving driver detects hands
  poorly → often worse.)

---

## 5. Procedural motion authoring (for simple "alive" loops)

When you DON'T have a driving video, hand-authored parametric motion on the detected skeleton works
well for simple moves (and is CPU-instant to iterate):

- **Bounce / press**: a real seated press is **lat-driven** — she presses DOWN through planted hands
  (arms straighten via 2-bone IK), shoulders **depress** (pull down, no shrug), body lifts. Shoulder-
  *shrug-up* looks unnatural/floaty. Use **asymmetric easing** (fast ease-out push → brief float →
  gravity fall), not a symmetric sine. (`animate_detected.py`, `skel_quality.py`.)
- **Stretch / "tilt head back"** = **chin up** = nose/eyes rise MORE than ears (face lifts toward
  ceiling). Do it as **pure vertical translation, NOT rotation** — rotating the torso made the whole
  **frame appear to rotate**. (`animate_stretch.py`.)
- **"Frame must not move/rotate"**: keep hips/legs/background keypoints fixed, move only the intended
  part by translation. Verify with corner-pixel drift (≈0 = locked).
- **2-bone IK** for a planted arm: wrist fixed, shoulder moves, solve the elbow with law-of-cosines
  so the arm **straightens without stretching**. Note: if the rest arm is *already straight* (e.g. a
  leaning-on-a-straight-arm pose), any lift overstretches the forearm → **pick an image whose pose
  has slack for the intended motion** (image choice matters as much as the math).

---

## 6. Secondary motion / physics (breasts, hair)

- The **skeleton can't drive breasts/hair** (not keypoints). Secondary motion comes from the **video
  model's learned physics**.
- **Free levers (no LoRA):** (1) **prompt for it** — "breasts bounce/jiggle with weight, momentum,
  follow-through, settle; hair sways"; (2) **bigger/faster primary motion** = more momentum = more
  induced jiggle. Measured chest-region motion at ~2× overall motion when working (= real jiggle).
- **Faster cadence** induced more secondary motion everywhere (chest + head/hair), but pushed
  anatomy distortion — there's a real **motion-vs-distortion ceiling**; back off amplitude when it
  distorts.
- **Hair**: a short bob barely moves no matter what (little length); long hair would show far more.
- Wan 2.2 5B physics LoRAs exist (Civitai "Boob Physics", "Breast Play TI2V-5B") if more is wanted;
  base-5B LoRAs should load on the Fun-Control 5B (shared blocks). NSFW-leaning; scale to the
  character's flirtiness level.

---

## 7. Render settings & quality

- **Resolution MUST be divisible by 32** for Wan (480×832 ✓, **704×1280** ✓, 720×1280 ✗ → tensor
  mismatch "12880 vs 12840"). 704×1280 is the native vertical bucket.
- **Image quality is mostly resolution + upscale**, not model size. We rendered far too long at
  **480×832** (low). The 5B Q8 fits **704×1280** (2.4× the pixels) → big quality jump; then
  **Real-ESRGAN anime (anime6b) upscale** to 4K. (`shorts/upscale_4k.py`, patched to handle
  audio-less clips.)
- VACE/Fun recommended sampler: **UniPC + flow_shift** (3.0 @480p / 5.0 @720p), **30 steps**,
  **cfg 5**. Animate base ~20 steps. (The `lightx2v` 4-step distill LoRA accelerates Animate to 4
  steps if speed matters.)
- **Camera lock**: prompt "static locked-off camera, fixed framing, background still" + negative
  "camera movement, pan, zoom, tilt, rotating frame" → background corner drift dropped to ~0.1.
- **No blink**: negative "blinking, eyes closed"; the skeleton doesn't control eyes.

---

## 8. VRAM / RAM (16 GB 4080 + 34 GB RAM)

- **5B Fun Control Q8**: ~8 GB at 480p, ~11–12 GB at 704p. Comfortable.
- **14B (Animate) Q4_K_M**: ~15.4 GB peak via **ComfyUI native offload** + **umt5 to system RAM**
  (needs 24–32 GB RAM; we have 34). Single-model Animate fits where the dual-expert A14B doesn't.
- **The local Claude Code model also sits on the GPU (~13–15 GB)** — free it (kill the stale ComfyUI
  server / unload LMs) before a heavy render or it competes. Restart the ComfyUI server between model
  switches to clear cached models from RAM+VRAM.
- Windows WDDM **silently spills GPU overflow to shared system RAM** → looks like 100 % util but
  near-zero progress (thrash). If a render sits at step 0 for minutes, it's thrashing — reduce
  frames/res or use a model that fits.

---

## 9. ComfyUI setup (on D:, not in git)

- `D:\ai-music\ComfyUI`, run on the existing `D:\ai-music\.venv` (ComfyUI doesn't use diffusers;
  installing its reqs into the venv did NOT disturb torch/transformers/diffusers — verified).
- Custom nodes: **ComfyUI-GGUF** (city96), **comfyui_controlnet_aux** (DWPose), **VideoHelperSuite**
  (video I/O). Removed **ComfyUI-Manager** (it hung startup installing GitPython).
- Native nodes present for the Animate path: `WanAnimateToVideo`, `DWPreprocessor`,
  `PixelPerfectResolution`, `UnetLoaderGGUF`, `CLIPVisionLoader/Encode`.
- Driven **headless via the HTTP API** (`POST /prompt`, poll `/history`) — fits our script-based,
  no-GUI workflow. (`run_fun.py`, `run_animate.py`.)
- Models (single-file, ComfyUI format): GGUF transformer → `models/unet/`; umt5_xxl_fp8 →
  `models/text_encoders/`; VAE → `models/vae/`; clip_vision_h → `models/clip_vision/`.
  `hf_hub_download` preserves repo paths → flatten the files into the right folders.

---

## 10. Wan-Animate vs Fun Control — the identity verdict

The whole ecosystem uses **Wan 2.2 Animate** for "replace yourself in a video with a character," and
it's a genuinely better *workflow* (auto-retarget, hands, face/expression + lip-sync, lighting match,
SAM2 masking for in-scene replacement). **BUT it is a *replacement* model**: it re-synthesizes the
character toward the performer, so on our test it **lost Mira's identity, proportions, and color**
(the relight/driver bias). For **preserving a specific anime character exactly**, the
**image-conditioned Fun Control 5B preserved her far better**. Choose by goal:
- Preserve a specific character exactly → **Fun Control 5B + FK retarget**.
- Generic "turn this performance into a character," identity-flexible → **Wan-Animate 14B**.

---

## 11. Recommended next step (when resumed)

**Fun Control 5B + FK retarget @ 704×1280 + Real-ESRGAN upscale** — preserves identity/proportions/
color (the things Animate broke) at high quality. Arms: lock (clean hands, body/legs dance) or
arm-damp ~0.5 (some arm motion, accept minor hand softening cleaned by the upscale). The deeper
endgame for true text-to-video of her is **training a Wan character LoRA** (route B).

---

## 12. Process notes (meta)

- **Check feasibility BEFORE downloading/building.** The 14B-in-diffusers thrash and the missing
  `WanFunControlPipeline` were both avoidable with a 5-minute API/availability check first.
- **Measure, don't eyeball motion.** Frame-diff scores (overall / chest-region / corner-drift)
  caught frozen clips, jiggle, and camera drift that still frames hid.
- **Use a stable HF_TOKEN** for downloads (unauthenticated HF was ~1.5 MB/s; authenticated was
  many× faster).
