# docs/lyrics/ — the channel's lyric-writing knowledge base

Documentation + the model-facing prompt for writing **good, coherent, fitting** lyrics. This
replaces the old `moods`/`themes` sampling: lyrics (and, eventually, the mix's title/description)
are now derived from the **actual chosen track**, not a random dice roll off the profile YAML.

## The files

| File | What it is | Layer |
|---|---|---|
| **`LYRIC_CRAFT.md`** | Universal, genre-agnostic lyric craft & rules. The "under" file. | base (all genres) |
| **`genres/liquid_dnb.md`** | Lyric context specific to liquid drum & bass. | genre (layers on base) |
| **`genres/pendulum.md`** | Lyric context for the Pendulum-style male-vocal profile (`liquid_dnb_male_pendulum`) — defiant anthems, vocal-forward male lead. | genre (layers on base) |
| **`genres/citypop.md`** | Lyric context for City Pop (`citypop` vocals) — found-phrase loops, chopped/stuttered, mood over story. **INVERTS** the under-file's coherence/relatability rules. | genre (layers on base) |
| **`TRACK_TO_BRIEF.md`** | How to turn a track's measured sound (BPM, key/mode, brightness, energy, structure) into a per-track lyrical brief — and how the same analysis infers the **mix's** metadata. | inference (the new core) |
| **`GUIDELINE_PROMPT.md`** | The distilled prompt the **driving agent** actually follows — built from the three docs above with the brief filled in. The bridge to code. | operational |

## How they fit

```
LYRIC_CRAFT.md  (universal rules)
      +  genres/<genre>.md  (genre world + bans)
      +  TRACK_TO_BRIEF.md  (this track's brief, from its audio)
      ──distilled into──►  GUIDELINE_PROMPT.md  ──►  agent  ──►  lyrics that fit the track
```

The **`write-lyrics` skill** (`.claude/skills/write-lyrics/`) is the operating procedure that ties
these together.

## Authoring rule

The markdown is the **knowledge**; `GUIDELINE_PROMPT.md` is the **operational** distillation of it.
When you change a craft rule or a genre rule, **re-distill the affected lines in `GUIDELINE_PROMPT.md`**
so the model-facing prompt stays in sync.

## Status

- **Docs + prompt: done.** This is the research-backed knowledge base.
- **Lyrics: WIRED (now-path).** `profiles.vocal_guideline` (the random `Mood:X. Theme:Y.` driver) is
  removed; the driving agent now writes lyrics from the craft prompt (`GUIDELINE_PROMPT.md`), fed to
  `ace15.py --lyrics-file`, with a per-track brief of **target tempo + arc**. Because vocals render
  free-key and lyrics are written *before* the audio exists, the now-path brief can't use measured
  key/brightness/energy — the genre's emotional world carries that, via `lyric_style` in the system
  prompt.
- **Full audio-derived brief: deferred.** Using a chosen track's *measured* key→valence,
  brightness→imagery, energy→arc (the full `TRACK_TO_BRIEF.md` mapping) needs lyrics written *after*
  selection + an ACE re-render of the picked instrumental — the deferred instrumental→lyrics→generate
  path. The signals are already extracted (`analyze_tracklist.py`, `src/music_channel/features.py`).
- **Mix description: WIRED.** The YouTube description blurb is now inferred from the *finished mix's
  songs* — their lyric-derived titles — via the driving agent (fed to `metadata.py --blurb-file`), not
  the YAML `moods`/`themes` (`metadata.generate_description_blurb` is the deterministic fallback).
  Song titles were already lyric-derived (`name_tracks`), so
  per-song title ← its own lyrics is already true.
- **Left unchanged (by scope).** The overall video **title** and **tags** still read `moods`/`themes`,
  and the cover↔title-word coupling is untouched. Richer inference (the description/title also using
  the mix's *audio feel* per `TRACK_TO_BRIEF.md` §5, and a fully song-inferred overall title) is an
  optional follow-up.
