---
name: salvage-clip
description: Salvage a near-miss animation clip WITHOUT re-rendering — trim a warped/wiggly lead-in or tail (re-cut from the ORIGINAL take), or stitch+recut the clean spans of multiple takes into one good clip. Use when inspect-video returns SALVAGEABLE (saves the render budget vs a GPU re-roll). NOT re-rendering (animation-fixer); NOT QC/verdict (inspect-video / animation-validator).
disable-model-invocation: false
---

# Salvage a clip by trimming / stitching (no GPU)

A clip that does the right beat but has a *localized* defect is usually rescuable in ffmpeg —
cheaper than a re-roll and it doesn't spend the render budget. Use the
frame windows that the `inspect-video` skill reported. Always **re-cut from the ORIGINAL take**, never from a
prior cut (avoids a 2nd-generation re-encode). One-shot beats (blink/wink/foot point) **needn't loop**,
so trimming a seam is free; a continuously-looping idle DOES need first≈last, so prefer pingpong or a
crossfade there.

Conventions: `A=output/<session>/animation`; encode `-c:v libx264 -crf 14 -pix_fmt yuv420p` (near-lossless
intermediate for the later 4K upscale/composite); fps is usually 24 → frame N starts at `N/24` s.

## 0. Repurpose — the zero-cost salvage (check FIRST)
A clip that misses its stated beat but is otherwise CLEAN can often serve a **different role as-is**
(user rule 2026-07-02): a "blink" take that never blinks but keeps her gently alive and undistorted
= a perfectly good **idle/alive** clip for the mix video; an over-quiet "sway" can be the calm
establish beat of a Short. No ffmpeg needed — just re-label it to the role it actually performs
(it must still clear that role's normal keeper bar: identity, no distortion/shimmer, subtle,
loops/boomerangs clean). The original ask still needs its beat — repurposing fills a DIFFERENT slot,
it doesn't cancel the re-render unless that slot was the real need.

## 1. Trim a bad lead-in / tail (the common case)
Inspect said e.g. "warp in frames 0–~31, blink at 38–56". Drop the first 32 frames:
```bash
ffmpeg -y -ss 1.3333 -i "$A/blink2_1.mp4" -c:v libx264 -crf 14 -pix_fmt yuv420p "$A/blink_cut.mp4" -loglevel error
# -ss seconds = first_bad_frames / fps   (32/24 = 1.3333).  Tail trim instead: add  -t <keep_seconds>
ffprobe -v error -select_streams v:0 -show_entries stream=nb_frames,duration -of csv=p=0 "$A/blink_cut.mp4"
```
**Verify the new boundaries** (start settled + eyes-open, beat preserved): extract first / pre-beat /
last frames into one strip and Read it —
```bash
ffmpeg -y -i "$A/blink_cut.mp4" -vf "select='eq(n\,0)+eq(n\,5)+eq(n\,25)',scale=300:-1" -vsync 0 "$SCR/nc_%02d.png" -loglevel error
# tile nc_*.png with PIL (see inspect-video step 3) -> Read it
```
If a residual wiggle remains at the new start, cut a few MORE frames — again from the original take
(recompute `-ss = total_dropped/24`). (Validated: blink2_1 → drop 32 frames → clean ~2.0s blink keeper.)

## 2. Stitch + recut across takes (no single take is clean end-to-end)
Take the clean settle from take A, the beat from take B, a clean tail from take C — per the frame
windows inspect-video gave each. Cut each span from its ORIGINAL take, then concat:
```bash
# span = frames [s,e]; -ss s/24  -t (e-s)/24 ; re-encode each to a uniform codec/fps first
ffmpeg -y -ss 0.50 -t 0.40 -i "$A/takeA.mp4" -c:v libx264 -crf 14 -pix_fmt yuv420p "$SCR/s1.mp4" -loglevel error
ffmpeg -y -ss 1.20 -t 0.60 -i "$A/takeB.mp4" -c:v libx264 -crf 14 -pix_fmt yuv420p "$SCR/s2.mp4" -loglevel error
printf "file '%s'\nfile '%s'\n" "$SCR/s1.mp4" "$SCR/s2.mp4" > "$SCR/list.txt"
ffmpeg -y -f concat -safe 0 -i "$SCR/list.txt" -c copy "$A/stitched.mp4" -loglevel error
```
- **Hide a hard cut** between spans with a short crossfade instead of a butt-join:
  `-filter_complex "[0][1]xfade=transition=fade:duration=0.15:offset=<s1_dur-0.15>"`.
- The spans must be **identity-consistent** (same take family) or the join will pop — inspect the seam
  frames after.

## After salvage
Re-run the `inspect-video` skill on the result to confirm PASS, then it's a keeper for the idle video / Short.
Delete the scratch frames + intermediate spans (housekeeping). If salvage can't produce a clean clip,
the take is **dropped and reported** — standing policy since 2026-07-02 is no re-rolls
(`.claude/agents/animation-fixer.md`).
