# genres/pendulum.md — lyric context for Pendulum-style rock-infused DnB (male vocal)

> Layers **on top of** `docs/lyrics/LYRIC_CRAFT.md` (the universal rules). This file only adds what is
> *specific to the Pendulum-style male-vocal profile* (`liquid_dnb_male_pendulum`) — its emotional
> world, how the voice behaves, the themes that fit, and the clichés we ban. Read the under file
> first. The craft rules in `LYRIC_CRAFT.md` (real experience → plain sense → one coherent thought)
> are **not** relaxed here; an anthem that's about nothing is still about nothing.

---

## 1. What this profile *is*, and what the voice is for

This is the channel's **dark, driving, rock-infused** end of drum & bass — Pendulum / Rob Swire
territory: heavy live-feel breakbeats, buzzing Reese bass, anthemic synth leads, tempos **136–184
BPM**. Where liquid is warm and soulful, this is **charged, defiant and intense**.

**The voice here is a LEAD, not a whisper.** Liquid's voice is an intimate, breathy accent; this one
is a **commanding straight-sung male tenor** that rides *on top* of the heavy bed — clean, slightly
nasal, reaching a bright airy falsetto, **anthemic and double-tracked**. When it enters it is the
centrepiece, a rallying cry, not a thread floating in the back. It still obeys the channel's
instrumental-led arc (long `[Intro]`/`[Instrumental]` sections), but the **sung hook is a stadium
hook** — built to be shouted back.

> Encode the persona as **traits, never the band name** — the words must never say "Pendulum",
> "Rob Swire", or any artist. Defiant *character*, original *words*.

---

## 2. The emotional world (what these songs are about)

This profile lives in **defiance and survival**. The reliable, genre-true territory:

- **The war between two sides of the self** — the part that wants to give in vs. the part that won't;
  fighting your own head, refusing the voice that says stop.
- **Rebellion against control** — someone or something trying to own, crush, or rewrite you, and the
  refusal to let it.
- **Alienation / standing apart** — being the outsider, not belonging, and turning that into resolve
  rather than self-pity.
- **Escape and transformation** — breaking out, burning the old self down, the moment you decide to
  change or run.
- **Survival and hard-won catharsis** — coming up for air after going under; adrenaline, paranoia,
  and the release on the other side.

The register is **defiant, powerful, restless** — anthemic, never whiny or emo. This is the energy of
*standing back up*, not of wallowing. One real fight, sung like a battle cry, beats five dramatic
abstractions about "demons."

> **These themes are the emotional *world*, not a substitute for a real moment** (§1 of the under
> file). "Inner war" is a mood, not a song. The song is still about ONE specific, recognizable human
> experience inside that world — *the night you stopped answering someone who only ever pulled you
> down; deciding you'd rather be alone than be controlled; the moment you chose to come up instead of
> sink* — said in plain, conversational language. A defiant mood over nothing real is the same
> "pretty but pointless" trap, just louder.

**Default stance:** first-person **man to a "you"** (or to himself / to the thing he's fighting) —
direct, charged, exposed under the bravado. The defiance is *earned*, with a crack of real
vulnerability under it.

---

## 3. Phrasing at 136–184 BPM — anthemic, but still sparse

The drums are fast and heavy, so the voice must still be **economical** — but the delivery is a
**belt**, not a hush.

- **Verses carry more syllables than liquid DnB.** Where liquid keeps every line under 8 words,
  this profile's verses breathe at **8–12 syllables** — near-spoken, lower energy, grounded in the
  real moment. That density is what makes the hook feel like release when it opens up.
- **ABCB rhyme in the verse is natural here.** Lines 1 and 3 don't need to rhyme; lines 2 and 4
  rhyme (or near-rhyme). Never force the rhyme at the cost of sense — a clean unrhymed line beats a
  contorted perfect one. The pre-chorus and chorus can tighten the rhyme scheme as tension rises.
- **The hook is short and explodes.** After verses with weight, the chorus hook should feel sudden —
  short lines, open vowels, a falsetto-friendly rise. It's the one line a crowd yells back. If it
  can't be belted in one breath, it's too wordy.
- **Leave room for the drop.** The bassline and the break are part of the anthem; write *into* the
  gaps so the instrumental hits land. Density still drops when the drums get busy.
- **Tension lives in restraint, release in the hook.** Verses are lower, tighter, almost spoken;
  the pre-chorus tightens the screw; the chorus opens up and soars. Match the music's build→drop
  with a held-back verse → a building pre-chorus → an exploding hook.

> Rule of thumb: if the hook can't be belted in one breath and felt, it's too wordy. Cut to the
> rallying line.

---

## 4. Section feel and full song structure

Use ACE's canonical tags (capitalized): `[Intro]`, `[Verse]`, `[Pre-Chorus]`, `[Chorus]`,
`[Instrumental]`, `[Bridge]`, `[Outro]`.

> **⏱ LENGTH BUDGET — size the lyric to 4:30–7:00, real ALBUM length.** A vocal track's duration is
> COUNTED from the lyrics you write (`profiles._estimate_vocal_seconds`): **~7 s per sung line
> + ~18 s per empty `[Intro]`/`[Instrumental]`/`[Outro]` break**, clamped to
> `vocal_length_range_sec` = **[270, 420] s** (user 2026-07-01, restored to Pendulum's real album
> range — "do pendulum as album"). With the two usual breaks (Intro + Instrumental) that's room for
> **~33–55 sung lines TOTAL across the whole song** (`(target − 36) ÷ 7`). Real Pendulum album tracks
> run 4:40–7:30 with ~38 sung lines — that now fits comfortably: write the **genuine album arc**,
> three verse rounds, two pre-choruses, a proper bridge, no condensing needed. The forms in §4.5 were
> drawn to the old condensed budget — treat them as a floor, not a ceiling; extend toward the album
> arc when the song calls for it.

The arc of a developed track (capped form):

```
[Intro] → [Verse] → [Pre-Chorus] → [Chorus] → [Instrumental] → [Verse] → [Chorus] → [Outro]
```

Each section has a distinct job (line counts are the CAPPED budget, not album length):

- **`[Intro]`** — the heavy bed alone; establishes tension before any voice. The first sung line
  is an *entrance*, not a start — it arrives charged.

- **`[Verse]`** — 3–4 lines, ABCB rhyme, lower and near-spoken. *Show* one concrete moment of the
  real fight (action + specific detail). New information in the second verse; don't repeat the
  first. Restraint here makes the hook land harder.

- **`[Pre-Chorus]`** — 2 lines that tighten the screw. This is where the singer names what's
  happening — the recognition, the rising pressure — before the hook explodes. Ends on a line that
  makes the chorus feel inevitable. **Use it once, not before every chorus** (budget).

- **`[Chorus]`** — 3–4 lines built around the **hook** (the short, belted, vowel-forward anthem
  line). The hook is the payoff of the whole build; the other chorus lines set it up or echo it.
  The hook repeats at the bottom of the chorus and once more in the outro — **two chorus
  appearances is plenty** at this length; a third blows the budget.

- **`[Instrumental]`** — the heavy drop; the bed does the talking. No voice here.

- **`[Bridge]`** — a **turn**: a different angle on the same experience, 2 stripped-down lines,
  lower and more exposed. It re-engages before the final chorus — an admission, a doubt, or the
  moment the defiance becomes fully earned. Never restate what the verses already said. **Optional
  — only some forms have room for it** (budget).

- **`[Outro]`** — the hook stripped, no build. Let it land ~2 lines and ride out. The final note
  of the song.

The arc to feel: **tension builds in the verse → the pre-chorus tightens it → the chorus
explodes → the drop carries it → the chorus comes back → the hook echoes out** — condensed into
~3 minutes, not stretched to album length.

### 4.5 Structure pool — vary the FORM, not just the words

The full arc above is the **richest** shape, not the only one — and running it on every track makes a
volume predictable (the *fixed-format diversity collapse* that high temperature can't fix). So **pick
one form per track and rotate across the batch** (`LYRIC_CRAFT.md` §14, lever 5); let the track's
brief lean it (a big build→drop wants the slow-burn; a relentless roller wants the single-stance).
All keep the defiant belted lead and heavy instrumental bed.

All forms are drawn to the §4 length budget (~16–22 sung lines, ≤8 sections, two breaks). Stay
inside them — don't re-add a second pre-chorus or a third chorus.

1. **Full rock anthem** *(the default — the §4 arc)* — `[Intro] / [Verse] / [Pre-Chorus] / [Chorus] /
   [Instrumental] / [Verse] / [Chorus] / [Outro]`. Two verse rounds, one pre-chorus, the chorus twice.
2. **Battle-cry first** — `[Intro] / [Chorus] / [Verse] / [Pre-Chorus] / [Chorus] / [Instrumental] /
   [Outro]`. The rallying line is **declared up front**, then the verse earns it.
3. **Stripped two-rounds** *(no bridge)* — `[Intro] / [Verse] / [Chorus] / [Instrumental] / [Verse] /
   [Pre-Chorus] / [Chorus] / [Outro]`. Tighter, relentless — one refusal driven twice, no turn.
4. **Breakdown-turn** — `[Intro] / [Verse] / [Pre-Chorus] / [Chorus] / [Instrumental] / [Bridge] /
   [Chorus] / [Outro]`. A stripped, near-spoken, exposed [Bridge] (the doubt) before the chorus comes
   back **harder**.
5. **Single-stance roller** *(relentless)* — `[Intro] / [Verse] / [Chorus] / [Instrumental] / [Verse]
   / [Chorus] / [Outro]`. No pre-chorus, no bridge — one rallying line, momentum over dynamics; for a
   driving relentless track.
6. **Slow-burn to one explosion** — `[Intro] / [Verse] / [Instrumental] / [Verse] / [Pre-Chorus] /
   [Chorus] / [Outro]`. Long held-back near-spoken verses; the hook **withheld** until late, then hit
   hard once.

> The form is a frame, not a cage — a hook that lands a beat early, a verse that runs one line long is
> what keeps it from sounding machine-stamped. Pick the form, then let the fight bend it — **but keep
> the total inside ~22 sung lines** (over that, the take runs long and rushed).

**Energy descriptors (optional, SOMETIMES — `LYRIC_CRAFT.md` §10).** This profile is the loudest,
most anthemic voice on the channel, so it takes energy labels best. Pendulum palette:
- the heavy `[Instrumental]` drop → `[Drop - explosive]` / `[Instrumental - heavy drop]`;
- the belted hook → `[Chorus - anthemic]` / `[Chorus - defiant]`;
- the `[Pre-Chorus]` that tightens the screw → `[Pre-Chorus - rising]`;
- the stripped turn → `[Bridge - stripped]` / `[Breakdown - dark]`.

Use it on the big build→drop forms (full rock anthem / slow-burn-to-one-explosion / breakdown-turn) —
the tension→release IS the point — one or two labels per track, not the relentless single-stance roller
every time. Keep it rare across the batch.

---

## 5. Banned clichés (hard rules — this channel)

Everything in `LYRIC_CRAFT.md` §12 still applies, **plus** the channel-wide bans. In particular:

- **NO neon / neon lights / neon city / neon nights** — standing project ban (the old pendulum
  `lyric_style` violated this; it's fixed). Reach for a *specific, true* image from the song's world
  instead (a flooded street, a locked door, the first breath above water).
- **No rave/EDM tropes** — "hands up", "feel the bass", "the drop", "we are one", "lose control",
  "all night long", "dancefloor".
- **No edgelord / emo clichés** — "demons inside me", "my own worst enemy", "save me from myself",
  "falling into the dark", "screaming inside", "break these chains", "burn it all down" as a *generic*
  flourish. Defiance must attach to a **real, specific** situation, not cosplay angst.
- **No tired pairs** — fire/desire, heart/apart, broken/spoken, "rise from the ashes", "fight till
  the end".
- **No abstraction stacks** — strings of big nouns (war, pain, fire, fate, shadows) standing in for
  an actual moment.

When you reach for one of these, that's the signal to find the **one fresh, concrete, specific** image
from *this* song's world instead.

---

## 6. Let the track choose the imagery (ties to TRACK_TO_BRIEF.md)

Because lyrics are written for the track:

- **Minor / dark / heavy** (most of this profile) → defiance, the fight, the going-under-and-coming-up.
  **Brighter / major** → the *transformation* side: breaking out, the resolve, the air after.
- **Buzzing, aggressive, dense** section → tighter, harder, more clenched phrasing.
- **Big dynamic build → drop** → a lyric with a *turn*: a held-back, near-spoken verse that opens into
  a belted hook on the drop.
- **Driving, relentless roller** → a single-stance anthem: one refusal, one rallying line, repeated.

See `docs/lyrics/TRACK_TO_BRIEF.md` for the full feature→brief mapping.

---

## 7. North-star references (for *vibe*, not for copying words)

Calibrate tone against the **rock-infused, anthemic DnB** lineage — study the *feel*, never reproduce
lyrics or name the artists in the song: **Pendulum (In Silico / Immersion era), Rob Swire's
toplines**, and the broader heavy/anthemic-DnB and electro-rock crossover. The throughline:
*defiant, charged, anthemic, emotionally real under the bravado* — a battle cry that still means
something. That is the bar.

---

## 8. Quick genre checklist (in addition to the under file's gate)

- [ ] Voice is a **defiant, belted male LEAD** — anthemic, phrased half-time with big held vowels, the
      hook a shout-back (not an intimate whisper).
- [ ] Sits in this profile's world (inner war / rebellion / alienation / escape / survival), **defiant
      not whiny**.
- [ ] First-person **man to a "you" or to himself**; real vulnerability **under** the bravado.
- [ ] About ONE specific, recognizable real fight — not abstract "war within" filler.
- [ ] **Length budget honoured** — ~33–55 sung lines TOTAL (4:30–7:00), the real album-length arc.
- [ ] **Verses** are 3–4 lines, ABCB, near-spoken, lower energy — they *show* a real moment.
- [ ] **Pre-chorus** (2 lines, used once) tightens the screw — makes the chorus feel inevitable.
- [ ] **Chorus** is 3–4 lines built around the hook; the hook repeats at the bottom of the chorus
      and once more in the outro (~2 lines stripped) — two chorus appearances, not three.
- [ ] **Bridge** (optional, 2 lines) turns the narrative — a new angle or admission, never a restatement.
- [ ] **Zero** banned clichés — **no neon**, no edgelord/emo stock phrases, no abstraction stacks.
- [ ] The artist/band is **never named**; the persona is encoded as traits only.
- [ ] The hook is short, vowel-forward, belt-it-back — if it can't be felt in one breath, cut it.
