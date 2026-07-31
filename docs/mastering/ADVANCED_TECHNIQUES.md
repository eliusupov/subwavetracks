# Advanced mastering techniques

Compiled from research (2026-06-25). Practical techniques beyond the basic EQ/limiter flow —
M/S processing, multiband, parallel compression, stereo imaging, reference workflow, and
Ozone module deep-dives. Read LESSONS.md and TUNING_PROCESS.md first.

---

## 1. Mid-Side (M/S) mastering

### What it is
- **Mid** = Left + Right — everything centered (kick, bass, vocal, lead)
- **Side** = Left − Right — everything unique between L and R (pads, room, stereo FX)
- M/S lets you EQ/compress the center and the width independently

### Must-do: mono the low end
High-pass the side channel at **120 Hz** (100–150 Hz acceptable). This keeps all sub-bass
and kick energy in mono. On club systems speakers are rarely perfectly stereo — wide bass
creates phase cancellation, the sub disappears. This is the #1 club translation fix.

### Side channel EQ moves
| move | effect |
|---|---|
| Boost side >5–7 kHz (+1–2 dB) | widen the stereo image |
| Cut mid at 3–5 kHz (−1–2 dB) | reduce center congestion → perceived width without adding energy |
| Cut side at 200–400 Hz (−2–3 dB) | clean up low-mid mud in the stereo field |

### Rules
- **Always use linear-phase EQ for M/S processing** — minimum-phase EQ introduces phase
  shift in the side channel → comb filtering artifacts.
- **Never use the Haas effect** (delaying one channel 0–30 ms) for widening on a full
  master — severe mono comb filtering.
- Run a **correlation meter**: values consistently below 0 = destructive phase cancellation.
  Below +0.5 consistently = worth investigating. Fix before limiting.

### Mono compatibility test (run every session)
Switch monitor to mono. Listen for: elements disappearing, bass thinning, kick losing punch,
hollow/phasey quality. Any of these = phase problem → fix before limiting.

---

## 2. Multiband compression

### When to use it
Use as a **problem-solving tool only**, not a default insert. Put it AFTER corrective EQ,
BEFORE the limiter.

| use multiband when | use dynamic EQ when |
|---|---|
| Low band is wildly inconsistent | The problem is a narrow specific frequency |
| Overall sub pumping into the limiter | Sibilance (5–8 kHz range) |
| Different zones need different attack/release | Subtle transparent correction (1.5–2 dB) |
| Broad zone energy control | A ring on a snare or narrow resonance |

Rule: **"Dynamic EQ for micro corrections; multiband for macro control."**

### Crossover points
- **2-band** (simplest): 120–200 Hz — isolates sub/low from everything else
- **3-band**: 150 Hz / 5–6 kHz
- **4-band**: 80–120 Hz / 250–300 Hz / 2–3 kHz / 8–10 kHz

### Settings starting point
- Threshold: −20 dB starting point
- Ratio: 2:1 (rarely above 4:1 in mastering)
- Attack: **at least 5–10 ms per band** — faster kills kick snap
- Release: 100 ms (low band: 200–300 ms for natural breathing)
- Gain reduction: **2–4 dB max per band**

### DnB-specific application
- Low band (<120–150 Hz): control inconsistent sub energy; slow attack to let kick transient through
- Mid band (150 Hz–5 kHz): rarely need heavy compression; use for uneven body only
- High band (>5–6 kHz): gentle compression to tame cymbal/synth harshness

---

## 3. Parallel compression

### What it does
Blends a heavily compressed signal with the dry signal. Adds density and weight without
killing transient peaks (the dry signal dominates the initial snap; the compressed signal
fills in the body underneath).

### Settings
- **Blend**: 20–30% compressed / 70–80% dry
- **Compressed signal**: ratio 4:1 to 10:1, attack 5–10 ms, release 80–120 ms
- Particularly useful for **liquid DnB** where you want weight without heaviness — the
  kick/snare still snap because the dry transient dominates

### At the mastering stage
Parallel compression raises RMS without adding peaks. With light saturation in the chain
before the limiter, you need 2–3 dB less limiting to hit the same target loudness.

---

## 4. Saturation / harmonic enhancement

- Saturation raises RMS without adding peaks (soft-clipping behavior)
- Adds even-order harmonics → perceived warmth, fills out the spectrum
- With saturation before the limiter, you need **2–3 dB less limiting** for the same
  perceived loudness
- Chain position: **before the limiter, always** — saturation after the limiter pushes peaks
  above your set ceiling and defeats the limiting
- Light tape or tube saturation works; heavy saturation colors too much for DnB masters

---

## 5. Transient preservation through the limiter

- Limiter gain reduction target: **no more than 2–3 dB peak gain reduction** on loud passages
- If the limiter is doing more than 3 dB, add more parallel compression or saturation before it
- Ozone Maximizer **IRC modes**:
  - `Classic` — vintage color
  - `Modern` — clean, detailed, good default for DnB
  - `Transient` — prioritizes transient preservation above all; **recommended for DnB** where
    kick/snare punch is the priority
- Look-ahead / slow attack: lets the initial transient pass before gain reduction clamps
- Over-limiting (6+ dB) = pumping, distortion, transient destruction; DnB loses punch/snap

---

## 6. Reference track workflow

### The core principle
Louder sounds better (Fletcher-Munson curve). **Always level-match references** before
comparing — 1 dB louder will sound "better" regardless of quality.

### Step-by-step
1. Select 2–3 references in the same sub-genre
   - Liquid DnB: Calibre, Logistics, S.P.Y., Nu:Tone, Maduk, Flite
   - Neuro/aggressive: Current Value, Phace
2. Measure reference's integrated LUFS
3. Match playback level to your master within **±0.3 LUFS** before comparing
4. Compare: low end presence, low-mid (mud vs warmth), mids (definition), highs (air vs harsh)
5. Compare stereo width: how wide are the sides? Where does stereo content sit?
6. Compare dynamics: how explosive does the drop feel vs the breakdown?

### What findings mean
| observation | action |
|---|---|
| "My bass is weaker than the reference" | sub level is a generation/mix property |
| "My high end is harsher" | dynamic EQ cut 3–8 kHz |
| "My drop doesn't punch as hard" | over-limiting → reduce limiter GR; add parallel comp |
| "My stereo width is narrower" | gentle side boost >5 kHz in M/S |

### Our reference curve
`src/music_channel/mastering/dnb_ref_curve.npy` — the corpus-learned DnB envelope (`build_reference.py`
over the v2-LoRA's 20 modern training tracks), resolved via the standard `<slug>_ref_curve.npy` ladder.
**Important:** match the reference's *shape*, not its loudness. A 15–20 dB deviation from the curve =
generation gap; EQ cannot bridge it.

---

## 7. Stereo imaging

### Widening that works
- Boost side channel above 5–7 kHz (+1–2 dB)
- Cut mid channel 3–5 kHz (−1–2 dB) — reduces center congestion
- Ozone Imager: set low crossover at **120 Hz** so width changes only affect mid+high content

### Widening that BREAKS mono compatibility
- Haas effect (0–30 ms L/R delay) → severe comb filtering in mono. **Never use on a full master.**
- Stereo enhancers that create out-of-phase content in the low frequencies
- Excessive side-boosting that pushes correlation meter below 0

### Correlation meter readings
- Consistently below +0.5 → investigate
- Consistently below 0 → destructive phase cancellation → fix before limiting

---

## 8. Ozone 12 module deep-dives

### Maximizer
- **IRC modes**: Classic / Modern / **Transient** (best for DnB punch preservation)
- IRC 5 (Ozone 12) is **multiband** — applies different gain reduction per frequency zone;
  better than IRC 4 for DnB where sub and high end behave very differently
- Ceiling (general Ozone practice): −0.3 dBTP (with dither, 24-bit); **−1.0 dBTP (streaming)**;
  −0.6 to −0.8 dBTP (when content will be encoded to AAC/MP3). **THIS RIG ALWAYS USES −1.0 dBTP** —
  everything we ship is AAC/Opus-encoded (`master_grade.MAX_TP = -1.0`, `master_tracklist.TP = -1`);
  −0.3 is reference reading, never our setting.
- Add drive in 0.5 dB increments; if kicks flatten or hats smear, pull back

### Dynamic EQ
- **Downward mode**: conditionally tames sibilance (5–8 kHz) or upper-mid harshness (3–5 kHz)
  — only attenuates when those frequencies exceed threshold. 1.5 dB dynamic dip at 3.8 kHz
  is a classic "harsh mix" fix. Better than a static EQ notch for something that isn't always harsh.
- **Upward mode**: subtly pulls up quiet transient detail — adds perceived punch without adding peaks
- Good alternative to a de-esser: narrower band, more precise
- Our flags: `--dyneq-hi N` (10kHz shelf, band 6) · `--dyneq-pres N` (5kHz bell, band 5)
  · `--dyneq-hi-thresh T` / `--dyneq-pres-thresh T` (default −24 dBFS)

### Spectral Shaper
- Functions as an **adaptive, always-scanning dynamic EQ for spectral resonance** — catches
  consistent resonant peaks that would take many Dynamic EQ bands to address manually
- Particularly useful for AI-generated music / synthesis-heavy DnB where certain frequency
  clusters repeat and ring (that's exactly our use case)
- Settings: Mode = Cut (more transparent than Shape); Amount 40–70; max reduction 3–6 dB
- Mode values: `Light / Medium / Heavy` (NOT "Aggressive" — that's not a real Ozone value)

### Stabilizer
- Adaptive mastering EQ — learns the tonal balance, applies corrections dynamically
- Three scale zones: Low (<100 Hz), Mid (100 Hz–5.6 kHz), High (>5.6 kHz) — back off Low
  scale to avoid pumping artifacts from the Stabilizer fighting aggressive sub-bass movement
- For DnB: use "Cut" mode for greater transparency; "Shape" mode is broader and more colored
- `--stab N` (default 55) · `--tame 0/1` (tame-transients; **always OFF=0 to preserve punch**)

---

## 9. Common mastering mistakes (what NOT to do)

1. **Over-limiting** (6+ dB GR) — pumping, distortion, transient destruction; DnB loses punch
2. **Sole reliance on the limiter** — no preceding compression/saturation; limiter does all
   the heavy lifting, artifacts are audible
3. **Boosting 200–400 Hz** without surgical purpose — almost always makes things boxier
4. **Static high-end boost** — makes the master sound bright in the room but fatiguing on
   headphones; use dynamic EQ conditionally instead
5. **No reference tracks** — your ears adapt to your own master's tonal balance; references prevent this
6. **Skipping the mono check** — wide stereo that collapses the bass in mono (critical for DnB)
7. **M/S with minimum-phase EQ** — introduces phase artifacts in the side channel; use
   linear-phase for all M/S work
8. **Over-EQing at the master** — large boosts/cuts to fix mix problems; mastering can't
   redesign the mix; it's polish
9. **Ignoring 200–400 Hz in the side channel** — very common buildup in the stereo field;
   2–3 dB side-channel cut here cleans up image without affecting warmth
10. **Haas effect for widening** — always fails the mono check

---

## 10. Vocal presence in a full master (no stem access)

> **UPDATE (2026-06-26): stem access now EXISTS.** `src/music_channel/mastering/stem_master.py` extracts a clean
> vocal (+ drums/bass/synth/…) stem via ACE-Step's native `extract` and fixes each in isolation, so the
> tradeoffs below (vocal moves that also harden drums/synths) are GONE on the stem path — de-ess or seat
> the vocal without touching cymbals. The 2-buss techniques below still apply when you don't want the
> ~9 min stem extraction; reach for `stem_master.py` when the vocal/part really needs surgical isolation.

Without a vocal stem all adjustments affect the whole mix.

- **Presence zone 3–5 kHz**: boost here helps vocal cut through but also sharpens drums/synths
- **2–4 kHz zone**: harsh buildup makes the mix aggressive and tiring; use dynamic EQ that
  only activates on loud passages (avoids making the whole master duller)
- **Air (10–12 kHz)**: adds vocal sparkle/openness but also brightens cymbals/synths — use
  dynamic EQ to manage sibilance at 5–8 kHz independently
- **De-ess approach for full mix**: boost 6–12 kHz slightly (air shelf) → control the
  resulting harsh transient energy with `--dyneq-pres` or `--sib` → net: brighter air without sibilance
- Male sibilance: 5–7 kHz · Female sibilance: 6–8 kHz
- If a vocal is buried in the mix, mastering cannot rescue it — broad 2–5 kHz boosts that
  help the vocal also harden the drums/synths. The fix is a mix revision.
