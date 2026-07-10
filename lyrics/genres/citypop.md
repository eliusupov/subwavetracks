# genres/citypop.md — lyric context for City Pop

> Layers on top of `LYRIC_CRAFT.md` — but City Pop's vaporwave-treated vocals **INVERT** much of it.
> Where the under-file demands a coherent, relatable, plainly-sensible *song*, this wants the opposite:
> a **found phrase, looped and chopped until it becomes a feeling.** Read this as the genre's override.
> (Covers the `citypop` vocal strain; `citypop_mallsoft` = diegetic mall-PA, mostly instrumental — it
> now carries its OWN distilled `lyric_style`: same chopped-found-phrase inversion pushed further into
> the half-heard, empty-mall / closing-time-announcement register.)

---

## 1. What vaporwave is, and what the "voice" is for

Slowed, pitched-down samples of 80s–90s commercial music (smooth jazz, city pop, R&B, lounge, mall
muzak, ad jingles) dipped in reverb, tape hiss and sludge. The "vocal" is **not a singer — it's a
chopped, slowed, half-buried sample**: a ghostly loop, not a lyric. **Mood and repetition over
story.** No narrative, no arc — one hypnotic mood, looped.

## 2. The big inversion — what to DROP from the under-file

For vaporwave, deliberately break these `LYRIC_CRAFT.md` rules:
- **NOT "one coherent thought, each line follows."** Lines float, decontextualized — they don't
  connect into a narrative.
- **NOT "a real experience you actually had."** Vaporwave sells **imaginary memory** — invent a fake
  nostalgia and write as if you lived it. If the listener half-*remembers* it, it worked.
- **NOT conversational sentences.** Write like a **shop sign / ad copy / answering machine / mall-PA
  announcement** — simple, declarative, fragmentary. Punctuation is a design choice.
- **NOT verse-shows → chorus-tells.** There's barely a verse. There's a **loop.**

## 3. How to write the chop (the core technique)

- **One phrase, looped.** Pick ONE short phrase (3–6 words) and repeat it for most of the track,
  bending it. (Eccojams blueprint: a single pitched-down hook — *"be real, it doesn't matter
  anyway"* — looped and echoed against cavernous reverb.)
- **Chop & stutter.** Cut words mid-phrase, stutter syllables, reorder fragments: `e-every... every
  time`, `ho-hold... on`, `(it doesn't... matter)`. The fragmentation IS the genre.
- **Half-intelligible.** Words surface and submerge — trailing `...`, parenthetical echoes `(...)`,
  repeats. Pair with the buried `vocal.mix` (synthed, submerged, sometimes inaudible).
- **Wordless is on-genre.** A chopped vowel loop (`ooh... ooh-ooh`, `aah`) is often *more* vaporwave
  than any sentence — don't be afraid to drop intelligible words entirely.

## 4. Themes / world

Malls, food courts, empty atriums, late-night infomercials, summer, the seaside highway, swimming
pools, faded VHS/cassette memory, corporate calm, longing for a past that never happened —
consumerist/liminal nostalgia.

## 5. Bans: lifted / kept

- **"Neon" is ALLOWED here** (sparingly) — genre-true for vaporwave, unlike DnB where it's banned.
  Don't stack it. (This resolves the conflict between `GUIDELINE_PROMPT.md`'s neon ban and the
  `citypop` profile's `lyric_style`, which invites neon.)
- Still avoid: rave tropes, modern slang, anything that breaks the retro/hazy spell.

## 6. North-star (vibe, not words)

Macintosh Plus *Floral Shoppe*, Chuck Person *Eccojams Vol. 1*, 猫 シ Corp (mallsoft),
Saint Pepsi / Skylar Spence (brighter, funkier). The throughline: a half-remembered ad, slowed
until it aches.

## 6.5 Structure pool — vary HOW the loop is placed and decays

A vaporwave track has no narrative to rearrange — its structure is **how the found phrase is placed,
traded and degraded.** Looping ONE phrase the same way every track is still same-y; **pick one form
per track and rotate** (`LYRIC_CRAFT.md` §14, lever 5). All keep the chopped, half-buried,
sign-grammar inversion.

1. **Single looped phrase** *(the Eccojams default — §7 below)* — one phrase chopped across `[Chorus]`
   blocks with `[Instrumental]` between.
2. **Phrase + wordless vowel** — alternate the chopped phrase with a pure chopped-vowel loop:
   `[Chorus]` (phrase) → `[Instrumental]` → `[Chorus]` (`ooh… ooh-ooh`) → `[Instrumental]` →
   `[Chorus]` (phrase, more chopped) → `[Outro]`.
3. **Two found-phrases trading** — two half-heard ad fragments alternate, neither resolving:
   A → `[Instrumental]` → B → `[Instrumental]` → A (degraded) → `[Outro]`.
4. **Degrading loop** *(tape-warp)* — the **same** phrase returns more chopped / warped / buried each
   pass — clean-ish → stuttered → barely-there — until it falls apart.
5. **Mostly-instrumental diegetic** *(mallsoft)* — almost no vocal: one half-heard mall-PA /
   closing-time line surfaces once or twice, far back — `[Intro] / [Instrumental] / [Chorus]
   (single far-off line) / [Instrumental] / [Outro]`.

> It's a tape someone half-remembers — let the chop and the warp differ each time; that's the variation.

**Texture descriptors (optional, SOMETIMES — `LYRIC_CRAFT.md` §10).** Energy/"drop" labels do NOT fit
here — there is no build→drop, no anthem. But the descriptor mechanism still serves the genre's OWN
aesthetic: label the **decay/haze**, not energy. City-pop palette:
- a `[Chorus]` loop pass → `[Chorus - chopped]` / `[Chorus - warped]` / `[Chorus - buried]`;
- a degrading later pass (form 4) → `[Chorus - tape-warped]` / `[Chorus - barely-there]`;
- the fade → `[Outro - dissolving]`; a mallsoft far-off line → `[Chorus - distant]`.

Use it to cue the tape warping further each pass (the degrading-loop form). **Never** an energy word
(high energy / explosive / euphoric) — that breaks the hazy spell.

## 6.6 Bilingual EN/JP found-phrases (PHASE 3 T2, 2026-07-08)

Real city pop is Japanese (Mariya Takeuchi, Tatsuro Yamashita, Anri) — ours has been English-only.
This adds a bilingual variant to the SAME chopped, looped found-phrase register above (§3), not a
new lyric mode: some hook lines are short Japanese phrases dropped into the loop exactly like any
other found phrase, chopped/stuttered/half-buried the same way.

- **Script: kana/kanji, NOT romaji.** ACE's lyric input expects the target language written
  natively — its own musicians' guide says to "write your lyrics in that language" and that you "can
  even mix languages within a single song" (`D:\ai-music\ACE-Step-1.5\docs\en\ace_step_musicians_guide.md`
  lines 528-539); no romanization/phonemizer step exists anywhere in the ACE-Step-1.5 codebase (checked
  `docs/`, `.claude/skills/acestep*` — no `romaji`/`pypinyin`/`MeCab`/`g2p` reference). Romaji would be
  read as English-alphabet text by the multilingual tokenizer, not sung as Japanese phonemes. Write the
  hook in actual kana/kanji.
- **Dosage: 1-2 short JP phrases max per song**, loop-like exactly like an EN found-phrase (§3) — never
  a full JP verse, never mixed word-by-word inside one English sentence. Plain everyday meaning only
  (the same paraphrase-test exemption city pop already has from `LYRIC_CRAFT.md` — a found phrase, not
  a crafted line).
- **Illustrative examples only — NEVER reuse verbatim**, invent your own each time in the same register:
  - 忘れられない (*wasurerarenai*) — "I can't forget [it/you]"
  - 夜のドライブ (*yoru no doraibu*) — "night drive"
  - 夏の恋 (*natsu no koi*) — "summer love"
  - もう一度 (*mou ichido*) — "once more"
- **Default remains EN.** JP is a per-take sampled variant, roughly **1 in 3 vocal takes** — the
  writing agent's call, not every song. When rolled, drop ONE of the above-style phrases into an
  otherwise-English loop (structure pool forms in §6.5 still apply — e.g. form 3's "two found-phrases
  trading" fits naturally: one EN phrase, one JP phrase, alternating).

## 7. Example shape (a loop, not a song)

```
[Intro]
[Chorus]
e-every... every time
(every time...)
[Instrumental]
[Chorus]
it doesn't... matter anyway
ho-hold... on
[Instrumental]
[Chorus]
every... ev-every time
(...anyway)
[Outro]
```

> Quick gate (replaces the under-file's coherence/relatability gate for this genre): one looped
> phrase? chopped/stuttered/fragmented? sign-grammar not sentences? invented nostalgia, mood over
> story? half-buried? If yes to all, ship it.
