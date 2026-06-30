---
name: progressive-techno-genre-staged
description: "progressive_techno genre — config/profiles + dataset + LoRA DONE (ep200 = final, wired @ scale 0.5)"
metadata: 
  node_type: memory
  type: project
  originSessionId: b0985b9c-cb19-4ffd-8dc5-ff42368d8caf
---

2026-06-28: **progressive techno** genre created as project CONFIG (LoRA deferred at the time). **2026-06-29 UPDATE: LoRA now TRAINED + WIRED.** `epoch_200_loss_0.6357` (plateau ~0.64, ep200 cap) is the keeper → copied to `D:\ai-music\lora\progressive_techno\final` (= ep200, byte-identical; `final/SOURCE.txt` documents it). Trained on `acestep-v15-xl-turbo`. All 3 profiles point at `final` @ **scale 0.5** (forks inherit via `base:`). Genre is live; the music LoRA is no longer the blocker.

**Done (committed-able config + data):**
- 3 profiles in `config/genres/`: `progressive_techno.yaml` (base) + `_melodic.yaml` + `_deep.yaml` forks. ACE-only, instrumental, share ONE LoRA `D:\ai-music\lora\progressive_techno\final` @ scale 0.35. Anti-sameness via `ace_style_pool` (per [[ace-caption-anti-sameness-pools]]), `lm_temperature: 0.1`. Compile-verified (distinct captions, bpm sampled 118–130).
- Spec: `genre-initiator/specs/progressive_techno.yaml`.
- Dataset: 120 FLAC from Forward Music "Progressive Collection" Vol 18+19 (`D:\Downloads\VA - Progressive Collection [Forward Music] FLAC\...`), one **180s energy-centered window per song** → `D:\ai-music\progtech-tuner-workspace\dataset`. annotated → `dataset.json` (all `[Instrumental]`, no Whisper).

**New reusable tool:** `build_dataset.py --audio-dir <folders...> --out <ws>\dataset --window-sec 180` = LOCAL-files mode (vs the URL/mix mode), recurses subfolders, picks the drop via RMS energy peak (`pick_window`). Self-check `tests/test_window_slice.py`. Use for curated-local-file LoRA datasets instead of slicing a DJ mix.

**bpm_floor LESSON:** for a ~123bpm genre use `bpm_floor: 75`, NOT 120 — 120 wrongly doubled librosa's near-correct ~118 detections to 236. Real tempo pocket 118–124.

**DONE:** preprocess → tensors (ace15 venv, xl_turbo) → trained LoRA → wired (above). Remaining-if-chasing-perfection: validation scale sweep 0.4–0.6 by ear (default locked at 0.5); ~3 outlier windows (tracks 14/59/72 cut 0–180s) could be force-recut. Followed [[genre-initiator]] playbook stages 5–8.
