---
name: auto-cover-qc-pipeline
description: "auto_cover.py — vision-QC'd anime-girl + JDM-car cover stills; detached, same model writes prompt & screens renders"
metadata: 
  node_type: memory
  type: project
  originSessionId: cd1a7ceb-0eb7-4a40-98fe-e96e81a9381e
---

`src/music_channel/auto_cover.py` (runs under `D:\ai-music\.venv`) makes ONE publishable
cover still — **always a fit sexy anime girl in heels + a named Japanese sports car** —
with an automatic **vision QC loop** instead of eyeballing. Built + verified end-to-end
2026-06-18; extended 2026-06-19.

**One model does both jobs.** QWOPUS (`qwen...uncensored...@iq4_xs`) both *writes* the
prompt (text mode) and *screens* the renders (vision mode, OpenAI-style base64 data-URI).

**Six stages:**
1. **Prompt** — manual `--prompt` verbatim, else QWOPUS writes one. `PROMPT_SYSTEM` is a
   meta-prompt: one sexy full-body fit anime girl in high heels + one named `JDM_CARS` car,
   booster-first comma-separated style, vary each run. Requirements enforced in the prompt:
   - Fit/athletic figure (toned abs, slim waist — NEVER soft/chubby)
   - High heels ALWAYS (stilettos/platform/strappy — NEVER flats/sneakers/bare feet)
   - Correct proportions: car ~1.3–1.5× person's height, girl fits naturally beside car
2. **Base engine ×10** raw 1024² via `art.py --engine <engine> --no-upscale --square --count 10`,
   then **vision QC** (stage 3 below). **Retried up to 3 rounds** if best score < `SDXL_SCORE_FLOOR`.
   Images land in `sdxl/r1/cand_*.png`, `sdxl/r2/`, etc. Global best tracked across all rounds.
   Engine defaults to `sdxl`; pass `--engine wai` (or `flux-anime`) for an anime fine-tune.
   `wai` = WAI-NSFW-Illustrious (NF4, strongest "sexy" style). (NoobAI XL v1.1 was deleted
   2026-06-20 — user keeps only `wai` + `flux-anime` as the anime engines; `illus`/Illustrious
   XL v2.0 was removed 2026-06-19 — single-file checkpoint incompatible with diffusers 0.38's
   single-file CLIP converter under transformers 5.x.)
   **WAI tested first (2026-06-19) — single image, good result.** Provisional default
   for cover art; test both before finalizing default.
3. **Vision QC** — each image gets strict JSON:
   `{anatomy_ok, car_ok, pose_ok, defects, sexy_score, score}`.
   **Prompt-aware car check**: expected car model extracted from prompt and injected into
   the instruction — QC fails `car_ok` and adds `wrong_car_model` defect if body style
   doesn't match. Proportion check: `wrong_proportions` defect if girl/car scale is off.
   **Score post-processing**: `anatomy_ok=false` or `car_ok=false` → caps score ≤ 4.0;
   `pose_ok=false` → caps ≤ 6.0; each defect string costs −0.5. So defective images always
   score lower than clean ones. Ranking key: `(anatomy_ok AND car_ok AND pose_ok, sexy_score, score)`.
4. **FLUX img2img ×3** `--strength 0.3 --no-upscale` on SDXL winner (skipped if score < `SDXL_SCORE_FLOOR`).
5. **Vision pick** the 3 raw FLUX raws.
6. **Upscale ONLY the chosen winner** `art.py --input <best>` (Real-ESRGAN x4) → `candidate.png`.

**Retry loop (2026-06-19):** stages 2+3 loop up to `MAX_SDXL_ROUNDS=3`. Each round generates
10 fresh SDXL images. The global best across all rounds is tracked. The loop exits early as
soon as any round's best hits `SDXL_SCORE_FLOOR=5.0`; after 3 rounds the best available
advances regardless.

**`--images-only` flag (2026-06-19):** stops after stage 1 (prompt) + stage 2 (SDXL x10).
No QC, no FLUX, no upscale, no retry. Images land in `sdxl/cand_*.png` flat. Returns the
`sdxl/` dir. For quick visual iteration.

**`SDXL_SCORE_FLOOR = 5.0`**: minimum score for SDXL winner to advance to FLUX (stage 4).
Below this, SDXL takes are retried (up to 3 rounds); if still below after max rounds, FLUX
is skipped and the best SDXL take goes straight to upscale.

**Detached like [[lmstudio-gpu-management]] `gen_image.py`:** unloading the LM model kills
the calling Claude session + sandbox kills attached subprocesses. Whole pipeline in one
`AutoCover_<ts>` Task Scheduler task → logs `output/cover_logs/<task>.log`, self-deletes.
Snapshots loaded model(s) at dispatch, restores in `finally`.

**QC retry-hardened** (`inspect_image(attempts=3)`): QWOPUS intermittently burns its whole
token budget thinking and returns empty content (~40% of vision calls). Retries re-roll that.

**Wired into `run_full_flow.py`** via `build_cover(out_dir, prompt, seed, emit)` +
`restore_models(restore, emit)` — the orchestrator calls it inline in its detached task.

Output `output/covers/<ts>/`: `prompt.txt`, `sdxl/r1/cand_*.png` (+ `r2/`, `r3/` if retried),
`qc_sdxl_r1.json` etc., `flux/refined_*.png`, `qc_flux.json`, `candidate.png`.
