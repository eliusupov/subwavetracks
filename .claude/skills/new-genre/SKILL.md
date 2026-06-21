---
name: new-genre
description: Add a NEW genre to the channel end-to-end — author the genre profile AND train its own per-genre LoRA (the part that made DnB sound right), then wire it in and validate. Use when the user wants a non-DnB genre (e.g. "add a vaporwave genre", "make a lofi profile and train a LoRA", "set up melodic techno for the channel"). NOT for improving an existing profile's prompt (craft-music-prompt) or scoring takes (score-takes).
---

# Add a new genre (profile + LoRA)

This skill adds a whole new genre to the channel: a `config/genres/<genre>.yaml` profile
**and** its own trained **LoRA** on real reference audio. The LoRA is mandatory — it's what
made the liquid-DnB sound actually land. Everything is local on the RTX 4080 (16 GB); no
paid APIs.

**The full process lives in `genre-initiator/NEW_GENRE_PLAYBOOK.md` — read it and follow it.**
This skill is the entry point + the guardrails.

## What you do

1. **Read** `genre-initiator/NEW_GENRE_PLAYBOOK.md` (the stages) and the parent `CLAUDE.md`
   (venv/GPU/D:-drive layout). Track the stages with TaskCreate.
2. **RESEARCH the genre FIRST (mandatory, user rule)** — `WebSearch`/`WebFetch` its **sound**
   (tempo, instrumentation, sub-styles), **vocals** (does it sing? delivery + lyrical subject
   world), and **visual** aesthetic. Confirm with the user — don't assume from the name
   (vaporwave burned us twice: "no vocals" then "more jazz"; truth = mostly instrumental, vocals
   are chopped/slowed smooth-jazz/city-pop samples).
3. **Intake** — fill `genre-initiator/specs/<genre>.yaml` from the template using the research:
   slug, reference URL, selection, vocal policy (`instrumental_only` / `vocal_tracks` if known by
   ear), `bpm_floor` (0 for slow genres), `lora_scale`, `cover_prompt`.
4. **Author profile(s)** — invoke **`craft-music-prompt`** to write `config/genres/<genre>.yaml`
   from `genre-initiator/templates/genre_profile.template.yaml` (incl. the `lora:` block, and
   `vocal.voice` + **`vocal.lyric_style`** if it sings). **Also make 2–3 forks** (base +
   `prompt_add` + deltas) for variety — like the DnB family — kept inside the tempo/feel the LoRA
   learned.
5. **Build the LoRA** — generic tuner (`build_dataset.py` → `annotate.py`) → ACE preprocess
   (`rm -rf tensors_xl` first if re-annotating) → train (xl_turbo, ~1 hr). May delegate the long
   run to the **`genre-initiator` agent**.
6. **Wire + validate** — verify `profiles.lora_for` and generate validation takes with
   `--profile <genre>` (run ace15 under **`.venv-ace15`**), sweep the LoRA scale, quality-gate,
   and **chroma-check for originality**.
7. **Cover** — expand the spec's `cover_prompt` with **`craft-image-prompt`** (channel/frame/
   upload stay on SUB WAVE TRACKS; only the illustration changes).
8. **Document** — update the parent `CLAUDE.md` + the `genre-initiator` memory once verified.

## Guardrails (the DnB lessons — do not skip)

- **D: drive only** for all heavy I/O; never C:.
- **Train against `xl_turbo`** (the inference DiT) — base mismatch wastes the run.
- **Free the GPU first** (one 16 GB card, shared with the session's LM); run training as an
  **in-session background command**, NOT detached Task Scheduler. **Relay % + ETA to chat.**
- **Don't auto-double BPM** — set `bpm_floor` per genre (slow genres = 0).
- **One LoRA per ACE call** — generate the genre with explicit `--profile <genre>`; don't mix
  genres in one invocation (the default profile glob would).
- **Overfitting/copyright** — chroma-check validation takes vs training tracks; keep
  public-bound output private until it passes.
- **Show the prompt before generating**; for profiles, **rich ≠ fixed** (enrich the pools).

## Done when

`config/genres/<genre>.yaml` loads with a working `lora:` block, `D:\ai-music\lora\<genre>\final`
exists and is selected by `ace15.py` for that genre, validation takes sound on-genre + pass the
quality gate + chroma-check as original, and the spec/cover/docs are written.
