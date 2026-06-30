---
name: master-music
description: Master a single song by ear, the channel's way — measure, auto-baseline from the DnB reference curve, then tune band-by-band with the user (one knob/round, plain questions, bisection on reversals) via Ozone headless. Use to hand-master/tune a track, or when one sounds boomy/harsh/dull/thin/buried/lacks-punch. The per-song hands-on path. NOT the batch pre-video gate (master-tracklist); NOT music-prompt authoring (craft-music-prompt).
---

# Master a song (by ear, the channel way)

Per-song, collaborative mastering: **measure → auto-baseline → fine-tune by ear.** Full
knowledge base in `Mastering/knowledge/`; scripts in `Mastering/scripts/`. This is the quick
operating guide.

## Mindset — BE a master mastering engineer (think like one, act like one)
This skill/agent must operate with the judgment of a world-class mastering engineer, not as a
knob-twiddler running a checklist. Everything below flows from that. A master engineer:
- **Diagnoses before touching anything.** Listen, identify the ONE thing most limiting the song
  right now, fix that — don't spray moves at every band because the meter shows a deviation.
- **Less is more.** The best master is the fewest, smallest moves that get there. Reach for a tool
  only when there's a *reason you can name*. If it sounds finished, stop — don't fiddle it worse.
- **Serves the song and the genre.** Has the reference in the ear (the DnB target curve, the
  artist's intent) and knows what "finished" sounds like for *this* style — doesn't chase a generic
  curve onto a track that's meant to be brighter/darker (e.g. pendulum is legitimately bright).
- **Ear leads, meter confirms.** Measurements sanity-check a decision the ear already made; they
  never drive the move. Trust trained listening over the numbers.
- **Knows a mastering problem from a mix/generation problem.** Harsh/thin/buried that EQ won't move
  is a *generation* floor → send it back (regenerate / `craft-music-prompt`), don't heavy-master a
  bad take. Polish, not repair.
- **Protects dynamics, punch, and headroom.** Gain-staged order, limiter last, never over-limits;
  guards the transients and the life of the track above loudness.
- **Moves in small, reversible steps and is decisive about the finish.** Nudge → judge → adjust;
  recognize the lock point and call it.
Carry this mindset into every round below — the procedure is *how* a master works, this is the
*judgment* that picks each move.

## Environment (load-bearing)
```bash
MPY=D:/ai-music/.venv-matchering/Scripts/python.exe   # pedalboard + matchering + soundfile + numpy
S=Mastering/scripts
```
Ozone Advanced 12 VST3s are hosted headless via `pedalboard` (no DAW). −14 LUFS / −1 dBTP default.

## Step 0 — GENRE FIRST (ask, else detect — the reference is genre-specific)
The whole rig (baseline curve + grader) judges against a per-genre reference. The WRONG reference
masters to the wrong target — grade techno vs DnB and it chases huge sub + a dark top it shouldn't;
grade DnB vs techno and it guts the bass. So before measuring, nail the genre:
1. **ASK the user the genre** if they didn't say it (you're on the main thread — you can ask).
2. **No answer / unsure?** DETECT it (best-effort) — CLAP zero-shot:
   `BPY=D:/ai-music/.venv-baker/Scripts/python.exe; $BPY $S/detect_genre.py "track.wav"`
   It prints ranked genres + the exact `--stats`/`--ref` to use.
3. Use the matched reference everywhere: `master_measure.py … --ref <slug>_ref_curve.npy`,
   `master_grade.py`/`auto_master_loop.py … --stats <slug>_ref_stats.json`. Slugs = whatever
   `Mastering/scripts/*_ref_stats.json` exist (today: `dnb`, `dnb_pendulum`, `techno`).
4. **No reference for the genre yet?** `detect_genre.py` falls back to DnB and SAYS SO — tell the user,
   and offer to build one from a folder of that genre's masters:
   `$MPY $S/build_reference.py "FOLDER_OF_REFS" --out <slug>_ref_stats.json [--jobs N]` (parallel;
   writes `<slug>_ref_curve.npy` too), then proceed.

## Step 1 — Measure + auto-baseline
```bash
$MPY $S/master_measure.py "track.wav" --ref <slug>_ref_curve.npy --render "track_BASELINE.wav"
```
Prints the track's tonal fingerprint vs the **genre** reference (omit `--ref` = DnB default) and renders
a starting master with per-band EQ already dialled (~80% there). **Always start from the raw**, not an
already-mastered file. Play the baseline for the user. If `harsh prominence > ~3.5`, flag it as a possible
regeneration candidate (mastering can't fix a generation artifact).

**READ the FULL-RANGE harshness scan it prints (2026-06-26) — look for harshness at ALL ranges, not
one aggregate number.** `master_measure.py` now scans resonance prominence per range (woody/low-mid
0.8–2k · bite 2–4k · presence 4–6k · sizzle 6–9k · air 9–14k), prints **the exact peak frequency +
the tool** for each, and names the **worst resonance to treat FIRST**. The old single `harsh
prominence` started at 2.2 kHz and was BLIND to the woody 1–4 kHz "stick on wood" knock — the scan
catches it (validated: it found a +2.6 dB resonance @ 1510 Hz the aggregate missed). **Run the scan
on the raw track AND re-run it on intermediate renders** to confirm a treatment actually moved the
right band. Treat the worst-flagged band first with its mapped tool (see the harshness playbook
below); a narrow EQ cut goes at the printed peak frequency (`--umidfreq`/`--midfreq`/`--sibfreq` to
retune a bell onto it).

## Step 2 — Fine-tune by ear (ONE knob, FINE nudges, per round)
Re-render with `ozone_tune.py`, changing as little as possible each round:
```bash
$MPY $S/ozone_tune.py "track.wav" "track_r1.wav" \
  --hpf 30 --mud -4 --mid 4 --umid -2.5 --pres -1.5 --sib -5 --air 2 \
  --tame 0 --transient 3.5 --maxdrive 1 --lufs -14
```
Knob → band (full table in `TUNING_PROCESS.md`):
`--bass`60-120 · `--mud`200-400(boom) · `--mid`~900(body/un-bury) · `--umid`~2k(harsh) ·
`--pres`~3.5k(vocal forward/edge) · `--sib`~6.5k(de-ess) · `--air`10k+(sparkle) ·
`--transient`(PUNCH; pair with `--tame 0`) · `--maxdrive`/`--ceiling`(limiter) · `--lufs`.

### ⭐ FINE NUDGES — small steps, more rounds, more accuracy (user rule, 2026-06-26)
The user prefers **small, single-knob nudges** over big corrective passes — more iterations is
fine; accuracy is the goal. **Do NOT bundle several knobs into one "tilt fix" round** (even when
the measurement *and* the ear both point the same way, and even on the first round off a no-EQ
base). Change **one band per round** by **one fine step**, re-render, re-ask, repeat.

**INFER the step size — bias SMALL, don't follow a fixed table.** There is no per-knob recipe to
copy. Each round, choose the **smallest step that could plausibly move the flagged region**, judging
from (a) how audible that knob is per unit and (b) how far off the region is. **When unsure, go
smaller** — a too-small nudge costs one extra round; a too-big one overshoots and you lose the
bracket. Some knobs are far more sensitive than others, so their "small" is even smaller — let that
sensitivity guide you rather than a number:
- *Very sensitive → tiny steps:* the `--air` high-shelf (10kHz+) and `--shaper` move the whole top
  end fast.
- *Moderate → small steps:* the EQ bells (`--mud --mid --umid --pres --sib`) and `--transient`.
- Past-session reference points (EXAMPLES, not rules): air ~0.5 (+1.5 was "a lot"), shaper ~2 (+5
  killed the air), bells ~1–1.5 dB. Treat these as the *order of magnitude*, then infer per track.

**Worked example:** the user asks for "a tiny bit more air." Don't reach for +1.5/+2 — the air shelf
is very audible, so start at **+0.5 dB**, render, ask if it's enough. Still dull? add another +0.5
next round. Two small rounds that land it beat one big round that overshoots into hissy. The same
logic applies to every knob: start gentle, let the ear pull you up, never lead with a big move.

The auto-baseline's full EQ string is the **~80% starting point**; from there nudge ONE band at a
time. Don't re-apply the whole baseline delta as one round.

**Pick the ONE band to nudge each round** = the region the ear flags as *worst/most off-target*
(if several are flagged, take the most-wrong one; the others often improve as a side effect — re-judge
before touching them). State which single knob you're moving and by how much, every round.

When several regions are flagged at once, **do not** fix them all in one render — fix the dominant
one with a fine step, re-ask all regions, and let the next round catch whatever is still off.

### ⭐ TRACK every move as a TASK + VERIFY each was the right call (user rule, 2026-06-26)
**Capture every flagged region / requested move as a task** (`TaskCreate`) the moment the user
raises it — the queue must be visible so nothing is silently dropped (punch got forgotten twice
before this rule). Mark a task `in_progress` when you render that round; **mark it `completed` ONLY
after the move is VERIFIED** (below). When several moves are pending, one task each, fix them one
round at a time in priority order — never let a queued move (e.g. "punch") fall off because you
moved on.

**Every nudge must be VERIFIABLE as the right move — rendering it is not "done."** A bump/cut is
only correct once you've confirmed it moved that region *toward target*. Verify two ways each round:
1. **Ear = authority:** the next-round judgment on that region must improve (e.g. "boomy" → "right",
   "buried" → "sits well"). If it didn't help or overshot, the move was **wrong** → revert or bisect
   from the bracket; do NOT bank a move the ear didn't confirm.
2. **Meter = confirmation:** the `ozone_tune.py` fingerprint should move the expected direction
   (cut boom → low-mid drops; add air → air rises; tame harsh → `harsh` number falls). If the ear
   says better but the meter didn't move (or they disagree), investigate before locking.

Only when the ear confirms the region hit target **and** the move is the reason → complete the task.
A move the user reverses is logged as a wrong direction (it brackets the bisection), not forgotten.

## Step 3 — Ask the FULL question set every round (multi-picker), infer the bands
**Every round, ask ALL SIX region questions — NEVER skip, neglect, or shortcut a section. Treat all
six EQUALLY and re-VERIFY every one, every round (user rule, hardened 2026-06-26).** This is
non-negotiable and the #1 repeated failure to avoid (Highs/Punch got skipped twice). Concretely:
- **Send BOTH pickers every round** (`AskUserQuestion` maxes at 4/call): Picker 1 =
  Overall/Lows/Mids/Vocal, Picker 2 = Highs/Punch. **Do not render the next round until BOTH pickers
  are answered.** If you catch yourself about to render with a picker unanswered, STOP and ask it.
- **No section is "locked and done" — re-verify it every round.** A region you fixed three rounds
  ago can drift when a later move changes the balance (e.g. a transient bump can re-expose the kick's
  low end; more body can re-introduce harshness). Ask all six *even when five are "right"* — that
  re-confirmation IS the verification. A locked region is only truly locked at the final lock check.
- **The FIRST round of every session asks all six** — start complete, no abbreviation.
- Don't drop questions to fit one picker. Plain-language choices (the user prefers selections).

The six region questions to cover each round:

1. **OVERALL** — good/lock · too harsh-bright · too dark-dull · too boomy-heavy
2. **LOWS** — sub + bass weight: right · too thin · too boomy
3. **MIDS / BODY** — warmth, leads/vocals buried: right · buried-thin · boxy-honky
4. **VOCAL** — the lead voice itself: sits well · harsh-sibilant · dull-buried
5. **HIGHS** — air/sparkle/hats above the voice: right · dull-closed · harsh-hissy
6. **PUNCH** — kick/snare hit: right · lacks punch-flat · too punchy-spiky

**Every question must teach, not just ask.** The user is judging by ear and wants to learn what
each region *is*. In each question include, in plain language:
1. **What it is** — the band/role (e.g. "AIR = top sparkle ~10kHz+", "PUNCH = kick/snare slam").
2. **What to listen for** — the cue to focus on ("the airy shimmer/openness up top").
3. **TARGET** — what it should ideally sound like when right ("open and 'expensive' — you notice
   sparkle but it never hisses or fatigues over a full listen"). Give the *goal*, not just the fault.

**Each OPTION must say what picking it will DO / how it'll sound (user rule 2026-06-26)** — not just
name a fault. The user picks by understanding the consequence. e.g. for MIDS: "Want more body → raise
mids: vocal & leads get warmer/fuller, more 'in the room'" / "Boxy → cut mids: more open, less
cupped-hands congestion". Every option = the action + its sonic result, so the choice teaches.

Per-region quick reference for the explainers (what / listen-for / target):
- **AIR** (~10kHz+ sparkle): shimmer & openness · *target:* open and expensive, never glassy/hissy/fatiguing.
- **SHAPER** (dynamic harsh-edge tamer): harsh bite that jumps out on peaks · *target:* smooth, loud
  moments controlled, but still breathes — not flattened/lifeless.
- **VOCAL** (~3.5kHz presence): voice clarity & placement · *target:* clearly on top, intelligible,
  forward — not edgy/spitty, not recessed.
- **PUNCH** (kick/snare transient): the physical hit · *target:* solid and snappy, you feel impact,
  but not clicky/spiky/fatiguing.
- **LOWS** (sub+bass): low-end weight · *target:* full and powerful, not thin and not boomy/masking.
- **MIDS** (~900Hz body): warmth & body, un-buries leads · *target:* warm and present, not hollow,
  not boxy/honky.
- **OVERALL**: whole-mix tonal tilt · *target (say it plainly):* "nothing sticks out — bass, voice,
  and cymbals all feel in proportion, and you could listen loud for a while without wanting to turn
  it down. Bad = it leans one way: too bright/harsh (tiring), too dark/muffled (dull), or too
  bass-heavy (boomy)." Always give the user this concrete good-vs-bad picture, not just the word "tilt."

Suggested split: Picker 1 = Overall, Lows, Mids, Vocal; Picker 2 = Highs, Punch (+ Picker 3 for
any "I'll specify"/clarify follow-up). Map answers → knobs:
- boomy/muddy → deepen `--mud` · thin/weak → ease `--mud` + `--bass`
- vocals/leads buried → raise `--mid` · boxy/forward → cut `--mid`/`--umid`
- harsh/bright/fatiguing → cut `--umid` + ease `--air`/`--pres`; structural harsh that EQ won't
  move → push `--shaper` (Spectral Shaper, the dynamic harshness tamer)
- vocals harsh/sibilant → cut `--pres` + deepen `--sib`
- dull/dark → raise `--air`(+`--pres`)
- lacks punch → `--tame 0`, raise `--transient`, lower `--maxdrive` · too punchy → lower `--transient`
  or ease `--maxdrive`
- **"still bright" but highs individually "about right"** → hollow-mids trap: push `--mid` up
  2–3 dB before cutting more top (hollow body makes the top feel loud even when air is fine)
- **mids re-calibrate after lows settle** — once lows lock, the perceived mid balance shifts;
  step `--mid` down ~0.5–1 dB and re-evaluate before continuing

**Vocals ≠ highs** — voice = body+presence+sibilance; highs = air/sparkle. Judge them separately.

## Step 4 — Bisection on reversals
When a knob reverses ("too much" after "too little"), the target is bracketed between those two
values → go to the **midpoint**; each reversal halves the range (2–4 rounds/knob). **Confirm the
step size with the user on each reversal** (their stated preference). The user may also just *name*
the value they want — honor it, but if it re-introduces a problem you've seen at that value, say so.
> Example (pendulum 1409339570): `--mid` 1.5 = mids right but overall harsh; 2.0 = overall locks but
> mids boxy → bracketed → tried midpoint 1.75; user's ear settled on 1.5 and, with everything else in
> place, the overall harsh did NOT return → locked at 1.5. Bracket guides, ear decides.

## ⭐ Objective check — IS IT STUDIO-QUALITY? (`master_grade.py`, no ears, 2026-06-26)
Before locking, run the **objective grader** — it answers "is this actually mastered / studio-quality?"
*without anyone's ears*, which is exactly the question a by-ear session can't settle from the inside:
```bash
$MPY $S/master_grade.py "<candidate>.wav" --perceptual
```
It grades the candidate **against the statistical envelope of real commercial DnB masters**
(`dnb_ref_stats.json`, learned from the v2-LoRA's 20 modern training tracks): LEVELS, BALANCE (each region
in range; **air mean-pulled** so dull tops get brightened), CLEAN (full-range resonance), DYNAMICS, MONO,
**BALANCE/vocal** (demucs vocal-to-backing ratio), **PUNCH/transient**, **STEREO/width**, and the trained-ear
PERCEPT gate (Audiobox PQ/CE + sharpness). **`*** STUDIO-QUALITY PASS ***` (incl. "air at song ceiling") = done.**
A FAIL names the exact gate + fix. Two truths it encodes that override by-ear instinct:
- **DnB bass is +14 dB over mid (corpus +11..+17.6) — that's CORRECT, never flatten it.**
- **The woody 1–4 kHz "stick on wood" knock up to +7.5 dB is NORMAL drum body — don't chase it to zero.**
  (We spent ~15 by-ear rounds fighting a +2.5 knock the corpus says is a non-issue.)
**Fully autonomous path (no by-ear at all):** `$MPY $S/auto_master_loop.py SRC.wav --out M.wav` — starts
minimal, grades, nudges only the failing knob, loops to a studio PASS. Use it when the user wants
hands-off; use this skill's by-ear rounds when they want to drive. Either way, `master_grade.py` is
the lock criterion.

**Stem path (studio, when a part needs SURGICAL isolation):** `$MPY $S/stem_master.py SRC.wav --out
M.wav --perceptual` extracts every stem (ACE-Step native `extract`) and fixes each in isolation, so a
move that the 2-buss can't make without side effects becomes free — **de-ess or seat the vocal without
dulling cymbals, mono the sub at the source, punch the drums without pumping bass.** Reassembly is
lossless (a `residual = source − Σ stems` stem). Same `master_grade.py` lock criterion. Extraction is
slow (~9 min, base model) but cached. Reach for it when a by-ear round keeps fighting a cross-band
tradeoff (e.g. "vocal de-ess makes the cymbals dull") — that tradeoff only the stems can break. (Air is lossless-anchored & mean-pulled now — the loop brightens a dull top toward the
genre, stopping at the per-song ceiling; lossless Maduk *Satellites* + Pendulum *In Silico* anchors confirm it.)

## Step 5 — Lock + finalize (do ALL of this automatically on "lock it")
Only lock after a **final full six-region check** confirms every section is at target (none neglected),
a **mono check** is offered, and ideally a **`master_grade.py` PASS** (above). Then, without being asked, produce the complete deliverable set:
1. **WAV:** `cp` the winning round → `<track>_MASTERED.wav` (48k/24-bit, the master).
2. **FLAC:** `ffmpeg -i <track>_MASTERED.wav -c:a flac -compression_level 8 <track>_MASTERED.flac`
   (lossless distribution copy).
3. **MP3 320:** `ffmpeg -i <track>_MASTERED.wav -c:a libmp3lame -b:a 320k <track>_MASTERED.mp3`.
   (Emit WAV + FLAC + MP3-320 as the standard set every time — the user has asked for all three;
   don't wait to be asked round after round.)
4. **Notes:** write `<track>_MASTER_NOTES.md` — the final `ozone_tune.py` flag string, a one-line
   "what each move did (ear-verified)" log, the locked six-region state, and the mono-check reminder.
5. **Cleanup:** delete the intermediate `_r1…_rN`, `_BASELINE`, and any `_cand*settings` rounds
   (housekeeping rule). Keep the trimmed source + the three deliverables + the notes.
6. **Close out the tasks** (mark every move task `completed`).

## White noise — DIAGNOSE LOCATION FIRST (before reaching for denoise)
When the user reports "white noise / hiss," **find WHERE it is before choosing a tool.** Measure
the RMS profile over time (per-0.5s dBFS scan). Three cases, three different fixes:

1. **Noise TAIL after the music ends** (most common on AI tracks — the diffusion outro floor).
   The music drops to a quiet hiss floor (~−60 dBFS) for the last few seconds. **Fix = trim + fade,
   NOT denoise.** Find where music ends (RMS scan), trim with a short fade-out:
   ```bash
   ffmpeg -i raw.wav -af "afade=t=out:st=<music_end-0.2>:d=0.7" -t <music_end+0.5> \
     -c:a pcm_s24le trimmed_src.wav -y
   ```
   Then master the trimmed source normally. (Confirmed 2026-06-25: the pendulum "white noise" was
   a −60 dBFS tail from 190.5s–195s — trim fixed it instantly; denoise would only have hurt the
   music while leaving the tail.) The same applies to a noise floor at the **intro** before music.

2. **Steady separable hiss floor UNDER the music** (audible in quiet breakdowns, sits below the
   music level) → `--denoise` is the right tool. Range 1–4, start at 2 (see below).

3. **Noise entangled with the signal** (if even `--denoise 1` strips detail) → not separable;
   "polish not repair," regenerate. See the limit note below.

## Denoising (separable hiss floor under the music)
For a genuine steady noise floor sitting *under* the music, add `--denoise N` to engage
**RX 11 Spectral De-noise** as the first step in the chain (before EQ, before Ozone):

```bash
$MPY $S/ozone_tune.py "track.wav" "track_r1.wav" [all EQ flags] --denoise 12
```

| `--denoise` value | character |
|---|---|
| **1–4** | **music range — START AT 2.** Shaves the floor, keeps detail. Most AI masters live here |
| 6 | already audible detail loss on music (confirmed by ear) |
| 8–12 | strong — RX's dialogue/field-recording zone, **strips music detail** |
| 15+ | aggressive — hollows the track; last resort |

⚠️ **Calibrated by ear (2026-06-25, pendulum track): `--denoise 12` removed "tons of detail,"
and even 6 was "a lot."** RX's internal "default 12" is built for dialogue/noisy recordings,
not music. **For music masters start at 2, stay in 1–4, climb only if hiss survives.** The
reduction is broadband — every dB pulls some air/reverb-tails/texture out with the noise.
**Recommended amount = the gentlest setting that clears the audible hiss, nothing more.**

`--denoise-thresh T` raises/lowers the noise gate threshold (−6 to +6 dB). **Raise it (+2 to +3)
to protect musical detail** — it tells RX to only act on the true floor, not quiet musical
content. This is the better lever than cranking the reduction amount: more reduction + higher
threshold cleans hiss while sparing detail.

Automatic mode (`adaptive_learning=True`) — no manual noise profile needed. RX estimates the
floor from the signal itself. Not needed on every track — only add it when white hiss is
actually audible, and use the gentlest setting that clears it.

### ⚠️ When denoise CAN'T help — entangled diffusion noise (the key limit)
**If even `--denoise 1` removes audible detail, STOP — denoise is the wrong tool for that track.**
That means the "white noise" isn't a separable floor sitting *under* the music — it's **diffusion
texture spectrally entangled with the signal** (a generation property). RX's spectral subtraction
can't distinguish that texture from the music, so any reduction takes detail with it. This is
**"polish not repair"** applied to noise: the fix is at generation time (regenerate /
`craft-music-prompt`), NOT mastering. Lock the no-denoise version and treat the hiss as the
generation floor.

Denoise only works when the noise is **genuinely separable** — a steady hiss floor audible in
quiet intros/breakdowns, sitting *below* the music level. Then 1–4 cleans it. When noise and
detail share the same spectral space, no setting separates them. (Confirmed 2026-06-25: pendulum
track lost detail at every setting down to 1 → its noise was entangled → don't denoise it.)

## Stubborn brightness toolkit (escalate in order)
When "still harsh/bright" persists despite EQ cuts (`--umid`, `--pres`, `--air`):

1. **`--shaper-mode Heavy`** (first escalation — zero cost, already in every render)
   Switch from the default `Medium` to `Heavy` broadband taming. Same amount, more aggressive
   character. Try this before touching the amount. Fixes mild generation brightness in one step.

2. **`--shaper N` (amount up)** + Heavy mode together
   If Heavy mode alone isn't enough, push the shaper amount in **small ~2 steps** (55 → 57 → 59…),
   NOT big jumps — it darkens/dulls the top as it climbs (a +5 step audibly killed the air on the
   pendulum track). Watch for squash (dynamics flatten, life disappears) — that's the ceiling.
   Use bisection if it reverses.

3. **`--dyneq-hi N`** (surgical dynamic high-shelf cut, last resort)
   Adds the Ozone Dynamic EQ as a dynamic Baxandall Treble shelf at 10kHz — only attenuates
   *when the high shelf spikes*, so steady-state air survives. Use when shaper squashes before
   it fixes. `N` = cut dB (e.g. `--dyneq-hi 3`). Combine with `--dyneq-hi-thresh T` (default
   −24 dBFS = engages on music, not floor noise).

4. **`--dyneq-pres N`** (dynamic presence/hat cut at 5kHz)
   Same idea but targets the hat/sibilance zone. Use when the bright is localized to cymbals
   or a 5kHz "splash" rather than the overall top. **PLATEAUS ~6** — past that switch to a STATIC
   `--sib` cut at 6.5kHz (see the harshness playbook below). Don't push 7/10, it does nothing.

5. **Accept the generation floor** — if shaper 55+ Heavy + dyneq-hi 3 still reads bright and
   shaper-squash hits before brightness clears, the character is baked in. Lock the best round
   (usually shaper 55 Heavy) and move on. Flag the profile for a `craft-music-prompt` review.

## ⭐ Harshness & vocal-prominence playbook — DIAGNOSE then reach for the RIGHT tool (auto-apply, learned 2026-06-26)
"Harsh" is not one thing — identify *which* harshness before nudging, and go straight to the matching
tool instead of fumbling band-by-band (a 50-round session collapsed to a handful once we did this):

- **Sizzle / "splashy" cymbals + vocal edge (~5–8 kHz)** → the dynamic duck `--dyneq-pres` is the
  FIRST reach, but **it PLATEAUS around 6** — pushing 7/10 does essentially nothing (verified: the
  band moved <0.5 dB from 6→10). Don't keep cranking a maxed knob. The **real fix for stubborn sizzle
  is a STATIC `--sib` cut at 6.5 kHz** (continuous, not just on peaks) — deepen it by ear (−3 → −6 →
  −7.5) until tamed; the ceiling is **over-de-ess** (cymbals go dull/lispy or audibly duck), an EAR
  call. The `harsh` meter FLOORS ~1.6 — once there, it can't guide you; a narrow 6.5 kHz cut won't
  move the broadband number, so judge by ear past that point.
- **Woody "stick hitting wood" knock (rimshot/stick attack, ~1–4 kHz transient)** → NOT a de-ess
  target. It's a transient/attack click: soften with **`--tame 1`** (Stabilizer transient taming) and/
  or a **narrow cut at the knock frequency** (`--umid`/`--mid` bell ~1.5–3 kHz). De-essing 6.5 kHz
  will NOT fix a woody knock — match the tool to the band.
- **Vocal reads "too prominent / too forward"** → first check the demucs ratio (`demucs_tool.py
  --mode ratio`). It is frequency-specific perception: the vocal can measure **BURIED** (e.g. −8.2 dB
  below backing) yet still *cut through* in the presence range. EQ scooping (umid/pres) will NOT fully
  seat a structurally-forward vocal and just dulls the band. The real tool is a **demucs NEGATIVE
  rebalance** — `demucs_tool.py --mode rebalance --gain -N` lowers the WHOLE vocal stem (the inverse
  of the buried-vocal +N lift). Rebalance the trimmed SOURCE (not an already-mastered file), then
  master the result. Nudge −N by ear (−2 → −4); it's the only thing that actually moves "too forward."
- **Reads bright/harsh but the `harsh` meter is LOW (~1.3–1.6) and the top is already cut** → it's
  the **MID SCOOP**, not real top energy (inverse hollow-mids trap). A deep `--mid` cut makes
  everything above stand out by contrast → perceived brightness. **Add mid back toward 0**, do NOT
  cut more top (further top cuts just go dull without fixing it).

**Tool-ceiling facts (don't push a dead knob):** `--transient` CANNOT go negative (range 0–200) — to
soften punch BELOW transient 0, use **`--tame 1`** (Stabilizer transient taming, which trades some
snap). `--dyneq-pres` plateaus ~6. `--shaper` darkens fast (steps ~2). The `harsh` meter floors ~1.6.

**Auto-master cross-check:** when the EAR and the metrics strongly DISAGREE (ear "too prominent",
demucs "buried"; ear "harsh", meter ~1.5) and many rounds aren't converging — **A/B the auto-master
candidate (`auto_master.py` / `auto_pendulum/auto_cand_*.wav`) EARLY** rather than chasing 40 rounds.
Note its tradeoff: auto's **+3 vocal LIFT makes the vocal forward, which is itself a harsh source**
(measured harsh 3.2 vs 1.6 for the seated −3.5 version) — a seated vocal is fundamentally less harsh.

## Before locking — mono check
Switch monitor to mono. Bass thin? Kick loses punch? Mix goes hollow? → phase issue → investigate.
For AI-generated tracks this is usually clean, but always run a quick check before locking.

## Chain order (reminder)
Corrective EQ → M/S/stereo → multiband → compression → saturation → additive EQ → **limiter last**.
Nothing gain-adding after the limiter. Saturation after = defeats limiting.

## Limiter discipline
Target ≤ 2–3 dB peak gain reduction. More than that → over-limiting → add parallel compression
or saturation *before* the limiter to raise RMS instead. IRC `Transient` mode in the Maximizer
preserves kick/snare punch best for DnB.

## AI songs vs any song — key difference
- AI tracks have no consistent mix baseline — measure every track, never use one preset for all.
- Generation artifacts (the harsh sweep) cannot be EQ'd out — Spectral Shaper + Dynamic EQ help,
  but if the harsh score stays >3.5 after both, **regenerate**. Don't heavy-master a bad take.
- Missing sub-bass is a generation property — a low-shelf boost only amplifies a weak signal.
  The fix is `craft-music-prompt` / `--shift` / DCW at generation time.
- With human music, the mix engineer has already solved level balance + sidechain. With AI, you
  start from raw generation output — expect wider variation per track.

## Don'ts
- Don't master on top of an already-mastered file (double-processing). Start from the raw.
- Don't expect EQ to fix a harsh/thin take — that's generation (`craft-music-prompt` / regenerate).
- Don't boost 200–400 Hz without surgical purpose — almost always makes things boxier.
- Don't use the Haas effect for widening — causes mono comb filtering, always fails the mono check.
- Don't use M/S processing with minimum-phase EQ — use linear-phase for M/S.
- Don't let the limiter do more than 2–3 dB GR — that's over-limiting.
- Shaper mode is `Light / Medium / Heavy` (NOT "Aggressive" — that's not a valid Ozone value).
