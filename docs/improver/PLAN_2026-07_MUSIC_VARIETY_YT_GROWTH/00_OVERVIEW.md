# PLAN 2026-07 — More Interesting Music + YouTube Growth

> **STATUS: EXECUTED 2026-07-08 — all 6 phases DONE** (Sonnet agents, coordinated + verified per
> phase). Phase 1's GPU verify passed (5/6 takes, new keys/BPMs landed); Phase 2/3 GPU verifies
> waived by the user ("I trust you"). OAuth re-consented to full `youtube` scope + live playlist
> round-trip verified same day. Remaining user steps: Studio "Test & compare" eligibility glance,
> fill GROWTH_LOG.md metric cells from Studio, ear-review new takes on the next volume run.

> **What this is.** A phased improvement plan produced from a full sweep of the music profiles
> (keys, BPM, prompts, structures, lyric generation) and research into why the channel gets no
> YouTube traffic despite good music. Each `PHASE_*.md` file is self-contained: goal, why, ordered
> tasks with subtasks, exact paths, verification, success criteria. Execute phases IN ORDER within
> each track; the two tracks (music, YouTube) are independent and can interleave.
>
> **Executor:** any driving agent (written for a Sonnet-level model). Read this overview + the one
> phase file you are executing + `CLAUDE.md`. Do not start a phase without the user's go.

## The problem (from the 2026-07-08 sweep)

**Music** — quality is good but takes within a genre sound same-y. Verified root causes:
1. **Keys**: minor-only, tiny pools. `liquid_dnb` = only E/F/G minor; `citypop` has NO key pool at
   all → `DEFAULT_KEYSCALE=""` → uncontrolled ACE auto-detect. No relative-major lifts.
2. **BPM**: `liquid_dnb` hard-locked `[174, 174]`.
3. **Captions**: the single-prompt path (`profiles.build_caption`, no `ace_style`) sends the
   IDENTICAL caption on every instrumental take — `ace_style_pool` only works on the legacy path.
   `ace_keyscale_pools` / `ace_bpm_pools` machinery exists in `profiles.py` but NO profile uses it.
4. **Structures**: archetype pools + section modifiers are good; palettes are small.
5. **Lyrics**: craft system is strong; gap = citypop is English-only (real city pop is Japanese).

**YouTube** — brand-first titles (`Mira's Mix | Liquid Drum & Bass | Vol 5`) carry near-zero
search intent. Small channels are found via search + suggested; that is driven by use-case
keywords (study / night drive / work), CTR packaging, playlists, session time, and (2026)
inauthentic-content-policy hygiene.

## User decisions (2026-07-08, binding)

- **Keyword-first titles approved** — search keywords/use-case lead, girl brand kept after.
- **Long formats (extended mixes / 24/7 stream): OUT of scope** — user decides per video.
- **City pop Japanese: IN, both** — bilingual EN/JP lyric option + JP metadata localization.
- **Core channel idea unchanged** — the girls + the music; clean girl cover stays the thumbnail.
- **Shorts: ignored in this plan.**

## Phases

| Phase | Track | File | Depends on |
|---|---|---|---|
| 1 | Music | `PHASE_1_keys_and_bpm.md` | — |
| 2 | Music | `PHASE_2_caption_variety.md` | — (verify batch best after 1) |
| 3 | Music | `PHASE_3_structure_and_lyrics.md` | — |
| 4 | YouTube | `PHASE_4_yt_search_metadata.md` | — |
| 5 | YouTube | `PHASE_5_yt_packaging_and_surface.md` | 4 (titles first) |
| 6 | YouTube | `PHASE_6_yt_compliance_and_analytics_loop.md` | 4 |

Mark progress by editing the `Status:` line at the top of each phase file
(`NOT STARTED` → `IN PROGRESS` → `DONE (YYYY-MM-DD)`), plus a one-line result note.

## KPIs (how we know it worked)

- **Music:** within one prepare batch, no two same-profile takes share key+BPM+caption-flavour+
  structure archetype; PQ pass-rate at the existing per-genre floors does NOT regress; user ear
  verdict on A/B takes is "more varied, not worse".
- **YouTube:** per volume, from Studio: impressions, CTR (target: >4% within 3 volumes), average
  view duration, % traffic from Search + Suggested (target: growing volume-over-volume). Logged in
  `GROWTH_LOG.md` (Phase 6).

## Ground rules for the executing agent (digest — CLAUDE.md is authoritative)

- **Venvs:** naming/img/metadata `D:\ai-music\.venv\Scripts\python.exe` · ACE vocals
  `D:\ai-music\.venv-ace15\Scripts\python.exe` · librosa/CLAP `D:\ai-music\.venv-baker\Scripts\python.exe`.
  NEVER cross-install between them.
- **Never use C: for project I/O** — temp/scratch under `D:\ai-music\tmp`.
- **Check the GPU before any GPU job** (`nvidia-smi --query-gpu=memory.used,memory.total,utilization.gpu --format=csv,noheader`);
  never overlap two GPU loads. **Ask the user before any GPU run longer than ~30 min.**
- **Seedless generation always** (never pass `--seed`).
- **Quality gate:** Audiobox PQ is THE ear-matching metric; per-genre floors in `quality_gate.py`
  (techno 7.85, default 7.5). Calibrate a floor DOWN only for a track the user calls GOOD that was
  rejected — never to admit "decent". "Off"/harsh output = regenerate, don't master.
- **No upload without user review; uploads default `--privacy private`.**
- **Brand rules:** the cover IS the clean full girl image — no text/overlay/badge on her, ever.
  Every girl's sheet (`docs/characters/<name>.md`) is read BEFORE rendering/writing copy for her.
- **No duplicate scripts** — extend an existing script with a flag, never write a parallel one.
- **Doc sync after verified work is mandatory** (CLAUDE.md / skills / lyrics KB that the change touches).
- **Housekeeping:** delete stage intermediates; keep only deliverables.
