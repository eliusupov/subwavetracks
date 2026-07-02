---
name: animation-qc-loop
description: "The animation QC loop: 3 seedless takes per motion → thorough frame-level QC → salvage near-misses (trim/stitch, no GPU) before re-rolling → autonomously re-render until a keeper — all capped by wall-clock budget (idle/cover video 1h TOTAL, 3 Shorts 2h)"
metadata:
  type: feedback
---

(Consolidates the former `animation-three-takes-keep-best`, `autonomous-rerender-on-qc-fail`, and
`render-time-budget` memories, 2026-07-02. All rules user-given 2026-06-29.)

**Every animation/idle clip = at least 3 takes (seedless), QC them, keep the best ONE.** Wan seeds are
a lottery — a single take often draws a dud. If none of the 3 pass, keep rendering more takes until a
keeper exists — never settle for the least-bad of a failing batch. Per motion:
`animate_cover.py --count 3` (one model load, 3 seeds, no RIFE), QC each (objective + REGIONAL motion
score + playback — stills lie; for a named body part score THAT region: face crop for a blink, foot
crop for a wiggle), keep the best. Only the keeper gets interpolated/loopified/used.

**On QC fail, DEFAULT to autonomous re-render — don't stop to present the failure.** The pipeline is
designed to run overnight unattended. Improve the prompt when the failure mode is clear. If the
failure is a framing limit (e.g. toes too small to articulate at that shot scale), change the motion
to one that reads at that scale instead of re-rolling a doomed beat. For a multi-beat motion Wan
averages into mush, CHAIN it in stages (each clip starts from the previous clip's last frame, then
concat — method in the `animation-fixer` agent). Only pause for human review when the user is
actively present or the budget is spent. Never upload regardless ([[no-upload-until-user-reviews]]).

**REPURPOSE before anything — a clip that misses ITS ask may be a keeper for ANOTHER role**
(user 2026-07-02): a "blink" take that never blinks but keeps the whole image gently alive and
undistorted is a good **idle/alive** clip for the mix video. When a take fails its stated goal,
ask what beat it DOES perform cleanly and bank it under that role (it must clear that role's normal
keeper bar); the original beat still gets its re-render unless the repurposed role was the real need.
Wired into `inspect-video` (the REPURPOSE verdict) + `salvage-clip` §0.

**SALVAGE before re-rolling — clips are often rescuable.** Inspect thoroughly (region-score + a frame
strip of the suspect span, not a single glance). A localized defect can be SAVED without GPU:
- **Trim the bad span** — re-cut from the ORIGINAL take (not a prior cut, avoids 2nd-gen re-encode).
  Validated: `blink2_1` warped in the lead-in; cutting the first 32 frames gave a clean blink keeper.
- **Stitch + recut across takes** — combine the clean spans of multiple takes (settle from A + blink
  from B + tail from C), concatenated/crossfaded and recut.
Always frame-analyze first so the cut removes the defect and keeps the beat. Tooling: the
**`animation-validator` agent** (QC, skill `inspect-video`) verdicts it; the **`animation-fixer` agent**
(salvage skill `salvage-clip` + autonomous re-roll) runs the fix end-to-end.

**Wall-clock budgets (cap by TIME, not take count):**
- **Idle/cover video animation = 1 hour TOTAL** of Wan render incl. QC fails/re-rolls.
- **3 Shorts = 2 hours TOTAL** (~40 min/Short).
- Per-clip cost ≈ **9–10 min** (720p / 81f / 50-step 5B; `--count` amortizes load → ~8.5 min/take).
  So 1h idle ⇒ ~6 renders; 2h/3 Shorts ⇒ ~12 renders (~4/Short). Compute `budget ÷ per-clip-time =
  max renders` FIRST, then pick motion count × takes × steps to fit.
- Levers: fewer steps/frames (step time dominates; quant is NOT a speed lever at 720p — VRAM only);
  draft takes on a fast distill pass (~1 min/clip) and re-render only the keeper at full steps;
  prioritize motions that read at the shot scale. When the budget is spent, stop and report
  BEST-EFFORT. Never infinite GPU.

Related: [[cover-idle-composite]], [[i2v-animation-prompting]], [[gpu-job-serialization]],
[[show-prompt-before-generating]].
