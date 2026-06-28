---
name: multi-source-volume-workflow
description: how to build one N-track volume video where each track is inspired by a different source song (remix --input xN -> combined report -> run_full_flow --reuse-report)
metadata: 
  node_type: memory
  type: project
  originSessionId: 05f7d03c-f96e-425f-bd92-99dce2948370
---

run_full_flow.py only takes ONE `--url` and makes N variations of ONE style. To build a
volume where each track is inspired by a DIFFERENT source song (e.g. "first 14 songs of a
mix, one new track each"), drive the stages directly:

1. **Generate** — `src/music_channel/remix.py --input <wav> ... (repeat) --tracks K` (one batch
   per source, K takes each). Always launch with `PYTHONUTF8=1` (see [[remix-inspiration-mode]]).
   Pass your own per-source `--input` wavs (the old `profile_baker/refs/tracks/NN_*.wav` baker
   slices are gone — `profile_baker/` was deleted 2026-06-26; segment it yourself if needed).
2. **Select + order** — `src/music_channel/build_combined_report.py --out <x.md> --src <wav> ...`
   (sources in the order given = final order). Picks each source's best take (highest
   rank_score) and writes ONE combined reuse-report whose `rank_score` is rewritten
   descending by position, so run_full_flow's `(passed, rank_score)` sort preserves that order.
3. **Assemble** — `run_full_flow.py --reuse-report <x.md> --tracks N --volume V --foreground
   --privacy private` (N = number of sources, so all winners are kept). Skips generation,
   runs name -> cover -> frame -> video -> metadata -> private upload.

Verified 2026-06-19 on the `7j4WQ5qOBZY` liquid-DnB mix's first 14 slices: Vol 2 (pure
inspiration) id `zXuGHb3x8ko`, Vol 3 (`--cover-strength 0.1`) id `dLN8qBs3Jio`, both
private. 28/28 takes passed the gate each run (PQ ~7.6-8.3).

**`--cover-strength` halves track length:** cover-mode tracks ran ~80s vs ~160s for pure
inspiration — passing the 90s source slice as a cover reference constrains ACE's output
length toward the reference. Expect a tighter volume. And cover-mode ~0.85 chroma-sim to
source = copyright-unsafe, keep private (see [[remix-inspiration-mode]]).

Two fixes this required (both committed): run_full_flow now preserves the chosen track
order (it was rebuilding via `sorted(glob)` = alphabetical-by-AI-title); `remix.py`
reconfigures stdout to UTF-8 (a non-cp1252 char ACE printed crashed the whole run under a
redirected cp1252 stdout). See [[full-flow-orchestrator]].
