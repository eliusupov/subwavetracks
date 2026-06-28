---
name: cover-animation-wan
description: "animate_cover.py — Wan 2.2 5B turns the cover girl into a seamless looping video background; freeze fix, speed/loop/motion learnings"
metadata: 
  node_type: memory
  type: project
  originSessionId: a3d904d8-0e1a-42ca-9ae9-83e9d82de514
---

`src/music_channel/animate_cover.py` animates the **cover girl** (not the retro frame) into a
**seamless looping clip** for the video background, via **Wan 2.2 TI2V-5B** (diffusers
`WanImageToVideoPipeline`, Apache-2.0, in `.venv`). **Full details + resume-here in
[ANIMATION.md](ANIMATION.md) at repo root** — read it before touching this feature.

Key non-obvious facts:
- **PC-freeze fix (do not regress):** the model is ~33 GB fp32 on disk; loading it all into RAM
  swaps to the **C: pagefile → whole-PC freeze**. Fixed by (1) pre-bf16 the transformer to disk
  (`convert_wan_bf16.py` → `D:\ai-music\wan-bf16\transformer`, lossless), (2) **two-phase load**
  (text-encoder only → encode → free → then transformer+VAE) → RAM peak ~13 GB. Keep **VAE fp32**
  (fp16 → black frames).
- **Use `enable_model_cpu_offload`** at 720p — the GPU-resident path OOMs from fragmentation
  (Windows has no `expandable_segments`), dies ~step 20/50.
- **Frame count is the cost** (O(frames²) compute; ~linear VRAM via flash-attn): 49f ~8 min, 81f
  ~40 min, 121f ~50 min on base-50. **Steps drive QUALITY:** 50 = sharp bar, 18 = soft on base 5B.
  Res 1280 (720p) sharp, 704 trash. **TURBO: stay at 4 steps — 8 INTRODUCES ARTIFACTS** (distill is
  tuned for its 4-step schedule; over-stepping goes off-distribution). More steps only helps base.
- **`--gguf` / `--4bit` = a SECOND 5B (added 2026-06-23):** GGUF transformers from
  `QuantStack/Wan2.2-TI2V-5B-GGUF` in `D:\ai-music\wan-gguf\`, loaded via
  `WanTransformer3DModel.from_single_file` + `GGUFQuantizationConfig(compute_dtype=bf16)`, config pulled
  from the diffusers MODEL repo's `transformer` subfolder. SAME TI2V-5B = image-to-video, drops into the
  existing `WanImageToVideoPipeline`; UMT5 text-encoder + fp32 VAE still come from the diffusers repo
  (GGUF repo ships only the transformer). Needs the `gguf` pip package (0.19.0, installed in `.venv`).
  - `--gguf` → **Q8_0** (`Wan2.2-TI2V-5B-Q8_0.gguf`, 5.4 GB, ~int8-class VRAM, near-lossless; default).
  - `--4bit` → **Q4_K_M** (`Wan2.2-TI2V-5B-Q4_K_M.gguf`, 3.4 GB, ~nf4-class VRAM; best Q4 k-quant —
    beats legacy Q4_0/Q4_1 + Q4_K_S). `--4bit` implies the GGUF engine on its own.
  - Code: `GGUF_DIR` + `GGUF_FILES={q8,q4}`; `animate(gguf=<key|None>)`. main() resolves
    `q4 if --4bit else q8 if --gguf else None`. VRAM follows the matching bnb class for placement
    (q8→int8, q4→nf4: resident; `--offload` for full 121f). Don't combine with `--nf4`/`--int8`.
    Wired through both the foreground `animate()` and the detached `--dispatch` path. Q8 load-verified
    on CPU (5.31B params); a real render still goes through the GPU/detached flow.
- **Quant axis WIRED** (`--nf4`/`--int8`/bf16 `--resident`). **MEASURED no-spill resident ceilings
  (correcting earlier wrong estimates):** **NF4 (~3 GB) = 121f/5 s, the ONLY quant that does a full
  5 s clip resident** (~13 GB, 9 s/it); **int8 (~5 GB) = ~65f/2.7 s** (97f spills @135 s/it, 121f
  CRASHES "CUDA unknown error"=OOM); **bf16 (~10 GB) = ~25-33f/~1.4 s** (49f spills 1.2 GB shared).
  bf16 dedicated floor pinned ~15 GB by weights+fp32-VAE-decode, NOT frames. **Windows WDDM spills a
  process to shared RAM at ~15.5 GB even with physical VRAM free.** Quant ≈ no quality lever (int8 ≈
  NF4 per user); real lever is turbo-vs-base+steps. Placement auto: quant/`--resident` →
  `pipe.to('cuda')`, plain bf16 → cpu offload.
- **Spill detection:** nvidia-smi memory query is GLITCHED on this box (overflow garbage) — use
  `Get-Counter "\GPU Adapter Memory(*)\Shared Usage"`/`Dedicated Usage` (PowerShell). Shared FLAT
  ~0.12 GB = desktop baseline (not us); shared GROWING into GBs = real spill. Speed also tells: light
  spill barely moves s/it (hides), heavy spill is 10-100×.
- **TURBO RETIRED (user verdict 2026-06-20):** the 5B-Turbo 4-step distill is **LOW QUALITY, NOT fit
  for this project at ANY quant** — so-so on subtle, bad on hands/turns/spins; quant doesn't fix it
  (it's the distill). **Production engine = non-turbo base 5B @ 50 steps** (next test + the one to
  wire in). If turbo is ever used for a throwaway fast draft, **8-bit (`--int8`) is its sweet-spot
  quant** — but nothing shipped uses turbo.
- **Chaining WIRED** (`--chain N`): pipe loaded once, N segments each `image=`prev-last-frame, final
  `last_image=cover` to close loop, dup seam frame dropped per join. Pushes bf16 past its ~2.5 s
  resident cap (`--resident --frames 49 --chain 3` ≈ 6 s). Drift grows per seam → prefer biggest
  `--frames` over more segments.
- **Motion:** subtle ≫ big; **keep hands DOWN** (hair-play/ear-tuck **break hands**); left/right
  unreliable; **distinct multi-beat choreography won't render in one clip** → needs chained segments.
- **Prompt presets that work (cover idle loops):**
  - **Wink** = single slow flirty wink: one eye closes/holds/opens, soft smile; "stays completely
    still, body/head/pose do not change, only her eyelid moves." **1.0s (25f) reads best** (user
    verdict — 1.5s drags).
  - **Wind/"alive"** = gentle breeze sways **hair and clothing** AND **"her chest jiggles gently
    with the wind"** (user 2026-06-22 — replaced the earlier "breathes slowly"; chest jiggle reads
    more alive than a breathing rise). **The prompt MUST forbid all OTHER motion explicitly: her
    EYES do NOT move, no facial movement, no other body parts move** — only hair + fabric + the
    chest jiggle. Keep "stays completely still, fixed locked camera, no camera motion." (Earlier
    wind prompts let eyes/face drift — lock that out.)
- **SEAMLESS IDLE LOOPS = boomerang in POST, not at generation (user, 2026-06-22).** The raw Wan
  wind/idle clips do NOT close the loop (measured first-vs-last frame diff ~6.5, and the hair is
  still mid-sway at the end) -> a hard position+velocity snap on repeat = "jarring end". Re-generating
  to fix it is expensive and unreliable (the model can't hit a seamless return). Instead **`src/music_channel/loopify.py`**
  (`boomerang()`) makes a forward+reverse pendulum loop in seconds of CPU ffmpeg — eases back to the
  start frame, velocity reverses at both ends, no snap. Standard: generate the idle ONCE, then loopify.
  Drops the reverse's first frame (junction) so the turnaround isn't a 1-frame freeze. Use for
  wind/breathing idles; NOT for one-shot gestures (a reversed wink reads wrong — keep winks one-shot).
- **Loops:** `last_image=source` = first==last (returning motion); `--pingpong` = mirror (one-way
  gestures); `--cadence 2` = anime "on twos". Single gen caps **~5 s/121 frames**; **8-15 s = chain
  segments** (each conditioned on prev last frame, final `last_image=A` to close), needs the turbo.
- **14B (A14B dual-expert) WIRED but motion-limited on 16 GB (`--arch 14b`, `animate_14b()`):** two
  ~14B experts (high `transformer` + low `transformer_2`) NF4 each + `enable_model_cpu_offload`;
  `--lightning` applies the on-disk Lightning 4-step LoRA per expert via `load_lora_adapter`. **bf16
  14B IMPOSSIBLE here** (1 expert ~28 GB > 16 GB VRAM; both ~56 GB > 34 GB RAM) — only NF4/int8 fit.
  **Frame ceiling brutal: 25f clean, 49f spills hard (111 s/it), 121f catastrophic** (13 GB spill to
  RAM, >15 min/step, free RAM → 6 GB ≈ freeze line). So **14B can't do 5 s on 16 GB at usable speed**
  (turbo ~1-1.5 hr/clip, base ~12-17 hr/clip); frame-locked to ~1 s. Turbo (Lightning) also near-static
  (distill kills motion). **Verdict: 5B base @ 50 steps is THE engine — only one that fits real 5 s.**
- **`--offload` flag (new):** forces CPU offload even with `--int8`/`--nf4` so the BASE (CFG ~doubles
  activation) at full 121f spills gracefully instead of OOM-crashing (int8 5B resident crashes at 121f).
  5B is small → activation spill won't freeze RAM (unlike the 14B's two experts). Production run =
  **5B base, int8 + `--offload`, 50 steps, 121f.**
- **Optimizations:** **RIFE** frame interpolation INSTALLED (`D:\ai-music\tools\rife-ncnn-vulkan-*`,
  runs on 4080; `rife-anime` model for anime, `rife-v4.6` for arbitrary fps) → wired as
  `--interpolate N`; **render fewer frames + interpolate = speed + smoothness**, model-agnostic.
  YouTube caps 60 fps → 48-60 fps sweet spot. TeaCache (~2× on many-step base models) = TODO.
- **Anime LoRA downloaded** (`D:\ai-music\lora\anime\wan2.2_i2v_animestyle_v2_{high,low}.safetensors`,
  A14B high+low noise) → **14B only** (not 5B). `CIVITAI_API_KEY` in `.env`. 14B-Turbo + anime LoRA =
  likely best quality.
- QC deferred (option 1 prevention first); later: reuse `auto_cover.py` QWOPUS vision QC on sampled
  frames + sharpness + best-of-N. Related: [[auto-cover-qc-pipeline]], [[never-use-c-drive-nvme-only]],
  [[image-gen-model-upgrade]].
