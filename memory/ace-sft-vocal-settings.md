---
name: ace-sft-vocal-settings
description: "ACE-Step 1.5 MUST stay on a turbo DiT (now XL 4B turbo); SFT/50-step broke it to incomprehensible. Fix high/autotuned vocals via keyscale + warm voice, NOT by changing the render"
metadata: 
  node_type: memory
  type: reference
  originSessionId: afa0e1a4-7247-4d4c-8db0-6492d9f16692
---

ACE-Step 1.5's render method matters enormously (learned the hard way 2026-06-17):

**KEEP a turbo DiT** (8 steps, `GUIDANCE=1.0` — turbo ignores CFG). It produces comprehensible,
high-quality music. The 2B `acestep-v15-turbo` scored **PQ 8.13 / CE 7.47** on a liquid_dnb
vocal take.

**Do NOT switch to a SFT DiT (50 steps + CFG).** It sounds like the "documented high-quality
mode" but in this setup the 2B `acestep-v15-sft` made output **"incomprehensible as music"**
(PQ ~6.0 / CE ~3.7). The render switch — not the LM — was the breakage. (A trailing repeat of
one audio code, `audio_code_35847` ~40×, appears in BOTH good turbo takes and bad SFT takes, so
it's harmless padding, NOT the bug — don't be misled by it again.)

**To fix the original "vocals too high / autotuned" complaint**, change the LM INPUT, not the
render: pin `keyscale` (profile `vocal.keyscale`, default `"F Minor"` = `profiles.DEFAULT_KEYSCALE`)
instead of `""`, and use a WARM, LOW-register voice descriptor (not breathy/airy/half-whispered
— that pushes ACE shrill/high; `liquid_dnb.yaml` was changed accordingly). These keep the
working turbo render.

**Upgraded to XL turbo (2026-06-17):** `ace15.py`'s `DIT_CONFIG` is now the 4B
`acestep-v15-xl-turbo` (released 2026-04-02) instead of the 2B turbo — same 8-step/no-CFG
render, just a bigger DiT, so the lesson above still applies (stay on turbo, don't touch SFT).
Fits the 16GB 4080 SUPER fine with `offload_to_cpu=True` (VAE/text-encoder offloaded, DiT
stays on GPU): observed peak 13.04GB allocated. A test take scored **PQ 7.62 / CE 6.73**. The
2B turbo checkpoint is kept on disk as a fallback; the unused 2B SFT checkpoint was deleted.

(ACE **v1** — `vocals.py`, `.venv-ace`, 3.5B — was deleted 2026-06-20 along with YuE;
ACE-Step 1.5 is the only vocal engine now. Historically its acapella stem scored
**PQ 7.12 / CE 6.43**.) Related: [[ace15-pt-backend-unparks-vocals]],
[[music-quality-gate]], [[two-engine-music-pipeline]].
