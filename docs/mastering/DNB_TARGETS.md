# Drum & Bass mastering targets (the "by-numbers" base)

The measurable rules a DnB master should hit. Mastering is ~90% these numbers + 10% ears.
Cross-checked against real masters, and superseded by the corpus-learned envelope
(`build_reference.py` over the v2-LoRA's 20 modern training tracks), whose tonal-balance curve is
saved as `src/music_channel/mastering/dnb_ref_curve.npy` and resolved via the standard
`<slug>_ref_curve.npy` ladder (`master_measure.py` default slug: `dnb`).

## 1. Loudness
| style | integrated LUFS | note |
|---|---|---|
| Aggressive / neuro DnB | −9 to −7 (some −5) | club-hot; streaming releases sit −9 to −10 |
| **Liquid / melodic DnB** | **−11 to −13** | our lane; dynamics ARE the feel |
| Club / DJ pool deliverable | −6 to −8 | festival systems; never submit to streaming |
| **Streaming target (YouTube/Spotify)** | **−14** | both normalize here; track turned DOWN if louder, NOT up if quieter |
| Apple Music | −16 | more headroom expected |

- **True peak ceiling — non-negotiable by use case:**
  - Streaming delivery: **−1.0 dBTP**
  - Content going to AAC/Opus encoding (YouTube, Spotify): **−1.0 to −1.5 dBTP** (inter-sample peaks overshoot 0 dBFS after codec reconstruction → subtle clipping)
  - Club / DJ pool master: −0.1 dBTP
  - True-peak ceiling everywhere in this rig: **−1.0 dBTP** (`master_grade.MAX_TP`).
  - Loudness is **NOT a fixed default**: `auto_master_loop` OPTIMIZES to each song's clean knee
    (`SWEEP_RUNGS = [-14, -12, -11, -10, -9]`, starting at −14), and the batch pre-video gate
    `master_tracklist.py` levels to **−12** (`--lufs` default, user preference). −14 is the streaming
    reference point above. See `docs/MASTERING_PLAYBOOK.md` — it is the source of truth.
- **LRA** (loudness range) ≈ 4–8 LU is the typical electronic *reference* window. The rig's actual
  PASS gate is wider — **4.9–18.5 LU** (`.claude/agents/auto-master.md`; a dynamic take above 8 is
  not a defect). Below ~4.9 = crushed, and that's a generation/arrangement problem, not a post fix.
- **Dual master strategy** (when needed): streaming master at −14 LUFS for YouTube; club master at −6 to −8 LUFS for DJ pools. Never submit the club master to streaming — normalization will pull it −8 dB and the flattened dynamics will sound worse than the streaming version.

## 1b. Streaming codec behavior (why true peak matters)
YouTube uses **AAC** (most clients) and **Opus** (browser). Both perform mathematical sample reconstruction between samples — the reconstructed waveform can overshoot 0 dBFS even if sample-domain peaks are exactly 0. This produces inter-sample clipping: a subtle hardness or brittleness on loud transients. True peak limiting (measured between samples) prevents this. −1 dBTP gives enough headroom for the codec's reconstruction overshoot.

## 2. Tonal-balance target (the reference curve)
Measured from the 3 references (relative dB, mean-removed). Shape = strong low-end shelf,
clean low-mids, smooth downward tilt up top (≈ −3 to −4.5 dB/octave):

| band | target | what lives there |
|---|---|---|
| sub 40–80 Hz | **strongest** (+7–8 dB) | sub-bass + kick fundamental |
| bass 80–160 Hz | strong, controlled | bassline body |
| **low-mid 200–600 Hz** | **clean / slightly cut** | the **mud** zone — DnB's #1 problem |
| mids 0.5–2 k | flat / neutral | snare body, vocals, leads |
| presence 2–5 k | gently down (−1.5 to −3) | snare crack, intelligibility (present, not harsh) |
| highs 5–8 k | −3 to −3.5 | hats, breakbeat sizzle |
| air 10–14 k | smooth roll-off (−5 to −7) | air — present but **never bright/harsh** |

## 3. The hard rules ("laws")
1. **Sub-bass is king — but tight.** HPF rumble below ~25–30 Hz; carve space for the
   kick fundamental (50–100 Hz).
2. **Mono the low end below ~100–120 Hz** — stereo sub collapses/weakens on club systems.
3. **Control the mud (200–600 Hz)** — most common DnB master problem; keep it clean.
4. **Smooth, controlled highs** — DnB highs are crisp but rolled off, not bright. Bright
   highs = the harsh "scream."
5. **Preserve transient punch** — kick/snare must hit despite the loudness (don't let the
   limiter/transient-tamer flatten them).

## 3b. Mastering chain order (proven sequence)
Order matters — each stage should receive a balanced, corrected signal from the one before it.
1. **Corrective EQ** — fix tonal imbalance first; compressor then reacts to a balanced signal
2. **M/S EQ / stereo processing** — mono the low end, widen sides if needed (before compression)
3. **Multiband compression** (if needed) — frequency-specific dynamic control
4. **Full-band bus compression** — glue/cohesion, max 2–3 dB gain reduction
5. **Harmonic enhancement / saturation** — adds density; MUST come before the limiter
6. **Additive EQ** (optional, post-compression) — subtle shaping on a stable signal
7. **Limiter / Maximizer** — always LAST; nothing gain-adding after this

Our Ozone chain maps to: corrective pre-EQ (ffmpeg) → Stabilizer (~glue) → Spectral Shaper (~saturation/de-resonance) → Dynamic EQ → Maximizer → loudnorm.

## 3c. Mono low-end rule (critical for DnB/club)
**Everything below 150 Hz must be mono.** High-pass the side channel at 100–150 Hz (120 Hz is the standard). Wide bass creates phase cancellation on club systems — the sub disappears or thins out. Always run a mono check: switch to mono and listen for bass thinning, kick losing punch, mix sounding hollow. If elements disappear in mono, there is a phase problem — fix before limiting.

## 3d. Master bus compression reference settings
- Ratio: 1.2:1 to 2:1 (mastering compression is subtle)
- Attack: 20–50 ms (lets transients through)
- Release: 100–200 ms
- Gain reduction target: **2–3 dB maximum**
- "2–3 dB is the whole job" — if you're compressing more, there's a mix problem

## 4. Reality check (very important)
Matching our AI tracks to this reference revealed **15–20 dB gaps** (mostly missing
sub-bass weight + the harsh sweep). EQ can only move the balance you HAVE — it can't
manufacture a sub-bass foundation that was never generated, and it can't remove a harsh
generation artifact. So:

> **Mastering is polish, not repair.** Hitting these targets makes a good take sit right.
> A take that's fundamentally thin/harsh is a **generation** problem → regenerate (and see
> the `craft-music-prompt` profile levers + `ace15.py` shift/DCW source-side fixes).

Sources: Warrior Sound (DnB loudness), Drum&Bass UK (mud 200–600 Hz), Dogs On Acid (LUFS
consensus), iZotope Tonal Balance Control (genre target curves), Bob Katz *Mastering Audio*.
