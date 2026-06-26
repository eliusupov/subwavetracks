---
name: compile-video
description: Compile the final mix video — mastered tracks + animated idle cover → 4K H.265 MP4. Use whenever a volume's tracklist is ready and mastered and needs to be turned into the final YouTube video. This is the VIDEO COMPOSITION step. Always uses build_idle_video.py (the animated idle cover builder) — NOT video.py (plain still, no animations). After rendering, write a BUILD_LOG.md in the video/ folder documenting exactly what was done.
---

# Video composition — compile the final mix video

Combines **mastered tracks + animated cover** into the final 4K H.265 MP4 for YouTube.

## The golden rule

**Always use `build_idle_video.py`, never `video.py` for a full mix video.**

- `build_idle_video.py` — animated idle cover (Wan wind + blinks + wink composited into the cover frame's art window). This is the channel's format.
- `video.py` — plain still image background. Only for one-off experiments or volumes that deliberately have no animation.

## Inputs required before running

1. **Mastered tracks** in `output/<session>/tracklist/mastered/*.wav` (NN-prefixed, sorted order)
2. **Framed cover** at `output/<session>/cover/framed_cover.png` (4K, native from `cover_art.py`)
3. **Animation clips** in `output/<session>/animation/` — at minimum:
   - `wind_rand_1_4k.mp4` + `wind_rand_2_4k.mp4` (boomeranged wind loops)
   - `wink_flirty_1p0s_4k.mp4` (one-eye flirty wink, one-shot)
   - `wink_flirty_1p0s_b_4k.mp4` (both-eyes blink, one-shot)
   - `eye_glance_4k.mp4` (optional — gaze glance; falls back to wind if absent)

If the animation clips don't exist yet, run the `create-cover-animation` skill first.

## Command

```bash
PY="D:/ai-music/.venv/Scripts/python.exe"

# BOTH --songs and --out are RELATIVE TO output/<session>/ (the script's `S` dir), NOT the repo root.
# Pass "video/Name.mp4", NOT "output/mira_vol1/video/Name.mp4" — the latter DOUBLES the path
# (-> output/mira_vol1/output/mira_vol1/video/Name.mp4). Or pass an ABSOLUTE --out.
$PY build_idle_video.py \
  --songs "tracklist/mastered" \
  --out "video/<VideoTitle>.mp4"
```

⚠️ **Path traps (both bit a previous session):**
1. **`--out` is relative to the session dir.** `--out "output/mira_vol1/video/x.mp4"` writes to
   `output/mira_vol1/output/mira_vol1/video/x.mp4`. Use `--out "video/x.mp4"`.
2. **Never chain `rm -rf` after a `mv` that can fail.** A just-rendered mp4 can be briefly file-locked
   ("Device or resource busy"); if the `mv` fails and an unguarded `rm -rf` runs next, it deletes the
   render. Always `mv … && rm …` (guarded), or verify the move landed before removing anything.

`build_idle_video.py` is hardcoded to `output/mira_vol1/` (the `S =` path at the top) — for a new
volume, update `S` first.

## What it does internally

1. Crops every animation clip to the art-window aspect ratio (keeps right side)
2. Builds a schedule: wind continuous, blink ~7/min, wink every 3 min, gaze every 45 s
3. Concatenates all segments into `_idle_work/window_track.mp4` (2496×1840)
4. Composites `window_track.mp4` over `framed_cover.png` at position (160,160)
5. Muxes crossfaded audio from mastered WAVs (0.25 s equal-power crossfade)
6. Encodes 4K H.265 (`libx265 -tag:v hvc1`) + AAC 320k
7. Deletes `_idle_work/` intermediates when done

## After the render — BUILD_LOG.md (mandatory)

Write `output/<session>/video/BUILD_LOG.md` documenting:
- Date + volume
- Mastered track list (name, duration, mastering verdict)
- Animation clips used + their roles
- Exact command run
- Output file (name, duration, size)
- YouTube upload ID(s) and Studio links
- Any issues or notes

This log is the single source of truth for "how was this video made" — critical for re-renders, debugging, and next volumes.

## Upload after

```bash
$PY src/music_channel/youtube_upload.py \
  --video "output/<session>/video/<VideoTitle>.mp4" \
  --privacy private \
  --thumbnail "output/<session>/cover/framed_cover_yt720.png"
```

Always upload private first. Record the video ID in the BUILD_LOG.

## Timestamps for the description

`build_idle_video.py` does NOT write a tracklist sidecar. Compute timestamps manually:

```python
cf = 0.25
t = 0.0
for name, dur in zip(track_names, durations):
    print(f"{int(t)//60}:{int(t)%60:02d} {name}")
    t += dur - cf
```

Paste into the `.youtube.md` description before uploading.

## Clean up

Delete `_idle_work/` (auto-deleted by the script) and any stale intermediates. Keep only:
- Final `.mp4`
- `BUILD_LOG.md`
- `.youtube.md` sidecar
- `framed_cover.png` + animation clips (source assets, keep)
