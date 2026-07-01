---
name: pendulum-lora
description: Pendulum-style DnB LoRA — trained (epoch 400, loss 0.7746) + wired into liquid_dnb_male_pendulum, but the profile is BENCHED (disabled:true, 2026-07-01 — LoRA renders bad music, gate batch scored 6.6-7.8 PQ all below floor); out of the default flow, still runnable via explicit --profile
metadata:
  node_type: memory
  type: project
  originSessionId: d1295840-f05e-4ba9-9446-c439705a7383
---

**BENCHED (user 2026-07-01):** `liquid_dnb_male_pendulum.yaml` carries `disabled: true` — a gate batch
scored the whole profile **6.61-7.84 PQ (all below the 7.85 floor)**, and the user judged it bad music
by ear. `profiles.default_profiles()` skips `disabled` profiles, so it's OUT of the default flow but
still runs via an explicit `--profile liquid_dnb_male_pendulum`. Remove the flag to re-enable once the
LoRA/profile is fixed. See [[autonomous-quality-gate]]. The LoRA/profile spec below is retained for that.

**The Pendulum LoRA is trained** — finished training to epoch 400 (loss 0.7746, 2026-06-22),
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

**GOTCHA — single-prompt drops `vocal.voice` (2026-06-30):** in single-prompt mode (`ace_style: ""`)
`build_caption` (profiles.py) sends ONLY `music_prompt` to ACE — the `vocal.voice` block is NEVER
appended (no `voice_pool`/`ace_voice_pools` here). So singer ACCENT/character must live in
`music_prompt`. Pendulum sounded **American instead of Rob Swire (Australian)** because the accent was
only in the unused `voice` block; fix = added "Australian-accented … an Aussie rock voice not an
American one" to `music_prompt`. Applies to ANY single-prompt vocal fork.

**GOTCHA — lyric doc was album-length (2026-06-30):** `lyrics/genres/pendulum.md` §4/§4.5 described the
real album arc (~11 sections, ~38 sung lines ≈ 5:00), but vocal length is COUNTED from the lyrics
(`profiles._estimate_vocal_seconds`: ~7 s/sung line + ~18 s/break) and clamped to
`vocal_length_range_sec` [135,195] = 2:15–3:15 → only ~16–22 sung lines fit. Lyrics came out "too
long" (crammed/rushed). Fix = trimmed §4 section line-counts + all six §4.5 forms to ≤8 sections /
≤22 sung lines + added a length-budget box. Verified: trimmed Form 1 = 176 s (in range). See
[[duration-from-structure]].
**SUPERSEDED (2026-07-01):** the flat coherence cap was reverted; `vocal_length_range_sec` is back to
`[270, 420]` (4:30–7:00, real album length). The trimmed §4.5 forms are no longer a hard ceiling —
the length-budget box now invites the genuine ~38-line album arc again.

**bpm_range [136, 184]** matches the LoRA's training data range (not the base's fixed 174).

Related: [[liquid-dnb-lora]], [[genre-initiator]]
