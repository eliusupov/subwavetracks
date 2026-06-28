---
name: ace-turbo-shift-dcw-clean
description: "Turbo harshness is a GENERATION artifact, not a missing EQ — fixed at the source via shift=3.0 + Think-tuned DCW, now the ace15.py default (2026-06-25)"
metadata: 
  node_type: memory
  type: project
  originSessionId: 1ec7acef-926a-4b2d-b0f1-786db5b71832
---

The harsh/piercing upper-mid+high "sweep" in ACE-Step 1.5 turbo output (the thing
`master_tracklist.py`'s multiband de-resonance repairs) is a **generation artifact**, not a
missing EQ stage — the model emits raw diffusion audio with no mastering. Two documented
source-side levers (from the model's own `docs/en/INFERENCE.md` + `docs/en/DCW.md`) now wired
into `ace15.generate_one` as the **DEFAULT** (2026-06-25, user: "make this the default"):

- **`shift=3.0`** — `ace15.SHIFT` (override `--shift`). INFERENCE.md's param table + Example 4
  ("Using Shift Parameter (Turbo Model)") explicitly recommend `shift=3.0` for the distilled
  turbo; it redistributes the tiny 8-step denoise budget so high-frequency detail resolves
  cleaner. We had been defaulting to `1.0`. `--base` resets to `1.0` (3.0 is turbo-specific).
- **DCW tuned per Think-state** — `ace15._dcw_kwargs(thinking)`. DCW (Differential Correction in
  Wavelet domain) is ACE's training-free per-frequency-band sampler correction, **on by default**
  and wired into `xl_turbo`; it corrects SNR-t drift in exactly the high band where harshness
  lives. Installed defaults are `mode="double", scaler=0.05, high_scaler=0.02`, BUT DCW.md says
  the optimum shifts with LLM Think state. Our `text2music` path runs `thinking=True`, so it now
  passes `dcw_scaler=0.02, dcw_high_scaler=0.06` (MORE high-band correction); the `cover` path
  (`thinking=False`) keeps `0.05/0.02`. Previously both inherited the non-Think default.

**Additional consistency settings (2026-06-25):**
- **Steps = 8 (effective default)** — `main()` sets `STEPS=8` when no `--steps`; the module
  `STEPS=20` is only the slider ceiling (turbo supports 1–20, no hard clamp). ACE's own UI runs **8**
  (confirmed by user screenshot 2026-06-26), so 8 is the real default — earlier docs saying "20" were
  stale. `--steps N` to override.
- **`lm_temperature` is LoRA-conditional, NOW with a per-profile override** (`LM_TEMPERATURE`,
  text2music only; default 2026-06-26, override 2026-06-28): **0.1 whenever a style LoRA is loaded**
  (DnB default — `liquid_dnb`, `liquid_dnb_male_pendulum`, …) so the LM executes the *trained* sound
  near-literally; **0.7 only on the base DiT (`--no-lora`)** vs the model's 0.85 default. `main()`
  resolves **`--lm-temperature` > profile `lm_temperature:` > LoRA/base default**
  (`LM_TEMPERATURE_LORA=0.1` / `LM_TEMPERATURE_BASE=0.7`). **`vaporwave` overrides to `lm_temperature:
  0.2`** (2026-06-28, user) — an instrumental genre needs a touch more LM freedom to not repeat
  itself; its 0.7 LoRA scale keeps it on-sound. `ace15_base.py` is LoRA-free and never sets a
  temperature. Cover path LM is skipped so temperature has no effect there. (The DnB 0.1 is
  user-directed; ACE's UI 0.2 was an unrelated value for those runs — but vaporwave deliberately
  takes the higher value.)
- **`infer_method="ode"`** — Euler / ODE is deterministic (same seed → same output); SDE is
  stochastic (adds per-step noise, different result every run even with fixed seed). Already the
  model default but now set explicitly.

**Turbo config aligned to ACE's own UI (2026-06-26, from user screenshots of their live render):**
- **CFG = the 5Hz LM's CFG, NOT the DiT's.** The DiT `guidance_scale` is **turbo-IGNORED**
  (inference.py docstring: "Only support for non-turbo model"), so it stays `GUIDANCE=1.0` — the old
  "turbo ignores CFG, negative does nothing" note was only ever about the DiT. The EFFECTIVE turbo
  CFG is `lm_cfg_scale` (default 2.0 → **3.0**, `ace15.LM_CFG_SCALE`) + `lm_negative_prompt` = the
  genre's real `negative_prompt`. The 5Hz LM runs whenever `thinking=True`, so its CFG + negative
  steer every turbo render (matches the UI's "LM CFG Scale = 3"). text2music only (cover skips the
  LM). ⚠️ pending ear-validation of OUR LoRA output.
- **Key PINNED per profile** — `vocal.keyscale` (liquid_dnb=F minor, pendulum=A minor, atmospheric
  inherits). Was "free key by default"; now pinned for harmonic consistency — supersedes the free-key
  note in [[ace-cot-caption-raw]]. **Exception — `vocal.keyscale_pool`** (2026-06-28): a profile can
  list MULTIPLE keys, sampled one per run (`vocal_keyscale(genre, rng)`), priority over a single
  pinned key. Vaporwave uses its LoRA dataset's key spread so tracks vary tonally. See [[genre-initiator]].
- **Duration MODEL-INFERRED** — pass `duration=-1.0`; the thinking LM plans length from
  caption+lyrics. Tracks no longer snapped to 16-bar phrases; `pick_duration`/`length_range_sec` now
  only pick the lyric ARC (long ≥2:34 / short).
- **`timesignature="4"`** — ACE's canonical numerator (VALID_TIME_SIGNATURES=[2,3,4,6]); "4/4" is
  INVALID (was silently wrong). `ace15_base.py` still has the old "4/4" (fix pending).
- **Flash attention ON** — `use_flash_attention=True` in `init_models` (flash_attn 2.7.4 installed,
  4080S Ada 8.9 ≥ 8.0 → FlashAttn-2; auto-fallback to SDPA). Speed lever.
- **16-bit (bf16), NO quantization** — `quantization=None` pinned explicit in `init_models` (user
  2026-06-26 "we need 16 by default"). The handler (`init_service_loader._apply_dit_quantization`)
  only quantizes when asked; `_configure_initialize_runtime` passes None through on CUDA — so we were
  already bf16. The auto-int8 default for 16 GB GPUs lives ONLY in the GUI startup
  `acestep_v15_pipeline.py` (the GUI is launched `--quantization none`), NOT in the handler.
- **Output stays WAV** (FLAC was tried 2026-06-26 then reverted): the GUI's "clearer vocals" turned
  out to be its loudness normalization, which our `master_tracklist.py` gate already owns. ACE's
  `enable_normalization` also defaults ON (−1 dBFS peak), so our raw output is normalized like the
  GUI's anyway. No format/normalization change needed.
- UI cross-check: shift=3, DCW double 0.02/0.06 haar, ode/euler, LM top-k 0 / top-p 0.9,
  normalization −1 dBFS, use_cot_caption OFF all already matched. NOT adopted: UI's
  `latent_shift=-0.02` (kept 0), UI's LM temp 0.2 (kept 0.1), UI's CoT-language-off (kept ON — we
  pass `vocal_language` explicitly anyway). Pendulum LoRA default scale → 0.5 (was 0.403), see
  [[pendulum-lora]].

Mastering ([[mastering-removed-from-pipeline]], `master_tracklist.py`) stays the polish gate —
these just reduce how much it must repair. Related: [[ace-retake-variance]],
[[ace-sft-vocal-settings]], [[music-quality-gate]], [[show-prompt-before-generating]],
[[ace-cot-caption-raw]], [[liquid-dnb-lora]].
