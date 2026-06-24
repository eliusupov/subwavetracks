# LYRIC_CRAFT.md — universal lyric-writing craft (the "under" file)

> **What this is.** The genre-agnostic rules for writing *good, coherent, fitting* lyrics. It is
> the base layer. A genre file (`lyrics/genres/<genre>.md`) layers its own world on top; the
> per-track brief (`lyrics/TRACK_TO_BRIEF.md`) adapts the brief to one specific song. The
> model-facing prompt (`lyrics/GUIDELINE_PROMPT.md`) is a *distillation* of these three into
> instructions QWOPUS can act on. **When you change a rule here, re-distill the prompt.**
>
> Our songs are **mostly instrumental** — the voice is a sparse, emotive accent floating over an
> instrumental bed, not wall-to-wall. So every rule below is applied to *few, well-chosen lines*.
> Sparse does not mean lazy: with so few words, each one carries more, so the craft matters *more*,
> not less.

---

## 0. The one test that matters

After writing, read the lyric aloud as if singing it. Ask: **does this feel like one real person,
in one real moment, saying one true thing — and could you hum the hook after one listen?** If yes,
it works. Everything below is in service of that. If a "clever" choice fails this test, cut it.

---

## 1. Prosody is the prime directive: everything serves one emotion

Pattison's definition (after Aristotle): **prosody = unity — every element works together to
support the central message.** Before writing a word, name the song's **one central emotion** (e.g.
*the ache of missing someone who's still nearby*). Then every line, image, rhyme and section exists
to express *that one thing*. If a line is beautiful but pulls toward a different feeling, it breaks
prosody — cut it. A song is not a collection of good lines; it is one feeling, delivered.

- **One emotion, one song.** Don't try to say three things. Say one thing completely.
- **Unity over cleverness.** A plain line that serves the center beats a brilliant line that doesn't.

---

## 2. Coherence — the rule AI lyrics break most

The single biggest failure of machine-written lyrics is **image-salad**: pretty fragments that
don't connect. Guard against it:

- **One voice.** First person, held the whole song. No drifting between "I", "we", "she".
- **One "you".** The song is sung *to* one person (or about one). Don't swap addressees.
- **One moment / one situation.** Pick a single scene or feeling and stay inside it start to finish.
- **Each line follows the last.** A listener should feel a thread: line 2 answers or extends line 1.
  Lines should read as *a single connected thought*, not a shuffled list of moods.
- **The chorus pays off the verse.** The verse sets something up; the hook resolves or crystallizes
  it. They must be about the *same* thing.

> Coherence test: read only your lines in order, ignoring the tags. Does it make plain sense as
> something a person would actually say? If any line could be deleted or reordered without loss,
> it isn't pulling its weight.

---

## 3. Show, don't tell (Action / Imagery / Detail)

Don't *name* the emotion — **make the listener feel it through concrete, observable detail.** The
working framework: a "shown" line carries **at least two of three**:

- **A — Action:** active verbs of what a person *does* (not "be" verbs). *clutch, trace, leave, wait.*
- **I — Imagery:** concrete nouns you can see/touch — a jacket, a doorway, a phone screen — not
  abstract nouns (love, sadness, forever).
- **D — Detail:** the specific adjective/adverb that makes it *this* thing, not any thing.

| Telling (weak) | Showing (strong) |
|---|---|
| I'm heartbroken | I hug the pillow where your head still leaves a dent |
| I miss you so much | I keep your text open, never answer it |
| She was beautiful | a jet-black ponytail curled around a small tattoo |
| I'm nervous | my hands won't settle, I count your steps to the door |

**Exception:** the hook is *allowed* to state the feeling once, plainly — that's where a direct,
simple emotional line lands hardest (see §7). Verses *show*; the hook can *say*.

---

## 4. Object writing — how to find the concrete detail (the 7 senses)

Generic lines come from describing only what something *looks* like. Vivid lines come from
**sense-bound** writing across Pattison's seven senses. Before writing, brainstorm the scene through:

1. **Sight** — what's visible 2. **Sound** — what's heard 3. **Smell** 4. **Taste** 5. **Touch** —
texture, temperature 6. **Organic** — the body: heartbeat, breath, the tightness in the chest
7. **Kinesthetic** — motion: falling, floating, leaning, being pulled.

The richest lines often use the *less obvious* senses — organic and kinesthetic carry emotion
directly ("my chest won't slow down", "I'm falling and I let it"). Pick **one or two** concrete
sensory details and let them imply the feeling. **A loose suggestion, never a checklist** — one
true physical moment between two people beats a catalogue of pretty nouns.

---

## 5. Specificity beats abstraction

> "Heartbreak" is a category. The jacket still on the hook by the door is the *song*.

- **One concrete detail outweighs ten abstractions.** Abstractions (forever, destiny, the night,
  emotion) are placeholders; concrete nouns are the thing itself.
- **Don't stack abstractions.** "Endless love in the silence of forever" says nothing. Ground it.
- **Specific is universal.** The more particular the detail, the more *every* listener projects
  their own version onto it. Vague lines feel like they're about no one.

---

## 6. One controlling image / world

Choose **one image-world** and stay consistent — water, driving at night, light through a window,
hands and skin. Pull most imagery from that world so the song feels designed, not assembled.

- **No mixed metaphors.** Don't drown in one line and burn in the next.
- **Let the music pick the world** (see `TRACK_TO_BRIEF.md`): a bright, airy track wants open
  imagery (sky, water, distance); a warm, dark track wants close imagery (skin, a room, breath).

---

## 7. The hook — the song's center of gravity

The hook is the one line a listener remembers. In our format it is the repeated **[chorus]** line.

- **It carries the thesis.** The hook is the single truest statement of the central emotion.
- **Short, open, vowel-forward.** Long open vowels (oh, ay, ee, oo) *sing*; consonant clusters
  choke. "hold on to me" sings; "the strict facts persist" doesn't.
- **Repeatable and frame-able.** It should bear repeating; keep it the *same* but let the line or
  music *around* it shift so repetition feels fresh, not looped.
- **Place it early and often.** The ear wants the hook back. The title usually lives here.
- **It can state the feeling directly** — the one place "telling" is right (§3).

---

## 8. Rhyme as a stability dial (Pattison's 5 types)

Rhyme isn't decoration — it's how *resolved* a line feels. Match rhyme closure to emotional closure.

| Type | Sound | Feel | Use for |
|---|---|---|---|
| **Perfect** | same vowel + same after-consonant (*night / light*) | fully resolved, closed | finality, certainty, the landing |
| **Family** | same vowel, related consonant (*rain / came*, m↔n, p↔t↔k) | mostly settled | gentle resolution |
| **Additive / subtractive** | one side adds/drops a sound (*home / roam→roams*) | slight tension | forward motion |
| **Assonance** | vowels match, consonants don't (*lost / off*) | open, unresolved | longing, uncertainty, modern feel |
| **Consonance** | consonants match, vowels don't (*home / time*) | most open | restlessness, dissonance |

Rules of thumb:
- **Meaning first, rhyme second.** Never twist a line into nonsense to hit a rhyme. A great near-rhyme
  beats a forced perfect rhyme every time.
- **Don't over-rhyme.** Sparse vocals don't need every line to rhyme. Unrhymed lines feel spoken,
  intimate, true.
- **Avoid the predictable pairs** (fire/desire, heart/apart, night/light as a crutch). They read as
  filler.
- **A song about something *unresolved* should not perfect-rhyme its way to a neat bow.** Let an
  assonance or an unrhymed line leave it open.

---

## 9. Prosody mechanics — fitting words to music

Because we write *after* the track exists (`TRACK_TO_BRIEF.md`), we can fit the words to the actual
groove. Even without that, obey these:

- **Stress lands on the beat.** The naturally stressed syllable of a word should fall on a strong
  beat; the most important *word* belongs in the most stressed *position*. Say it aloud — if you
  have to mis-stress a word to make it scan ("be-CAUSE", "re-MEM-ber" wrong), rewrite the line.
- **Singable vowels on long notes.** Held/sustained notes want open vowels (ah, oh, ay), not
  clipped ones or consonant clusters. Put the ugly consonants on short, passing notes.
- **Line length = one breath.** A sung line is a breath. Keep lines short enough to sing in one.
- **Match phrasing density to tempo** (see genre file + brief): fast track → *fewer* syllables, more
  space and held notes; slow track → the voice can carry more.

---

## 10. Structure & section function

Each section does a *different job*. (Our format leans on long **[inst]** sections; the sung parts
are sparse accents between them.)

- **[verse]** — situate and advance. New information each time; sets up the hook. *Show* here.
- **pre-chorus / lift** (optional) — build tension and lean into the chorus; a turn of phrasing that
  makes the hook's arrival feel earned.
- **[chorus]** — the emotional center; **lyric-invariant** (same words each time); contains the hook
  / thesis / title. This is what repeats and what they remember.
- **[bridge]** — a turn: a new angle, a small twist, a deeper look, or the other person's side.
  Re-engages the ear before a final chorus. Use sparingly; often omitted in sparse songs.
- **[inst]** — the instrumental lead breathes. Lyrically this is silence; *design for it* — the
  voice should feel like it enters and leaves the instrumental, not fights it.

---

## 11. Point of view, tense, and address

- **First person, present tense** = immediate and inside the moment ("I trace the rim of the cup").
  Past tense = reflection/distance. Choose deliberately and **hold it.**
- **Direct address ("you")** creates intimacy — the listener overhears something meant for one
  person. Our channel's default is **first-person, singing to one "you".**
- **Perspective is set by the voice descriptor** (female voice → woman's POV, male → man's). Don't
  drift mid-song.

---

## 12. Economy — cut everything that isn't load-bearing

Sparse vocals are unforgiving: filler is obvious.

- **Kill the crutch words:** *just, only, gonna, wanna, baby, yeah, oh-oh* used as filler, "I want
  you to know that...", throat-clearing intros. Every word earns its place.
- **Fewer, truer lines.** Two great lines beat six okay ones. White space is part of the writing.
- **No explaining.** Don't tell the listener what the image means. Trust the detail.

---

## 13. Failure modes (and the fix)

The recurring ways lyrics — especially AI lyrics — go wrong:

| Failure | Looks like | Fix |
|---|---|---|
| **Image-salad** | pretty lines that don't connect | §2 coherence: one voice/you/moment, each line follows |
| **Abstraction soup** | forever, destiny, emotion, the night, the light | §3/§5: replace with one concrete detail |
| **Cliché stacking** | neon, fire/desire, broken heart, dancing in the rain | §8 + genre bans; find a fresh, specific image |
| **Forced rhyme** | meaning bent to land a rhyme | §8: meaning first; use near-rhyme or no rhyme |
| **Perspective drift** | I → we → she, addressee changes | §11: lock POV and "you" |
| **Syllable overstuffing** | cramming words against a fast beat | §9 + genre: write sparser, hold vowels |
| **Telling** | "I'm so sad / I miss you so bad" | §3: show through action + image |
| **On-the-nose hook** | the hook explains itself | §7: state the *feeling*, not the analysis |
| **Genre-blind** | rave tropes on a tender liquid roller | use the genre file's world + bans |

---

## 14. The final checklist (the quality gate)

Before a lyric ships, all of these should be **yes**:

- [ ] I can name the **one central emotion** in a sentence, and every line serves it.
- [ ] **One voice, one "you", one moment** — held throughout.
- [ ] Verses **show** (≥2 of Action/Imagery/Detail per line); the hook states the feeling once.
- [ ] At least one **concrete, sensory** detail; **zero** abstraction-stacks.
- [ ] **One image-world**, consistent; no mixed metaphors.
- [ ] A **hook** that's short, vowel-forward, repeatable, and carries the thesis.
- [ ] Rhyme (if any) **fits the meaning's closure**; nothing forced; no crutch pairs.
- [ ] Lines **scan** — stress on the beat, singable vowels on held notes, one breath per line.
- [ ] Phrasing density **fits the track's tempo/energy** (see brief).
- [ ] **No banned clichés** (see genre file); no filler/crutch words.
- [ ] Reads aloud as something **a real person would actually say**, and the hook sticks.

> If you can't check a box, the fix is *rewrite*, not *ship*. With only a handful of lines, there's
> nowhere for a weak one to hide.
