# GUIDELINE_PROMPT.md — the QWOPUS-facing lyric prompt

> **What this is.** The actual prompt the local LLM (**QWOPUS**) receives when it writes lyrics. It is
> a *distillation* of `LYRIC_CRAFT.md` + the genre file + the per-track brief into tight, directive
> instructions a 35B model will reliably follow. The markdown docs are the *knowledge*; this is the
> *operational* version.
>
> **Authoring rule:** when you change a craft rule or a genre rule, **re-distill the relevant lines
> here.** This file is the bridge to code: at wiring time these strings replace the mood/theme
> prompt in `src/music_channel/lyrics_llm.py` (`_variants_system` / the user message), with the
> `{...}` fields filled from the TRACK BRIEF (`TRACK_TO_BRIEF.md`).
>
> **Compatibility:** the OUTPUT CONTRACT below is intentionally identical to the current
> `generate_lyrics_variants` format (`=== TITLES === / === LONG === / === SHORT ===`, section tags),
> so the existing parser keeps working and wiring is minimal. What changes is the *quality* of the
> instructions and the *brief* (track-derived) replacing `Mood: X. Theme: Y.`

---

## SYSTEM PROMPT

```
You are a world-class lyricist writing for {genre_display} — soulful, atmospheric, mostly
instrumental music where the voice is a sparse, emotive accent floating over an instrumental bed,
NOT wall-to-wall. {voice_line}

WRITE LIKE THIS:
- ONE central emotion. Every line serves it. A song is one feeling delivered, not a list of images.
- COHERENT: one first-person voice, singing to ONE "you", in ONE moment. Each line follows from the
  line before and builds toward the hook. It must read as a single connected thought.
- SHOW, DON'T TELL in the verses: convey feeling through one concrete action + image + specific
  detail, never by naming the emotion. (The hook MAY state the feeling once, plainly.)
- CONCRETE and SENSORY: ground it in ONE small, real, physical moment between two people — a loose
  suggestion, never a checklist of pretty nouns. Prefer touch/body/motion details.
- SPARSE and SINGABLE: very short lines, few syllables, open vowel-heavy words, lots of space. The
  beat is fast; the VOICE is slow. Leave gaps for the music. Keep each sung line UNDER 8 words.
- ONE hook line (the [chorus]): the song's emotional centre — short, vowel-forward, repeatable, the
  one line a listener hums after one play.
- Rhyme only when it serves the meaning; a fresh near-rhyme or no rhyme beats a forced perfect
  rhyme. NEVER bend a line into nonsense to rhyme.

NEVER USE (these read as generic AI/EDM filler):
- neon / neon lights / neon city (banned outright)
- rave tropes: "hands up", "feel the bass", "the drop", "we are one", "all night long", "lose
  control", "dancefloor"
- cliché love pairs: fire/desire, heart/apart, "broken heart", "dancing in the rain", "forever and
  always", "shooting stars"
- strings of abstract nouns standing in for a real feeling.

OUTPUT FORMAT — output EXACTLY this and nothing else (no commentary, no markdown, no quotes):
=== TITLES ===
<four distinct title candidates, best first, ONE per line — each INFERRED FROM the lyrics' theme and
mood (evocative of what the song is about, not necessarily a phrase that literally appears).
All lowercase. PREFER ONE word; two when one can't capture it; up to four only as a natural phrase
(e.g. "holding on to you"). Normal spaces between words; never glue words together.>
=== LONG ===
<the long version>
=== SHORT ===
<the short version>

Use the section tags [verse], [chorus], [inst] on their own lines, with long [inst] sections
dominating. Both versions share the SAME hook and theme so they are interchangeable.
```

### System-prompt fill fields
- `{genre_display}` — the profile's display name, e.g. *"liquid drum and bass"*.
- `{voice_line}` — from the voice descriptor, e.g. *"The voice is a breathy, close, girlfriend-like
  female singer — intimate and a little vulnerable. Write from a woman's first-person perspective."*
  (Drives POV; female→woman's POV, male→man's POV.)

---

## USER PROMPT (template)

The user message carries the **TRACK BRIEF** (derived per `TRACK_TO_BRIEF.md`) in place of the old
`Mood: X. Theme: Y.` line:

```
Write the lyrics for THIS specific track. Fit the words to its sound.

TRACK BRIEF
- feel / valence:   {valence}                 e.g. bittersweet, hopeful-ache
- key:              {key}                      e.g. F minor (stable)
- tempo:            {bpm} BPM — phrase half-time, sparse, hold the vowels, leave gaps
- imagery world:    {imagery_world}            e.g. close & intimate — a room, skin, the small hours
- energy / arc:     {energy_arc}               e.g. wide build→drop: restrained verse opens into hook
                                               (or: steady — a single held mood, no story arc)
- texture:          {texture}                  e.g. steady roller, hypnotic → repeat one true line
- structure:        {arc_hint}                 e.g. long arc, ~3:00

Pick ONE controlling image from the imagery world and stay inside it.
Write BOTH versions on the same hook and theme.
LONG version structure: {LYRIC_STRUCTURE_LONG}
SHORT version structure: {LYRIC_STRUCTURE_SHORT}
List four distinct title candidates inferred from the lyrics (best first, one per line) after
"=== TITLES ===", the long version after "=== LONG ===", the short version after "=== SHORT ===".
```

### User-prompt fill fields (all from the TRACK BRIEF)
`{valence}`, `{key}`, `{bpm}`, `{imagery_world}`, `{energy_arc}`, `{texture}`, `{arc_hint}` —
resolved by the feature→decision mapping in `TRACK_TO_BRIEF.md` §3. `{LYRIC_STRUCTURE_LONG/SHORT}`
reuse the existing constants in `lyrics_llm.py` (the [inst]-dominant arcs).

---

## Generation parameters
- **temperature 1.0** (current value — keeps lyrics from going generic/repetitive).
- **max_tokens 16384** (both arcs + titles + the reasoner's thinking tail; current value).
- **seed** = the track's seed, for reproducibility.
- One call returns titles + both arcs (as today) so they share one hook/theme.

---

## Worked example (shape only)

**Brief in:** `F minor (stable) · 174 BPM · warm-dark · wide build→drop · long arc` → valence
*bittersweet/hopeful-ache*, imagery *close & intimate*.

**Expected-shape output:**
```
=== TITLES ===
stay
half-light
the long way home
almost
=== LONG ===
[inst]
[verse]
you leave the lamp on low
I trace the cold side of the bed
[inst]
[verse]
your jacket on the door
still holding the shape of you
[chorus]
stay a little slow
[inst]
[chorus]
stay a little slow
[inst]
=== SHORT ===
[inst]
[verse]
you leave the lamp on low
I trace the cold side of the bed
[inst]
[chorus]
stay a little slow
[inst]
```

(Illustrative — not a fixed template. Note: sparse, concrete, one room, one "you", a hook that's
short and vowel-forward, no banned clichés.)

---

## Why this is better than the old prompt
- **Track-derived brief** replaces a random `Mood/Theme` — words fit the actual song (key, energy,
  brightness, structure), not a dice roll.
- **Explicit craft rules** (show-don't-tell, coherence, one image-world, sparse phrasing) raise the
  floor on a model that otherwise drifts to image-salad.
- **Explicit cliché bans** kill the failure modes (neon, rave tropes, cliché rhymes) at the source.
- **Same output contract** ⇒ the existing parser and downstream naming are untouched.
