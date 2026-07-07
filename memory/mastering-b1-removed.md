---
name: mastering-b1-removed
description: B1 macro-dynamics (dynamics_expand.py) REMOVED 2026-07-03 — it pumped the level by flattening builds it mistook for low sections; get LRA from arrangement + not over-limiting instead
metadata: 
  node_type: memory
  type: project
  originSessionId: e1097c75-6fab-4629-8144-2a24a6f27d28
---

2026-07-03: **removed the B1 macro-dynamics stage (`Mastering/scripts/dynamics_expand.py`) from the
mastering pipeline.** It was broken by design and pumped most of a batch.

**What B1 did:** before mastering, it downward-expanded the sections BELOW the 75th-percentile energy
envelope (pulled "quiet" parts down, smoothed ~1 s) to raise a FLAT AI track's LRA toward the genre
commercial mean. Sounded like an always-good idea ("AI is flat LRA ~2.7 vs commercial 5–9; a compressor
can't ADD macro-dynamics, automation can").

**Why it's actually wrong:** it keys purely on the energy percentile, so **it can't tell a musical BUILD
from a genuinely low section.** A build is *supposed* to be quieter-then-rising — B1 saw "below median →
suppress," held builds flat and low, then the drop jumped in. That's not "more dynamic," it's **pumping**
(the level lurches up and down). It games a single number (LRA) by carving holes.

**Evidence (nadia_vol1_techno):** proven B1, NOT the generation — same takes, the OLD masters (no B1) are
clean, the NEW (B1) ones pump. On "13 signal" the 0:36–1:00 build (a smooth −11→0 crescendo in the old
master) was pinned flat at ≈−12 then jumped. Blast radius: **9 of 16 tracks heavily pumped** (13 signal
worst at 143 one-second windows moved >2.5 dB vs old), 4 more borderline. The −11 loud-war density stage
on top then made everything else uniformly loud, so B1's holes stuck out as conspicuous drops.

**The RIGHT way to get LRA** (this is the durable lesson): (1) **arrangement** — the `structure:` build→drop
arc gives real contrast; generate/SELECT raw takes that already measure dynamic (favor higher-LRA takes);
(2) **don't destroy it** — master to **−14** (streaming normalizes to ~−14 anyway; a −11 loud-war crushes
LRA to ~3.9 then needs faking back). **LRA is a RESULT of arrangement + sane loudness, never a target to
chase with a post-hoc envelope ride.** A genuinely flat take is a REGENERATION problem, not a mastering one
(polish-not-repair). B1 should basically never run; a truly uniform-energy take is the only case and that's
a regen candidate.

**What changed in code/docs:** unwired from `run_full_flow.py` (no longer passes `--dynamics-stats`;
removed `_resolve_ref_stats`) and `master_tracklist.py` (removed `b1_expand`/`DYN_EXPAND`/`--dynamics-stats`).
`auto-master.md` T3 rewritten (was "ALWAYS run B1 first" → "NO macro-dynamics stage, B1 removed"). Docs:
FULL_PROCESS.md, MASTERING_PLAYBOOK.md updated. `dynamics_expand.py` left on disk as an unwired standalone
(not deleted). The nadia_vol1_techno batch is being re-mastered without B1 at −14 (per-track auto-master
agents, source = `master/compare/tilt/*` pre-B1). Supersedes the B1 parts of [[objective-master-grader-loop]];
tasks #19–23 built it, now retired.
