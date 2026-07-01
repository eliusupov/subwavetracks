---
name: full-flow-orchestrator
description: run_full_flow.py — --mode prepare/assemble (default; generate 24 candidates (12 instr + 12 vocal, 6 enabled profiles) + cover, user picks into tracklist/, then finish) or remix (one-URL flow); detached, GPU unmount up front / remount at end
metadata: 
  node_type: memory
  type: project
  originSessionId: 4d3c349d-a0a0-4892-bcd4-b80c8c062fa9
---

**NEW DEFAULT — `prepare`/`assemble` pick-your-own-volume flow (2026-06-19).** `run_full_flow.py`
now has `--mode {prepare,assemble,remix}`, **default `prepare`**. The user wants to hand-pick the
tracklist from a pool:
- **`prepare --volume N`** → shells `run_full_generation.py --engine ace15 --takes 4 --no-score
  --out-dir <session>/candidates` (6 ENABLED profiles × 4 = **24 candidates: 12 instrumental +
  12 sung-vocal, each at the profile's own `lora.scale`** — pendulum is `disabled: true`, benched;
  the LAST 2 takes of each profile sing via `ALLOW_VOCALS=1`
  (`VOCAL_TAKES=2`); no effects, ALL kept; **scoring SKIPPED (`--no-score`, 2026-06-20)** since the
  user picks by ear — `qc_report.md` still lists each candidate with its `kind` instr/vocal tag, just
  no PQ/CE; see [[music-quality-gate]])
  → builds the cover image
  (`build_cover`, inline) → creates an EMPTY `<session>/tracklist/` folder + writes `prepare.json`
  (cover path + volume) → STOPS and prints next-step instructions. The mixed-vocal split is
  `run_engine_takes` (last 2 takes per profile → `generate(vocal=True)` at the profile's own scale); see
  [[instrumental-only-and-effects]] + [[liquid-dnb-lora]]. "Prepare everything apart from the tracklist."
- user manually copies the keepers into `<session>/tracklist/`. (Folder renamed `selected/`→`tracklist/`
  on 2026-06-20, user: "create the tracklist folder that I will put the songs in".)
- **`assemble --session <session> --volume N`** → reads the `tracklist/` audio (**`.flac` now**, legacy
  `.wav` still read — [[music-output-is-flac]]; running order = filename sort) + the prepared cover →
  `_finish()` = frame → video → metadata → upload.
- **Custom running order (2026-06-20, user: "dont sort the songs by letter, mix the positions").**
  Prefix tracklist files with a 2-digit number (`01 sunbeam [...].wav`, `02 cascade [...].wav`, …):
  `sorted()` plays them in that order; `video.py._title` (imported by `cover_art.py` + `metadata.py`,
  so it can't drift) strips a leading `^\d{1,3}[ ._-]+` prefix so titles display clean. No prefixes =
  alphabetical fallback. The `[profile_seed]` tag still parses fine under a prefix (TRACK_RE matches
  the bracket tag, not the start). This is a DJ-set order knob, not auto-sequencing — the human sets it.
Both modes dispatch as the SAME detached Task-Scheduler job (GPU unmount/remount as below).
`run_full_generation.py` gained **`--takes N`** (keep-ALL mode: N takes/profile, score+log but
don't prune — distinct from `--max-attempts` best-of-N) and **`--out-dir`**. Stages 4-7 (frame→
video→meta→upload) were extracted into a shared `_finish()` used by both `run_flow` (remix) and
`run_assemble`. `--mode remix` is the original one-URL inspiration flow described below.

---

`src/music_channel/run_full_flow.py` (under `.venv`, 2026-06-18) `--mode remix` runs the WHOLE channel
pipeline from ONE input song to a **private** YouTube upload as a single detached command.
Built when the user asked to "run a full flow, from song generation to video upload" off
`https://www.youtube.com/watch?v=ry9nqy_WJzM` (*Maduk – Colours ft. Diamond Eyes* — a SINGLE
song, so `remix.py --url`'s first-~90s style slice = the whole track; no segmentation needed).

**Stages (worker):** (1) `src/music_channel/remix.py` inspiration mode → original DnB tracks +
master + Audiobox score; keep best `--tracks` by `(passed, rank_score)` from the remix report
JSON. (2) copy chosen takes → `output/<ts>/tracks/liquid_dnb_<seed>_master.wav`, then
`name_tracks.py` → `<Title> [liquid_dnb_<seed>].wav`. (3) `auto_cover.build_cover(...)` inline →
`candidate.png` (anime girl + JDM car, vision-QC'd). (4) `cover_art.py --art candidate.png` →
retro frame (adaptive palette). (5) `video.py` → 2560×1440 MP4 + tracklist. (6) `metadata.py`
→ `<mp4>.youtube.md`. (7) `youtube_upload.py --privacy private`.

**Why the inspired tracks are tagged `liquid_dnb`:** metadata/cover read the profile from the
`[profile_seed]` filename. `liquid_dnb` (the north-star liquid profile the remix is derived
from) carries the `title_template` (`... | Vol N`), moods/themes and curated hashtags that the
baked remix profile lacks. The AUDIO is the original inspired output; `liquid_dnb` is only its
metadata source.

**Detached for the same reason as [[lmstudio-gpu-management]] / [[auto-cover-qc-pipeline]]:**
generation/QC unload the LM model that local Claude Code runs on, which would kill the session;
the job-object sandbox kills attached subprocesses. So dispatch snapshots loaded models
(`loaded_models()`), fires a one-shot Task Scheduler task, returns; the task logs to
`output/full_flow_logs/<task>.log` and self-deletes.

**GPU unmount/remount — the load-bearing fix the user explicitly asked about.** `unload_model(m)`
in `lyrics_llm.py` frees a SPECIFIC named model. `unload_model(QWOPUS)` does NOT free the local
Claude Code model (`qwen3.6-35b-a3b-mtp` — a different identifier), and `load_model` doesn't
auto-evict. So the worker **explicitly unloads the dispatch-time snapshot model(s) UP FRONT**
(before stage 1) via `lyrics_llm.unload_model`, giving the first GPU stage the full 16 GB. Each
later stage's subprocess/inline code loads+unloads its own model and runs sequentially (so VRAM
frees between stages automatically — only one model resident at a time), and
`auto_cover.restore_models(restore, emit)` remounts the snapshot in the `finally`. One unmount
up front, one remount at the end (not per-step — no point reloading the local model between GPU
stages just to evict it again).

**auto_cover refactor:** `build_cover(out_dir, prompt, seed, emit) -> Path|None` (stages 1-6)
and `restore_models(restore, emit)` were factored out of `auto_cover.work()` so the cover
pipeline is callable inline (no nested scheduled task); `work()` still wraps them for the CLI.

**Upload guard:** `token_ok()` checks `token.json` is present + refreshable WITHOUT opening a
browser (refreshes + persists if expired); if it would need a fresh consent the worker SKIPS
upload and logs the manual `youtube_upload.py` command, so the headless task never blocks.
`--no-upload` stops after metadata. Privacy defaults `private` per the standing review-first rule.

**Start it:**
```
D:/ai-music/.venv/Scripts/python.exe src/music_channel/run_full_flow.py \
    --url "https://www.youtube.com/watch?v=XXXX" --tracks 2 --volume 0 --privacy private
```
`--gen-tracks N` overrides the over-generate count (default `tracks+2`; keep the best `--tracks`).

**Status:** VERIFIED end-to-end (2026-06-18). First full live run passed all 7 stages, exit 0,
session `output/20260618_231309/` — run **foreground** (`--foreground` runs the worker inline,
no schtasks; `--reuse-report <path.md>` skips stage-1 regeneration), reusing the real Maduk remix
take. Confirmed: cover QC (SDXL ×5, winner scored 10.0 → FLUX img2img ×3 → upscale →
`candidate.png`), **adaptive frame ran with no `--static-frame` fallback**, 2560×1440 MP4 (2:22),
`.youtube.md` ("Dreamy Liquid Drum & Bass | Vol 0"), and a **real private upload, video id
`RaJzxfreNXY`**. The GPU per-stage load/unload behaved (QWOPUS in/out per stage, one model
resident at a time); foreground means no session-kill so the up-front snapshot-unmount wasn't
exercised live. **Two debug flags added during validation:** `--foreground` (inline, observable)
and `--reuse-report` (skip remix). **Still pending: a clean DETACHED dispatch run** — the
schtasks path is the same worker code but earlier detached attempts failed on contaminated
overlapping mid-edit runs; validate one clean detached run before relying on the
local-Claude-Code path. The **`full-flow` skill is written** (`.claude/skills/full-flow/`).
Adaptive-palette detail in
[[retro-cover-art-frame]]; remix in [[remix-inspiration-mode]]; upload in [[youtube-upload-pipeline]].
