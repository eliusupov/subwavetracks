# genres/progressive_techno.md — lyric context for progressive / melodic techno

> Layers **on top of** `docs/lyrics/LYRIC_CRAFT.md` (the universal rules). This file only adds what is
> *specific to progressive/melodic techno* — the sound's emotional world, how the voice behaves at
> ~120–128 BPM, the themes that fit, and the clichés we ban. Read the under file first.
>
> **NOTE:** the `progressive_techno` profile is **instrumental by default** (`vocal.instrumental: true`)
> — most techno takes have NO sung vocal. This file applies only when vocals are enabled for a run
> (`ALLOW_VOCALS=1`), where the voice is a *texture*, not a song.

---

## 1. What progressive/melodic techno *is*, and what the voice is for

Hypnotic, **driving, atmospheric** club music (~120–128 BPM): a relentless rolling groove, deep
analog bass, long evolving synth lines and big emotional pads that **build and release** over minutes,
not bars. It's cinematic and forward-moving — the feeling of being *carried somewhere* in the dark.

**The vocal is a hypnotic accent, never a lead.** Not a singer telling a story — a **short, repeated,
mantra-like phrase** that floats over the build, reverb-soaked and processed, half-dissolved into the
atmosphere. It enters, says one true thing, and loops. **Repetition and mood over narrative.** The
groove is the engine; the voice is one glowing line that keeps returning. Breathy, ethereal,
restrained — often female or androgynous, a little cold.

---

## 2. The emotional world (what these songs are about)

Melodic techno lives in **surrender, motion and dissolve** — the 4am headspace. Genre-true territory:

- **Losing yourself** — letting go, surrendering to the room, the self quietly coming undone.
- **Motion / being pulled forward** — driving in the dark, falling, being carried, no way back.
- **Time dissolving** — the night with no edges, hours gone, nothing but now.
- **Distance & longing, cooled down** — wanting someone across a dark room; intimacy at arm's length.

The register is **introspective and a little melancholic** — euphoric but cold-tinged, never warm or
chatty, never cheesy. One sensation, stated plainly, repeated until it becomes a feeling.

> Still anchor it to ONE real, recognizable human sensation (letting go of control; wanting to stay in
> a night that's ending; being pulled toward someone you shouldn't). A pretty cosmic mood about
> *nothing* is the "pretty but pointless" trap — the mantra has to mean one true thing.

---

## 3. Phrasing at ~120–128 BPM — the voice is a loop, not a verse

- **Short mantra, long vowels.** A 2–5 word phrase that repeats. Think one line you could chant, not
  a paragraph. Lots of space and reverb between repeats.
- **Repetition is the form.** The same phrase returns across the build — small variations at most. Do
  NOT write a busy, wordy, fast-changing vocal; it fights the hypnosis.
- **Sit behind the groove.** The voice is half-submerged in the mix; leave the relentless drums and
  bass room. Stripped breakdown = the phrase can surface; full drive = it recedes.

---

## 4. Section feel

Use ACE's canonical tags: `[Intro]`, `[Verse]`, `[Chorus]`, `[Instrumental]`, `[Outro]`.

- **Long [Intro] / [Instrumental]** — the groove and atmosphere build alone, dominant throughout.
- **[Verse]** — one short, sparse line of mood (barely a verse — a single image/sensation).
- **[Chorus]** — THE mantra: one short hypnotic phrase, repeated, the emotional centre.
- **Long [Outro]** — the track rides the groove out; the phrase echoes and dissolves.

The arc to feel: **groove builds in the dark → a voice surfaces and aches → the build carries it under.**

### 4.5 Structure pool — vary WHERE the mantra surfaces

Techno has no verse/chorus story to rearrange — so its structural variety is **where the phrase
enters, how often it returns, and how it fragments.** Running the same "phrase loops over the build"
shape every time is still same-y; **pick one form per (vocal) track and rotate** (`LYRIC_CRAFT.md` §14,
lever 5). All stay `[Instrumental]`-dominant — this only applies on `ALLOW_VOCALS=1`.

1. **Late-surfacing mantra** *(default)* — `[Intro] / [Instrumental] / [Chorus] / [Instrumental] /
   [Chorus] / [Outro]`. Long instrumental build before any voice; the phrase enters deep in and loops out.
2. **Two-fragment alternation** — `[Intro] / [Verse] / [Instrumental] / [Chorus] / [Instrumental] /
   [Verse] / [Outro]`, where `[Verse]` = fragment A and `[Chorus]` = fragment B — two short phrases (or
   a phrase and its half) trade across the build, neither resolving.
3. **Stripping mantra** *(word-by-word dissolve)* — `[Intro] / [Chorus] / [Instrumental] / [Chorus] /
   [Instrumental] / [Chorus] / [Outro]`, the **[Chorus] text eroding each pass** until it's a single
   word, then a vowel.
4. **Single appearance at the peak** — `[Intro] / [Instrumental] / [Chorus] / [Instrumental] /
   [Outro]`. The phrase surfaces **once** at the emotional peak, then dissolves — never repeated.
5. **Wordless surfacing** — `[Intro] / [Instrumental] / [Chorus] / [Instrumental] / [Chorus] /
   [Outro]`, the `[Chorus]` a chopped **vowel/breath** (`aah…`, `ooh-ooh`) surfacing and receding — no
   intelligible words at all. Fully on-genre.

> The point isn't a new skeleton each time — it's *when* the glow appears and how it comes apart. Pick
> one, and let the reverb decide exactly where it lands.

**Energy descriptors (optional, RARE — `LYRIC_CRAFT.md` §10).** Techno's power is a SUSTAINED, driving
burn — high energy delivered as relentless DRIVE, not an EDM burst. So the palette leans **driving /
hypnotic / euphoric**, and **`high energy` is allowed** on the peak (user 2026-07-03: techno peaks *are*
high-energy) — but **never `explosive`** (that's the cheesy-EDM *burst* the genre bans, §5; techno's
energy sustains, it doesn't detonate). Techno palette:
- the long build → `[Build - hypnotic]` / `[Build - driving]`;
- the peak where the groove locks in → `[Drop - driving]` / `[Drop - high energy]` / `[Drop - hypnotic]`;
- the stripped release where the pads open → `[Breakdown - euphoric]`.

Applies only on `ALLOW_VOCALS=1` runs, and even then sparingly — the voice is a submerged mantra, so
label the INSTRUMENTAL beats, not the `[Chorus]` mantra. Most techno takes are plain and instrumental.

---

## 5. Banned clichés (hard rules for this channel)

- **NO neon** (explicit standing project ban).
- **No rave/EDM tropes:** "hands up", "feel the bass", "the drop", "we are one", "turn it up", "lose
  control on the dancefloor", "till the sunrise". (Surrender/motion are fine — the *cheesy EDM*
  phrasing of them is not.)
- **No tired pairs / abstraction stacks:** fire/desire, heart/apart, "take me higher", strings of
  cosmic nouns (stars, void, universe, energy) standing in for a real feeling.

When you reach for one, that's the signal to find the **one fresh, concrete, true** sensation instead.

---

## 6. North-star references (for *vibe*, not for copying words or naming them)

The moody, hypnotic, melodic-techno lineage to calibrate tone against — study the *feel*, never
reproduce lyrics or name artists in the song: **Tale Of Us, Mind Against, Stephan Bodzin, Adriatique,
Mathame, Innellea, RÜFÜS DU SOL** (on the more vocal end). The throughline: *cinematic, nocturnal,
emotionally restrained, hypnotic surrender.* That is the bar.

---

## 7. Quick genre checklist (in addition to the under file's gate)

- [ ] Voice is a **hypnotic mantra** — one short phrase, repeated, vowel-forward, lots of space.
- [ ] Sits in techno's world (surrender / motion / time dissolving / cooled longing), **introspective
      not cheesy**, cold-tinged not warm.
- [ ] Repetition over narrative — NOT a busy, wordy, fast-changing verse.
- [ ] Half-submerged texture that leaves the groove room; never a wall-to-wall lead.
- [ ] Anchored to ONE real sensation, not a cosmic mood about nothing.
- [ ] **Zero** banned clichés — especially **no neon**, no cheesy-EDM phrasing.
