---
name: full-flow
description: "Run the whole pipeline in one detached command (run_full_flow.py): generate → name → master → cover → frame, then hand off to compose-video. Use to go end-to-end in one shot. The video/metadata/upload tail is opt-in via --still-video (experiments only)."
disable-model-invocation: false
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
3. **Cover still** — `build_cover` inline: renders **`--cover-prompt "…"`, which YOU (the driving
   agent) write** — there is no local text LLM (CLAUDE.md) — through `gen_image.py` →
   `<session>/cover/candidate.png`. With `--character <name>` she renders on her locked recipe.
   ONE candidate, no auto-pick; for a pickable pool use `character-scenarios` + `image-validator`.
4. **Cover compose** — `cover_art.py --art candidate.png`, **`--style plain` by default: the cover IS
   the full girl image, no frame** (CLAUDE.md; `run_full_flow.py --cover-style`). `crt` adds CRT
   scanlines; the framed looks (`boxart`/`vaporwave`/`win98`) are opt-in and then carry the
   **adaptive palette derived from the candidate image's own pixels** (`--static-frame` for the old
   fixed colors).
5. **Video** — **the flow STOPS here** and hands off: the shipping mix video is built by the
   **`compose-video` §A** path / `video-compositor` agent, never by `video.py` (`CLAUDE.md` hard rule),
   and that path needs QC gates this unattended flow can't run. Pass **`--still-video`** to opt into
   the old plain-still `video.py` compile (4K 3840×2160 H.265/AAC + tracklist sidecar) — experiments
   or volumes deliberately without animation only — which then continues through 6–7.
6. **Metadata** *(`--still-video` only)* — `metadata.py` → `<mp4>.youtube.md` (blurb written by the driving agent via `--blurb-file`; the local-LLM call is the detached-run fallback only).
7. **Upload** *(`--still-video` only)* — `youtube_upload.py --privacy private` (parses the sidecar; uses `token.json`).

Output lands in `output/<session>/` (tracks/, cover/, videos/). The session folder is named
**`<girl>_vol<n>_<genre>`** (e.g. `mira_vol1_vaporware`) when both `--character` and `--genre` are
given, else a timestamp `output/<ts>/` fallback. `--genre` is a free label (folder name only —
e.g. the brand spelling `vaporware`); it does NOT select profiles. `assemble` reuses the existing
`--session` dir, so its name comes from the prepare run.

## Default mode: prepare / assemble (pick-your-own tracklist)

`--mode` defaults to **`prepare`** (the remix/`--url` flow below is `--mode remix`). The
pick-your-own-volume path is two steps:

> **`--cover-prompt "…"` is REQUIRED for `prepare` and `remix`** — the agent writes the cover prompt
> (use `craft-image-prompt`), the flow only renders it. Omitting it exits immediately, before the
> hours of generation, instead of failing at the cover stage.

- **`--mode prepare --volume N`** → generates **24 candidates** (6 ENABLED profiles × 4 takes —
  pendulum is `disabled: true`, benched; the **last 2 takes of each profile SING**, so 12
  instrumental + 12 sung-vocal, each at the profile's own `lora.scale`; no effects, no scoring —
  `qc_report.md` tags each `kind` instr/vocal), builds the cover
  image, then creates an empty **`<session>/tracklist/`** folder + `prepare.json` and STOPS.
- The user copies their keepers into **`<session>/tracklist/`** (filename = play order).
- **`--mode assemble --session output/<ts> --volume N`** → reads `tracklist/*.flac` (+ legacy `.wav`) + the
  prepared cover → master → frame, then stops (the same `_finish` stages); build the video via
  `compose-video`. `--still-video` restores the old → video → metadata → upload tail.

> **MANDATORY pre-video mastering.** Before ANY video is compiled from a tracklist, master every
> track in place with **`src/music_channel/master_tracklist.py`** (multiband dynamic de-resonance +
> measured tone + -12 LUFS — the `master-tracklist` skill / `docs/MASTERING_PLAYBOOK.md` is the source of
> truth). `--mode assemble` runs it automatically (a `.mastered` sentinel prevents double-processing);
> call it by hand only outside the orchestrator:
> ```bash
> D:/ai-music/.venv/Scripts/python.exe src/music_channel/master_tracklist.py >   --src output/<ts>/tracklist --out output/<ts>/tracklist
> ```
> (The old HPF->limiter->loudnorm ffmpeg one-liner is SUPERSEDED - too weak for the ACE-Step
> resonance defect; never use it.)

## Multi-source volume — one DIFFERENT inspiration song per track

`run_full_flow.py` takes only ONE `--url` and makes N variations of ONE style. To build a volume where
each track is inspired by a **different** source song ("first 14 songs of a mix, one new track each"),
drive the stages directly:

1. **Generate** — `src/music_channel/remix.py --input <wav> … (repeat) --tracks K` (one batch per
   source, K takes each). Always launch with `PYTHONUTF8=1`; supply your own per-source `--input` wavs
   and segment them yourself if needed.
2. **Select + order** — `src/music_channel/build_combined_report.py --out <x.md> --src <wav> …`
   (**sources in the order given = the final order**). It picks each source's best take (highest
   `rank_score`) and writes ONE combined reuse-report whose `rank_score` is rewritten descending by
   position, so `run_full_flow`'s `(passed, rank_score)` sort preserves that order.
3. **Assemble** — `run_full_flow.py --reuse-report <x.md> --tracks N --volume V --foreground
   --privacy private` (N = number of sources, so every winner is kept). Skips generation; runs
   name → cover → frame, then hands off to `compose-video` (add `--still-video` for the old
   video → metadata → private-upload tail).

Verified 2026-06-19 on the first 14 slices of a liquid-DnB mix: 28/28 takes passed the gate per run
(PQ ~7.6–8.3).

**`--cover-strength` halves track length and is copyright-unsafe.** Cover-mode tracks ran ~80 s vs
~160 s for pure inspiration — passing a 90 s source slice as a cover reference constrains ACE's output
length toward the reference, so expect a tighter volume. Cover mode also measures ~0.85 chroma-similarity
to the source (see the `remix-songs` skill) = **keep it private**.

Two bugs this flow exposed, both fixed: `run_full_flow` now preserves the chosen track order (it was
rebuilding it via `sorted(glob)` = alphabetical-by-AI-title), and `remix.py` reconfigures stdout to
UTF-8 (a non-cp1252 character ACE printed crashed the whole run under a redirected cp1252 stdout).

## Pick-your-own COVER + ANIMATIONS, non-blocking (user direction 2026-06-22)

The user hand-picks the **cover image** AND the **cover animations** themselves — same as picking
the tracklist. So `prepare` should produce ALL the pickable pools and **never block on a human
choice**; do every part that doesn't need a pick, ask for the picks, and keep working. Build the
parts SEPARATELY (each is its own skill) and assemble once the picks land:

- **Songs** — already the prepare/assemble model (copy keepers into `tracklist/`).
- **Cover image** — generate a pool of the recurring girl in ~10 scenarios (`character-scenarios`
  skill) into `<session>/cover_candidates/`; the user copies their pick to `<session>/cover.png`.
  (Replaces `build_cover`'s single auto-built still when a recurring character is the cover.)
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
flow already works this way). See `docs/cover/docs/IDLE_ANIMATION.md`.

## Run it

Always use `--foreground` with `run_in_background: true` (Bash tool) — the detached Task
Scheduler path is unreliable when no LM Studio model is loaded at dispatch. After launching,
immediately start a Monitor on the log so the user gets stage-by-stage updates.

```bash
# Step 1 — start the pipeline in background (Bash tool, run_in_background: true)
D:/ai-music/.venv/Scripts/python.exe src/music_channel/run_full_flow.py \
    --url "https://www.youtube.com/watch?v=XXXX" \
    --cover-prompt "<the cover prompt YOU wrote — craft-image-prompt>" \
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
| `--still-video` | — | EXPERIMENTS ONLY: compile the plain-still `video.py` MP4 (+ metadata + upload). Off = stop at the cover, build the video with `compose-video` |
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
- Adaptive-palette detail → `docs/ENGINE_NOTES.md` (retro cover frame).
