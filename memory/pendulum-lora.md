---
name: pendulum-lora
description: Pendulum-style DnB LoRA — COMPLETE (epoch 400, loss 0.7746, 2026-06-22), wired into liquid_dnb_male_pendulum profile
metadata:
  node_type: memory
  type: project
  originSessionId: d1295840-f05e-4ba9-9446-c439705a7383
---

**The Pendulum LoRA is COMPLETE** — finished training to epoch 400 (loss 0.7746, 2026-06-22),
wired into `config/genres/liquid_dnb_male_pendulum.yaml` as `lora: {path: D:\ai-music\lora\pendulum\final, scale: 0.5}`.
**Default scale 0.5 (user 2026-06-26, was 0.403)** — the Pendulum LoRA wants a stronger blend than the
liquid_dnb default to land the rock character. NOTE: this profile-default governs DIRECT `ace15.py`
calls; the `run_full_generation.py` prepare flow still hardcodes a per-kind override (0.30 vocal /
0.403 instr) tuned for the liquid_dnb LoRA, so it would override 0.5 there.
The earlier PAUSED-at-150 state from memory is stale; the final adapter is live.

**Spec:** rank 64, 14 tracks — full In Silico (10) + 4 Immersion (Watercolour, Crush, Under The Waves,
Witchcraft) — 28 clips ≤240s, 26 vocal / 2 instr, BPM half-time-corrected ~136–184 BPM. Dataset in
`D:\ai-music\pendulum-tuner-workspace\`, tensors in `…/tensors_xl/`. ~161 MB adapter.

**Profile caption (2026-06-25):** `liquid_dnb_male_pendulum` migrated from LEGACY caption wiring
(display_name + ace_style) to SINGLE-PROMPT (`music_prompt`). The `ace_style` key was removed;
`music_prompt` now holds the full Pendulum sound description (Bonham drums, sine sub doubled with
cutting synth, buzzing reese mid-bass, guitar walls, belted Rob Swire tenor). The `vocal:` block
(voice, language, lyric_style) is kept intact for lyrics generation context but is no longer
appended to the ACE caption.

**Why single-prompt:** the base `liquid_dnb` music_prompt describes female vocals; keeping legacy
wiring meant inheriting a fragment of that female description. Giving the Pendulum fork its own
`music_prompt` cleanly overrides the base and gives ACE a coherent single caption.

**bpm_range [136, 184]** matches the LoRA's training data range (not the base's fixed 174).

Related: [[liquid-dnb-lora]], [[genre-initiator]]
