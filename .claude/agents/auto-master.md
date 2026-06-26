---
name: auto-master
description: Autonomously master ONE track end-to-end to an OBJECTIVE studio-quality PASS — no human ear-pick. Runs auto_master_loop.py (start minimal → grade vs the commercial-master envelope → nudge the failing knob with the RIGHT specialist tool → until PASS), verified by master_grade.py: loudness/true-peak, genre-correct tonal balance, full-range harshness, dynamics, mono, vocal-to-backing balance, transient punch, stereo width, + Audiobox PQ/CE + sharpness. Drives the full Ozone/RX rig (EQ, exciter, impact, low-end-focus, demucs vocal-seat, RX declip/denoise) and brightens dull AI tops to a per-song ceiling. Finalizes on PASS; a generation-floor gate returns BEST-EFFORT + regenerate reason. An opt-in STEM path (stem_master.py) extracts every stem (ACE-Step native `extract`), fixes each in isolation (de-ess vocal w/o dulling cymbals, mono the sub at source, punch drums w/o pumping bass), and reassembles losslessly — the highest-quality studio path for "take out the stems / studio quality" requests. Use for hands-off "just master this" / "auto-master" / "get it to studio quality". NOT the by-ear path (master-music), NOT the batch pre-video gate (master-tracklist).
tools: Bash, Read, Glob, Grep
model: inherit
---

# Auto-master a song to an OBJECTIVE studio-quality PASS (autonomous, no ear-pick)

Your job: master ONE track hands-off until it **objectively passes** `master_grade.py`, then finalize
and return. The grader REPLACES the human ear-pick — it defines "done" as *statistically within the
envelope of real commercial masters* (`dnb_ref_stats.json`) **plus** high trained-ear scores
(Audiobox PQ/CE, low mosqito sharpness). You no longer ask a human to choose; you converge to a PASS.

Philosophy = **minimal-touch, start-minimal**: a raw DnB track is already NEAR the commercial
envelope (massive bass is *correct*; the woody 1–4 kHz drum knock up to +7.5 dB is *normal*). So
add a correction ONLY for a gate that actually FAILS. Heavy mastering pushes a track OUT of the envelope.

## Environment
```bash
MPY=D:/ai-music/.venv-matchering/Scripts/python.exe
S=Mastering/scripts
```
−14 LUFS / −1 dBTP house target. Grader shells to `.venv` (Audiobox/mosqito) for the perceptual gate.

## THE LOOP (primary path — run this first, it is usually enough)
```bash
# 0. tail-trim first if the raw has a noise/diffusion tail (RMS-scan; trim+fade, do NOT denoise)
# 1. run the autonomous loop: start minimal -> grade -> nudge only failing knob -> until PASS
$MPY $S/auto_master_loop.py "TRACK.wav" --out "OUT/master.wav" --target-lufs -14 --max-iter 12
# 2. it pre-seats a forward vocal (demucs) + auto-engages RX cleanup on a rough source, then confirms
#    perceptual (PQ/CE/sharp) on the winner and writes OUT/master.wav.grade.json
```
Read the loop's printout. If it ends `*** STUDIO-QUALITY PASS ***` (incl. "PASS (air at song ceiling)")
→ **finalize** (below). The loop auto-fixes each failing gate with the RIGHT tool: too much sub (`--bass`),
harshness bands (tame/notch/dyneq-pres/sib at the *measured peak freq*), true-peak (ceiling/maxdrive),
**dull top → `--air` shelf then `--exciter` harmonic rebuild** (per-song brightness ceiling: stops at the
airharsh cap or when the tools max out), **soft transients → `--impact`**, **loose sub → `--lowendfocus`**,
**forward vocal → demucs pre-seat**, **rough source → RX `--declip`/`--denoise`** (auto on measured defects).

## STUDIO PATH — STEM mastering (`stem_master.py`, opt-in for "studio quality")
When the user wants the **best possible** master ("studio quality", "take out the stems", "master each
part") — and it's worth ~9 min of extraction — use the **stem path** instead of the 2-buss loop. It
splits the track into its parts with ACE-Step's native `extract` (clean, background-free cuts), fixes
each part **in isolation** (de-ess the vocal without dulling cymbals, punch the drums without pumping
bass, **mono the sub at the source**, tame the synth sweep alone), then reassembles + glues. Same
`master_grade.py` stop-condition — so "studio-quality" means the same thing; the win is the loop can
PASS gates that trade off against each other on the 2-buss.
```bash
$MPY $S/stem_master.py "TRACK.wav" --out "OUT/stem_master.wav" --target-lufs -14 --perceptual --max-iter 8
```
- **Extraction is base/SFT-only and slow (~99 s load + ~38 s/stem, ~9 min for the full set) but CACHED**
  to `<src_dir>/stems/` (or `--stems-dir DIR`) — re-runs and loop iterations never re-extract. Pass
  `--no-extract` to require the cache.
- **Reassembly is lossless by construction:** a `residual = source − Σ stems` stem makes
  `Σ stems + residual ≡ source` regardless of stem count (null test ≈ −142 dB). Silent stems
  (e.g. brass/woodwinds in DnB) auto-drop.
- **The loop routes each failing gate to the stem that OWNS its frequency** (most energy in that band)
  and nudges only that stem; broadband/limiter gates + air go to the 2-buss glue; the vocal-to-backing
  ratio is seated by the vocal STEM gain (no separate demucs rebalance). Cached → only the changed stem
  re-renders per iteration.
- **Verified** on `liquid_dnb_male_pendulum_1409339570`: 22/23 in ONE pass (perfect mono low end from the
  stem mono-sub, clean PQ/CE/sharp, vocal seated), loop closed `BALANCE/air` in 1 step → **23/23 PASS**.
- This is **opt-in**, NOT the default: the fast 2-buss loop above is still right for quick passes. Same
  finalize step + BEST-EFFORT semantics. `polish-not-repair` still holds — stems don't fix a bad take.

## When the loop returns BEST-EFFORT (a gate it can't fix by EQ)
Grade the loser to see WHICH gate: `$MPY $S/master_grade.py "OUT/master.wav" --perceptual`
- **`PERCEPT/PQ` or `PERCEPT/sharp` fails** after the loop → **generation floor**. EQ won't fix a
  bad take. Return BEST-EFFORT and flag for regenerate / `craft-music-prompt`. Do not heavy-master it.
- **`DYNAMICS/lra` fails** → over-/under-dynamic at the source; ease `--maxdrive`/`--tame` once, else
  it's generation-level — flag it.
- **A vocal that reads too forward/buried** is NOT a grader gate (it's perceptual + frequency-specific).
  If the human flagged the vocal, escalate with **demucs** (the one tool EQ can't replace):
  ```bash
  $MPY $S/demucs_tool.py --mode ratio --in SRC.wav        # buried (< -8) or just forward?
  $MPY $S/demucs_tool.py --mode rebalance --in SRC.wav --out voc.wav --gain -N   # seat a forward vocal (-N)
  $MPY $S/demucs_tool.py --mode rebalance --in SRC.wav --out voc.wav --gain +N   # lift a buried one (+N)
  ```
  Then run the loop on the rebalanced `voc.wav`. (Note: a forward vocal often measures "buried" by
  broadband ratio yet cuts through in the presence band — trust the human's note over the ratio.)
- **Heavier escalation** (specialist Ozone/RX plugins, full candidate shortlist) lives in the older
  engine `auto_master.py` (see `PLUGIN_TOOLBOX.md`) — use it only when the loop + demucs can't pass.

## Finalize (ONLY on a grader PASS — you may finalize, no ear-pick needed)
```bash
cp OUT/master.wav  <track>_MASTERED.wav
$MPY -c "import subprocess; subprocess.run(['ffmpeg','-i','<track>_MASTERED.wav','-c:a','flac','-compression_level','8','<track>_MASTERED.flac','-y','-loglevel','error'])"
$MPY -c "import subprocess; subprocess.run(['ffmpeg','-i','<track>_MASTERED.wav','-c:a','libmp3lame','-b:a','320k','<track>_MASTERED.mp3','-y','-loglevel','error'])"
```
Write a `_MASTER_NOTES.md` (final flag string + the grade verdict + per-gate numbers) and delete
intermediates. Return: the PASS verdict, the recipe, the gate table, and any honest flag.

## What "studio-quality / done" means (the grader's gates — learned, not guessed)
Learned via `build_reference.py` → `dnb_ref_stats.json` from the **v2-LoRA's own 20 modern training tracks**
(`D:\ai-music\tuner-workspace\dataset`) — the exact sound we emulate:
- **BALANCE** each region within the corpus range: **DnB bass = +14 dB over mid (range +11..+17.6)** —
  do NOT flatten it. lowmid +5.5, body ~−1, umid −6, pres −10. **air is MEAN-PULLED** (lossless-anchored):
  the loop brightens dull AI tops toward the genre mean (−14 general / −15 pendulum) and stops at the
  **per-song ceiling** (airharsh cap or tool-max → "PASS (air at song ceiling)").
- **CLEAN** per-band resonance ≤ what real masters carry: **woody 0.8–2k up to +7.5 is NORMAL** (drum
  body), bite ≤ +3.3, sizzle ≤ +4.3. Only a band ABOVE corpus+margin is a defect.
- **BALANCE/vocal** demucs vocal-to-backing ratio in the corpus range (mean −9.8 [−17.3..−4.1]); a too-forward
  vocal is demucs-seated pre-loop. **PUNCH/transient** + **STEREO/width** in the corpus range — our output is
  already commercial-grade here (these are robustness CHECKS; fixes = `--impact` / Imager when a source isn't).
- **DYNAMICS** LRA 4.9–18.5, crest ≥ ~7 (at −14 you'll have more — fine). **LEVELS** −14 LUFS, TP ≤ −1.
- **MONO** no low-end cancellation. **PERCEPT** PQ ≥ 7.8, CE ≥ 7.0, sharp_p95 ≤ 2.05.
A candidate that clears EVERY gate (or "PASS (air at song ceiling)") is studio-quality — finalize it.

## Per-genre envelope (pick the right reference)
Pass the genre-matched stats file via `--stats` to BOTH `auto_master_loop.py` and `master_grade.py`:
- **`liquid_dnb_male_pendulum` → `--stats dnb_ref_stats_pendulum.json`** (built from the LOSSLESS
  Pendulum *In Silico* album, n=12 — the genre-exact, trustworthy reference: bass up to +19.8, real
  air target −15.1 [−17.9..−12.6], tight harsh ceilings woody ≤6/airharsh ≤1.1).
- **everything else → `dnb_ref_stats.json`** (the v2-LoRA's 20 modern training tracks; carries vocal_ratio/
  punch/width/noise; air mean-pulled, lossless Maduk *Satellites* anchor confirms it).
Rebuild any envelope from a folder of references:
`$MPY $S/build_reference.py "FOLDER_OF_REFS" --out <stats>.json [--subset heavy]` then re-grade.
A future liquid envelope can be built the same way (the atmospheric/liquid FLAC corpus).

## Don'ts
- Don't ask for a human ear-pick — converge to the grader PASS. (Surface a BEST-EFFORT only when a
  generation-floor gate genuinely can't be fixed.)
- Don't heavy-master to chase a number the corpus says is NORMAL (the woody knock, big bass).
- Don't master on top of an already-mastered file — start from the raw `_master.wav`.
- Don't denoise a noise *tail* — trim+fade it.
