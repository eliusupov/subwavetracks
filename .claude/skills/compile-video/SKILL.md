---
name: compile-video
description: Compile the final mix video — mastered tracks + animated idle cover → 4K H.265 MP4 (build_idle_video.py, NOT video.py). Use when a mastered tracklist is ready to become the YouTube video. Write a BUILD_LOG.md in the video/ folder after.
disable-model-invocation: false
---

# Video composition — compile the final mix video

Combines **mastered tracks + animated cover** into the final 4K H.265 MP4 for YouTube.

## The golden rule

**This skill is the WINDOWED-FRAME variant only** (retro/win98/box-art cover with an animated art
window). The channel's **default** mix video is the plain full-frame cover built by
**`compose-video` §A** (`docs/FULL_PROCESS.md` Stage 4) — reach for that unless the volume is
explicitly framed. **Never `video.py`, on either path.**

- `build_idle_video.py` — animated idle cover (Wan wind + blinks + wink composited into the cover frame's art window).
- `video.py` — plain still image background. Only for one-off experiments or volumes that deliberately
  have no animation, and only via an explicit opt-in (`run_full_flow.py --still-video`); nothing
  reaches it by default. `metadata.py`/`cover_art.py` still import its timestamp helpers, so the
  module stays.

## H.265 always — every deliverable

**4K is not vanity — it is how the AUDIO survives the upload.** YouTube tiers **audio** bitrate by
**video resolution**: 1080p and 1440p land on the crushed **~126k AAC** path, while **2160p gets the
high-bitrate Opus tier (~160–256k)**. The user heard a 1440p upload "crush" the sound; bumping the
default to 4K (2026-06-21) was the fix. On a music channel this is the single most load-bearing encode
decision — **never ship a mix below 2160p to save render time.**

**Every shipped video is encoded H.265/HEVC, never H.264** (standing rule, user 2026-06-29). H.265
roughly **halves** the ~850 MB 4K upload at equal quality with **zero audio impact** — audio is a
separate AAC 320k stream the video codec never touches, and the delivered audio tier is
**resolution**-driven, not codec-driven. So a stray libx264 final ships below spec for size, not sound.

- Mix video: `libx265 -tag:v hvc1`, `-pix_fmt yuv420p10le`, `-r 60 -g 120` — **the same on BOTH paths**
  (`compose-video` §A and `build_idle_video.py`, since 2026-07-31). The windowed variant RIFEs each
  short Wan segment 24→60 fps ONCE (`interpolate.py`, `--intermediate`-equivalent) *before* the
  schedule concatenates them, so RIFE never touches the full-length window track. Override with
  `--fps` if you ever need the old 24.
- Shorts 4K finish: `hevc_nvenc` (`shorts/upscale_4k.py` — already HEVC).
- `libx264` is acceptable ONLY for throwaway native intermediates (the loop QC pass, `clip_to_short`
  edit steps) that get re-encoded to HEVC before delivery — never for the file that ships.
- **Pre-ship check, mandatory:** `ffprobe` the output and confirm `codec_name` is `hevc` before
  presenting or uploading anything.
- Gotcha: **libx265 has no `-tune stillimage`** (x264-only), so that still-image optimization is not
  available on the shipping path. libx265 also encodes slower than x264 — budget for it.
- Need trailing silence on a track? `ffmpeg -af "apad=pad_dur=N"` — then **re-run the frame and
  metadata**, or the runtime total and the description timestamps go stale.

## Inputs required before running

1. **Mastered tracks** in `output/<session>/tracklist/` (`.flac`, mastered in place; NN-prefixed,
   sorted order — legacy `.wav` is still picked up)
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

# BOTH --songs and --out are RELATIVE TO --session, NOT the repo root.
# Pass "video/Name.mp4", NOT "output/mira_vol1/video/Name.mp4" — the latter DOUBLES the path
# (-> output/mira_vol1/output/mira_vol1/video/Name.mp4). Or pass an ABSOLUTE --out.
$PY src/music_channel/build_idle_video.py \
  --session "output/<session>" \
  --songs "tracklist/mastered" \
  --out "video/<VideoTitle>.mp4"
```

⚠️ **Path traps (both bit a previous session):**
1. **`--out` is relative to the session dir.** `--out "output/mira_vol1/video/x.mp4"` writes to
   `output/mira_vol1/output/mira_vol1/video/x.mp4`. Use `--out "video/x.mp4"`.
2. **Never chain `rm -rf` after a `mv` that can fail.** A just-rendered mp4 can be briefly file-locked
   ("Device or resource busy"); if the `mv` fails and an unguarded `rm -rf` runs next, it deletes the
   render. Always `mv … && rm …` (guarded), or verify the move landed before removing anything.

`--session` defaults to `output/mira_vol1/` (legacy default) — **pass `--session` for any other
volume**; no source edit needed any more.

## What it does internally

1. Crops every animation clip to the art-window aspect ratio (keeps right side)
2. **RIFEs each short segment 24→60 fps** (`interpolate.py`, in place, x264 mid-pipeline encode) —
   the static 1-frame open is skipped
3. Builds a schedule: wind continuous, blink ~7/min, wink every 3 min, gaze every 45 s
4. Concatenates all segments into `_idle_work/window_track.mp4` (2496×1840, `-r 60`)
5. Composites `window_track.mp4` over `framed_cover.png` at position (160,160)
6. Muxes crossfaded audio from the mastered tracklist (0.25 s equal-power crossfade)
7. Encodes 4K H.265 (`libx265 -tag:v hvc1 -pix_fmt yuv420p10le -r 60 -g 120`) + AAC 320k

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
  --thumbnail "output/<session>/cover/framed_cover.png"   # NATIVE res — _prepare_thumbnail auto-fits ≤2 MB (never pre-downscale to 720)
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

Delete `_idle_work/` **by hand — the script does NOT clean it up** (it's ~1.6 GB) and any stale
intermediates. Keep only:
- Final `.mp4`
- `BUILD_LOG.md`
- `.youtube.md` sidecar
- `framed_cover.png` + animation clips (source assets, keep)
