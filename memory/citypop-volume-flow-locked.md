---
name: citypop-volume-flow-locked
description: "locked City Pop volume recipe (genre = city pop + mallsoft, base vaporwave DROPPED; LoRA 0.3, temp 0.4; Mira full girl-image cover, no frame/win98)"
metadata: 
  node_type: memory
  type: project
  originSessionId: b0d3b848-297a-4815-b5e8-fc427716fce7
---

The Mira **City Pop** volume flow → addon `docs/genres/citypop.md` (layers on the genre-agnostic
`docs/FULL_PROCESS.md`); this memory holds the locked defaults. (Rebranded from "vaporwave"
2026-06-29: the base vaporwave profile drifted to oscillating noise and was DROPPED. The genre is now
**City Pop**, made of two profiles — `citypop` + `citypop_mallsoft` — both of which sound great. The
LoRA artifact is still the vaporwave-trained adapter; branding ≠ retraining.)

**Profiles (config/genres/):** `citypop.yaml` = the self-contained primary/base (City Pop). `citypop_mallsoft.yaml`
= `base: citypop`, the dead-mall strain under the City Pop brand ("City Pop — Mallsoft", shared #citypop tags).
The old `vaporwave*.yaml` files are deleted.

**Locked gen defaults:** LoRA **0.3** (user 2026-06-29; was 0.7 — `--lora-scale` overrides per run), lm_temperature
**0.4** (user 2026-06-29; was 0.2), `--bound-length` default-ON in ace15.py, `--lm-cfg 2.5` used on recent runs (default const 3.0).
citypop length `[135,190]`, mallsoft `[135,215]`. Both SING only with `ALLOW_VOCALS=1` (mallsoft = diegetic
dead-mall PA voice); instrumental otherwise. All seedless (see [[always-seedless-generation]]).
`--count N` now generates one track at a time in-process (own caption/bpm/key per track, no pair-batching,
model loads once — no remount); `generate_pair` removed.

**Per-profile target:** ~10–20 instrumental (+ vocal) per profile into the candidates pool. Vocal takes get
DISTINCT agent-written lyric sets (the AGENT writes them, QWOPUS never loads — see [[agent-does-text-when-driving]]);
lyric world in `lyrics/genres/citypop.md`. citypop = neon-city romance hooks; mallsoft = mall-PA announcements.

**Cover = the FULL girl image, NO frame, NO win98 (2026-06-29).** Mira on-recipe render →
`cover_art.py --style plain` (full image at 4K; `--crt` optional). The girl fronts the cover edge-to-edge —
nothing cropped, nothing overlaid ([[dont-cover-the-cover-girl]]). The win98/framed players are no longer
part of the flow.
