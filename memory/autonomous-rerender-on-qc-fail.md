---
name: autonomous-rerender-on-qc-fail
description: "When my QC judges a generated clip/artifact NOT per-spec, DEFAULT to autonomously re-rendering (3 takes, keep best, loop until a keeper) — don't stop to ask; the flow is meant to run overnight unattended"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: b0d3b848-297a-4815-b5e8-fc427716fce7
---

**When I judge a generated artifact (especially animation clips) is wrong / not per-spec, the safe default is to RE-RENDER autonomously — not to stop and present the failure.** Render 3 takes, QC, keep the best; if none pass, keep rendering (improving the prompt when the failure mode is clear) until a keeper exists (user, 2026-06-29). See [[animation-three-takes-keep-best]].

**Why:** the pipeline is meant to run **overnight as an autonomous loop**. A human isn't watching, so converging to a correct clip on its own is the point; re-rendering is cheap vs. a person waiting. If the user happens to be at the computer they can stop it and review by hand — but the design target is hands-off.

**Inspect THOROUGHLY, and salvage before re-rolling — clips are sometimes rescuable, not all-or-nothing (user, 2026-06-29).** Every clip gets a **thorough frame-level inspection** (region-score + a frame strip of the suspect span, not a single glance — a warp/wiggle is often a few frames a quick look misses). A clip that fails QC for a *localized* defect can usually be SAVED instead of re-rendered:
- **Trim the bad span.** A clip that does the right motion (a blink) but **warps/wiggles in the lead-in** → cut those frames, keep the good beat. A one-shot beat (blink/wink) needn't loop, so trimming the seam is free. **Re-cut from the original take** (not a prior cut) to avoid a 2nd-gen re-encode. (Validated: `blink2_1` blinked ~frames 38–56 but warped in the lead-in; cutting the first 32 frames gave a clean ~2s blink keeper.)
- **Stitch + recut across takes.** When no single take is clean end-to-end, **combine the good portions of multiple takes into one** — e.g. a clean settle from take A + the blink from take B + a clean tail from take C, concatenated/crossfaded and recut. Inspect each take frame-by-frame to find which span each contributes.
**Always analyze the frames first** (locate the defect window vs. the wanted motion) so the cut/stitch removes the defect and keeps the beat. Salvage is cheaper than a re-roll and doesn't spend the render budget ([[render-time-budget]]) — try it before another GPU pass.

**Tooling (2026-06-29):** the **`video-validator-fixer` agent** runs this end-to-end — it QC-inspects clips (**`inspect-video`** skill, region-scored vs the original ask) and salvages near-misses (**`salvage-clip`** skill, trim/stitch, no GPU), or flags a budget-bounded re-render. It does NOT render. (Custom agents load at Claude Code startup → restart to spawn it.)

**How to apply:**
- QC every generated clip (objective + regional motion score, NOT just global mean or a single still — a blink/toe move is local). For a motion that names a body part, score THAT region: face/eye crop for a blink (look for a transient diff spike), foot crop for a foot wiggle, etc.
- On fail, **re-render automatically**. If the failure is a framing limit (e.g. toes too small/distant to articulate in a wide reclining shot), don't just re-roll the same prompt — **change the motion to one that reads at that shot scale** (toe-wiggle → foot/ankle sway) instead of repeating a doomed beat.
- **If budget remains and the motion is problematic (won't complete in one clip), CHAIN it in stages** — split into single beats, each new clip starting from the previous clip's LAST FRAME (e.g. raise a leg → lower the leg), then concat. The recovery move for a multi-beat motion Wan averages into mush; full method in the `animate-character` skill ("Chaining clips…").
- **Cap by WALL-CLOCK, not take count** — the whole idle/cover animation gets **1h total**, 3 Shorts **2h** ([[render-time-budget]]); when the budget is spent, stop and report BEST-EFFORT. Never infinite GPU.
- Only pause for human review when the user is actively present, or attempts are exhausted. Never upload regardless ([[no-upload-until-user-reviews]]).
