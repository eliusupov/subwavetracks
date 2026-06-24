# lyrics/ — the channel's lyric-writing knowledge base

Documentation + the model-facing prompt for writing **good, coherent, fitting** lyrics. This
replaces the old `moods`/`themes` sampling: lyrics (and, eventually, the mix's title/description)
are now derived from the **actual chosen track**, not a random dice roll off the profile YAML.

## The files

| File | What it is | Layer |
|---|---|---|
| **`LYRIC_CRAFT.md`** | Universal, genre-agnostic lyric craft & rules. The "under" file. | base (all genres) |
| **`genres/liquid_dnb.md`** | Lyric context specific to liquid drum & bass. | genre (layers on base) |
| **`TRACK_TO_BRIEF.md`** | How to turn a track's measured sound (BPM, key/mode, brightness, energy, structure) into a per-track lyrical brief — and how the same analysis infers the **mix's** metadata. | inference (the new core) |
| **`GUIDELINE_PROMPT.md`** | The distilled prompt **QWOPUS** actually receives — built from the three docs above with the brief filled in. The bridge to code. | operational |

## How they fit

```
LYRIC_CRAFT.md  (universal rules)
      +  genres/<genre>.md  (genre world + bans)
      +  TRACK_TO_BRIEF.md  (this track's brief, from its audio)
      ──distilled into──►  GUIDELINE_PROMPT.md  ──►  QWOPUS  ──►  lyrics that fit the track
```

The **`write-lyrics` skill** (`.claude/skills/write-lyrics/`) is the operating procedure that ties
these together.

## Authoring rule

The markdown is the **knowledge**; `GUIDELINE_PROMPT.md` is the **operational** distillation of it.
When you change a craft rule or a genre rule, **re-distill the affected lines in `GUIDELINE_PROMPT.md`**
so the model-facing prompt stays in sync.

## Status

- **Docs + prompt: done.** This is the research-backed knowledge base.
- **Wiring: follow-up.** Removing the `moods`/`themes` lyric driver (`profiles.vocal_guideline`),
  generating lyrics *after* track selection from the per-track brief, and inferring the mix's
  title/description/tags from the chosen songs — all happen in the wiring step. The signals the brief
  needs are already extracted today (`analyze_tracklist.py`, `profile_baker/features.py`).
