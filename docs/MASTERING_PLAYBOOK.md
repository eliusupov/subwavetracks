# Mastering AI-Generated Tracks — Playbook

> Everything we learned mastering Mira Vol 1 (14 liquid-DnB tracks, ACE-Step 1.5 + SA3).
> Validated by ear + measurement and approved 2026-06-23. Tool: `src/music_channel/master_tracklist.py`.
> Skill: `master-tracklist`. This supersedes the old "HPF → limiter → loudnorm" one-liner.

> ### ⭐ 2026-07-03 — the STUDIO-QUALITY system now sits ON TOP of this playbook
> This doc is the **foundation** (de-resonance, the tone block, measure-don't-trust — all still true).
> The current **studio-quality / release** mastering added a whole layer on top — full detail in
> **`docs/mastering/STUDIO_MASTER_PLAN.md`** + the `auto-master` agent's OPTIMIZE LOOP. In one breath:
> - **Shape-match, not band-averages** — masters match the tonal CURVE of real commercial masters per
>   genre (`<genre>_ref_curve.npy`, techno = 360 tracks). Fixed the "muffle" = a TILT problem (dark 6–10k
>   openness + fizzy >14k), via `ozone_tune.py --brilliance` (openness bell) + `--lowpass` (steep ultrasonic roll).
> - **Full density toolkit** (opt-in) in `ozone_tune.py`: `--comp` (multiband glue), `--tape` (saturation),
>   `--clip` (soft-clip), `--widen` (Imager), `--unlimiter`, `--narrow-high`. This is what hits **studio
>   loudness (−11 for Bandcamp/release) LOUD *and* punchy** (crest ~11), instead of a crushed peak-limit.
> - **Soft-target optimizer** — `master_grade.py --score` (0–100 + `worst`; loudness NOT hard-capped, a
>   **crest guardian** finds each song's "good loud"; loudness aims HOT so it PUSHES — the agent SWEEPS `--lufs`
>   and keeps the top score). **`master_try.py` (full render + real perceptual grade) is the single evaluator**
>   (warm-session live-tuner removed 2026-07-03). The agent OPTIMIZES the score, not stop-at-first-PASS.
> - Per-song release path = raw take → curve-match tone (stems) → density → optimize → lossless FLAC/MP3.
>   **Loudness: OPTIMIZE to each song's clean KNEE — push as loud as the crest/detail guardian allows, per
>   song (some land −14, some −11), NOT a fixed target. This is the DEFAULT. The failure mode is OVER-limiting
>   PAST the knee (crushes crest + flattens the build/drop contrast), not loudness itself — and the push must
>   be UNIFORM, never section-selective (that section-selective ride was B1's pumping). Platforms normalize
>   playback to ~−14, so the extra loudness mostly helps downloads/fullness — never at the cost of detail.**
> - **Macro-dynamics (LRA) come from the ARRANGEMENT + not over-limiting — NOT from mastering.** A downward-
>   expansion stage (B1 / `dynamics_expand`) was tried and **REMOVED 2026-07-03**: keyed on the energy
>   percentile it flattened musical BUILDS it mistook for low sections → the level pumped up/down (broke 9/16
>   techno masters). Get LRA from dynamic takes (the `structure:` build→drop arc; SELECT higher-LRA raw takes)
>   + a sane −14 loudness. A genuinely flat take is a REGENERATION problem.
>   **Evidence (so B1 isn't re-proposed):** `nadia_vol1_techno`, same takes — the OLD (no-B1) masters are clean,
>   the NEW (B1) ones pump, so it's B1 not the generation. On "13 signal" the 0:36–1:00 build (a smooth −11→0
>   crescendo in the old master) was pinned FLAT at ≈−12 then jumped. Blast radius **9 of 16 tracks heavily
>   pumped** (13 signal worst: 143 one-second windows moved >2.5 dB vs old) + 4 borderline; the −11 density stage
>   on top made everything else uniformly loud so B1's holes stood out as conspicuous drops. It keys on the energy
>   percentile alone → **can't tell a musical BUILD from a genuinely low section**, i.e. it games one number (LRA)
>   by carving holes. `src/music_channel/mastering/dynamics_expand.py` was deleted 2026-07-31 (dead since the B1 removal — git history
>   has it). Do not resurrect it under any name.
>
> ### 2026-07-08 — auto-master-upgrade (speed + quality); the phase plan + bench logs were deleted 2026-07-31 (git history has them)
> - `master_grade.py` is now **curve-aware** (`SHAPE/tilt` gate vs `<genre>_ref_curve.npy`), and the loop
>   **starts from the measured tilt baseline** instead of flat.
> - `auto_master_loop.py --optimize` is now the **per-track default** (density × drive-coupled
>   `--sweep-lufs` × targeted refinement, one call, budget-capped) — the old hand-driven sweep is
>   retired; `--sweep-lufs` itself was fixed to actually couple drive to loudness (the old form was a no-op).
> - Stem path got faster (parallel per-stem renders, genre-aware reduced stem set, batch extraction) and
>   now **sweeps loudness by default** on the final buss (`--no-sweep` opts out), graded at its own knee
>   instead of stopping at −14. **It is the DEFAULT for VOCAL tracks (2026-07-10)** — the caller passes
>   vocal/instr per track; instrumentals stay on the 2-buss `--optimize` loop (stems opt-in there for
>   "studio quality"). See the `auto-master` agent T2 + `FULL_PROCESS.md` Stage 3.
> - `--optimize` ends with a **clean pass** (`--clean-budget` 6): cleanliness outranks score — it
>   de-harshes the winner (spectral tools only) and ships the cleanest render it can reach.

---

## The core problem with AI audio

ACE-Step 1.5 output sounds finished but carries a **characteristic harshness defect**: sharp
resonant peaks in the upper-mids and highs — vocal "bite", sibilance, fizzy overtones — that read
as *ear-piercing*, sometimes literally "a sound so high it hurts the brain." Two facts make it
hard:

1. **It's often a SWEEP, not a fixed tone.** The piercing peak rises/moves over time (a hallmark
   of low-step turbo generation). A static EQ notch parked on one frequency can't catch a moving
   target.
2. **You can't fix it with a treble cut.** Pulling the highs down with a shelf kills the *whole*
   top end → the track goes "dark and muted." The harsh peak and the nice air live in the same
   region.

> Mastering is **polish, not repair.** It tames the artifact so a good take sits better; it can't
> rebuild a bad take. The real root fix for the worst takes is **regeneration** (higher steps /
> lower CFG / pick a better take). EQ surgery is the second-best, applied here because re-rolling
> a whole approved volume wasn't wanted.

---

## What actually works: multiband DYNAMIC de-resonance

Split the harsh zone into **narrow, independent bands** and run a **compressor on each** so a band
**ducks only when a resonance spikes through it** — steady air passes untouched. This is a
poor-man's Soothe2 and it's the heart of the chain.

Bands (8th-order crossover): `2200 2800 3500 4400 5500 7000 9000 11000 12000`
→ compress every band **between 2.2k and 12k**; **pass through `<2200` and `>12000` untouched**.
Per-band `acompressor=threshold=0.018:ratio=4:attack=1:release=80:knee=4:detection=peak`.

### Why narrow independent bands (the key insight)
A single wide 2.8–10k dynamic band works but, when a 3k spike fires, it ducks the **whole** band
including the 9–12k air → costs ~2 dB of air (audibly darker). With **narrow** bands, a 3k spike
ducks only the 3k band; the air bands only duck when *they* spike. Same peak reduction, ~0.5 dB
air cost instead of ~2. **More bands = more surgical = less collateral darkening.**

### Why only ≥ 2.2 kHz (the trap we fell into)
A scan "find every peak in every band and flatten it" looks principled but is **wrong below
~2.2 kHz**: down there the prominent peaks are the **music** — melody leads and vocal
fundamentals (e.g. a +12 dB peak at 1068 Hz in "horizon" was the lead, not an artifact).
Flattening them guts the track. Harsh *artifacts* live ≥ ~2.5 kHz; that's the only zone safe to
de-resonate. Treat low-mid honk (if any) with a gentle *static* notch, capped small, never a
dynamic flatten.

---

## The full chain (per track, originals never modified)

| Stage | Filter | Purpose |
|------|--------|---------|
| HPF | `highpass=f=30` | sub-rumble cut (hygiene) |
| Tone | `+2 @45` `-2 @70` `-2.5 @300` `+2 @2.5k (w0.9)` | measured: firm sub, cut boom + mud, lift scooped presence |
| **De-reson** | multiband dynamic 2.2–12k (above) | **the fix** — duck resonances only where/when they spike |
| Air tame | `treble=g=-2.5:f=10000` | gentle shelf, not a hard cut |
| Limiter | `alimiter=limit=0.891:attack=5:release=50:level=false` | peak safety (−1 dBFS) |
| Loudness | `loudnorm I=-12:TP=-1:LRA=11` (two-pass, `linear=true`) | YouTube-ready level |

Output: 48 kHz / 24-bit WAV.

### The tone block is measured, not guessed
It came from averaging the octave-band spectrum of all 14 tracks (`_spectrum.py`): ACE/SA3 output
tends to have **low-mid mud (~250–300 Hz)** and **scooped presence (~2.5 k)**. The moves are tiny
(±2–2.5 dB) and corrective. In a blind A/B the **tone-on ("FULL")** master beat the
**tone-off ("CLEAN", de-resonance + leveling only)** master — "easy win for FULL" — so tone stays
**on** by default. `--no-tone` renders the clean variant if a track fights the curve.

### Loudness: −12 vs −14
Project standard is −14 LUFS (YouTube normalizes playback to ~−14, so louder masters just get
turned down). The user preferred the **denser −12** for these vocal-forward DnB tracks; that's the
tool default. Pass `--lufs -14` for the conservative standard. Either way keep `TP=-1`.

---

## Verify by measurement (we can't trust "it sounds fine")

Two numbers per track, both scale-free:

- **Worst harsh-zone peak prominence** — in 2.2–13 kHz, the loudest 1/12-oct band's 95th-pct
  energy *above its local ±0.5-oct trend*. Target **≤ ~3.5 dB**. (Mira Vol 1 landed +1.1 to +2.8
  on 13/14; "horizon" +4.9 at a borderline-musical 2.3k peak — acceptable.)
- **Air delta (`dAir`)** — median 9–14 k vs 800–2.5 k, output minus reference. Guards against
  darkening. Against the *previous approved* master keep within ~1 dB; against the *raw* original a
  full-tone master will read ~−2 (expected — we intentionally tame the raw top).

`master_tracklist.py` prints `harshIN/harshOUT/@Hz/dAir` per track at the end of every run.

---

## How the iteration actually went (so we don't relearn it)

1. Generic tilt / bass-mid-treble knobs by ear → endless back-and-forth, no convergence.
2. Static notches → can't catch the **sweep**.
3. De-esser → **choppy/pumping** vocals. Rejected.
4. Blanket low-pass / heavy treble cut → killed the screech but went **dark and muted**. Rejected.
5. **Per-track adaptive low-pass + multiband dynamic** → all pass, but a few takes still dull.
6. Anchored to the last "**a lot better**" version (a *measured* tone correction, `vol1_matched`),
   preserved it, and added **surgical** de-bite on top instead of broadband cuts.
7. **Static de-bite bells** (−2.5 dB bite, air kept) → good; then **dynamic de-bite** (peaks −4
   to −6 dB, air −1.2) → better and *safe*.
8. User pointed at a residual spot ("first 2 s of the reel" = horizon @0:45) → found it at
   **3.2k/4.8k**, *below* the clamp band → **widened the band down to 2.2k**.
9. Generalized to a **full-spectrum scanner** → discovered the low-mid "peaks" were the **music**;
   scoped treatment to **≥2.2 k** only.
10. A/B **FULL vs CLEAN** → FULL won → locked.

### Gotchas
- **ffmpeg + MSYS paths:** `cd` into the dir and use **relative** paths; absolute `/c/Users/...`
  fails "No such file or directory".
- **Reels start each clip at 0:45** — when the user references "the first N seconds of the reel,"
  that's **0:45 of the song**, not its start.
- **loudnorm:** always two-pass (`print_format=json` → `linear=true`) and keep `-ar 48000`
  explicit, or its 192 kHz internal analysis rate leaks into the output.
- **In-place safety:** render to a temp then `os.replace` — never write the output over the file
  ffmpeg is still reading.

---

## Usage

```bash
PY=D:/ai-music/.venv/Scripts/python.exe
# standard pre-video master, in place (tracklist holds the user's picked copies):
$PY src/music_channel/master_tracklist.py --src output/<ts>/tracklist --out output/<ts>/tracklist
# keep originals: point --out at a copy folder instead
$PY src/music_channel/master_tracklist.py --src .../tracklist --out .../tracklist_eq
# one-off end trim + fade (cut 8s from END, 3s fade): 
$PY ... --trim "02 resonance:8:3"
$PY ... --no-tone          # CLEAN variant (de-resonance + leveling only)
$PY ... --lufs -14         # project-standard loudness
```

**Wired into the pipeline:** `run_full_flow.py --mode assemble` calls this automatically in place
on `tracklist/*.flac` (+ legacy `.wav`) before building the video, guarded by a `.mastered` sentinel (won't
double-process on re-run). It is the **mandatory pre-video mastering gate**.

### Legacy standalone: `master.py --light`
Nothing in the pipeline calls `src/music_channel/master.py` — it's a by-hand one-off tool. `--light`
(`LIGHT_PRE_CHAIN`, `LIGHT_LRA=20`, `master(..., light=True)`) = rumble HPF → loudnorm → limiter only,
dropping the tone EQ + glue comp; bare `master.py` still runs the old full chain.

**Quality-gate true-peak caveat:** `quality_gate.py` skips a clip gate because the take used to be TP-limited by
mastering. It no longer is — mastering left the *generation* pipeline 2026-06-19 — but ACE raw output is
internally peak-normalized below 0 dBFS, so clipping isn't a practical concern. Re-add a true-peak check in
`quality_gate.py` if that ever changes.

---

## Stems (`src/music_channel/mastering/stem_master.py`) — routing + the Phase 5.4 verdict

Routing/defaults live in `.claude/agents/auto-master.md` (T2). What belongs here is *why*:

- **Reassembly is lossless by construction** — per-stem projection gains + a `residual = source − Σ g·stem`
  stem, so `Σ g·stem + residual ≡ source`; measured null ≈ **−142 dB** at ANY stem count. Nothing is lost by
  taking a track apart, so the only question is whether the surgical moves are worth the time.
- **The win = surgical moves with no side-effects the 2-buss can't make:** de-ess/seat the vocal without
  dulling cymbals, **mono the sub at the source** (`ozone_tune.py --mono-below`), punch drums without
  pumping bass, tame the synth sweep alone. The loop routes each failing gate to the stem that OWNS its
  frequency (most band energy), nudges only that stem, re-grades (cached → only the changed stem re-renders).
  A **vocal** track whose `PERCEPT/sharp` failure sits in the **5–9k sibilance band** auto-escalates to the
  stem path even outside the default-for-vocals case (de-essing that band on the 2-buss also dulls cymbals).
- **Phase 5.4 verdict (don't re-litigate):** on two instrumental broadband-harsh bench tracks (techno + DnB),
  the 2-buss `--optimize` path outscored stems by **5.9–8.6 pts** — but that gap is **almost entirely the
  loudness lane**: stems landed at their −14 floor while `--optimize` swept to each song's knee (−11/−9). At
  **matched −14 the two paths tie** (stems 72.2/73.0 vs the 2-buss −14 rung 73.6/73.0). Neither cleared
  `PERCEPT/sharp`. Stems bought **no sharpness win** on instrumental/broadband harshness — consistent with the
  rule that stems only help when the harshness is vocal-sibilance-band (5–9k) and isolable on a stem. (The
  loudness gap was later closed by design: stems sweep by default; `--no-sweep` restores the −14 landing.)
- **Which separator:** stems for mastering come from ACE-Step 1.5's **native `extract`**; the grader's
  level-seat/vocal-ratio separator stays **demucs**. A/B was roughly on par — demucs slightly cleaner on
  bleed-floor + air, ACE smoother with fewer discrete bleed transients but duller up top — and since our
  standing fight is a *dull top*, demucs preserving more air wins for measurement. Gotcha: `extract` is
  **base/SFT-only** (`constants.py` `TASK_TYPES_TURBO = [text2music, repaint, cover, cover-nofsq]` excludes
  it), so it rides the XL base model; that's fine because `extract` skips the LM (instruction + source audio
  condition the DiT) and the mix already carries the LoRA's sound.

---

## Appendix — performance (all changes proven zero-quality-loss before landing)

The auto-master loop hit ~1 hr/track because each candidate made ~10 full-track passes AND cold-loaded every
Ozone/RX VST3 from disk. Fixes, with the numbers:

| Fix | Win | Proof |
|---|---|---|
| **Warm VST cache** — `auto_master_loop.py` imports `ozone_tune` and calls `render_file(p, cache)` with a module-level `_CACHE` instead of spawning a subprocess per candidate | plugins load once per batch, not per candidate (biggest single win) | cold vs warm render of the same recipe = **0.0 max sample diff**; `configure_chain` resets always-on enables each call, so warm reuse needs no `.reset()` |
| **One shared decode in `grade()`** — the four numpy analyzers take a pre-read `xsr=(array,sr)`; ffmpeg loudnorm still separate (needs a path) | 5 file reads → 1 | all four return identical values either way |
| **`--instrumental` skips demucs** — short-circuits the pre-loop `vocal_ratio()` model load | one model load saved | mastering can't move the ratio and the vocal gate is skipped anyway |
| **Perceptual daemon** — `perceptual.py --serve` (127.0.0.1:8765, GPU serialized behind a lock); `--cands` transparently routes to it, falls back to in-process load when down, so no caller changed | **~6 s/call vs ~30 s** local load; **~1.8 GB resident vs ~10.5 GB** (9–16 parallel agents each loading their own Audiobox) | 3 concurrent clients all returned valid scores. **Batch cap stays 8** — CPU-bound above that and the daemon's eval queue backs up |
| **`master_try.py` in-process** (Phase 1.2) — imports `ozone_tune`/`master_grade`, reuses the same warm `_CACHE`; `--recipes FILE` batch mode | small per candidate on a ~3.7-min track (VST load is a thin slice of full-file DSP+loudnorm); accumulates across a long `--target`/`--optimize` search | bit-identical audio + identical scores, old vs new |
| **`perceptual.py` lazy torch import** (Phase 1.1) — `music_channel.quality` moved into `score_one()` | **~2.3 s/call** with the daemon up (a socket forward no longer pays a torch import) | measured |
| **Parallel per-stem renders** — `STEM_JOBS` env, default `min(jobs, max(2, cpu//2))` | **309 s → 209 s** (−32 %) on a 4-iteration bench | bit-identical gate tables |
| **Genre-aware reduced stem set** — `dnb*`/`techno*` default to 5 stems (vocals, backing_vocals, drums, bass, synth); citypop/unknown keep all 12; `--tracks` overrides | extraction **10.4 min → 4.9 min** | PASS-equivalent grades (metrics within 0.1 dB), same lossless null |
| **Batch extraction** — `ace15_extract.py src1 src2 … --tracks …`, one model load for N sources; `stem_master.py --no-extract` reads each source's cache | **~60 s saved per additional source** | — |

**Root cause worth keeping — the loudnorm finalize overshoot.** `ozone_tune`'s old finalize ran
`loudnorm … TP=-1 … linear=true`, which **re-lifted the Maximizer-limited peak** and overshot the ceiling by
up to **+2.8 dBTP**; `--ceiling` had no effect on the final TP. Fix: measure loudness + true-peak, then apply a
**single transparent flat gain** clamped so TP can't exceed the ceiling —
`gain = min(lufs − measured_I, ceil − measured_TP)`. It now hits −14 exactly when headroom allows and, on a hot
target, caps TP at −1.00 and simply lands quieter. **Extra loudness must come from `--maxdrive` pre-limiting,
never from re-lifting.** This retired the post-hoc −0.2 dB trim the previous batch needed.

**Tried and dropped:** `--sharp-only` (the daemon is the better fix — keeps PQ/CE diagnostics *and* removes the
load cost) and a ternary `--lufs` sweep (the gate loop uses a fixed target; the optimize loop's sweep is
agent-driven, no grid to replace).
