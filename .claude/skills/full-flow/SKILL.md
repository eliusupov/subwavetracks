---
name: full-flow
description: Run the WHOLE channel pipeline from one input song to a private YouTube upload as a single detached command (src/music_channel/run_full_flow.py). Use when the user wants to go end-to-end from an input/inspiration song (a YouTube URL) to a finished, uploaded mix video in one shot — generate → name → cover → frame → video → metadata → upload.
---

# Run the full channel pipeline from one input song

`src/music_channel/run_full_flow.py` (runs under `.venv`) chains every stage from a single
input song to a **private** YouTube upload. It's the one-command path; each stage already
exists standalone (see `remix-songs`, `create-cover-art`, `youtube-metadata`,
`youtube-upload` skills) — this just orchestrates them with correct GPU handoff.

## Stages (worker)

1. **Generate (inspiration)** — `src/music_channel/remix.py` analyzes the input song's style →
   generates ORIGINAL DnB tracks + master + Audiobox-score; keeps the best `--tracks`.
   (Copyright-safe: original audio, NOT a cover — see the `remix-songs` skill.)
2. **Name + stage** — staged as `liquid_dnb_<seed>_master.wav` → `name_tracks.py` →
   `<Title> [liquid_dnb_<seed>].wav`. Tagged `liquid_dnb` **only as a metadata source** — it
   carries the title template (`... | Vol N`), moods/themes and hashtags the baked remix
   profile lacks; the audio is the original inspired output.
3. **Cover still** — `auto_cover.build_cover` inline: QC'd anime-girl + JDM-car still
   (SDXL ×5 → vision QC → FLUX img2img ×3 → vision pick → upscale winner → `candidate.png`).
4. **Cover frame** — `cover_art.py --art candidate.png` → retro frame with **adaptive
   palette derived from the candidate image's own pixels** (default; `--static-frame` for the
   old fixed colors).
5. **Video** — `video.py` → 2560×1440 H.264/AAC MP4 + tracklist sidecar.
6. **Metadata** — `metadata.py` → `<mp4>.youtube.md` (one QWOPUS blurb call).
7. **Upload** — `youtube_upload.py --privacy private` (parses the sidecar; uses `token.json`).

Output lands in `output/<session>/` (tracks/, cover/, videos/). The session folder is named
**`<girl>_vol<n>_<genre>`** (e.g. `mira_vol1_vaporware`) when both `--character` and `--genre` are
given, else a timestamp `output/<ts>/` fallback. `--genre` is a free label (folder name only —
e.g. the brand spelling `vaporware`); it does NOT select profiles. `assemble` reuses the existing
`--session` dir, so its name comes from the prepare run.

## Default mode: prepare / assemble (pick-your-own tracklist)

`--mode` defaults to **`prepare`** (the remix/`--url` flow below is `--mode remix`). The
pick-your-own-volume path is two steps:

- **`--mode prepare --volume N`** → generates **28 candidates** (7 profiles × 4 takes; the
  **last 2 takes of each profile SING**, so 14 instrumental @ LoRA 0.35 + 14 sung-vocal @ LoRA
  0.4; no effects, no scoring — `qc_report.md` tags each `kind` instr/vocal), builds the cover
  image, then creates an empty **`<session>/tracklist/`** folder + `prepare.json` and STOPS.
- The user copies their keepers into **`<session>/tracklist/`** (filename = play order).
- **`--mode assemble --session output/<ts> --volume N`** → reads `tracklist/*.wav` + the
  prepared cover → frame → video → metadata → upload (the same `_finish` stages).

> **MANDATORY pre-video mastering.** Before ANY video is compiled from a tracklist, master every
> `tracklist/*.wav` with `HPF → limiter → loudnorm`, **replacing the originals in place** (standing
> user rule, 2026-06-22). Run this right before the video step (`video.py` / `build_idle_video.py`
> read the wavs directly). Same chain for every track so the volume is level-matched:
> ```bash
> ffmpeg -y -i "<track>.wav" \
>   -af "highpass=f=40,alimiter=limit=0.891:attack=5:release=50:level=false,loudnorm=I=-14:TP=-1:LRA=11" \
>   -ar 48000 -c:a pcm_s24le "__tmp.wav" && mv -f "__tmp.wav" "<track>.wav"
> ```
> HPF@40Hz (cut sub-rumble) → limiter −1 dBFS (`limit=0.891`, tame peaks) → loudnorm −14 LUFS / −1 dBTP
> (YouTube loudness). Keep `-ar 48000` explicit or loudnorm leaks its 192 kHz analysis rate into the output.
> See CLAUDE.md "Pre-video mastering" + the `mastering-removed-from-pipeline` memory.

## Pick-your-own COVER + ANIMATIONS, non-blocking (user direction 2026-06-22)

The user hand-picks the **cover image** AND the **cover animations** themselves — same as picking
the tracklist. So `prepare` should produce ALL the pickable pools and **never block on a human
choice**; do every part that doesn't need a pick, ask for the picks, and keep working. Build the
parts SEPARATELY (each is its own skill) and assemble once the picks land:

- **Songs** — already the prepare/assemble model (copy keepers into `tracklist/`).
- **Cover image** — generate a pool of the recurring girl in ~10 scenarios (`character-scenarios`
  skill) into `<session>/cover_candidates/`; the user copies their pick to `<session>/cover.png`.
  (Replaces auto_cover's single auto-built still when a recurring character is the cover.)
- **Cover animations** — generate **4–6 candidate idle clips** per type (`create-cover-animation`
  skill) into `<session>/anim_candidates/`; the user picks → loopify + `upscale-frames` → composite
  the alive cover.
- **Everything else proceeds meanwhile** (frame palette prep, metadata blurb draft, etc.). When a
  pick is still missing, surface a clear "pick needed: <what> in <folder>" and continue other parts;
  assemble the final video only once songs + cover + (optional) animations are chosen.

Status: the modular **parts exist as skills** (`character-scenarios`, `create-cover-animation`,
`upscale-frames`, plus `loopify.py`, `cover_art.py --tagline`, `youtube_upload.py --thumbnail`). The
`run_full_flow.py` wiring to emit these pools + run non-blocking is the **next integration step** —
until then, drive the parts via their skills and assemble manually (the prepare/assemble tracklist
flow already works this way). See `cover-idle-composite` + `full-flow-orchestrator` memories.

## Run it

Always use `--foreground` with `run_in_background: true` (Bash tool) — the detached Task
Scheduler path is unreliable when no LM Studio model is loaded at dispatch. After launching,
immediately start a Monitor on the log so the user gets stage-by-stage updates.

```bash
# Step 1 — start the pipeline in background (Bash tool, run_in_background: true)
D:/ai-music/.venv/Scripts/python.exe src/music_channel/run_full_flow.py \
    --url "https://www.youtube.com/watch?v=XXXX" \
    --tracks 2 --volume N --privacy private --foreground

# Step 2 — find the log (ls output/full_flow_logs/ to get FullFlow_fg_<ts>.log)
# Step 3 — start Monitor on that log (persistent: true) filtering for milestones:
tail -f output/full_flow_logs/FullFlow_fg_<ts>.log | grep -E --line-buffered \
    "=== stage|=== FLOW DONE|=== EXCEPTION|Uploaded video id|ERROR|Traceback"
```

Tell the user the output folder (`output/<ts>/`) right after launch.
Only notify the user at stage transitions, FLOW DONE, upload ID, or errors — not every log line.

| flag | default | meaning |
| ---- | ------- | ------- |
| `--url` | (required unless `--reuse-report`) | input/inspiration song URL |
| `--tracks N` | 2 | tracks to KEEP in the volume |
| `--gen-tracks N` | tracks+2 | how many to generate before keeping the best `--tracks` |
| `--volume N` | 0 | volume number for title/cover |
| `--privacy` | private | `private`/`unlisted`/`public` |
| `--no-upload` | — | stop after metadata; don't upload |
| `--foreground` | — | run inline with live logging (USE THIS, not detached) |
| `--reuse-report <path>` | — | skip generation; reuse an existing remix report (.md/.json) — debug/resume |

## Why --foreground (not detached)

Claude Code uses the **cloud Anthropic API** (not a local LM Studio model), so `lms ps`
returns `[]` at dispatch — no model to snapshot. The detached task then has nothing to
unload before generation and silently fails before writing any log. `--foreground` runs the
same worker code synchronously in a background Bash process, which survives because the
cloud session is never killed by LM Studio model eviction.

**Monitoring:** the log emits `=== stage N: ... ===` markers per stage and ends with
`=== FLOW DONE -> <mp4> ===` (or `=== EXCEPTION ===`). Upload prints
`Uploaded video id <id> (privacy=private)`.

## Notes

- **`--privacy` defaults to `private`** — standing instruction; don't change without the user
  explicitly asking (review before anything goes public).
- **Upload guard:** if `token.json` is missing/expired and would need fresh browser consent,
  the worker SKIPS upload and logs the manual `youtube_upload.py` command instead of blocking
  the headless task on a browser. `--no-upload` stops cleanly after metadata.
- **Single-song input is fine** — `remix.py`'s first-~90s style slice is the whole track; no
  segmentation needed.
- **Use `--foreground` always** — detached dispatch silently fails when `lms ps` returns `[]`
  (no local LM model at dispatch time, which is normal when Claude Code uses the cloud API).
  Foreground runs succeeded for Vol 0 (id `RaJzxfreNXY`) and Vol 1 (in progress 2026-06-18).
- See the `full-flow-orchestrator` memory for design/status, and `retro-cover-art-frame` for the
  adaptive-palette detail.
