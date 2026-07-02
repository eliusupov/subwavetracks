---
name: lmstudio-models-and-baker-llm
description: LM Studio model ids on this PC + the 3-tier model chain (qwopus/qwopus_fallback/gemma) used by lyrics_llm.py (the baker that also used it was deleted 2026-06-26)
metadata: 
  node_type: memory
  type: project
  originSessionId: 7bba2c37-5a3c-4e3a-9119-e90a5f707217
---

LM Studio (`http://localhost:1234`, OpenAI-compatible; controlled via `lms` CLI at
`C:\Users\elius\.lmstudio\bin\lms.exe`) has these local models (`lms ls`):
`qwen2.5-coder-14b-instruct-128k`, `qwen3.5-9b-mtp`, `qwen3.6-27b-instruct-revised`,
`qwen3.6-27b-mtp`, `qwen3.6-35b-a3b-mtp` (15.86 GB, serves Claude Code's own session in
some configs — see CLAUDE.md, don't load/unload this one casually),
`qwopus3.6-35b-a3b-v1-mtp` (qwen35moe, 35B-A3B, 14.15 GB), and two uncensored qwen35moe
variants: `qwen3.6-35b-a3b-uncensored-hauhaucs-aggressive@iq4_xs` (19.63 GB) and
`@q4_k_m` (22.07 GB, larger quant, unused).

**`gpt-oss-20b` was TRIED as the text default and REVERTED (2026-06-22).** User asked to switch
the whole project to `gpt-oss-20b` (11.62 GB, much faster, fits 16 GB easily) — wired in as
`GPT_OSS`/`DEFAULT_MODEL` + a `--llm gptoss` choice everywhere — then REVERTED it after seeing the
lyrics: gpt-oss is great for short single-word/phrase TITLES, but its actual LYRICS come out terse
and FRAGMENTED (image-stacks like "late city glow rain drips", not grammatical sung sentences —
violates DEFAULT_LYRIC_STYLE's "complete, grammatical phrasing that actually sings"). qwen writes
properly connected first-person lines, so qwen stays the text default. (If revisiting: a lyric/title
model SPLIT — gpt-oss for titles+metadata, qwen for lyrics — was the suggested compromise the user
didn't take. gpt-oss is also TEXT-ONLY, so it could never replace qwen for `auto_cover.py` vision QC.)

**Model chain (2026-06-22) — the 3-tier chain in `src/music_channel/lyrics_llm.py`
(main pipeline: lyrics, track naming, description blurb).** (`profile_baker/llm.py` defined an
identical chain for the baker; the whole `profile_baker/` was deleted 2026-06-26.) The module
defines the `QWOPUS` / `QWOPUS_FALLBACK` / `GEMMA` constants:

- **`QWOPUS`** (default/primary) = **`qwen3.6-35b-a3b-uncensored-hauhaucs-aggressive`**.
  35B-A3B MoE, IQ4_XS, ~19.6 GB. Kept under the `QWOPUS` name / `DEFAULT_MODEL`. The
  "uncensored-aggressive" RP tuning is tonally OFF for soft/romantic lyrics — steer with the
  prompt; a plain qwen3.6-35b would suit better if available. Also the `auto_cover.py` vision model.
- **`QWOPUS_FALLBACK`** = `google/gemma-4-e4b` — gemma STAYS the fallback (user chose
  "defaults only, keep gemma fallback"). Selectable via `--llm qwopus_fallback`.
- **`GEMMA`** = `google/gemma-4-e4b` — lightest fallback. Fixed the lone non-mythos default
  in `male_vocal_full_sweep.py` (was `GEMMA`, now `DEFAULT_MODEL`) so QWOPUS is the default
  EVERYWHERE; gemma only ever the explicit fallback.
- `MAX_TOKENS` is now **16384** (doubled 2026-06-22, was 8192/4096) — budget for the
  single-call BOTH-arcs lyric request + reasoning tail (see [[instrumental-only-and-effects]]).

**LLM load is fragile — VERIFY it (2026-06-22).** The 19.6 GB model > 16 GB VRAM, so it runs
with **GPU offload 40 + "force MoE weights onto CPU: 14 layers"** (GUI-only experimental setting;
CLI `lms load` has NO flag for it). KEY: load it ONCE from the LM Studio GUI with **"Remember
settings" checked** — LM Studio then applies that config (incl. MoE-CPU-offload + the GUI context,
e.g. 32091) on EVERY later load, including `lyrics_llm.load_model`'s `lms load … --gpu max`. It
**idle-auto-unloads**, but the pipeline reloads it (with remembered settings) when needed.
Two gotchas fixed: (1) GUI loads register the id WITH an `@iq4_xs` suffix while CLI loads don't —
`_already_loaded` now compares the BASE id (`split("@")[0]`) so it detects either and skips a
clobbering reload; (2) `load_model` used to print "loaded" WITHOUT checking — a silent `lms load`
failure then made every call 400 → all FALLBACK lyrics. `load_model` now re-checks `/v1/models`
after loading and warns loudly if it didn't take. Safest: pre-load via CLI, confirm with a real
test call, THEN run the pipeline (it skips the reload).

**`--llm` choices are 4-way** (`qwopus` / `qwopus_fallback` / `gemma` / `none`), **default
`qwopus`**, on `src/music_channel/metadata.py` (the baker CLIs that also exposed this flag —
`profile_baker/bake.py`/`profile_synth.py`/`listen.py` — were deleted 2026-06-26). Each maps the
choice to a constant via a small dict literal. (The brief `gptoss` choice was removed with the
revert above.)

**Track naming is now MOSTLY ONE word** (2026-06-22, user: "some should be 1 word, mostly 1
word actually") — changed from `"exactly 1 or 2 words"`. The shared `lyrics_llm._names_system`
now says "PREFER a SINGLE word; two only when one genuinely can't capture it", and callers pass
`length_hint="mostly one word, two at most"` (`name_tracks.py`, `name_tracklist.py`); the
`generate_names` default hint matches. Result: clean single-word titles (horizon, resonance,
pulsar, gossamer, …). Affects the orchestrator's naming pass (the `name_tracks.py --baked` path
the deleted baker drove still exists for remix's `baked_*` inspiration profiles). **`src/music_channel/name_tracklist.py`** is a NEW namer for a
hand-built `tracklist/` folder: the stock `name_tracks.find_tracks` only matches
`[profile_seed].wav`/`_master.wav`, NOT the `NN <profile>_<seed>.wav` form a curated tracklist
holds, so it's a thin wrapper that reuses `generate_names`+`vibe_for`+`style_for` and PRESERVES
the `NN ` order prefix, emitting the flow's `NN <title> [profile_seed].wav`.

**Naming is ONE LLM pass for the whole folder (2026-06-20, user: "it can be done with 1
pass of the model for all, its fast").** `name_tracks.py` now calls
`lyrics_llm.generate_names(vibes)` — a NEW batch helper that sends a numbered list of track
vibes and parses back a numbered list of distinct titles in a SINGLE chat completion —
instead of looping `generate_name` once per track. Naming is cheap, so batching collapses
~21 requests into one. Parser takes the last `N. title` line per number (thinking models
restate input first) and rejects >5-word matches so a leaked vibe can't masquerade as a
title; any omitted title falls back to the profile name, and the `[profile_seed]` filename
suffix keeps files unique even on a title clash. `generate_name` (single) is kept for any
one-off caller.

Related: [[two-engine-music-pipeline]].
