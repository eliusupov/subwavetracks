# Mastering — lessons learned (2026-06-25)

The hard-won conclusions from a full day of testing Matchering, Ozone, reference-matching,
an iterative loop, and hands-on by-ear tuning. Read this before re-deriving any of it.

## 1. Mastering is polish, not repair
Every approach hit the same wall: you cannot EQ in quality that the generator never made.
The harsh "scream" is a generation artifact; the missing sub-bass weight is a generation
property. Mastering makes a *good* take sit right; it can't rescue a bad one.

## 2. Generic presets ≠ mastering
A fixed Ozone chain (Stabilizer 55 / Spectral Shaper 35 / Maximizer) applied to every track
only **levels + lightly evens** — it makes no song-specific decisions. Real mastering is
per-song moves driven by what you hear. That's the whole point of the by-ear rig.

## 3. ACE-Step output varies a LOT — per track AND per profile
- Some tracks come out **bass-heavy + dark** (10 current, gilded), some **bass-light +
  harsh** (pendulum tracks). No single recipe fits all → measure each, tune each.
- Profiles differ: `liquid_dnb_male_chester` vs `pendulum` vs base `liquid_dnb` each have
  their own tendency (different LoRA + voice). Pendulum is legitimately brighter/buzzier.

## 4. The reference is the target — and it's a diagnostic
Matching to the Maduk/Flite curve "failed" to fix the tracks, but **succeeded as a
diagnostic**: it quantified the gap (15–20 dB, mostly sub-bass + harshness) and proved the
fix belongs to **generation**, not mastering. Use the reference to know the target and to
measure how far off a take is — not to brute-force EQ it into place.

## 5. Tools tested, and the verdict
- **Matchering 2.0** — free/local, reference-match; **static** FR match → can't fix the
  moving harsh resonance (even nudged it up), and downsamples to 44.1 kHz. Good leveler,
  not a scream fix.
- **iZotope Ozone Advanced 12** — installed as **plugins only** (no standalone). Driven
  **headless via `pedalboard`** (loads VST3, renders at 48 kHz, no GUI). Master Assistant
  is GUI-only / can't be triggered by code (no automatable param, needs real-time listen).
- **Our own `master_tracklist.py`** (multiband dynamic de-resonance) — still the best
  *automatic* scream tamer we have, but darkens/pumps.
- **Reference-matched iterative loop** — right architecture, but our own-smoothed target
  went muted; the real reference revealed the source-gap wall (lesson #4).
- **Conclusion → the hybrid we shipped:** Ozone (Stabilizer + Spectral Shaper + Maximizer)
  via pedalboard, with explicit per-band EQ + punch knobs, measured baseline from the DnB
  reference, then **tuned by ear.** = `ozone_tune.py` + `master_measure.py`.

## 6. Practical truths
- **Vocals span 3 regions**, not "the highs": body (200 Hz–1 k) + presence/forwardness
  (2.5–5 k) + sibilance (5–10 k). Judge the voice separately from air/sparkle.
- **Punch is dynamics, not EQ**: tame-transients OFF + transient shaping + easing the
  limiter. The Stabilizer's tame-transients silently kills snap.
- **Bisection converges fast**: bracket a knob between "too little" and "too much," go to
  the midpoint; each reversal halves the range.
- **−14 LUFS / −1 dBTP** is the streaming-safe default; the references sit ~−6.5 (club-hot)
  and get normalized down — so match their *shape*, not their loudness.

## 8. The hollow-mids / perceived-brightness trap
**Symptom:** "still harsh/bright" but EQ cuts on `--umid`, `--pres`, `--air` don't clear it;
highs and overall individually read "about right" but the track still feels bright.
**Root cause:** when the mids (body, ~900 Hz) are hollow or scooped, the top end has nothing
to sit *against* — so the high-frequency content feels relatively too loud even if absolute
air levels are fine. Cutting the top makes it worse (now dark AND hollow).
**Fix:** fill the mids (`--mid` up) rather than keep cutting the top. Once the body is full,
the air perception recalibrates — you can then ease `--air` back if needed.
**Test:** if you keep cutting air and the track keeps reading "harsh", stop cutting and push
`--mid` up by 2–3 dB. If it immediately sounds better, this was the trap.

## 9. Lows settling shifts the mid balance
When lows go from "boomy" to "about right," the perceived mid balance shifts — what felt
like the right `--mid` with heavy lows will now feel boxy (the low-end was masking the
hollow warmth). **Once lows lock, recalibrate mids from scratch** — don't trust a mid value
set when lows were still being tuned. Typically need to step `--mid` down 0.5–1 dB after
lows settle.

## 10. Profile tendencies (ACE-Step generated, mira_vol1)
- **chester** (`liquid_dnb_male_chester`): bass-heavy + dark raw; **harsh prominence often
  +4–5 dB** (above the 3.5 flag threshold). Needs big mid lift (+8–10), heavy de-ess (−5–6),
  and the Spectral Shaper at 55+ to handle the structural harsh. Air deficit is real but EQ
  ceiling is low — don't chase it past +9.
- **more_melody** (`liquid_dnb_more_melody`): very boomy raw (bass/low-mid excess +10–14 dB);
  low harsh prominence (+1–2). Needs aggressive low cuts (bass −4 to −5, mud −6 to −8) and
  big mid boost (+8–10) to fill the mid scoop. Has an **inherent brightness character** that
  the Spectral Shaper + Dynamic EQ can reduce but not fully eliminate — accept generation floor.
- **pendulum** (`liquid_dnb_male_pendulum`): legitimately brighter/buzzier profile by design
  (Pendulum tenor sound). Don't target the Maduk reference aggressively — trust ears over curve.

## 8. Stubborn brightness toolkit
When EQ (`--umid`, `--pres`, `--air`) doesn't clear the brightness, escalate:
1. `--shaper-mode Heavy` (free win — more aggressive taming at same amount)
2. Push `--shaper` amount (55 → 65+) with Heavy; watch for squash (bisect if it reverses)
3. `--dyneq-hi N` — Ozone Dynamic EQ band 6 (10kHz Baxandall Treble shelf, dynamic mode ON):
   only ducks when the high-shelf spikes; steady-state air survives. `N` = cut dB.
4. `--dyneq-pres N` — same at 5kHz (hat/cymbal zone)
5. Accept the generation floor and lock the best round.

Shaper mode valid values: `Light / Medium / Heavy`. (NOT "Aggressive" — not a real Ozone value.)
The Dynamic EQ is in the chain always (it's loaded), but bands 5+6 are bypassed unless
`--dyneq-hi` or `--dyneq-pres` is nonzero. No overhead when unused.

## 11. Mastering any song vs mastering AI-generated songs

### What applies to ALL songs (universal rules)
These are true regardless of source — human mix, AI-generated, or anything else:
- **Chain order is load-bearing**: corrective EQ → M/S → multiband → compression →
  saturation → additive EQ → limiter. Nothing gain-adding after the limiter.
- **Mono the low end below 120 Hz**: always, especially for DnB/club.
- **Limiter gain reduction ≤ 2–3 dB**: more than that = over-limiting. Add parallel
  compression or saturation to raise RMS *before* the limiter instead.
- **Level-match references before comparing** (±0.3 LUFS): louder always sounds better;
  don't let the reference fool you.
- **True peak −1.0 dBTP ceiling**: non-negotiable for streaming/YouTube; codecs overshoot.
- **Mastering cannot fix a bad mix** — it's polish. Buried vocals, bad kick/bass
  relationship, harsh generation artifacts: all of these belong upstream, not at mastering.
- **Common mistakes apply everywhere**: boosting 200–400 Hz without surgical reason, Haas
  effect for width, M/S with minimum-phase EQ, skipping the mono check.

### What is DIFFERENT about mastering AI-generated music

**1. No consistent mix baseline**
Human mixes go through a mix engineer who has already solved many of these problems (level
balance, sidechain, kick/bass relationship). AI music is raw generation output — each track
can have wildly different tonal balance, loudness, and harshness. You must measure each
track individually (our `master_measure.py` step) — you cannot use one preset for all.

**2. Generation artifacts that EQ cannot fix**
The harsh "sweep" / scream in 2–10 kHz range on AI DnB is a **generation artifact**, not a
frequency-domain imbalance that EQ can resolve. A static notch can't catch a moving sweep;
a static shelf goes dark. Our tools that help:
- `--shaper` (Spectral Shaper) — adaptive resonance taming
- `--shaper-mode Heavy` — more aggressive taming without more squash
- `--dyneq-hi` / `--dyneq-pres` (Dynamic EQ) — only attenuates when the zone spikes
- But: if the harsh prominence score stays above +3.5 despite these tools, it's a
  **regeneration candidate** — the generator didn't make a masterable take.

**3. Missing frequency content you cannot EQ in**
AI tracks often have 15–20 dB gaps vs reference in the sub-bass. EQ can move the balance
you HAVE — it cannot manufacture sub-bass that was never generated. If the sub is thin, the
right tool is the generation prompt (`craft-music-prompt`, `--shift`, DCW at the source),
not a low-shelf boost that only amplifies a weak signal.

**4. Batch variation — same profile, different result every run**
Even the same profile/seed can produce tracks with very different tonal character across
generations. Profile tendencies (chester = harsh; more_melody = boomy; pendulum = bright) are
starting expectations, not guarantees. Always measure first.

**5. No mix stems — everything in one pass**
With a human production you can request stem revisions for a buried vocal. With AI you have
one audio file. You can't fix a vocal that is baked too quiet in the generation. All the
"vocal presence at mastering" tricks (3–5 kHz presence boost, de-ess the sibilance at 6–7k)
apply here, but the ceiling is lower — big presence boosts also harden the drums and synths.

**6. The "mastering is polish, not repair" rule hits HARDER with AI**
With human music, a mastering engineer may be polishing an already well-mixed track that
just needs loudness and tonal shaping. With AI, you often receive tracks that are:
- Technically masterable (no corruption, clean silence, good length)
- But sonically raw: uneven levels, sweeping resonances, thin sub, hot highs
The temptation is to use heavy mastering to "fix" these. Resist it — heavy mastering of a
bad AI take produces a compressed, still-harsh, lifeless result. **Regenerate instead.**
The correct workflow: measure → baseline → 1–2 tune rounds → if still harsh/thin, regenerate.

## 7. Environment
- Headless Ozone + measurement run under **`D:/ai-music/.venv-matchering`** (has
  `pedalboard`, `matchering`, `soundfile`, `numpy`). Ozone VST3s at
  `C:/Program Files/Common Files/VST3/iZotope/`.
