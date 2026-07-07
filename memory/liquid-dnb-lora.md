---
name: liquid-dnb-lora
description: Liquid-DnB LoRA — v3 (D:\ai-music\lora\liquid_dnb_v3\final, epoch_20/loss 0.7275) NOW WIRED as the liquid_dnb default for MODERN DnB @ scale 0.5; lm_temperature 0.4 + lm_cfg_scale 2.6 (ear-tuned 2026-07-01 for tighter/in-key note choice on turbo, where DiT guidance is inert); gate PQ floor 7.95. v2 (\liquid_dnb_v2\final, 800ep/0.7104) + v1 kept as rollback (yaml comment).
metadata: 
  node_type: memory
  type: project
  originSessionId: d1295840-f05e-4ba9-9446-c439705a7383
---

**2026-06-30 — v2 promoted for MODERN DnB.** `config/genres/liquid_dnb.yaml` now points `lora.path` →
`D:\ai-music\lora\liquid_dnb_v2\final`, `lora.scale: 0.5`, and sets `lm_temperature` + `lm_cfg_scale`
(both profile-readable in `ace15.main()` — `lm_cfg_scale` was a module constant before, mirrored on
`lm_temperature`). **Current values: temp 0.4 / cfg 2.6** (2026-06-30 seeded 0.3/2.5 → 2026-07-01
standardized to 0.5/2.5 → then user −0.1 temp / +0.1 cfg to 0.4/2.6 for tighter, more in-key melody:
on turbo the DiT `guidance_scale` is INERT so the 5 Hz LM's temp/cfg are the ONLY note-choice levers).
Classic DnB is PARKED via `ace_flavour_lock: 0` (runs
modern only) because it needs its OWN LoRA; v1 path kept in a YAML comment for rollback. See
[[ace-caption-anti-sameness-pools]] (flavour/key/voice/bpm pairing + the lock).

**A liquid-DnB LoRA for ACE-Step 1.5 was trained 2026-06-19** (the `tuner/` folder — scripts
`build_dataset.py` / `annotate.py` / `train.py` / `train_progress.py`; design in
`docs/improver/LORA_TRAINING_PLAN.md`). Trained adapter (PEFT): **`D:\ai-music\lora\liquid_dnb\final`**
(`adapter_model.safetensors` 168MB + `adapter_config.json`), 400 epochs, final loss ~0.78,
intermediate checkpoints in `.../checkpoints/`.

**How to use it:** `ace15.py --lora <dir> --lora-scale <0-1>` loads the adapter onto the
resident XL-turbo DiT (256 target modules). **The LoRA is now the CHANNEL DEFAULT (2026-06-19):**
`ace15.py` defaults `--lora` to `D:\ai-music\lora\liquid_dnb\final` and `--lora-scale` to **0.35**
(the user-chosen sweet spot — `DEFAULT_LORA`/`DEFAULT_LORA_SCALE` consts), so every run — incl.
the orchestrator and the full-flow prepare phase, which shell out with no LoRA flags — uses it
automatically. `--no-lora` disables it (base DiT only); a missing adapter dir warns + skips
instead of crashing.

**Key is now FREE (2026-06-19):** `profiles.DEFAULT_KEYSCALE = ""` (was "F Minor"), so ACE
auto-detects the key and the LoRA nudges harmony toward the liquid-DnB training material — the
user's call ("remove all key requirements, let the model decide, the LoRA will nudge it").

**Dataset = SLICES, not full songs.** Built from the DJ mix `7j4WQ5qOBZY` (148.7 min, 89
chapters): `build_dataset.py` cut 20 chosen chapters (2 Maduk + 9 vocal + 9 instrumental) to
`D:\ai-music\tuner-workspace\dataset\NN_*.wav`, 5s edge-trim per boundary. Because a DJ mix
only plays ~1-2.5 min of each track, the files are **66-145s each** (the in-mix segment,
usually the drop/groove section — not the full studio versions, and DJ-mix mastering). ACE's
trainer `max_duration=240s` (default, not overridden) > all slices, so nothing was cropped
further. Trained against `acestep-v15-xl-turbo` + `--base-model xl_turbo` so the LoRA matches
the inference DiT (no base mismatch). Tensors in `tuner-workspace/tensors_xl/`.

**Findings:** for INSTRUMENTALS the user found LoRA > no-LoRA, narrowed the sweet spot to
**0.30–0.40**, and **chose 0.35** (it "makes banger tracks"). Sweeps in `output/lora_sweep/` (with
effects) and `output/lora_sweep_noeffects/` (0.30–0.40 @0.02, seeds 101/202, `NO_EFFECTS=1`),
files `lora0pNN_seedNNN.wav`. A 4-track 0.35 effects-vs-noeffects compare lives in
`output/lora_0p35_compare/`.

**PER-KIND SCALE SPLIT (user, 2026-06-19): instrumentals @ 0.35, vocals @ 0.4.** A seed-202 vocal
sweep (`output/vocal_test_0p35/vocal_lora0pNN_seed202.wav`, 0.34–0.40) found **vocals are "spot on"
at 0.4** while the user keeps **0.35 for the music**. One LoRA = one global scalar (256 modules,
uniform), so 0.4-vocals + 0.35-music is impossible in a SINGLE render → the channel splits BY TRACK:
the prepare flow's final take per profile sings @ 0.4, the rest are instrumental @ 0.35 (14+7=21).
See [[instrumental-only-and-effects]] + [[full-flow-orchestrator]]. To combine 0.4-vocals onto a
0.35-instrumental in ONE track would need a Demucs stem-swap (the old `.venv-ace` +
`stems.py`/`mix.py`/`align.py` tooling — DELETED 2026-06-20, would need rebuilding) or two
independently-scaled LoRAs via ACE multi-adapter (needs a separate vocal-trained LoRA) —
neither built yet. Voice descriptor swapped to "natural relaxed
female vocal, breathy and emotive, live studio take" (anti-robotic); turbo stays 8 steps (12 tested
& rejected; `ace15.py --steps` flag added, default 8).

**LoRA SCALE — FINAL: UNIFIED 0.403 for BOTH kinds (user, 2026-06-21, after a 0.401–0.405
micro-sweep).** `ace15.DEFAULT_LORA_SCALE = 0.403`; `run_full_generation` uses 0.403 for every
take (vocal + instrumental). This SUPERSEDES the per-kind split below. The intermediate ear-check
that led here:
- **Instrumentals: 0.35.** (earlier point — now folded into the unified 0.403)
- **Vocals: 0.39–0.43 (0.43 is the MAX).** (the micro-sweep then landed on 0.403)

Scale **above ~0.43 is NOT fit for liquid DnB in our case** — pushing the adapter too hard
drags the output away from the genre character (so the earlier 0.35–0.70 sweep's upper half was
rejected on this basis). A focused male-vocal sweep zoomed into **0.39 / 0.40 / 0.41** to find
the vocal sweet spot inside that window. This SUPERSEDES the earlier "vocals @ 0.4" single-point
call below with the 0.39–0.43 range.

---

## LoRA v3 — trained + wired 2026-07-05 (CURRENT DEFAULT)

**v3 = `D:\ai-music\lora\liquid_dnb_v3\final` (checkpoint `epoch_20`, loss 0.7275).** `config/genres/liquid_dnb.yaml`
now points `lora.path` → v3 @ `scale: 0.5` (v2 + v1 paths kept in the yaml comment for rollback).

- **Best checkpoint = e20** — loss dipped to 0.7275 at e20 then ROSE (25:0.7331, 30:0.7524 rising), so e20 is the
  sweet spot before overfit. Trend: 5:0.7477 10:0.7395 15:0.7407 **20:0.7275** 25:0.7331 30:0.7524.
- **Dataset:** 511 clips (198 vocal / 313 instr) from Liquicity COMP001-024 + Reflections — bigger + cleaner than v2's.
- **Ear-validation status:** v3's own WINNER.md still says "not yet ear-validated," but it was wired into the profile
  anyway to be tried on the Nadia Vol 1 DnB run (2026-07-05) alongside the new structure/profile changes. So that
  generation IS the v3 ear-test. If v3 loses to v2 by ear at pick time, rollback = swap the yaml path to `liquid_dnb_v2\final`.

---

## LoRA v2 — trained 2026-06-26

**v2 trained to `D:\ai-music\lora\liquid_dnb_v2`** (800 epochs, final loss **0.7104** — best checkpoint `epoch_800_loss_0.7104`). Key differences from v1:

- **Dataset:** full standalone songs (not DJ-mix slices) — fixes v1's vocal register/key defect caused by thin 66–145s in-mix segments. Downloaded via `build_dataset.py --redownload`.
- **Epochs:** 800 (vs v1's 400). Loss descended steadily: 0.784 @e50 → 0.763 @e100 → 0.712 @e600 → **0.710 @e800** (best). v1 plateaued at ~0.78; v2 hit 0.71 and kept improving to the end.
- **Checkpoint ladder** (`D:\ai-music\lora\liquid_dnb_v2\checkpoints\`): e50/100/150/200/250/300/350/400/450/500/550/600/650/700/750/800. Best candidates by loss: **e800 (0.7104)**, e600 (0.7121), e750 (0.7160).
- v1 stayed the live default until v2 was ear-validated; v2 was then exported to `liquid_dnb_v2/final` and promoted 2026-06-30 (see header). v1 kept as rollback.
- Resume script: `tuner/resume_v2.py` (auto-picks latest checkpoint, enforces `--optimizer-type adamw` to match the saved state).

*(Stale line corrected 2026-07-02: v2 WAS ear-validated and wired as the default on 2026-06-30 — see header.)*

---

**Vocal re-test (2026-06-19):** with free key + LoRA, the user re-tested vocals via `ALLOW_VOCALS=1`
+ `--lyrics-file` (fixed lyrics held constant, seed 202, LoRA scale swept 0.34–0.40) in
`output/vocal_test_0p35/` (files `vocal_lora0pNN_seed202.wav`). The captured seed-202 lyrics live
at `~/.claude/jobs/.../tmp/seed202_lyrics.txt`. Channel stays instrumental-only regardless; this
is just evaluating whether the vocal quality finally became usable. The thin/fragmentary vocal
data in the mix slices was the suspected reason vocals stayed bad; a real fix needs a rebuilt
dataset of full standalone tracks. Related: [[two-engine-music-pipeline]],
[[ace15-pt-backend-unparks-vocals]].
