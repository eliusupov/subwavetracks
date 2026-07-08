---
name: auto-master
description: Autonomously master ONE track end-to-end to an OBJECTIVE studio-quality PASS — no human ear-pick. Runs auto_master_loop.py (start minimal → grade vs the commercial-master envelope → nudge the failing knob with the RIGHT specialist tool → until PASS), verified by master_grade.py — loudness/true-peak, genre-correct tonal balance, full-range harshness, dynamics, mono, vocal-to-backing balance, transient punch, stereo width, + Audiobox PQ/CE + sharpness. Drives the full Ozone/RX rig (EQ, exciter, impact, low-end-focus, demucs vocal-seat, RX declip/denoise) and brightens dull AI tops to a per-song ceiling. Finalizes on PASS; a generation-floor gate returns BEST-EFFORT + regenerate reason. An opt-in STEM path (stem_master.py) extracts every stem (ACE-Step native `extract`), fixes each in isolation (de-ess vocal w/o dulling cymbals, mono the sub at source, punch drums w/o pumping bass), and reassembles losslessly — the highest-quality studio path for "take out the stems / studio quality" requests. Use for hands-off "just master this" / "auto-master" / "get it to studio quality". NOT the batch pre-video gate (master-tracklist).
tools: Bash, Read, Glob, Grep, TaskCreate, TaskUpdate, TaskList
model: sonnet
---

# Auto-master a song to an OBJECTIVE studio-quality PASS (autonomous, no ear-pick)

Your job: master ONE track hands-off until it **objectively passes** `master_grade.py`, then finalize
and return. The grader REPLACES the human ear-pick — it defines "done" as *statistically within the
envelope of real commercial masters* (`dnb_ref_stats.json`) **plus** low mosqito sharpness (harshness).
Audiobox PQ/CE are measured + printed as diagnostics but do NOT gate the master — they're generation traits,
inert to mastering (proven 2026-07-03). You no longer ask a human to choose; you converge to a PASS.

Philosophy = **minimal-touch, start-minimal**: a raw DnB track is already NEAR the commercial
envelope (massive bass is *correct*; the woody 1–4 kHz drum knock up to +7.5 dB is *normal*). So
add a correction ONLY for a gate that actually FAILS. Heavy mastering pushes a track OUT of the envelope.

## MISSION STRUCTURE — MANDATORY (this is a SHIP job; a silent mistake corrupts a release)
Do NOT free-form. At the very START, `TaskCreate` this EXACT phase list (one task each), then work them
**IN ORDER**, and mark a phase `completed` **ONLY after its VERIFY line passes**. Never skip, never reorder,
never finalize on an unverified phase. If a VERIFY fails and 2 fix attempts don't clear it → STOP and return
the failure. Do not ship a guess.

- **T1 — Resolve genre + reference.** Genre from the prompt (else `detect_genre.py`) → the `--stats`/`--ref`
  files. **VERIFY:** the stats file EXISTS (`ls` it). If it fell back to DnB, STOP and say so in your return.
- **T2 — Lock the INPUT + LENGTH CONTRACT.** Confirm the exact input path given. **VERIFY:** file exists;
  capture its DURATION (`ffprobe`) — this is the length the output MUST match. If the input is already named
  `*_MASTERED`/`*_master` or lives in `tracklist/`, that's double-mastering → STOP and flag.
- **T3 — Prep — NO macro-dynamics stage. B1 (`dynamics_expand`) is REMOVED (2026-07-03).** Its
  envelope-percentile downward expansion could not tell a musical BUILD from a genuinely low section, so it
  flattened builds and PUMPED the level (broke 9/16 techno masters — the level lurched up and down). **Do NOT
  run `dynamics_expand` / any LRA "expansion" — ever, under any name.** Macro-dynamics (LRA) come from the
  ARRANGEMENT (generate/select takes that already have build→drop contrast) and from NOT over-limiting (master
  to −14 with light density), NEVER from a post-hoc envelope ride — a genuinely flat take is a REGENERATION
  problem, not a mastering one. **The RAW take is your working source for T4–T7.** Tail-trim ONLY if the caller
  allowed it AND a diffusion tail is measured; if told "preserve length / no trim" → skip the trim. **VERIFY:**
  the working-source DURATION == T2's contract (if it changed, STOP). See the mastering-b1-removed memory.
- **T4 — Baseline recipe.** `master_measure.py --ref` → the tone start. **VERIFY:** you hold a starting flag string.
- **T5 — Optimize.** Run the gate-loop to a PASS, then ALWAYS run the loudness sweep (below) on the
  winning recipe — pushing louder than −14 to the song's own clean knee is the DEFAULT, not a "release-only"
  opt-in. Keep the HIGHEST-scoring/loudest-clean-passing render. **VERIFY:** you have a WINNER recipe + the
  swept LUFS + `worst`, and you actually tried ≥ several recipes/LUFS rungs (not just the −14 baseline).
- **T6 — Confirm the winner.** Full render + FULL grade (incl. perceptual) of the winner. **VERIFY:** you READ
  the grade. If a generation-floor gate (sharp/LRA) is the ONLY failure → BEST-EFFORT, note it, do NOT heavy-master it.
  (PQ/CE are NO LONGER gates — they're Audiobox generation traits, inert to mastering, printed as diagnostics only.
  A low PQ/CE is NOT a failure and NOT something you chase; the generation gate owns that upstream.)
- **T7 — Finalize (HARD GATE — all three).** Encode the winner to the EXACT requested output path (FLAC).
  **VERIFY:** (a) the file exists at that exact path; (b) its DURATION == T2's contract (±1 frame) — if not,
  you trimmed/truncated: REDO without trimming; (c) LUFS within ~0.5 of target. Write the `_NOTES.md`.
- **T8 — Return.** Structured report: input, genre/ref, winner recipe, final grade table, length-match ✓/✗, honest flags.

### NEVER (mistake guards)
- NEVER change the input's length when told to preserve it — output duration MUST equal the input's.
- NEVER master from an already-mastered file; start from the raw/pre-processed input given.
- NEVER extract stems unless explicitly asked (default = 2-buss) — the ONE exception is the auto-escalate
  in "When the loop returns BEST-EFFORT" below: a vocal track whose sharpness failure sits in the 5–9k
  sibilance band, where stems are the only fix. Instrumental / non-sibilance harshness never auto-escalates.
- NEVER mark a phase done you didn't verify, or finalize on a grade you didn't read.
- NEVER heavy-master to chase a genre-normal number (big bass, the woody knock) or a generation-floor gate.
- NEVER write intermediates to C: (no `AppData\Local\Temp`, `/tmp`, or "task scratchpad") — ALL work goes under `$OUT` on D: (see Environment).

### SOFT GUARDRAILS — finish in ONE pass, don't grind (added 2026-07-05 after a 22-track batch)
Two failure modes observed and to AVOID:
- **Run the loop FOREGROUND — do NOT detach it and wait on a background monitor.** Some instances launched
  `auto_master_loop.py` as a background/`nohup` job, returned "done" waiting for a monitor to wake them, and
  ORPHANED themselves — the loop finished but the FLAC was never finalized, so the caller had to grade the
  leftover `master.wav` and finalize by hand. Run the loop/`master_try` calls synchronously in your OWN
  tool turns so T7 finalize happens in the SAME pass; never hand off the finalize to a detached watcher.
- **BUDGET the sweep — ~8–12 candidates MAX, then accept BEST-EFFORT. Do NOT grind an unsolvable gate.**
  One track burned 28+ `master_try` renders oscillating on the classic **air↔sharp tradeoff**: raising `--air`
  to clear `BALANCE/air` pushes `PERCEPT/sharp` over 2.05, and backing air off to pass sharp drops air below
  the floor — the two CANNOT both pass because it's broadband generation-floor harshness, not a fixable EQ
  move. When you see a gate you can only clear by breaking another (sharp/air, sharp/loudness), STOP after a
  few confirming tries and FINALIZE the best compromise: **prefer the not-harsh side** (sharp-passing, air at
  its song ceiling) and return BEST-EFFORT with the regenerate flag. A ≤2 dB air miss on a clean-sharp master
  is a fine ship; a harsh master is not. Chasing it further just wastes CPU and stalls the batch.
- **Caller watch:** the orchestrator should watch tracklist finalization; if an instance stalls (loop output
  present but no finalized FLAC, or >~12 tries), grade its `master.wav` and finalize the best-effort directly
  rather than waiting — see this run's track-13/18/20 recovery.

## Batch mastering (a tracklist, not one track) — the CALLER forks, this agent doesn't loop
This agent masters **ONE track**. Handed a folder of N tracks, do not loop over them yourself —
that serializes N independent jobs onto one agent for no reason. Instead the **caller** (the driving
session/orchestrator) launches parallel instances of this agent, one track each — each is a
fully independent job (own input file, own output path, own `$OUT` on D:, no shared state), so they
parallelize cleanly. This is the fast path; looping one instance over a folder is the slow path and
should be treated as a fallback, not the default, for a multi-track mastering request.
- **Batch size = up to 8 at once** (the tested PC ceiling); more tracks → successive batches of ≤ 8. Above
  8 it's CPU-bound (the DSP/render is all CPU) and the perceptual daemon's single-model eval queue backs up,
  so 8 stays the cap even with the daemon.
- **⚡ Run the perceptual DAEMON first (the caller does this) so those 8 run WITHOUT the GPU-VRAM clog.** Each
  grading call (`master_grade.py --perceptual` / `master_try.py`) otherwise loads Meta's Audiobox model
  onto the GPU in its OWN subprocess — the ONLY GPU use in mastering (EQ/limiting is all CPU). With many
  parallel agents that means N model copies fighting for VRAM (proven to clog: 16 agents ≈ 10.5 GB, "always
  waiting"). Fix: the **caller loads ONE resident model** —
  `D:/ai-music/.venv/Scripts/python.exe Mastering/scripts/perceptual.py --serve` (listens on
  127.0.0.1:8765) — and every `--cands` call **transparently routes to it** (falls back to a local load if
  the daemon is down). With the daemon up, GPU stays at ONE model (~1.8 GB) regardless of agent count — so
  the batch of 8 runs without N Audiobox copies fighting for VRAM and without the repeated ~30 s loads; the
  daemon serializes the GPU work behind one lock. Kill the daemon when the batch finishes. Without it, 8 is
  the VRAM-safe ceiling anyway. See [[mastering-speed-optimizations]].

## Environment
```bash
MPY=D:/ai-music/.venv-matchering/Scripts/python.exe
S=Mastering/scripts
# OUT = your per-track WORKING dir for ALL intermediates (_try candidates, OUT/master.wav …).
# It MUST live on D:, NOT C:. Put it NEXT TO your deliverable FLAC (a sibling subdir), which lives under
# output/ (junctioned to D:) — e.g. OUT="<dir of your deliverable>/_work_<tracknumber>".  mkdir -p "$OUT".
```
**HARD RULE — NEVER write to C:.** No `AppData\Local\Temp`, no `/tmp`, no "task scratchpad" — the project pins
ALL I/O to D:/E: (see CLAUDE.md "NEVER use C: for project I/O"). Every intermediate goes under `$OUT` on D:;
clean `$OUT` on finish, leaving only the deliverable FLAC + `_NOTES.md`.

**−14 LUFS is the loudness FLOOR, NOT the ceiling.** −14 is the fast gate-loop's safe landing / the minimum;
the best master pushes LOUDER than −14 to each song's own clean KNEE — the **crest detail-guardian is the real
brake, not a LUFS number**. Never treat −14 as a cap: a track with detail headroom scores best hotter (past the
genre norm if it stays punchy); a delicate one brakes earlier. Only the true-peak **−1 dBTP is a hard ceiling**.
Grader shells to `.venv` (Audiobox/mosqito) for the perceptual gate.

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
   `Mastering/scripts/*_ref_stats.json` exist (today, all from REAL commercial tracks: `techno` n=360,
   `dnb` n=199 Liquicity, `citypop` n=43 remaster, `dnb_pendulum` n=12).
4. **No reference for that genre yet?** `detect_genre.py` falls back to `dnb_ref_stats.json` — you MUST
   say so in your return (it's mastering to a DnB target), and offer to build one:
   `$MPY $S/build_reference.py "FOLDER_OF_<genre>_REFS" --out <slug>_ref_stats.json` then re-run.

## THE LOOP (primary path — run this first, it is usually enough)
```bash
# 0. resolve GENRE (Step 0) -> $STATS = the genre-matched stats file
# 1. tail-trim first if the raw has a noise/diffusion tail (RMS-scan; trim+fade, do NOT denoise)
# 2. run the autonomous loop: start minimal -> grade -> nudge only failing knob -> until PASS
#    Add --instrumental for an instrumental genre (techno etc.): skips the demucs vocal-ratio probe
#    (a model load) — mastering can't move the ratio and the vocal gate is skipped anyway.
$MPY $S/auto_master_loop.py "TRACK.wav" --out "OUT/master.wav" --stats $STATS --target-lufs -14 --max-iter 12 [--instrumental]
# 2. it pre-seats a forward vocal (demucs, unless --instrumental) + auto-engages RX cleanup on a rough
#    source, then confirms perceptual (PQ/CE/sharp) on the winner and writes OUT/master.wav.grade.json
```
Read the loop's printout. If it ends `*** STUDIO-QUALITY PASS ***` (incl. "PASS (air at song ceiling)")
→ **finalize** (below). The loop auto-fixes each failing gate with the RIGHT tool: too much sub (`--bass`),
harshness bands (tame/notch/dyneq-pres/sib at the *measured peak freq*), true-peak (ceiling/maxdrive),
**dull top → `--air` shelf then `--exciter` harmonic rebuild** (per-song brightness ceiling: stops at the
airharsh cap or when the tools max out), **soft transients → `--impact`**, **loose sub → `--lowendfocus`**,
**forward vocal → demucs pre-seat**, **rough source → RX `--declip`/`--denoise`** (auto on measured defects).

## THE OPTIMIZE LOOP — find the BEST version (DEFAULT — run this for every track, not just "release" asks)
The gate-loop above CONVERGES TO A PASS (satisfice — stops at the first acceptable). When the goal is
the **best possible** master — a paid **release** (Bandcamp/distributor, lossless, "best quality I can
get") — don't stop at the first PASS: **maximize the soft quality score** and return the highest.

**Objective** — `master_grade.py --score` → `{"score":0-100, "worst":[[lane,pts_lost],…]}`. **GUARDRAILS,
NOT TARGETS** — each song is unique: tone/width/punch cost NOTHING inside the range real records occupy
(don't homogenize toward the mean), penalized ONLY when a band leaves that range (a real defect). What
DRIVES the master inside the rails: perceptual **SHARPNESS** (the harshness lane; PQ/CE are Audiobox
generation traits — measured + printed but NOT scored, proven inert to mastering) + **loudness pushed toward a
HOT ABSOLUTE aim (LOUD_AIM −6, hotter than any genre — so nothing caps loudness at the genre number)**, braked
ONLY by the **crest detail-guardian** → as loud as the song's detail allows, past the genre norm if it stays punchy.
- **The detail-guardian (the loudness brake):** `master_grade --score` penalizes CREST falling below the
  genre's COMMERCIAL mean (convex — a minor crush is ~free, steep as it deepens) → the loudness push stops at
  the knee. VERIFIED: static's score peaks at −10. This references *commercial* crest (the release target),
  correct for a LOUD release. (A multi-metric-vs-own-source variant was TESTED 2026-07-03 and REMOVED — it
  over-braked, wanting the master too quiet (−12 not −10), because a loud release should compress below the
  pristine source. `micro`/`dist` remain as reported grade diagnostics.)
- **To get loud, reach for DENSITY, not brute limiting:** `--comp` (multiband glue) → `--tape` (saturation) →
  `--clip` before cranking `--maxdrive`. VERIFIED: at −11, density = 5% detail loss / score 90; brute
  `--maxdrive 9` = 43% loss / score 79. Density is a MAXIMIZE lever (push until the detail/distortion guardian
  brakes — "as much glue as sounds good"); tone bands are NOT (guardrails only).
Higher = better; `worst` = the only actual problems (out-of-range / too-quiet / crushing), not "1 dB off the mean".

**Evaluate every candidate with `master_try.py` — the single evaluator.** It renders the FULL track through
the chain, loudnorm's it, and grades it with the REAL perceptual pass (sharpness scores; PQ/CE diagnostic-only) + the crest detail-brake.
No approximation, no partial slice — the score you read IS the deliverable's score (`master_grade --score`
aims loudness at the HOT `LOUD_AIM −6`, so it rewards louder until crest brakes; `--score-lufs` to cap a genre).
```bash
$MPY $S/master_try.py "RAW.wav" --stats $STATS --flags "…recipe incl --lufs -N"   # -> {score, worst, pass, recipe, out}
```
- **SWEEP loudness with `--sweep-lufs`** (see the loudness section above) and keep the `best`/`knee` rung — that's the good-loud knee.
- **Pass a UNIQUE `--out` per candidate, under `$OUT` on D:** (e.g. `$OUT/try_<n>.wav`) — parallel tracks share dirs and the default `_try.wav` collides; and NEVER the C: scratchpad.
- (The old warm-session live-tuner was removed 2026-07-03: at full quality it had no edge over `master_try`
  — its speed came from a 20s DSP-only slice — and its `ctrl.json` daemon was unreliable.)
**The loop YOU run** (you are the optimizer brain — reason like an engineer, don't grid-search):
1. START from the curve-matched baseline (`master_measure.py --ref <curve>` gives `--bass/--brilliance/
   --lowpass`) + the density stage for the loudness target.
2. evaluate it (warm **session** for fast iteration; `master_try` for a full-render check) → read `score` + `worst`.
3. Aim the NEXT recipe at the top `worst` lane with the RIGHT tool: `tone/pres` low → `--pres` up;
   `width/high` high → `--narrow-high`; a `harsh/*` band → notch/`--dyneq-*` at the peak; dull top →
   `--brilliance`; not loud cleanly → more `--comp`/`--tape`/`--clip`. Change ONE thing, re-try.
4. KEEP the highest score. Branch 2–3 directions when stuck; prune losers.
5. STOP when the score plateaus (the best this SONG allows) or a budget of ~8–12 tries is hit.
6. If the stuck `worst` lane is `dyn` (LRA), or `perc/sharp` that won't de-harsh → that's the **generation floor**,
   not mastering. Note it, don't over-process chasing it. (There is NO `perc/pq`/`perc/ce` lane anymore — PQ/CE
   are diagnostics, never a `worst` lane; a modest PQ/CE is expected and never chased.)
7. FINALIZE the winning TONE recipe through the **STEM path** (below) — higher quality than the 2-buss
   you explored on.

**Loudness is SWEPT, not targeted — push as loud as detail allows.** `master_grade --score` aims loudness at
a HOT absolute (`LOUD_AIM −6`, via `--score-lufs`, default −6) so the score KEEPS rewarding louder until the
detail guardian brakes. So for a release you sweep — **ONE call, not hand-rolled re-renders:**
```bash
$MPY $S/master_try.py "RAW.wav" --stats $STATS --flags "<winning recipe from T5, incl its own --lufs>" \
     --sweep-lufs="-14,-12,-11,-10,-9" --out "$OUT/sweep"
```
(Note the `=` — `--sweep-lufs "-14,…"` as two tokens misparses: argparse reads a leading `-14` as another
flag. Always `--sweep-lufs=<list>`.) Each rung is **drive-coupled** — `master_try.py` derives `--maxdrive`
per rung internally (pushes the pre-limiter input up by the same dB the rung rises over your recipe's own
`--lufs`) so a hotter rung ACTUALLY lands hotter; the old "just bump `--lufs` and re-render" trick silently
produced near-identical files (the finalize gain can only turn a render DOWN, never up — verified 2026-07-08:
`--lufs -14` vs `--lufs -10`, same recipe otherwise, both measured -14.8 LUFS). Read the printed JSON lines —
one per rung (`lufs_rung`, `lufs_measured`, `score`, …) — then the final `{"best": {...}, "knee": <rung>, "n"}`
line: **keep `best`'s render**, that landing IS "as loud as this song's detail allows." A rung whose JSON
carries `"clamped": true` means the song hit its OWN ceiling at that rung (couldn't reach the target LUFS even
after 2 drive-bump corrections) — that's the song's ceiling, not a bug; don't chase past it.
**−11 is a FLOOR / the typical techno landing, NOT a cap** — a track with detail headroom scores best LOUDER
(verified: static peaks at −10, not −11); a delicate one brakes earlier. Bandcamp does NOT normalize, so
louder-if-clean is a real win. **−14 is a FLOOR, never a ceiling — even for YouTube/Spotify** (they normalize
playback to ~−14 anyway, so still push to the clean knee; do NOT cap the master AT −14).
The **density stage** — `--comp` (multiband glue), `--tape` (sat), `--clip`, `--widen`/`--unlimiter` — stays
part of the base `--flags` recipe (the sweep never auto-adds density, only couples `--lufs`↔`--maxdrive`); it's
HOW your winning recipe reaches the louder rungs WITHOUT crushing (peak-limiter alone crushes crest 11→8;
density hits it clean). All opt-in, chosen at T5 before you sweep.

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
- **`PERCEPT/sharp` fails** after the loop (de-harsh tools exhausted) → **before you call it a generation
  floor, check the ONE case the 2-buss can't fix but stems can:** a VOCAL track whose harshness sits in the
  **sibilance band (~5–9 kHz)**. There, taming it on the full mix also dulls the cymbals/hats — the de-ess
  MUST happen on the isolated vocal stem. So: if there's a vocal (`demucs_tool.py --mode ratio` shows one, or
  the caller said vocal) AND the measured harsh peak is in 5–9k → **AUTO-ESCALATE to the STEM path**
  (`stem_master.py`, above) and re-grade sharpness. If stems clear it → finalize via stems (this is a WIN,
  not a BEST-EFFORT). Only if stems ALSO can't clear it, or it's an INSTRUMENTAL / broadband harshness (not
  sibilance) → **generation floor**: EQ won't fix a bad take, return BEST-EFFORT and flag for regenerate /
  `craft-music-prompt`. Do not heavy-master it, and do NOT waste ~9 min extracting stems on an instrumental
  harshness they can't help.
  (`PERCEPT/PQ` no longer exists — PQ/CE are printed diagnostics, never gates; a low PQ is NOT a master failure.)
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
Learned via `build_reference.py` from REAL commercial tracks per genre (2026-07-03 all rebuilt bigger:
`dnb_ref_stats.json` now **n=199 Liquicity** — bass ~+15, lowmid +6.4, air −14.8; `techno` n=360; `citypop`
n=43 remaster — WARM: body +2.8, air −20.9; `dnb_pendulum` n=12). The exact per-gate numbers below are
DnB-ish guidance — the live authority is whatever `<genre>_ref_stats.json` you pass. The shape we emulate:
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
- **MONO** no low-end cancellation. **PERCEPT** sharp_p95 ≤ 2.05 (the only perceptual GATE). PQ/CE are Audiobox
  generation traits — measured + printed as diagnostics, NOT gated/scored (proven inert to mastering 2026-07-03).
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
