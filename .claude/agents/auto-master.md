---
name: auto-master
description: Autonomously master ONE track end-to-end to an OBJECTIVE studio-quality PASS — no human ear-pick. Runs auto_master_loop.py (start minimal → grade vs the commercial-master envelope → nudge the failing knob with the RIGHT specialist tool → until PASS), verified by master_grade.py — loudness/true-peak, genre-correct tonal balance, full-range harshness, dynamics, mono, vocal-to-backing balance, transient punch, stereo width, + Audiobox PQ/CE + sharpness. Drives the full Ozone/RX rig (EQ, exciter, impact, low-end-focus, demucs vocal-seat, RX declip/denoise) and brightens dull AI tops to a per-song ceiling. Finalizes on PASS; a generation-floor gate returns BEST-EFFORT + regenerate reason. An opt-in STEM path (stem_master.py) extracts every stem (ACE-Step native `extract`), fixes each in isolation (de-ess vocal w/o dulling cymbals, mono the sub at source, punch drums w/o pumping bass), and reassembles losslessly — the highest-quality studio path for "take out the stems / studio quality" requests. Use for hands-off "just master this" / "auto-master" / "get it to studio quality". NOT the batch pre-video gate (master-tracklist).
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

## Batch mastering (a tracklist, not one track) — the CALLER forks, this agent doesn't loop
This agent masters **ONE track**. Handed a folder of N tracks, do not loop over them yourself —
that serializes N independent jobs onto one agent for no reason. Instead the **caller** (the driving
session/orchestrator) launches **N parallel instances of this agent, one track each** — each is a
fully independent job (own input file, own output path, no shared state), so they parallelize cleanly.
This is the fast path; looping one instance over a folder is the slow path and should be treated as a
fallback, not the default, for a multi-track mastering request.
- **Caveat, not a blocker:** the perceptual gate (`master_grade.py --perceptual`) briefly touches the
  GPU per grading call (Audiobox PQ/CE). Running many tracks in parallel means occasional short GPU
  queuing during those calls — the DSP/EQ/limiting work itself is CPU-only, so this doesn't erase the
  speedup, just don't expect N-way-linear scaling if N is large.

## Environment
```bash
MPY=D:/ai-music/.venv-matchering/Scripts/python.exe
S=Mastering/scripts
```
−14 LUFS / −1 dBTP house target. Grader shells to `.venv` (Audiobox/mosqito) for the perceptual gate.

## Step 0 — GENRE FIRST (resolve the reference BEFORE you master)
The grader + baseline are genre-specific — the WRONG reference masters to the wrong target (grade a
techno track vs DnB and it chases huge sub + a dark top it shouldn't have; grade DnB vs techno and it
guts the bass). So nail the genre first:
1. **Genre in your prompt?** Use it. (The dispatcher should pass it — you have no AskUserQuestion,
   so you can't ask from here.)
2. **Not given?** DETECT it (best-effort) — CLAP zero-shot:
   ```bash
   BPY=D:/ai-music/.venv-baker/Scripts/python.exe
   $BPY $S/detect_genre.py "TRACK.wav"   # prints ranked genres + the exact --stats/--ref to use
   ```
3. Map genre → reference and pass `--stats <slug>_ref_stats.json` to BOTH the loop AND the grader
   (and `--ref <slug>_ref_curve.npy` to any `master_measure.py` baseline). Available slugs = whatever
   `Mastering/scripts/*_ref_stats.json` exist (today: `dnb`, `dnb_pendulum`, `techno`).
4. **No reference for that genre yet?** `detect_genre.py` falls back to `dnb_ref_stats.json` — you MUST
   say so in your return (it's mastering to a DnB target), and offer to build one:
   `$MPY $S/build_reference.py "FOLDER_OF_<genre>_REFS" --out <slug>_ref_stats.json` then re-run.

## THE LOOP (primary path — run this first, it is usually enough)
```bash
# 0. resolve GENRE (Step 0) -> $STATS = the genre-matched stats file
# 1. tail-trim first if the raw has a noise/diffusion tail (RMS-scan; trim+fade, do NOT denoise)
# 2. run the autonomous loop: start minimal -> grade -> nudge only failing knob -> until PASS
$MPY $S/auto_master_loop.py "TRACK.wav" --out "OUT/master.wav" --stats $STATS --target-lufs -14 --max-iter 12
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
Output is **FLAC + MP3 only** — no `_MASTERED.wav` deliverable (`OUT/master.wav` is an intermediate).
```bash
$MPY -c "import subprocess; subprocess.run(['ffmpeg','-i','OUT/master.wav','-c:a','flac','-compression_level','8','<track>_MASTERED.flac','-y','-loglevel','error'])"
$MPY -c "import subprocess; subprocess.run(['ffmpeg','-i','OUT/master.wav','-c:a','libmp3lame','-b:a','320k','<track>_MASTERED.mp3','-y','-loglevel','error'])"
```
Write a `_MASTER_NOTES.md` (final flag string + the grade verdict + per-gate numbers) and delete
intermediates (including `OUT/master.wav`). Return: the PASS verdict, the recipe, the gate table,
and any honest flag.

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

## Per-genre envelope (pick the right reference — see Step 0)
Resolve genre in Step 0, then pass the matched stats file via `--stats` to BOTH `auto_master_loop.py`
and `master_grade.py`. Available references (`Mastering/scripts/*_ref_stats.json`):
- **techno / progressive house → `--stats techno_ref_stats.json`** (`--ref techno_ref_curve.npy`; built
  from 60 Progressive Collection masters, n=60: bass ~+19 over mid, dark top air ~−16 — do NOT chase
  DnB sub/air on these; the loop correctly accepts big bass + the woody knock as genre-normal).
- **`liquid_dnb_male_pendulum` → `--stats dnb_ref_stats_pendulum.json`** (LOSSLESS Pendulum *In Silico*,
  n=12 — bass up to +19.8, air −15.1 [−17.9..−12.6], tight harsh ceilings woody ≤6/airharsh ≤1.1).
- **other DnB / unknown → `dnb_ref_stats.json`** (v2-LoRA's 20 modern training tracks; carries vocal_ratio/
  punch/width/noise; air mean-pulled, lossless Maduk *Satellites* anchor confirms it).
Don't have one for the genre? `detect_genre.py` says so + falls back to DnB. Build a real one:
`$MPY $S/build_reference.py "FOLDER_OF_REFS" --out <slug>_ref_stats.json [--subset heavy --jobs N]`
(parallel; writes `<slug>_ref_curve.npy` too) then re-grade.

## Don'ts
- Don't ask for a human ear-pick — converge to the grader PASS. (Surface a BEST-EFFORT only when a
  generation-floor gate genuinely can't be fixed.)
- Don't heavy-master to chase a number the corpus says is NORMAL (the woody knock, big bass).
- Don't master on top of an already-mastered file — start from the raw `_master.wav`.
- Don't denoise a noise *tail* — trim+fade it.
