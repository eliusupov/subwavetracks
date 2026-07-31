# TRACK_TO_BRIEF.md — derive the lyric brief from the actual track

> **This is the mechanism that replaces the old mood/theme system.** Instead of sampling a random
> `"Mood: X. Theme: Y."` off the profile YAML *before* the song exists, we **pick the tracks for a
> mix first, then read each track's measured sound** and turn it into a per-track lyrical brief.
> The "theme" of a song now comes **from the song**, not from a dice roll.
>
> The **same** analysis also aggregates across the chosen tracks to infer the **mix's** title,
> description and "feel" (see §5) — so all downstream text is track-true, not YAML-static.
>
> **Status: design/spec.** This documents *what* the brief contains and *how* features map to it.
> The code that runs the analysis and fills the prompt is wired in the follow-up step. The signals
> below are already extracted by the repo today (`analyze_tracklist.py`, `src/music_channel/features.py`).

---

## 1. Why analyze the track at all

Two reasons the words fit better when derived from the audio:

1. **Emotional truth.** A track's key/mode, brightness, and energy *are* its emotion. Lyrics built
   from those feel inevitable; lyrics bolted on from a random theme feel pasted.
2. **Prosody / fit.** Knowing the real BPM, energy arc, and section structure lets us set phrasing
   density and where the voice enters/leaves so it sits *in* the track instead of over it.

---

## 2. Signals we measure (and where they come from today)

All of these are already computed by `src/music_channel/analyze_tracklist.py` and
`src/music_channel/features.py` via **librosa** — no new analysis stack needed:

| Signal | What it is | Source today |
|---|---|---|
| **bpm** | tempo (beat_track) | both |
| **key + mode** | Krumhansl–Schmuckler chroma correlation → e.g. `F min` | both |
| **key_confidence** | how tonal/stable the key is | `features.py` |
| **brightness** | spectral centroid (Hz) — dark↔airy | both |
| **rms** | overall energy/loudness | both |
| **rms_std / dynamic_range_db** | how much energy *varies* — flat vs dynamic | both |
| **spectral_movement** | how much timbre moves over time | `features.py` |
| **onset_density_hz** | event/rhythmic busyness | `features.py` |
| **segments** | distinct structural sections (intro/build/drop…) | `features.py` |
| **repetition** | self-similarity — hypnotic vs evolving | `features.py` |
| **duration_sec** | length → short vs long arc | both |

---

## 3. Feature → lyric decision (the mapping)

This is the heart of the doc. Each measured signal pushes a specific lyrical choice. (Research basis:
mode/harmony drive **valence**; tempo/loudness/brightness drive **arousal** — the valence/arousal
model of musical emotion.)

### Key **mode** → emotional valence (what the song is *about*)
- **Minor** → longing, ache, bittersweet, melancholy, wistful (liquid's home turf).
- **Major** → warmth, hope, tenderness, lift, an easier closeness.
- Specific minor flavours by feel: natural minor = sad/soft; with bright pads = *hopeful* sadness
  (the liquid sweet spot — write hope *and* ache, not pure despair).

### Key **confidence** → concreteness vs impressionism
- **High confidence** (stable, tonal) → a clearer single situation; the listener can follow a thread.
- **Low confidence / atonal / drifting** → lean more **impressionistic** — image and feeling over a
  literal scene; don't impose a story the harmony won't support.

### **BPM** → phrasing density
- Our range is fast (≈170–175). Always phrase **half-/quarter-time** (see the DnB file): *fewer*
  syllables, held vowels, space. Faster ⇒ sparser. Never raise word-density to "match" tempo.

### **Brightness** (spectral centroid) → imagery palette
- **High / airy** (shimmer, bright pads, high centroid) → **open** imagery: sky, water, distance,
  light, breath, leaving, floating.
- **Low / warm** (deep sub, Rhodes, dark) → **close** imagery: a room, skin, hands, the small hours,
  staying, warmth.

### **RMS energy + dynamic range** → intensity & narrative arc
- **Wide dynamic range** (quiet→loud, build→drop) → write a lyric with a **turn**: a restrained
  verse that *opens* into the hook; the words rise with the track.
- **Flat / steady energy** → a **single-mood mood-piece**: one image held, no dramatic arc; the
  emotion is a *state*, not a story.

### **Onset density** → how many words the voice adds
- **Busy** section → the voice adds **fewer** words; don't fight a dense roller.
- **Sparse / stripped breakdown** → the voice can **carry more** — this is where verses live.

### **Segments / structure** → where verse vs hook lands
- **More segments** (clear intro/build/drop/breakdown) → room for verse → turn → hook; map the sung
  parts onto the breakdown/roller sections.
- **Few segments** (one evolving idea) → keep it to a single hook + maybe one verse.

### **Repetition** → narrative vs hypnotic
- **High repetition** (hypnotic roller) → **single-hook**, meditative, hypnotic — repeat one true
  line; don't develop a plot.
- **Low repetition** (evolving) → you may develop a small two-step idea (verse sets up, hook pays).

### **Duration** → arc length
- Keep the existing rule: **≥154 s (2:34) → long arc** (extra verse + chorus repeat); **< 154 s →
  short arc** (one verse + one repeated hook).

---

## 4. The brief format (what the prompt consumes)

The mapping above collapses into a compact, structured **brief** — a handful of resolved decisions
that `GUIDELINE_PROMPT.md` drops into the model prompt in place of the old mood/theme line:

```
TRACK BRIEF
- profile:        liquid_dnb            # genre file to apply
- bpm:            174                   # → phrase half-time, sparse
- key:            F minor (conf 0.71)   # stable, minor → longing, clear situation
- valence:        bittersweet / hopeful-ache
- brightness:     warm-dark             # → close imagery (room, skin, small hours)
- energy arc:     wide, build→drop      # → restrained verse opens into hook
- texture:        steady roller, mid repetition
- phrasing:       sparse, long vowels, leave gaps for the beat
- imagery world:  one close, intimate, night image — pick ONE
- POV:            first-person woman → one "you", intimate
- structure:      long arc (3:00) → verse / inst / verse / hook / inst / hook
- bans:           no neon, no rave tropes, no cliché rhyme pairs
```

This is *derived*, not free-text mood/theme. Two tracks in the same profile get **different** briefs
because their audio differs — which is exactly the variety the old system faked with randomness.

---

## 5. Same engine → the mix's metadata (title / description / feel)

The user's extension: **all the YouTube text should be inferred from the chosen songs too**, not
from YAML moods/themes. The same analysis powers it:

- **Per-track,** we already get the song's **valence, brightness, energy, and its sung lyric theme**
  (the lyrics the driving agent writes, plus the lyrics-derived title candidates the pipeline already produces).
- **Across the mix,** aggregate those: the dominant valence + brightness + energy + the recurring
  lyric themes describe the **mix's overall feel** (e.g. *"warm, nocturnal, bittersweet, intimate"*).
- **Title** → inferred from that aggregate feel + the strongest track themes (evocative, fitting),
  not `render_title`'s `rng.choice(moods/themes)`.
- **Description / blurb** → written from the *actual* emotional profile of the set and what the songs
  are about, in the DJ girl's voice.
- **Tags** → drawn from the inferred feel + genre, not from the static `moods`/`themes` lists.

> **Status:**
> - **Description — WIRED (simple form).** `metadata.generate_description_blurb` now infers the
>   YouTube description from the finished mix's **song titles** (each already lyric-derived) + genre +
>   runtime, via the driving agent (`metadata.py --blurb-file`) — not the YAML `moods`/`themes`. Song titles are already per-song
>   lyrics-derived (`name_tracks`).
> - **Audio-feel aggregation — deferred (richer form).** Folding the *measured* aggregate feel
>   (dominant key-mode → valence, mean brightness → texture, energy → intensity) into the
>   description/title, and a fully song-inferred overall **title** + **tags**, is the richer version
>   documented above. It needs the librosa aggregation wired into `metadata.py` and a decision on the
>   cover↔title-word coupling. Left as a follow-up.

---

## 6. Pipeline position (old vs new)

```
OLD:  profile YAML  ──(random Mood:X. Theme:Y.)──►  lyrics written BEFORE audio  ──►  ACE sings
NEW:  generate pool ──► user picks X tracks for the mix
                          └─ per track: librosa analysis ──► TRACK BRIEF (this doc)
                                                              └─► GUIDELINE_PROMPT ──► agent ──► lyrics that FIT the track
                          └─ aggregate briefs + lyric themes ──► mix title / description / tags (§5)
```

The brief is the new contract between "the audio we chose" and "the words we write." Get this layer
right and both the lyrics and the metadata become track-true instead of YAML-static.
