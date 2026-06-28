---
name: vaporwave-volume-flow-locked
description: "locked start-to-finish vaporwave volume recipe (LoRA 0.7, temp 0.2, 20 vocal + 20 instr per profile, distinct agent lyrics, Mira win98 dark cover)"
metadata: 
  node_type: memory
  type: project
  originSessionId: b0d3b848-297a-4815-b5e8-fc427716fce7
---

The Mira vaporwave volume flow is LOCKED (2026-06-28) → full spec in `docs/VAPORWAVE_FLOW.md`.

**Locked gen defaults (all 3 profiles, set in config/genres/vaporwave*.yaml):** LoRA **0.7**, lm_temperature
**0.2** (set on base `vaporwave`, citypop/mallsoft inherit), `--bound-length` **default-ON** in ace15.py.
Lengths: base 2:15–4:20 `[135,260]`, citypop 2:15–3:10 `[135,190]`, mallsoft 2:15–3:35 `[135,215]`.
Base AND mallsoft now SING with `ALLOW_VOCALS=1` (mallsoft = diegetic dead-mall PA voice); citypop sings.
All seedless (see [[always-seedless-generation]]).

**Per-profile target:** 20 vocal + 20 instrumental = 120 tracks/volume pool. Each vocal take gets a
DISTINCT agent-written lyric set (the AGENT writes them, QWOPUS never loads — see [[agent-does-text-when-driving]]),
choppy/looped/half-buried per [[vaporwave-lyrics-are-choppy]]. citypop = neon-city romance hooks; mallsoft =
mall-PA announcements (attention shoppers / now closing).

**Open automation gap:** ace15.py/run_full_generation.py can only feed ONE `--lyrics-file` to all vocal
takes — needs a `--lyrics-dir` that cycles distinct lyric files per take to fully automate Stage 1. Until
then drive generation as a per-lyric bg loop. Cover = Mira on-recipe render → win98/vaporwave DARK bios+thumb
frame, tagline "MIRA SOUND SERIES", now-playing highlight per track ([[win98-now-playing-highlight]],
[[dont-cover-the-cover-girl]]). Mira's DnB hashtag swaps to vaporwave tags in metadata.
