# genres/liquid_dnb.md — lyric context for liquid drum & bass

> Layers **on top of** `docs/lyrics/LYRIC_CRAFT.md` (the universal rules). This file only adds what is
> *specific to liquid DnB* — the sound's emotional world, how the voice behaves at 170–175 BPM, the
> themes that fit, and the clichés we ban. Read the under file first.

---

## 1. What liquid DnB *is*, and what the voice is for

Liquid (a.k.a. liquid funk) is the **warm, soulful, melodic, atmospheric** end of drum & bass:
fast smooth breakbeats (≈170–175 BPM) under lush pads, Rhodes/piano, strings, and jazz/soul
harmony (7ths, 9ths, 11ths). It's built to **invoke emotion**, not aggression.

**The vocal is an accent, not the engine.** In our tracks the music leads and the voice is a
**sparse, soulful, emotive thread** that floats *over the breakdown and the rolling sections* — it
enters, says something true, and leaves. It is never wall-to-wall. The instrumental is the product;
the voice is the cherry that makes a passage land in the chest.

Our channel's voice: a **breathy, close, "girlfriend-like" female singer** — intimate, a little
vulnerable, sung as if close to the mic. (Brand: every girl is flirty *scaled to her personality*;
our default girl Mira is **subtle / low–moderate** — warmth and a knowing softness, never explicit.
Her flirtiness shows as *closeness and a held gaze in the words*, not as content.)

---

## 2. The emotional world (what these songs are about)

Liquid lyrics live in **soul and longing**. The reliable, genre-true territory:

- **Love and closeness** — desire, missing someone, falling and holding on, the ache of someone
  who's near but not *yours*.
- **Escape and motion** — driving at night, getting away, being carried somewhere by the music.
- **Lost love / bittersweet** — the beautiful sadness that is liquid's signature: hope wrapped in
  melancholy, euphoria with a tear in it.
- **Late-night intimacy** — the small hours, a quiet room, a held breath, skin and warmth.

The register is **yearning but not maudlin** — emotive and open, never whiny or melodramatic.
Liquid earns its feeling through restraint. One true ache, sung simply, beats five dramatic ones.

> **These themes are the emotional *world*, not a substitute for a real moment.** "Late-night
> longing" is a mood, not a song. The song still has to be about ONE specific, recognizable human
> experience inside that world — *texting an ex good morning out of habit; keeping their hoodie;
> being the one who loves more* — said in plain, conversational language (see `LYRIC_CRAFT.md` §1–§2).
> Atmosphere without a real, relatable experience is exactly the "pretty but pointless" trap.

**Default stance:** first-person **woman to a "you"** — intimate, warm, a little exposed. Subtle
flirtiness = a soft, knowing closeness, never a come-on.

---

## 2.5 Classic vs Modern register — same world, two energies

Our liquid profile sings in **two flavours** (sampled per track — see `config/genres/liquid_dnb.yaml`
`ace_style_pool`). They share this whole emotional world (love / longing / escape / bittersweet) and
every craft rule + ban below; what differs is the **register and energy**, not the subject:

- **MODERN** (festival, 174 BPM, the airy topline voice) — **our DEFAULT register now** (user
  2026-06-30; classic is parked). The **uplift**: the same love/longing world pointed **up and out** —
  **anthemic, euphoric, hopeful, cathartic** (*euphoria with a tear in it*). A **clear, fuller hook
  built to be sung back by a crowd**, soaring and open with bigger vowels; the emotional *release*
  lands on the drop. Still plain, still true, still one real moment — just lifted, not whispered.
  Don't let the uplift become rave cheese (the §5 bans still hold: no "hands up", no "we are one").

- **CLASSIC** (deep rolling, ~165–170 BPM, the soul-diva voice) — **PARKED for now** (it needs its own
  LoRA to be great). Restrained, intimate, late-night, *headsy*; sparse, a soulful refrain repeated,
  **mood and feel over a big narrative**; the ache sung *quietly and inward* (Calibre, Marcus Intalex,
  Lenzman, *"Inner City Life"*). This is the code `DEFAULT_LYRIC_STYLE` register — kept here for when
  classic is unparked, but **not the active default**.

> Rule of thumb: **classic = the ache, intimate and restrained; modern = the lift, open and anthemic.**
> If a line could be whispered to one person at 3am, it's classic; if a room could sing it back, it's
> modern. **Default to MODERN** (the active register) unless you're explicitly writing parked-classic.

---

## 3. Phrasing at 165–175 BPM — the voice moves *slow*

This is the genre-specific craft point most worth internalizing: **the drums are fast, so the voice
must be sparse.** Writing lines as if the tempo were the syllable rate produces a breathless,
crammed, un-singable vocal that fights the beat.

- **Half-time / quarter-time feel.** Phrase as if the song were ~85 BPM. Sit the voice in a slow
  pulse *over* the fast breaks. The drums skitter; the melody glides.
- **Few syllables, long vowels.** Short lines, lots of held open vowels, lots of **space**. A line
  can be 3–5 words and breathe across a whole bar.
- **Few LINES per section — cap verses/choruses at ~5 short lines (user 2026-07-04).** The vocal is a
  sparse ACCENT, not a full topline: most of the track is instrumental. Write FEWER lines than feels
  natural — a **verse of 4–5** short lines, a **hook of 3–4**, is plenty. **Do NOT stack 6–7-line
  verses** — that reads too dense/wordy for liquid (the voice ends up wall-to-wall instead of floating
  over the roll). Duration is counted from the lyric, so fewer lines also keeps the track from bloating.
- **Leave gaps for the beat.** The drum roll and the bassline *are* part of the song. Silence in the
  vocal is not absence — it's where the track speaks. Write *into* the gaps, not over them.
- **Onset-aware:** the busier the drums in a section, the *fewer* words the voice should add (don't
  fight a dense roller); the more stripped the breakdown, the more the voice can carry.

> Rule of thumb: if you'd struggle to sing the line slowly and still feel it lands every word
> clearly inside one bar, it's too many words. Cut.

---

## 4. Section feel in our instrumental-dominant format

Use ACE's canonical tags (capitalized): `[Intro]`, `[Verse]`, `[Chorus]`, `[Instrumental]`, `[Outro]`.


- **Long [Intro]** — the track establishes itself before any voice. The first sung line should
  feel like an *entrance*, not a start.
- **[Verse]** — one short, sparse 2-line idea. *Show* a single small moment (§3 of the under file).
- **[Instrumental] break** — the voice steps back and lets the music roll.
- **[Chorus]** — ONE short, repeated **hook** line: the emotional centre, vowel-forward, the line a
  listener hums after one play. (Longer tracks may take a 2nd verse + a repeat of the chorus.)
- **Long [Outro]** — the track rides out instrumentally.

The arc to feel: **instrumental world → a voice enters and aches → the music carries it out.**

---

## 4.5 Structure pool — vary the FORM, not just the words

The arc above is **one** shape, not THE shape. Handing every track the same Intro/Verse/Verse/
Chorus/Chorus/Outro skeleton is what makes a volume sound same-y even when the words differ (it's a
documented LLM failure — *fixed-format diversity collapse*, which high temperature does **not** fix).
So **pick one of these forms per track, and rotate across the batch** (`LYRIC_CRAFT.md` §14, lever 5).
Let the track's brief lean the choice (a build→drop wants a lift form; a steady roller wants the
refrain form). All stay instrumental-led with sparse, half-time vocals.

1. **Build-and-lift** *(the default)* — `[Intro] / [Verse] / [Instrumental] / [Verse] / [Chorus] /
   [Instrumental] / [Chorus] / [Outro]`. A held-back verse opens into the anthem hook on the drop.
2. **Hook-first** — `[Intro] / [Chorus] / [Verse] / [Instrumental] / [Chorus] / [Verse] / [Chorus] /
   [Outro]`. The crowd-singalong lands *immediately*; the verses justify it after. Very modern/anthemic.
3. **Refrain-roller** *(no separate chorus)* — `[Intro] / [Verse] / [Instrumental] / [Verse] /
   [Instrumental] / [Verse] / [Outro]`, each verse opening or closing on the **same refrain line**.
   One mood, looped — for steady hypnotic rollers (§6); don't force a narrative.
4. **Double-lift** *(two drops)* — `[Intro] / [Verse] / [Chorus] / [Instrumental] / [Chorus] /
   [Instrumental] / [Chorus] / [Outro]`. No second verse; two euphoric hook peaks around a mid break.
5. **Late turn** *(a bridge before the last lift)* — `[Intro] / [Verse] / [Chorus] / [Instrumental] /
   [Verse] / [Bridge] / [Chorus] / [Outro]`. A short bridge — a new admission — re-engages before the
   final chorus.
6. **Linear / no repeat** *(intimate, classic-leaning)* — `[Intro] / [Verse] / [Instrumental] /
   [Verse] / [Chorus] / [Outro]`. The hook stated **once** and never repeated — the ache left hanging.
   Suits the parked-classic register or a track with no second drop.

> Don't treat a form as rigid either — a moving hold, an extra instrumental bar, a chorus that lands a
> beat early is what makes it feel human. Pick the form, then let the track bend it slightly.

**Energy descriptors (optional, SOMETIMES — `LYRIC_CRAFT.md` §10).** MODERN liquid is anthemic, so a
build→drop track can label its big beats and ACE lifts them (proven by ear 2026-07-03). DnB palette:
- the pre-hook `[Instrumental]` build → `[Build]`, then `[Drop - high energy]` or `[Drop - explosive]`;
- the peak hook → `[Chorus - high energy]` / `[Chorus - euphoric]`;
- the mid break before the final lift → `[Breakdown - euphoric]`.

Use it on the **anthemic forms** (build-and-lift / hook-first / double-lift) whose brief is a real
build→drop, and only a couple of the batch — **not** the intimate refrain-roller or linear/no-repeat
forms (those stay plain). One or two labels per track, never every section.

---

## 5. Banned clichés (hard rules for this channel)

These read as generic AI/EDM filler and are **not allowed**:

- **NO neon / neon lights / neon city** imagery (explicit standing project ban — it's the single
  most overused liquid/synthwave cliché).
- **No rave/EDM tropes:** "hands up", "feel the bass", "drop", "we are one", "lose control on the
  dancefloor", "turn it up", "all night long" as a hook crutch.
- **No tired love clichés:** fire/desire and heart/apart rhyme pairs, "broken heart", "dancing in
  the rain", "you complete me", "shooting stars", "forever and always".
- **No aesthetic checklists** — strings of pretty nouns (rain, city, lights, stars, smoke) standing
  in for an actual feeling or moment.

When you reach for one of these, that's the signal to find the **one fresh, concrete, specific**
image from *this* song's world instead (let the track's brief pick the world — §6).

---

## 6. Let the track choose the imagery (ties to TRACK_TO_BRIEF.md)

Because we write lyrics **after** the song exists, the *track itself* tells you where to point:

- **Minor key** (most liquid) → longing, bittersweet, the ache. **Major** → warmth, hope, a lighter
  closeness.
- **Bright / airy** track (high spectral centroid, shimmering pads) → **open** imagery: sky, water,
  distance, light, breath, getting away.
- **Warm / dark** track (low centroid, deep sub, Rhodes) → **close** imagery: a room, skin, a held
  hand, the small hours, staying.
- **Big dynamic build → drop** → a lyric with a *turn*: a held-back verse that opens into the hook.
- **Steady, hypnotic roller** (high repetition, flat dynamics) → a **single-mood** piece: one image,
  one hook, meditative — don't force a narrative the music doesn't have.

See `docs/lyrics/TRACK_TO_BRIEF.md` for the full feature→brief mapping.

---

## 7. North-star references (for *vibe*, not for copying words)

The soulful-vocal liquid lineage to calibrate tone against — study the *feel*, never reproduce
lyrics: **London Elektricity, High Contrast, Calibre, LSB, Netsky, Hospital/Med School roster**, and
on the songwriting/MC side **DRS** and **Inja**. The throughline: *real emotion, soulful restraint,
intimate human warmth* — adult, sincere, a little melancholy. That is the bar.

---

## 8. Quick genre checklist (in addition to the under file's gate)

- [ ] Voice is **sparse** — phrased half-/quarter-time, few syllables, long vowels, gaps left for
      the beat.
- [ ] Sits in liquid's emotional world (love / longing / escape / bittersweet), **yearning not
      maudlin**.
- [ ] First-person **woman to a "you"**, intimate; flirtiness (if any) is *subtle warmth*, not
      explicit.
- [ ] Imagery world matches the **track's** key/brightness/energy (§6), not a default.
- [ ] **Zero** banned clichés — especially **no neon**.
- [ ] The hook is one hummable, vowel-forward line that floats over the roller.
