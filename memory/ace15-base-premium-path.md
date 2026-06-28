---
name: ace15-base-premium-path
description: "ACE base = SEPARATE premium script ace15_base.py with an EMPIRICAL safe recipe (NOT the doc's best-quality one); base/sft CFG path is fragile & aliens under aggressive guidance — bisected 2026-06-25"
metadata: 
  node_type: memory
  type: project
  originSessionId: 1ec7acef-926a-4b2d-b0f1-786db5b71832
---

The non-distilled **XL 4B base** DiT (`acestep-v15-xl-base`, CFG path, higher quality ceiling than
the 8-step turbo) is wired as a **standalone script**: `src/music_channel/ace15_base.py`
(`.venv-ace15`), NOT a `--base` flag on `ace15.py` (the old broken `--base` was removed; ace15.py is
turbo-only). Premium/final A/B render, ~2-2.5 min/track -> NOT a batch engine; text2music only.

**"base = noise / alien noises" is a KNOWN upstream issue** (ace-step/ACE-Step-1.5 #1220 "Getting
Noise In API With XL-SFT", Comfy-Org/ComfyUI #12322 "CFG on DiT looks broken"). The non-distilled
base/sft CFG path is FRAGILE; native Gradio runs it with simple CFG fine, but aggressive
guidance/correction warps it to alien tonal garble. NOT the model or a bad download (checkpoint
complete) and NOT only the LoRA.

**SAFE recipe (EMPIRICAL, the ace15_base.py defaults) - NOT the doc's "best quality" recipe:**
`inference_steps=50, guidance_scale=7.0, use_adg=False, shift=1.0, DCW OFF, thinking OFF,
cfg_interval 0-1, infer_method="ode", wav, NO LoRA`. CFG is LIVE so the genre `negative_prompt` is
fed as `lm_negative_prompt` and works (turbo ignores it). Matches the base README's canonical "50
steps with CFG" + community ~7 CFG.

**Bisect (2026-06-25, fixed seed, user-confirmed by ear + voiced-frac/f0-jitter metrics):** the doc
"best quality" recipe (`steps64 cfg8 use_adg shift3 + think-DCW`) rendered **ALIEN**; stripping to
the vanilla above rendered **MUSIC**. The TURBO quality levers do NOT transfer to base - `shift=3`,
DCW, `use_adg`, and `cfg>=8` EACH alien it (turning off ADG alone OR thinking alone did NOT fix it -
shift3/DCW/cfg8 were the breakers). Lesson: spectral-flatness is NOT a noise detector (alien output
is tonal, flatness 0.003); use **voiced fraction + f0 jitter** vs known anchors instead. `--adg
--dcw --shift --think` are opt-in EXPERIMENTAL flags (expect noise).

**Decisions / pending:** base is **LoRA-free** for now (more generic than the turbo LoRA sound);
a base-targeted LoRA (reuse tuner dataset, ~1 hr) is the deferred follow-up. Still pending: a base
VOCAL render + base-vs-turbo A/B at the same seed. Related: [[ace-sft-vocal-settings]],
[[ace-turbo-shift-dcw-clean]], [[liquid-dnb-lora]].
