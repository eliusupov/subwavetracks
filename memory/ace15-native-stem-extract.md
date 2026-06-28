---
name: ace15-native-stem-extract
description: "ACE-Step 1.5 has native stem separation (extract) + multi-track (lego), base/SFT-only; ace15_extract.py wraps extract for clean stems"
metadata: 
  node_type: memory
  type: reference
  originSessionId: 0804bd01-6ac9-416d-860d-8c75811d2f96
---

2026-06-26: ACE-Step 1.5 has **native source separation**. `task_type` includes `extract` ("Extract the
{TRACK}…") and `lego` (multi-track gen) + `complete` — but they are **base/SFT-ONLY**: `constants.py`
`TASK_TYPES_TURBO = [text2music, repaint, cover, cover-nofsq]` excludes them, `TASK_TYPES_BASE` includes
them. So our turbo render engine **cannot** extract; it rides the XL **base** model (same as `ace15_base.py`).
`extract` SKIPS the LM internally (instruction + src audio condition the DiT), so it works on an
already-rendered mix **without** the liquid_dnb turbo LoRA (the mix already carries the sound) — base
being LoRA-free is fine for separation (it would be "alien noise" only for GENERATION). 12 track types:
woodwinds brass fx synth strings percussion keyboard guitar bass drums backing_vocals vocals.

Wrapper: **`src/music_channel/ace15_extract.py`** (`.venv-ace15`): `SRC --tracks vocals drums … [--out-dir]
[--normalize]`. **`enable_normalization=False` is the DEFAULT** (user: "no normalise default") → stems at
TRUE level so they sum back toward the source for stem mastering; `--normalize` peak-normalizes to −1 dB
for standalone auditioning. ~99 s base-model load + ~38 s/stem.

**Why kept / how to apply:** the user heard ACE's vocal extract = a clean background-free cut and chose it
over demucs; it's the engine behind [[stem-mastering-path]]. A/B vs htdemucs (one-off): roughly on par —
demucs slightly cleaner on bleed-floor + air, ACE smoother with fewer discrete bleed transients but a bit
duller up top; for OUR dull-top fight demucs preserves more air, so demucs stays the level-seat/grader
separator while ACE-extract feeds stem mastering. `lego` (real generated stems) and `complete` are
documented-not-wired. Don't confuse with [[ace15-base-premium-path]] (text2music base render).
