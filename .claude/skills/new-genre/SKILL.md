---
name: new-genre
description: Add a NEW genre end-to-end — author the profile AND train its own per-genre LoRA, then wire it in and validate. Use for a non-DnB genre ("add vaporwave", "set up melodic techno"). NOT improving an existing profile's prompt (craft-music-prompt).
disable-model-invocation: false
---

# Add a new genre (profile + LoRA)

This skill adds a whole new genre to the channel: a `config/genres/<genre>.yaml` profile
**and** its own trained **LoRA** on real reference audio. The LoRA is mandatory — it's what
made the liquid-DnB sound actually land. Everything is local on the RTX 4080 (16 GB); no
paid APIs.

**The full process lives in `docs/NEW_GENRE_PLAYBOOK.md` — read it and follow it.**
This skill is the entry point + the guardrails.

## What you do

1. **Read** `docs/NEW_GENRE_PLAYBOOK.md` (the stages) and the parent `CLAUDE.md`
   (venv/GPU/D:-drive layout). Track the stages with TaskCreate.
2. **RESEARCH the genre FIRST (mandatory, user rule)** — `WebSearch`/`WebFetch` and **look up the
   genre's actual conventions, then fill them in** (don't default): **tempo** (canonical BPM
   range/cluster), **KEY/harmony standards** (what keys, scales, modes the genre really uses — e.g.
   DnB minor keys; melodic techno minor/modal-often-free; city-pop jazzy maj7/9th), **instrumentation
   + sub-styles**, **vocals** (does it sing? delivery + lyrical subject world → the lyric flavour),
   **SONG STRUCTURE** (the genre's real arrangement forms — DnB two-drop, techno long-build, AABA pop,
   vaporwave loop — research them so the pools below are genre-true, not invented), **track DURATION**
   (MEASURE the genre's REAL track lengths — e.g. the LoRA reference tracks — for min/avg/max, then set
   `length_range_sec` to fit; ACE hard cap is 600s), and **visual** aesthetic. Confirm with the user — don't assume from the name
   (vaporwave burned us twice: "no vocals" then "more jazz"; truth = mostly instrumental, chopped
   smooth-jazz/city-pop samples). **Everything must make sense for THIS genre — nothing inherited blindly.**
3. **Intake** — fill `src/music_channel/training/specs/<genre>.yaml` from the template using the research:
   slug, reference URL, selection, vocal policy (`instrumental_only` / `vocal_tracks` if known by
   ear), `bpm_floor` (0 for slow genres), `lora_scale`, `cover_prompt`.
4. **Author profile(s)** — invoke **`craft-music-prompt`** to write `config/genres/<genre>.yaml`
   from `src/music_channel/training/templates/genre_profile.template.yaml` (incl. the `lora:` block). **Settle
   BPM, KEY, and LYRIC FLAVOUR per the playbook's MANDATORY checklist** (`docs/NEW_GENRE_PLAYBOOK.md` §2):
   set the BPM (`bpm_pool`/`bpm_range`; pool overrides range, forks override the pool); align the KEY
   (pin/pool a real key for singing genres, or free + chord-text `key_pool` for modal/instrumental —
   techno = no key needed); and if it sings, **flavour the lyrics with the `write-lyrics` skill** —
   create `docs/lyrics/genres/<genre>.md` AND set `vocal.lyric_style`, and **wire a real popular singer
   delivery with the `research-vocal-profile` skill** (`vocal.voice`/`voice_pool`, no artist names). **Also settle SONG
   STRUCTURE — as a POOL, never one fixed skeleton** (a fixed format is a documented diversity-collapse
   driver that temperature can't fix; verified ACE responds to instrumental arrangement tags):
   - **Vocal forms** (if it sings) → a `## Structure pool` (§4.5) in `docs/lyrics/genres/<genre>.md`: 4–6
     genre-true section arcs the agent picks from and ROTATES across same-style siblings (`LYRIC_CRAFT.md`
     §14 lever 5). Look at the genre uniquely — DnB rearranges verse/chorus/drop; techno varies *where
     the mantra surfaces*; vaporwave varies *how the loop decays*.
   - **Instrumental forms** → run **`structure-creator-for-genre`**: research the genre's real
     arrangement and author its `structure:` block (the ONE canonical section arc, ACE-standard tags,
     one big breakdown — length carried by the duration param, NOT extra stages) in the profile yaml,
     so instrumental takes carry a crafted [Intro]/[Build]/[Drop]/[Breakdown]/[Outro] arc instead of
     the bare `[Instrumental]` token.
   **Also make 2–3 forks** (base + `prompt_add` + deltas), kept inside the tempo/feel the LoRA learned.
5. **Build the LoRA** — generic tuner (`src/music_channel/training/build_dataset.py` →
   `src/music_channel/training/annotate.py`) → ACE preprocess
   (`rm -rf tensors_xl` first if re-annotating) → train (xl_turbo, ~1 hr). May delegate the long
   run to the **`genre-initiator` agent**. The cut/annotate knobs are **genre-dependent**
   (peak-centered window for drop genres, `bpm_floor`, vocal policy, epochs-by-size) — see the
   **`train-music-lora`** skill for the decision tables.
6. **Wire + validate** — verify `profiles.lora_for` and generate validation takes with
   `--profile <genre>` (run ace15 under **`.venv-ace15`**), sweep the LoRA scale, quality-gate,
   and **chroma-check for originality**.
7. **Mastering reference envelope** — the **auto-master** agent grades against the genre's
   commercial-master envelope; a new genre has none → it falls back to DnB's (wrong target). **Source
   QUALITY material and sweep it:** 10–20 professionally-mastered *individual* commercial tracks of the
   genre (NOT the sliced LoRA mix — crossfades/level-riding poison the stats; include ≥1 LOSSLESS rip
   for the air-band anchor) → `src/music_channel/mastering/build_reference.py "D:\...\<genre>-refs" --out <genre>_ref_stats.json`
   (`.venv-matchering`), which writes `<genre>_ref_stats.json` + `<genre>_ref_curve.npy`. Independent
   of the LoRA — runs in parallel. See `docs/NEW_GENRE_PLAYBOOK.md` §9.
8. **Cover** — expand the spec's `cover_prompt` with **`craft-image-prompt`** (channel/frame/
   upload stay on SUB WAVE TRACKS; only the illustration changes).
9. **Document** — update the parent `CLAUDE.md` + `docs/NEW_GENRE_PLAYBOOK.md` once verified.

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
quality gate + chroma-check as original, and the spec/cover/docs are written. **AND the three
researched conventions are filled in:** BPM (`bpm_pool`/`bpm_range`, verified via `pick_bpm`), KEY
(researched genre standard — pinned/pooled `vocal.keyscale` for singing genres, or free + chord-text
`key_pool` for modal/instrumental), and — if it sings — LYRIC FLAVOUR (`docs/lyrics/genres/<genre>.md`
authored + distilled into `vocal.lyric_style` + a real popular `vocal.voice` from `research-vocal-profile`).
**SONG STRUCTURE:** an instrumental genre has a `structure:` block (from `structure-creator-for-genre`)
so takes carry a crafted arc, not the bare `[Instrumental]`; a singing genre also gets a vocal
`## Structure pool` in `docs/lyrics/genres/<genre>.md` §4.5 as a lyric-form variety aid. **LENGTH:**
`length_range_sec` set from the genre's MEASURED real track lengths. **MASTERING ENVELOPE:**
`src/music_channel/mastering/<genre>_ref_stats.json` + `<genre>_ref_curve.npy` swept from quality commercial
masters (`build_reference.py`), so the auto-master agent grades the genre on-genre, not off DnB's.
