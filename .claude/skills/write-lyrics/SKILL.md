---
name: write-lyrics
description: Write good, coherent, track-fitting vocal lyrics for the channel's songs — derived from each chosen track's actual sound (BPM, key/mode, brightness, energy, structure), NOT from a profile's mood/theme list. Use when generating or improving lyrics for a vocal mix, when the user has picked tracks and wants fitting lyrics, or when authoring/tuning the lyric guideline prompt. The local LLM (QWOPUS) does the writing; this skill is the craft knowledge + the analyze→brief→prompt→review procedure. NOT for the music prompt (craft-music-prompt), naming-only/metadata (youtube-metadata), or scoring takes (score-takes).
---

# Write fitting lyrics (track-driven)

The knowledge base is the **`lyrics/`** folder; this skill is the operating procedure. Read the docs
before writing — they are the source of truth:

- **`lyrics/LYRIC_CRAFT.md`** — universal craft & rules (the "under" file). The quality bar.
- **`lyrics/genres/<genre>.md`** — genre-specific world + banned clichés (today: `liquid_dnb.md`).
- **`lyrics/TRACK_TO_BRIEF.md`** — turn the track's measured audio into a per-track brief.
- **`lyrics/GUIDELINE_PROMPT.md`** — the distilled prompt QWOPUS receives (with the brief filled in).

## The core idea

Lyrics are written **after** the track exists and are derived **from the track itself**. We replaced
the old `moods`/`themes` random sampling: the song's key, brightness, energy and structure decide the
feel, imagery and phrasing. Two tracks in the same profile get different lyrics because their *audio*
differs. The writer is the local **QWOPUS** model; this skill makes sure it's briefed and reviewed.

## Procedure

1. **Identify the tracks + genre.** Usually the user has picked the mix's vocal tracks (e.g. a
   `tracklist/` or the vocal candidates of a session). Note the profile → which `genres/<genre>.md`
   applies.
2. **Analyze each track.** Run the existing librosa analysis to get BPM, key+mode, brightness,
   RMS/dynamics, onset density, segments, repetition, duration:
   ```bash
   D:/ai-music/.venv/Scripts/python.exe analyze_tracklist.py <folder>
   ```
   (or `profile_baker/features.py` for the fuller feature set).
3. **Build the brief** per `TRACK_TO_BRIEF.md` §3–4: map each signal to a decision (valence from
   mode, imagery from brightness, arc from dynamics, phrasing from BPM, arc length from duration),
   and write out the compact `TRACK BRIEF` block.
4. **Fill the guideline prompt** (`GUIDELINE_PROMPT.md`): system prompt from the genre + voice;
   user prompt with the brief fields. Keep the existing output contract
   (`=== TITLES === / === LONG === / === SHORT ===`, section tags, lines < 8 words).
5. **Generate** via the local LLM (QWOPUS) — same HTTP/load/unload path as
   `src/music_channel/lyrics_llm.py`. Once wired, this is the brief-driven replacement for
   `generate_lyrics_variants`.
6. **Review against the checklists** — `LYRIC_CRAFT.md` §14 + the genre file's §8. Specifically:
   one voice / one "you" / one moment; verses *show* (action+image+detail); a short vowel-forward
   hook; sparse half-time phrasing for 170–175 BPM; **zero banned clichés (no neon)**; nothing
   forced. If a box fails, **regenerate or rewrite** — don't ship a weak line; sparse vocals hide
   nothing.

## Genre dispatch

Apply the matching `lyrics/genres/<genre>.md` on top of `LYRIC_CRAFT.md`. Existing files:
`liquid_dnb.md` (default, female sparse-accent) and `pendulum.md` (the `liquid_dnb_male_pendulum`
profile — defiant male-vocal anthems, vocal-forward). A new genre adds its own file (same shape:
sound + vocal role, themes, phrasing-vs-tempo, section feel, banned clichés, references) — mirroring
how the music side adds a genre profile. The genre file is distilled into the profile's
`vocal.lyric_style` (the runtime injection point read by `lyrics_llm.generate_lyrics_variants`).

## Authoring / tuning the prompt

The markdown docs are the knowledge; `GUIDELINE_PROMPT.md` is the operational distillation. If you
change a rule (craft or genre), **re-distill the affected lines in `GUIDELINE_PROMPT.md`** so the
model-facing prompt stays in sync. That file is what gets baked into `lyrics_llm.py` at wiring time.

## Status / wiring

- **Knowledge base + prompt: done** (`lyrics/`).
- **Code wiring: follow-up.** Removing `profiles.vocal_guideline` (the `Mood: X. Theme: Y.` driver),
  feeding the per-track brief into the lyric LLM after track selection, and inferring the mix's
  title/description/tags from the chosen songs (`TRACK_TO_BRIEF.md` §5) are done in the wiring step.
  The brief's input signals are already extracted by `analyze_tracklist.py` / `profile_baker/features.py`.
