# Plugin toolbox — escalating beyond the base knobs

When the base `ozone_tune.py` controls (EQ + Stabilizer + Spectral Shaper + Dynamic EQ +
Maximizer) can't fix a diagnosed issue, reach into the specialist Ozone/RX plugins. Each is an
**opt-in flag** that loads the VST3 **headless via pedalboard** (proven pattern) and slots into
the **load-bearing chain position** below. **This is escalation, not the default** — try the base
knobs first; a specialist plugin is for an issue that genuinely resists them.

> **The autonomous loop now AUTO-DRIVES several of these from the gates** (`auto_master_loop.py`):
> dull-top → **`--exciter`** (after the `--air` shelf maxes), soft-transient → **`--impact`**,
> loose-sub → **`--lowendfocus`**, rough-source → RX **`--declip`/`--denoise`** (on measured defects),
> forward-vocal → demucs pre-seat. This table stays the reference for the by-ear path + the older
> `auto_master.py` escalation; the loop just reaches for them objectively now.

## Chain order (where each plugin sits)
```
pre-EQ (ffmpeg) → [De-clip] → [De-reverb] → [De-noise] → Stabilizer → [Low End Focus]
   → Spectral Shaper → Dynamic EQ → [De-ess] → [Impact] → [Exciter] → Maximizer (LIMITER LAST)
```
Cleanup operates on the raw signal first; tone/dynamics in the middle; transient (Impact) and
additive harmonics (Exciter) just before the limiter; nothing gain-adding after the limiter.

## Issue → plugin map

| Symptom the base knobs can't fix | Plugin | Flag | Notes |
|---|---|---|---|
| **Buried vocal** (vocal mixed low at generation) | **demucs stem-rebalance** (NOT a plugin) | `demucs_tool.py --mode rebalance --gain N` | EQ can't lift a vocal that's low in the mix. Separate the vocal stem, boost it, remix → a new SOURCE wav, then master normally. `--mode ratio` detects it (ratio < −8 dB = buried). **The authoritative vocal tool.** (Ozone Master Rebalance can't target the vocal headless — no component param — so demucs is used instead.) |
| Dull / no sparkle (raising `--air` just goes harsh) | Ozone **Exciter** | `--exciter N` | Adds *harmonic* brightness (bands 3–4) — perceived sparkle without a raw high-shelf boost. ~4–8. |
| Boom / mud that `--mud` + `--lowendfocus` EQ can't tame | Ozone **Low End Focus** | `--lowendfocus N` | Dynamic low-end *contrast* — tightens a woolly/boomy low end. ~20–40. |
| Punch beyond the Maximizer transient knob | Ozone **Impact** | `--impact N` | Multiband transient/“macrodynamics” — adds groove/punch per band. ~3–8. |
| Sibilance a static de-ess bell can't catch | RX **De-ess** | `--deess-rx N` | Dynamic de-ess @6 kHz; `N` = dB below the −12 threshold (more = stronger). ~3–6. |
| Muddy reverb wash blurring the mix | RX **De-reverb** | `--dereverb N` | `N` = reduction dB. Use sparingly — over-use sounds dry/gated. ~6–12. |
| Clipping / crackle / distortion baked into the generation | RX **De-clip** | `--declip` | Reconstructs clipped peaks. First in chain. |

### Two blind spots — don't grade vocal balance with these

- **Audiobox PQ/CE rates a buried-vocal mix HIGHLY** — it judges production quality, not balance. A
  clean-sounding master with an inaudible vocal passes it.
- **CLAP's `vocal_clarity` is NOISY** — don't trust it for vocal balance either.

Vocal balance is decided by **demucs vocal-ratio** (`demucs_tool.py`, the row above) and nothing else.

## Dropped (don't try headless)
- **Ozone Master Rebalance** — only `mrebal_gain` is exposed; the Vocals/Bass/Drums *target* is
  GUI-only, so it can't reliably lift the vocal headless. Use **demucs stem-rebalance** instead.
- **Ozone Match EQ** — needs a reference *snapshot* captured in the GUI; no headless way to load
  one. Tonal reference-matching is covered by `master_measure.py`'s DnB ref curve + CLAP ref-sim.
- **Unlimiter** — not installed (separate product). For an over-squashed source, prefer a lower
  `--maxdrive` or regenerate.

## Golden rule
Specialist plugins **polish**, they don't **repair**. If a buried vocal, a harsh sweep, or a thin
low end is baked into the generation and a specialist only half-helps, that's the **generation
floor** — flag it for `craft-music-prompt` / regeneration. The demucs vocal-rebalance is the one
true exception: it can actually move a generation-level balance problem.
