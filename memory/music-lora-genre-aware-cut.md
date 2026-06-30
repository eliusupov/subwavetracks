---
name: music-lora-genre-aware-cut
description: Slice a music-LoRA dataset with a peak-centered build->drop->breakdown window per song (genre-aware) via build_dataset.py; never energy-max-sum
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 39ab5442-2458-4740-ae3a-2be0dc2e10a6
---

When building an ACE-Step music-LoRA dataset from full tracks, cut ONE **energy-PEAK-centered**
window per song (peak ~45% into the window) so each clip spans **build → drop → breakdown**.
`genre-initiator/tuner/build_dataset.py --audio-dir <folders> --out <ws>\dataset --window-sec <=240`
already does this (`pick_window`) — reuse it, don't write a new cutter. The genre decides the
approach (full tables in the [[train-music-lora]] skill): drop-centric (DnB/dubstep/house) +
long-form (techno/trance) → peak-centered; loop/formless (vaporwave/ambient) → chopped/whole,
peak-centering is meaningless.

**Why:** a max-energy-SUM window (slide a window, pick the highest total RMS) sits *on* the
loudest sustained block and starts mid-drop, dropping the buildup lead-in. I built that worse
cutter once for the Liquicity DnB v3 dataset and the user caught it ("for techno we took the
best parts right before buildup"). Peak-centered captures the part right before the drop — the
genre-defining moment — same way the prog-techno LoRA was cut.

**How to apply:** `--window-sec` ≤240 (ACE preprocess front-truncates beyond ~240s);
`--min-sec 90` / `--max-sec 1200` skip fragments + continuous DJ "Album Mix" megamixes
(transition-contaminated — the playbook's core warning). Then [[train-music-lora]] for the rest
(bpm_floor by tempo, vocal policy, epochs-by-dataset-size). Related: [[liquid-dnb-lora]],
[[genre-initiator]].
