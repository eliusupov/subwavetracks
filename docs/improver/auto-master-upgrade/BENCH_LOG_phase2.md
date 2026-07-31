# Bench Log — Phase 2 (loudness sweep)

Bench track: `output/mastering-work/techno_21d0e3da/src.wav` (techno, `techno_ref_stats.json`).
Bench dir: `D:\ai-music\tmp\am_upgrade_bench\phase2\`.
Perceptual daemon: **UP** throughout (127.0.0.1:8765, PID 53724, verified via `netstat` before starting;
left running per instructions — shared with other agents, not killed). All `perceptual()` calls in this
log routed to the daemon (no local-load fallback observed).
GPU at bench start: 11.9/16 GB used (concurrent session), 25% util — did not need to wait, mastering/
sweep work is CPU-bound (VST + ffmpeg), the only GPU hop is the daemon-routed Audiobox perceptual call.

## Task 2.1 — "before" evidence: the OLD behavior was broken

Base recipe: `--bass -2 --brilliance 3 --lowpass 16000 --comp 3 --tape 2 --maxdrive 2`, only `--lufs`
changed (`ozone_tune.py` direct, no sweep coupling — the pre-Phase-2 behavior).

| render | requested `--lufs` | measured LUFS (`master_grade.loudness`) | measured TP |
|---|---|---|---|
| `before_lufs14.wav` | −14 | **−14.8** | −1.0 dBTP |
| `before_lufs10.wav` | −10 | **−14.8** | −1.0 dBTP |

**Identical measured loudness despite a 4 dB hotter request** — confirms the documented defect:
`ozone_tune.render_file`'s finalize gain is `min(lufs_target − I, ceiling − TP)`, and since the
Maximizer already parks true-peak at the ceiling, `ceiling − TP ≈ 0` caps the finalize gain near zero
regardless of how much louder `--lufs` asks for. Raising `--lufs` alone cannot make the render louder;
only pre-limiter drive (`--maxdrive`) can — which the old workflow never coupled to the rung.

## Task 2.1 — `--sweep-lufs` VERIFY

Command:
```
$MPY master_try.py "output/mastering-work/techno_21d0e3da/src.wav" --stats techno_ref_stats.json \
  --flags "--bass -2 --brilliance 3 --lowpass 16000 --comp 3 --tape 2 --lufs -14 --maxdrive 2" \
  --sweep-lufs="-14,-12,-11,-10" --out "D:/ai-music/tmp/am_upgrade_bench/phase2/sweep" \
  --log "D:/ai-music/tmp/am_upgrade_bench/phase2/master_search.log"
```
Wall clock: **4m 27s** for 4 rungs (incl. 3 drive-bump corrections + full perceptual grade each, daemon-routed).

| rung (`lufs_rung`) | derived `maxdrive` (initial → final) | corrections | measured LUFS | Δ vs rung | score | clamped? |
|---|---|---|---|---|---|---|
| −14.0 | 2.0 → 3.5 | 1 | −14.00 | 0.00 | 86.0 | no |
| −12.0 | 4.0 → 5.5 | 1 | −12.09 | 0.09 | 89.3 | no |
| −11.0 | 5.0 → 6.5 | 1 | −11.17 | 0.17 | 89.9 | no |
| −10.0 | 6.0 → 7.5 | 1 | −10.49 | 0.49 | 88.9 | no |

Final line: `{"best": {"score": 89.9, ...}, "knee": -11.0, "n": 4}`.

**Confirms:** every rung landed within ±0.7 LUFS of its target (max observed drift 0.49 dB, well inside
tolerance — each rung needed exactly 1 of the allowed ≤2 corrections); scores differ meaningfully across
rungs (86.0 → 89.3 → 89.9 → 88.9); the best-scoring rung (−11, score 89.9) is **not** the first rung
(−14, score 86.0, the pre-Phase-2 landing) — the sweep found a real knee past the naive floor, exactly
the win Phase 2 targets. No rung needed the `"clamped": true` fallback on this bench track (its detail
headroom covers all 4 rungs tried); `dyn/crest` starts costing points at −11/−10, which is the crest
detail-guardian correctly starting to brake as the push gets hotter — expected, not a bug.

Note the initial rung-1 drive (2.0, unchanged from the base recipe) still needed a +1.5 correction to
land at exactly −14 (base recipe alone measured −14.8, see "before" table above) — the correction loop
caught and fixed the same undershoot the "before" evidence exposes, on the very first rung.

## `--dry-run` check (Task 2.1.3)

```
$MPY master_try.py "output/mastering-work/techno_21d0e3da/src.wav" --stats techno_ref_stats.json \
  --flags "--bass -2 --brilliance 3 --lowpass 16000 --comp 3 --tape 2 --lufs -14 --maxdrive 2" \
  --sweep-lufs="-14,-12,-11,-10" --dry-run
```
Output (no rendering, <1s):
```
{"lufs_rung": -14.0, "maxdrive": 2.0}
{"lufs_rung": -12.0, "maxdrive": 4.0}
{"lufs_rung": -11.0, "maxdrive": 5.0}
{"lufs_rung": -10.0, "maxdrive": 6.0}
```
Ascending maxdrive confirmed (the internal `assert` did not fire).

## Argparse gotcha found during bench (documented, doc updated)

`--sweep-lufs "-14,-12,..."` as two separate tokens **fails** — Python's argparse negative-number
heuristic only recognizes a bare `-14`, not a comma-list starting with `-14,`, so it misreads the value
as another flag (`expected one argument`). Reproduced directly against `argparse` outside this script
too — not a shell-quoting artifact. Fix: always pass `--sweep-lufs=<list>` (equals form). The
`.claude/agents/auto-master.md` example was updated to the `=` form and a one-line note added so the
next agent doesn't hit this.

## Task 2.2 — doc example command, copy-paste-run (VERIFY)

The edited `.claude/agents/auto-master.md` example was run verbatim against the bench track
(`--flags` = the same mid-density base recipe standing in for "the winning recipe from T5",
`$OUT=D:/ai-music/tmp/am_upgrade_bench/phase2/doc_verify`):
```
$MPY $S/master_try.py "output/mastering-work/techno_21d0e3da/src.wav" --stats $STATS \
     --flags "--bass -2 --brilliance 3 --lowpass 16000 --comp 3 --tape 2 --lufs -14 --maxdrive 2" \
     --sweep-lufs="-14,-12,-11,-10,-9" --out "$OUT/sweep"
```
Exit 0. Per-rung results (5 rungs, ~5.5 min total, daemon UP):

| rung | final `maxdrive` | measured LUFS | score | clamped? |
|---|---|---|---|---|
| −14.0 | 3.5 | −14.00 | 86.0 | no |
| −12.0 | 5.5 | −12.09 | 89.3 | no |
| −11.0 | 6.5 | −11.17 | **89.9** | no |
| −10.0 | 7.5 | −10.49 | 88.9 | no |
| −9.0 | 10.0 (2 corrections) | −9.00 | 84.1 | no |

Final line: `{"best": {..., "lufs_rung": -11.0, "score": 89.9}, "knee": -11.0, "n": 5}` — matches the
4-rung run's knee. The −9 rung shows the design working end-to-end: the correction loop pushed drive to
10.0 to actually LAND at −9.0 (the old path would have silently rendered another −14.8 file), and the
crest detail-guardian then punished it hard (`dyn/crest` 10.6 lost) — the knee is found, not assumed.
The doc-verify renders were deleted after logging (intermediates; the numbers above are the deliverable);
the 4-rung sweep renders + the two "before" renders referenced by the tables above are kept under
`D:\ai-music\tmp\am_upgrade_bench\phase2\`.
