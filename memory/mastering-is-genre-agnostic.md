---
name: mastering-is-genre-agnostic
description: master_tracklist.py is genre-AGNOSTIC (safe for vaporwave/any genre); only the DnB-anchored objective grader is genre-specific
metadata: 
  node_type: memory
  type: reference
  originSessionId: b0d3b848-297a-4815-b5e8-fc427716fce7
---

The mandatory pre-video master **`master_tracklist.py` is genre-agnostic** — pure measurement: tames
harsh-zone resonance spikes (2.2–13k) dynamically, **preserves air** (guards `dAir > -1.5`, so it
never brightens OR darkens), levels to −12 LUFS. No `genre`/`profile`/`reference` branch. It does NOT
fight vaporwave's intentionally rolled-off/muffled highs — safe to run on any genre as-is.

The genre-specific bias lives ONLY in the **objective grader** `Mastering/scripts/master_grade.py`
+ `auto_master.py`: gated against `dnb_ref_stats.json` (learned from 20 pro DnB masters), with
`AIR_DULL_MARGIN` pulling air toward the DnB mean and a "DnB IS bass-heavy" balance target. Running
it on vaporwave would push it toward DnB brightness — so **do NOT grade non-DnB genres with
auto-master.** Making the grader genre-agnostic = a per-genre `build_reference.py` corpus (not needed
unless objective grading is wanted for that genre).

So for vaporwave/any non-DnB volume: master with `master_tracklist` (or by-ear [[mastering-by-ear-system]]),
skip the DnB-locked grader. (Corrected my mis-aimed "standard mastering brightens vaporwave" caveat,
2026-06-28.) See [[objective-master-grader-loop]], [[mastering-removed-from-pipeline]].
</content>
