# The by-ear tuning process

How we master one song: **measure → auto-baseline → fine-tune by ear, one knob at a time.**
This is song-specific mastering (not a preset) — every move comes from something heard.

> **Operate as a master mastering engineer, not a knob-twiddler.** Diagnose before touching;
> make the fewest/smallest moves that get there (less is more); serve the song + genre target
> (ear leads, meter only confirms); tell a mastering problem from a generation problem (regenerate,
> don't heavy-master a bad take); protect dynamics/punch/headroom (limiter last, never over-limit);
> move in small reversible steps and be decisive about the lock point. The procedure below is *how*
> a master works; that judgment is *which* move to pick each round. (user rule 2026-06-26)

## Step 1 — Auto-baseline (gets ~80% there with zero ears)
```bash
MPY=D:/ai-music/.venv-matchering/Scripts/python.exe
$MPY src/music_channel/mastering/master_measure.py "track.wav" --render "track_BASELINE.wav"
```
`master_measure.py` measures the track's tonal balance, compares it to the DnB reference
curve, and renders a starting master with sane per-band EQ already dialed in. Listen to the
baseline — it's the starting point, not the finish.

**It also prints a FULL-RANGE HARSHNESS SCAN (2026-06-26) — read it, look for harshness at ALL
ranges.** Per-range resonance prominence (woody/low-mid 0.8–2k · bite 2–4k · presence 4–6k · sizzle
6–9k · air 9–14k) with the **exact peak frequency + the fixing tool** for each, and the **worst
resonance to treat FIRST**. The old single `harsh prominence` started at 2.2 kHz and was BLIND to the
woody 1–4 kHz "stick on wood" knock; the scan catches it (validated: +2.6 dB @ 1510 Hz the aggregate
missed). Run it on the raw track AND re-run on intermediate renders to confirm a move hit the right
band. Narrow EQ cut goes AT the printed peak freq (`--umidfreq`/`--midfreq`/`--sibfreq` retune a bell onto it).

## Step 2 — Fine-tune by ear with the rig
Every band + dynamics is one CLI flag on `ozone_tune.py`. Each round = change one thing,
re-render, listen.
```bash
$MPY src/music_channel/mastering/ozone_tune.py "track.wav" "track_r1.wav" \
  --hpf 30 --mud -4 --mid 4 --umid -2.5 --pres -1.5 --sib -5 --air 2 \
  --tame 0 --transient 3.6 --maxdrive 1 --lufs -14
```

### The full knob/band map
| knob | band | controls | typical |
|---|---|---|---|
| `--hpf` | rumble | sub-rumble cut | 30 |
| `--bass N --bassfreq F` | 60–120 Hz | low-shelf weight | low-shelf |
| `--mud N --mudfreq F` | 200–400 Hz | **boom / mud** (cut) | −2 to −6 |
| `--mid N --midfreq F` | ~900 Hz | **body / warmth** — un-buries vocals/leads | 0 to +4 |
| `--umid N --umidfreq F` | ~2 kHz | **harsh upper-mid** (the nasal/scream zone, cut) | −2 to −4 |
| `--pres N --presfreq F` | ~3.5 kHz | **presence / vocal forwardness / edge** | ±2 |
| `--sib N --sibfreq F` | ~6.5 kHz | **de-ess** vocal sibilance (cut) | −3 to −6 |
| `--air N` | 10 kHz+ shelf | sparkle / openness | 0 to +3 |
| `--stab N` `--tame 0/1` | — | Stabilizer tonal-even; **tame-transients OFF preserves punch** | 55 / 0 |
| `--shaper N --shaper-mode` | — | Spectral Shaper dynamic harshness tamer | 35 / Medium |
| `--transient N` | — | **PUNCH** (Maximizer transient shaping) | 0–6 |
| `--maxdrive N --ceiling N` | — | limiter drive / true-peak ceiling | 1–3 / −1 |
| `--lufs N` | — | integrated loudness | −14 |

The script prints a `sub / low-mid / pres / air / harsh` fingerprint each run — use it to
sanity-check, but **the ear is the judge.**

### ⭐ FINE NUDGES — small single-knob steps, more rounds (user rule, 2026-06-26)
The user prefers **small, one-knob nudges** over big corrective passes — more iterations is fine,
accuracy is the goal. **Do NOT bundle several bands into one "tilt fix" round** (even when the
measurement *and* the ear agree on the direction, and even on the first round off a no-EQ base).
Each round: pick the **single** region the ear flags as most off, move **one knob by one fine step**,
re-render, re-ask. **INFER the step size, bias SMALL — don't follow a fixed table (user rule
2026-06-26).** Choose the smallest step that could plausibly move the flagged region, from (a) how
audible the knob is per unit and (b) how far off the region is; **when unsure, go smaller** (a
too-small nudge costs one round, a too-big one overshoots and loses the bracket). Sensitivity guides
the size: `--air` high-shelf and `--shaper` move the whole top fast → tiny steps; EQ bells + `--transient`
→ small steps. Past-session reference points (EXAMPLES, not rules): air ~0.5 (+1.5 was "a lot"),
shaper ~2 (+5 killed the air), bells ~1–1.5 dB — order-of-magnitude only, infer per track.
**Example:** "a tiny bit more air" → start at +0.5 dB (not +1.5), render, re-ask; still dull → +0.5
again. Two small rounds that land beat one big one that overshoots into hissy. The auto-baseline EQ
string is the ~80% start; from there nudge ONE band at a time — never re-apply the whole baseline
delta as a single round. Cutting the dominant problem
(e.g. boom) often improves correlated regions (boxy mids, buried vocal) as a side effect — re-judge
before touching them.

## Step 3 — The question loop (ask the FULL set every round, multi-picker)
**Ask ALL six region questions every round — NEVER skip, neglect or shortcut a section; treat all
six EQUALLY and re-VERIFY every one every round (user rule, hardened 2026-06-26).** This is the #1
repeated failure (Highs/Punch skipped twice). You MUST send **both pickers** every round and not
render the next round until both are answered — if a picker is unanswered, STOP and ask it. **No
section is ever "locked and done" mid-session — re-ask it every round** (a fixed region can drift
when a later move shifts the balance: a transient bump re-exposes the kick low end, more body
re-introduces harshness; re-confirmation IS the verification). Ask all six even when five read
"right." **Every session STARTS with the complete six-region set** — no abbreviation on round one.
`AskUserQuestion` max 4/call, so **split across two pickers (a third for a clarify follow-up)**;
never drop a region to fit one picker. Plain-language choices (the user prefers selections).
**Each OPTION states what picking it will DO + how it'll sound** (the action + its sonic result),
not just a fault label — the choice itself teaches.

The six regions to cover each round:
1. **OVERALL** — lock / too harsh-bright / too dark-dull / too boomy-heavy
2. **LOWS** — sub + bass weight: right / thin / boomy
3. **MIDS / BODY** — warmth, leads-vocals buried: right / buried-thin / boxy-honky
4. **VOCAL** — the lead voice itself: sits well / harsh-sibilant / dull-buried
5. **HIGHS** — air/sparkle/hats above the voice: right / dull-closed / harsh-hissy
6. **PUNCH** — kick/snare hit: right / lacks-punch / too-punchy

Suggested split: **Picker 1** = Overall · Lows · Mids · Vocal; **Picker 2** = Highs · Punch;
**Picker 3** (optional) = a single "what's the X you flagged" clarify question.

**Each question must TEACH, not just ask** (user preference, 2026-06-25). Include in plain language:
(1) **what it is** — band/role; (2) **what to listen for** — the cue; (3) **TARGET** — what it
should sound like when right (the goal, not just the fault). Per-region targets:
- AIR (~10kHz+ sparkle) → open/expensive, never glassy/hissy/fatiguing
- SHAPER (dynamic harsh-edge tamer) → smooth peaks, controlled but still breathing (not flattened)
- VOCAL (~3.5kHz presence) → clearly on top, forward & intelligible, not edgy/spitty or recessed
- PUNCH (kick/snare transient) → solid & snappy, feel the impact, not clicky/spiky
- LOWS (sub+bass) → full & powerful, not thin, not boomy/masking
- MIDS (~900Hz body) → warm & present, not hollow, not boxy/honky
- OVERALL → say it plainly: "nothing sticks out — bass, voice, and cymbals all in proportion, and
  you could listen loud for a while without wanting to turn it down. Bad = it leans one way: too
  bright/harsh (tiring), too dark/muffled (dull), or too bass-heavy (boomy)." Give this concrete
  good-vs-bad picture, never just the word "tilt."

INFER the granular bands from the answers:
- **"Boomy / muddy"** → deepen `--mud` (and/or tighten/mono sub)
- **"Thin / weak"** → ease `--mud`, add `--bass`
- **"Vocals/leads buried"** → raise `--mid` body (+ a touch of `--pres`)
- **"Boxy / honky / too forward"** → cut `--mid` / `--umid`
- **"Harsh / bright / fatiguing"** → cut `--umid` + ease `--air`/`--pres`; if the harsh is
  **structural** (EQ cuts don't move the `harsh` fingerprint number) → push `--shaper` up
  (Spectral Shaper = the dynamic harshness tamer; 35 default → 50–60 catches a baked-in bite)
- **"Vocals harsh / sibilant"** → cut `--pres` + deepen `--sib` de-ess
- **"Dull / dark"** → raise `--air` (+ `--pres`)
- **"Lacks punch / flat"** → `--tame 0`, raise `--transient`, lower `--maxdrive`
- **"Too punchy / spiky"** → lower `--transient`, or ease `--maxdrive`

## Track moves as TASKS + verify each was the right call (user rule 2026-06-26)
Capture every flagged region / requested move as a task (`TaskCreate`) so nothing is silently
dropped (punch got forgotten twice before this rule). One task per pending move; mark `in_progress`
when rendering that round, `completed` ONLY after it's verified. Fix one move per round in priority
order — never let a queued move fall off because you moved on.

**Every nudge must be VERIFIABLE as the right move — rendering ≠ done.** Confirm two ways: (1) **ear
= authority** — the next-round judgment on that region must improve toward target ("boomy"→"right");
if it didn't help or overshot, the move was WRONG → revert/bisect, don't bank it; (2) **meter =
confirm** — the fingerprint moves the expected way (cut boom → low-mid drops, add air → air rises,
tame harsh → `harsh` falls). Complete the task only when ear hits target AND the move is the reason.
A reversed move brackets the bisection; it's logged, not lost.

## Watch-out: lows settling shifts mids
Once lows go from "boomy" to "about right," the perceived mid balance shifts — a `--mid` value
that felt right with heavy lows will now feel boxy (the low-end was masking the hollowness).
**Recalibrate `--mid` after lows lock.** Typically step down 0.5–1 dB.

## Watch-out: hollow mids → perceived brightness trap
If "still harsh/bright" persists but highs individually read "about right," stop cutting the
top — instead **push `--mid` up 2–3 dB**. Hollow body makes the top feel relatively too loud
even if absolute air levels are fine. Filling the mids recalibrates the perception; the top
often self-corrects or needs only a small ease after.

## White noise — DIAGNOSE LOCATION FIRST
Before reaching for denoise, find WHERE the hiss is (RMS-over-time scan). Three cases:
1. **Noise TAIL after music ends** (most common — diffusion outro floor, music → ~−60 dBFS for the
   last few seconds) → **trim + fade, NOT denoise**: `ffmpeg -i raw.wav -af "afade=t=out:st=<end-0.2>:d=0.7" -t <end+0.5> -c:a pcm_s24le trimmed.wav` then master the trimmed source. (2026-06-25: pendulum "white noise" was a −60 dBFS tail 190.5–195s; trim fixed it, denoise only hurt the music.) Same for an intro floor.
2. **Steady floor UNDER the music** (audible in quiet breakdowns) → `--denoise` is right (below).
3. **Entangled** (even `--denoise 1` strips detail) → regenerate, don't denoise.

## Denoising (separable hiss floor under the music)
For a genuine steady floor sitting *under* the music, add `--denoise N`
(RX 11 Spectral De-noise) to any ozone_tune.py render — runs first, before EQ and Ozone.
**Scale: 1–4 = music range (START AT 2), 6 = audible detail loss, 8–12 = RX dialogue zone (strips
music), 15+ = aggressive.** ⚠️ Calibrated by ear (2026-06-25): `--denoise 12` stripped "tons of
detail" and even 6 was "a lot" — RX's internal default-12 is built for dialogue/field recordings,
not music. **For music masters start at 2, stay in 1–4, climb only if hiss survives.** The
reduction is broadband, so every dB pulls air/reverb-tails/texture out with the noise. Recommended
amount = the gentlest setting that clears the audible hiss, nothing more.
`--denoise-thresh T` (−6 to +6): **raise to +2/+3 to protect detail** — better lever than cranking
the amount (more reduction + higher threshold = clean hiss, spare detail). Automatic mode, no
manual profile. Only use when hiss is actually audible.

⚠️ **When denoise CAN'T help:** if even `--denoise 1` removes detail, the noise is **entangled
diffusion texture** (shares the spectrum with the music), not a separable floor — STOP, denoise is
the wrong tool. "Polish not repair": fix at generation (regenerate / craft-music-prompt), lock the
no-denoise version, treat the hiss as the generation floor. Denoise only works on a *separable*
floor (steady hiss below the music, audible in quiet intros). Confirmed 2026-06-25 (pendulum lost
detail at every setting down to 1 → entangled → don't denoise).

## Stubborn brightness toolkit (escalate in order)
When the user keeps saying "still harsh/bright" despite EQ cuts on `--umid`, `--pres`, `--air`:

1. **`--shaper-mode Heavy`** — first escalation, zero cost. Switch from default `Medium`; same
   amount but more aggressive taming character. Always try this first.
2. **Push `--shaper` amount in small ~2 steps** (55 → 57 → 59…) with Heavy mode — NOT big jumps;
   it darkens/dulls the top as it climbs (a +5 step audibly killed the air on the pendulum track).
   Watch for squash (life disappears) — that's the ceiling; use bisection if it reverses.
3. **`--dyneq-hi N`** — Ozone Dynamic EQ high-shelf (10kHz, Baxandall Treble, dynamic mode).
   Only attenuates when the top spikes — steady air survives. `N` = cut dB (e.g. `--dyneq-hi 3`).
   `--dyneq-hi-thresh T` sets the threshold (default −24 dBFS = always on during music).
4. **`--dyneq-pres N`** — same thing but at 5kHz (cymbals/hat zone).
5. **Accept the generation floor** and lock the best round so far.

Shaper mode valid values: `Light / Medium / Heavy` (NOT "Aggressive").

## ⭐ Harshness & vocal-prominence playbook — DIAGNOSE then pick the RIGHT tool (auto-apply, 2026-06-26)
"Harsh" is several distinct problems; identify which, then go straight to the matching tool (a
50-round session collapsed once we did this):
- **Sizzle/splashy cymbals + vocal edge (~5–8 kHz):** dynamic `--dyneq-pres` is the first reach but
  **PLATEAUS ~6** (7/10 do nothing, verified). Real fix for stubborn sizzle = **STATIC `--sib` cut at
  6.5 kHz** (continuous), deepen by ear (−3 → −6 → −7.5); ceiling = over-de-ess (dull/lispy cymbals),
  an EAR call. The `harsh` meter FLOORS ~1.6 and a narrow 6.5 kHz cut won't move it — judge by ear past that.
- **Woody "stick hitting wood" knock (rimshot/stick attack ~1–4 kHz transient):** NOT a de-ess target.
  Soften with **`--tame 1`** (Stabilizer transient taming) and/or a narrow `--umid`/`--mid` cut at the
  knock freq. De-essing 6.5 kHz won't touch a woody knock — match the tool to the band.
- **Vocal "too prominent/forward":** check `demucs_tool.py --mode ratio` first. It's frequency-specific
  perception — the vocal can measure BURIED (−8 dB) yet cut through in the presence range. EQ scooping
  won't seat it. Real tool = **demucs NEGATIVE rebalance** (`--mode rebalance --gain -N`, the inverse of
  the buried-vocal lift): lowers the whole vocal stem. Rebalance the trimmed SOURCE, then master the
  result; nudge −N by ear (−2 → −4).
- **Reads bright but `harsh` meter is LOW (~1.3–1.6) + top already cut:** it's the **MID SCOOP** (inverse
  hollow-mids). Add `--mid` back toward 0; do NOT cut more top.
- **Tool ceilings (don't push a dead knob):** `--transient` can't go negative (range 0–200) → soften
  punch below 0 with `--tame 1`. `--dyneq-pres` plateaus ~6. `--shaper` darkens fast (~2 steps). harsh floors ~1.6.
- **Auto-master cross-check (historical, pre-`auto_master_loop.py`):** when ear vs metrics strongly
  DISAGREE and rounds aren't converging, A/B against the objective loop EARLY. A forward vocal (+3
  LIFT) is itself a harsh source (harsh 3.2 vs 1.6 seated); a seated vocal is fundamentally less harsh.

## Step 4 — Bisection on reversals (fast convergence)
When the user reverses on a knob (e.g. "too much" after "too little"), the sweet spot is
**bracketed** between the last too-little and last too-much value → go to the **midpoint**
(not back to original, not a blind nudge). Each reversal halves the range → 2–4 rounds to
pin a knob. (Project preference: confirm the step size with the user on each reversal.)

## Step 4b — Mono check (before locking)
Before locking any master, **switch your monitor to mono** and listen:
- Bass thin or disappearing → phase problem in the low end (M/S side channel has sub content)
- Kick losing punch → phase issue in the low-mid
- Mix sounding hollow or phasey → stereo content causing cancellation
- If the mix sounds basically the same in mono → you're clean; lock it

For AI-generated tracks this is usually fine (mono is baked in at generation). Still worth a
quick check, especially if the generation had stereo FX processing applied.

## Step 5 — Lock + finalize (do ALL of this automatically on "lock it")
Lock only after a **final full six-region check** (every section at target, none neglected) + an
offered **mono check**. Then emit the standard deliverable set without being asked:
1. **WAV** — `cp` winning round → `<track>_MASTERED.wav` (48k/24-bit master).
2. **FLAC** — `ffmpeg -i <track>_MASTERED.wav -c:a flac -compression_level 8 <track>_MASTERED.flac`.
3. **MP3 320** — `ffmpeg -i <track>_MASTERED.wav -c:a libmp3lame -b:a 320k <track>_MASTERED.mp3`.
   (WAV + FLAC + MP3-320 every time — the user wants all three; don't wait to be asked.)
4. **Notes** — `<track>_MASTER_NOTES.md`: final flag string + one-line per-move "what it did
   (ear-verified)" log + locked six-region state + mono-check reminder.
5. **Cleanup** — delete `_r1…_rN`, `_BASELINE`, `_cand*settings`; keep trimmed source + 3
   deliverables + notes.
6. **Close out all move tasks** (`completed`).

> Worked example (the first track mastered this way, "10 current"): 16 rounds →
> `--hpf 30 --mud -4 --mid 4 --umid -2.5 --pres -1.5 --sib -5 --air 2 --tame 0
> --transient 3.4 --maxdrive 1 --lufs -14`.
