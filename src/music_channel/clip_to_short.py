#!/usr/bin/env python
"""clip_to_short.py — turn a short Wan clip into a full-length, alive YouTube Short.

WHY THIS EXISTS
---------------
Rendering Wan video is expensive and our clips are tiny (~2.7 s, ~65 frames). The whole
strategy of this tool is to **manufacture length and life out of a clip we already have**
by editing it into a believable, looping performance — for the dance shorts, but the
*building blocks here are reusable for any character-motion short* (sway, idle, gesture).

Proven + locked 2026-06-24 on Mira (`selfie8_07_0`) at the "my-call @30%" grade, 60 fps.
The full reasoning, every number, and the design philosophy live in
`docs/SHORTS_ANIMATION_PLAYBOOK.md` — read it before changing defaults. Skill: `animate-dance-short`.

THE PIPELINE (stages = reusable techniques)
-------------------------------------------
  1. interpolate    raw clip -> 96 fps (minterpolate=blend). Dense frames are what let us
                    speed motion up later WITHOUT choppiness. This is THE key trick.
  2. build moves    cut the clip into "moves": each = slow wind-up OUT -> anticipation ->
                    accelerating SHARP thrust IN -> hard stop ("hit"). Ease-in at the start
                    smooths the seam from the previous move. Normal / "lazy" / pose variants.
  3. sequence       concat moves into a phrased routine (curated "my-call" or seeded random),
                    biased to BIG motions, with off-beat timing so she's humanly imperfect.
  4. camera         a held-by-hand feel: SUB-PIXEL drift (oversample 2x so it glides, never
                    stair-steps) + an optional slow push-in to build energy.
  5. (speed)        OPTIONAL global speed-up as a post effect (the motion design itself does
                    NOT rely on it — speed lives inside the moves). Default 1.0x.
  6. audio + mux    pick the hottest N seconds of the track (energy+onset analysis) and mux.

USAGE
-----
  PY=D:/ai-music/.venv/Scripts/python.exe   # librosa lives here (auto audio-section pick)
  $PY src/music_channel/clip_to_short.py \
      --clip  output/.../selfie8_07_0.mp4 \
      --track "output/.../10 current [...].wav" \
      --out   output/.../mira_dance_short.mp4
  # full reproduction of the locked file is the default: 15 s, 60 fps, density 30, my-call,
  # 1.0x, pushin camera, 864x1280 (upscale to 1080x1920 afterwards, separately).

Only ffmpeg/ffprobe are required for video; librosa (in .venv) is only needed for the
automatic best-section pick (`--audio-start auto`). Everything runs on CPU.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# THE LOCKED RECIPE (see docs/SHORTS_ANIMATION_PLAYBOOK.md for the derivation of every number)
# ---------------------------------------------------------------------------
INTERP_FPS = 96            # interpolate the raw clip to this before cutting (the "frame bank")
INTERP_MODE = "blend"      # DEFAULT. blend = safe on Wan's SLOW output; a FAST/dynamic clip ghosts
                           # (double image) on blend -> pass --interp-mode mci (sharper, can warp
                           # edges). Rule + evidence: docs/SHORTS_ANIMATION_PLAYBOOK.md.

# Moves are cut from the 96 fps source. Frame numbers are in 96 fps space (= orig_frame * 4).
# Peaks are expressed as a FRACTION of the interpolated frame count so the recipe transfers to
# clips of other lengths; the defaults are the content-picked poses for selfie8_07_0 (a beach
# lean: frame 0 = closest to camera / most expressive, higher frame = pulled further back).
PEAK_FRAC = {"B": 0.46, "C": 0.62, "D": 0.73}   # B shallow, C mid, D deep ("bigger = fuller")
MID_FRAC = 0.40                                   # thrust hand-off point, as a fraction of the peak
EASE_FRAMES = 10                                  # first N frames of the wind-up = gentle ease-in (seam smoother)

# Per-segment SPEED is setpts=(PTS)/divisor  ->  bigger divisor = FASTER.
THRUST_1 = 5.0             # first half of the inward thrust (fast)
THRUST_2 = 8.0             # second half (faster) -> the SHARP finish; the hard stop then "hits"
ANTIC_NORMAL = 0.06        # anticipation hold at the far pose, before the thrust (seconds)
HIT_NORMAL = 0.10          # hard-stop hold after landing the thrust ("the hit")
ANTIC_LAZY = 0.10
HIT_LAZY = 0.13
HIT_POSE = 0.27            # the deep "Dp" pose: same move, much longer hold = a musical accent

# WIND-UP speed (BM) is how we tune MOTION DENSITY without any global speed change: a slower
# wind-up = a longer move = fewer moves fit in the clip. Measured ladder (% = fewer moves than
# the busy baseline). 30% was the locked sweet spot; 40% dragged, 20% was a touch busy.
DENSITY_BM = {0: 3.5, 20: 2.3, 25: 1.9, 30: 1.75, 40: 1.2}
LAZY_BM_RATIO = 0.857      # "lazy" variant winds up slower still (1.75 -> 1.5) -> off-beat drift
BE_RATIO = 0.74            # ease-in divisor relative to the wind-up divisor (BE = BM * ratio)

# Curated "my-call" phrasing: open medium, GROW into big motions, land deep POSE holds on phrase
# boundaries (~every 4-5 moves), sprinkle "lazy" (l) moves for human off-beat feel, end on a pose.
MYCALL_SEQ = ["C", "B", "Cl", "D", "Dp", "C", "D", "Bl", "D", "Cl", "Dp"]
# Seeded-random alternative: a big-motion-weighted backbone with ~33% chance of a lazy variant.
RANDOM_BACKBONE = ["C", "D", "C", "B", "D", "C", "D", "B"]
RANDOM_LAZY_PROB = 0.33

# Camera: drift is done on a 2x-oversampled canvas so integer crop/pan steps become sub-pixel and
# glide (a plain crop pan stair-steps and looks robotic). Slow sine periods = a held hand, not a
# wobble. Push-in lifts energy and helps hide loop repetition.
OVERSAMPLE = 2
DRIFT_PX = 6               # effective handheld amplitude (x); y uses 0.75x of this
DRIFT_PERIOD_X = 8.0       # seconds per drift cycle (x)
DRIFT_PERIOD_Y = 11.0      # seconds (y) — coprime-ish with x so the path never obviously repeats
PUSH_IN = 0.05             # zoom grows 1.0 -> 1.0+PUSH_IN across the whole clip
ZOOM_BASE = 1.0            # set slightly >1.0 (e.g. 1.01) if you want drift present from the very first frame


def run(cmd: list[str]) -> None:
    """Run a command, surfacing ffmpeg's stderr only on failure."""
    p = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if p.returncode != 0:
        sys.stderr.write(p.stderr[-4000:])
        raise SystemExit(f"command failed ({p.returncode}): {' '.join(cmd[:3])} ...")


def ffprobe_frames(path: Path) -> int:
    out = subprocess.check_output(
        ["ffprobe", "-v", "quiet", "-count_frames",
         "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames",
         "-of", "csv=p=0", str(path)], text=True).strip()
    return int(out)


def ffprobe_duration(path: Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(path)], text=True).strip()
    return float(out)


# ---------------------------------------------------------------------------
# Stage 1 — interpolate (the frame bank)
# ---------------------------------------------------------------------------
def interpolate(clip: Path, work: Path, fps: int, mode: str) -> Path:
    out = work / "source_interp.mp4"
    run(["ffmpeg", "-y", "-i", str(clip),
         "-vf", f"minterpolate=fps={fps}:mi_mode={mode}",
         "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", str(out)])
    return out


# ---------------------------------------------------------------------------
# Stage 2 — build one move
# ---------------------------------------------------------------------------
def build_move(src: Path, out: Path, *, peak: int, mid: int, be: float, bm: float,
               antic: float, hit: float, fps: int) -> None:
    """A single move: ease-in -> wind-up OUT (+anticipation) -> thrust IN (t1 fast, t2 sharp) -> HIT.

    Forward (0 -> peak) pulls the body AWAY from camera (the wind-up); the reverse (peak -> 0)
    leans back IN toward camera and is the powerful accent — fast and accelerating to a hard stop.
    """
    fc = (
        f"[0:v]trim=end_frame={EASE_FRAMES},setpts=(PTS-STARTPTS)/{be}[we];"
        f"[0:v]trim=start_frame={EASE_FRAMES}:end_frame={peak},setpts=(PTS-STARTPTS)/{bm},"
        f"tpad=stop_mode=clone:stop_duration={antic}[wm];"
        f"[0:v]trim=start_frame={mid}:end_frame={peak},reverse,setpts=(PTS-STARTPTS)/{THRUST_1}[t1];"
        f"[0:v]trim=end_frame={mid},reverse,setpts=(PTS-STARTPTS)/{THRUST_2},"
        f"tpad=stop_mode=clone:stop_duration={hit}[t2];"
        f"[we][wm][t1][t2]concat=n=4:v=1:a=0[o]"
    )
    run(["ffmpeg", "-y", "-i", str(src), "-filter_complex", fc, "-map", "[o]",
         "-r", str(fps), "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", str(out)])


def build_move_set(src: Path, work: Path, *, density: int, fps: int) -> dict[str, Path]:
    """Build B/C/D plus their 'lazy' (l) variants and the deep pose 'Dp'."""
    nframes = ffprobe_frames(src)
    bm = bm_for_density(density)
    bm_lazy = bm * LAZY_BM_RATIO
    peaks = {k: max(2, min(nframes - 1, round(v * nframes))) for k, v in PEAK_FRAC.items()}
    mids = {k: max(1, round(MID_FRAC * p)) for k, p in peaks.items()}
    moves: dict[str, Path] = {}
    for k in ("B", "C", "D"):
        moves[k] = work / f"m{k}.mp4"
        build_move(src, moves[k], peak=peaks[k], mid=mids[k], be=bm * BE_RATIO, bm=bm,
                   antic=ANTIC_NORMAL, hit=HIT_NORMAL, fps=fps)
        moves[k + "l"] = work / f"m{k}l.mp4"
        build_move(src, moves[k + "l"], peak=peaks[k], mid=mids[k], be=bm_lazy * BE_RATIO,
                   bm=bm_lazy, antic=ANTIC_LAZY, hit=HIT_LAZY, fps=fps)
    moves["Dp"] = work / "mDp.mp4"
    build_move(src, moves["Dp"], peak=peaks["D"], mid=mids["D"], be=bm * BE_RATIO, bm=bm,
               antic=ANTIC_NORMAL, hit=HIT_POSE, fps=fps)
    return moves


def bm_for_density(pct: int) -> float:
    """Piecewise-linear wind-up divisor for a 'fewer moves' percentage (see DENSITY_BM)."""
    pts = sorted(DENSITY_BM.items())
    if pct <= pts[0][0]:
        return pts[0][1]
    if pct >= pts[-1][0]:
        return pts[-1][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:], strict=False):
        if x0 <= pct <= x1:
            return y0 + (y1 - y0) * (pct - x0) / (x1 - x0)
    return DENSITY_BM[30]


# ---------------------------------------------------------------------------
# Stage 3 — sequence the moves into a routine
# ---------------------------------------------------------------------------
def build_sequence(moves: dict[str, Path], work: Path, *, mode: str, seed: int,
                   min_seconds: float) -> Path:
    order: list[str] = []
    if mode == "mycall":
        # Repeat the curated phrase until we have enough material to cover the clip.
        while sum(ffprobe_duration(moves[m]) for m in order) < min_seconds + 2:
            order += MYCALL_SEQ
    else:  # seeded random, big-motion weighted
        import random
        rng = random.Random(seed)
        i = 0
        while sum(ffprobe_duration(moves[m]) for m in order) < min_seconds + 2:
            mv = RANDOM_BACKBONE[i % len(RANDOM_BACKBONE)]
            if rng.random() < RANDOM_LAZY_PROB:
                mv += "l"
            order.append(mv)
            i += 1
    listfile = work / "sequence.txt"
    # absolute paths: the concat demuxer resolves relative entries against the LIST file's dir
    listfile.write_text("".join(f"file '{moves[m].resolve().as_posix()}'\n" for m in order))
    out = work / "sequence.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listfile),
         "-c", "copy", str(out)])
    print("  sequence:", " ".join(order))
    return out


# ---------------------------------------------------------------------------
# Stage 4 (+5) — camera, optional global speed, trim to length
# ---------------------------------------------------------------------------
def camera_pass(seq: Path, work: Path, *, camera: str, w: int, h: int, fps: int,
                duration: float, speed: float, drift_px: float, push_in: float) -> Path:
    total = duration * fps
    ow, oh = w * OVERSAMPLE, h * OVERSAMPLE
    ampx, ampy = drift_px * OVERSAMPLE, drift_px * OVERSAMPLE * 0.75
    pre = f"setpts=PTS/{speed}," if abs(speed - 1.0) > 1e-6 else ""

    if camera == "pushin":
        # zoompan supports float zoom + sub-pixel pan; 'on' = output frame index.
        vf = (
            f"{pre}scale={ow}:{oh}:force_original_aspect_ratio=increase,crop={ow}:{oh},"
            f"zoompan=z='min({ZOOM_BASE}+{push_in}*on/{total:.0f},{ZOOM_BASE + push_in})':"
            f"x='iw/2-(iw/zoom/2)+{ampx}*sin(2*PI*on/{DRIFT_PERIOD_X * fps:.0f})':"
            f"y='ih/2-(ih/zoom/2)+{ampy}*sin(2*PI*on/{DRIFT_PERIOD_Y * fps:.0f})':"
            f"d=1:s={w}x{h}:fps={fps},trim=duration={duration},setpts=PTS-STARTPTS"
        )
    elif camera == "drift":
        # No zoom: oversample, crop a window that drifts on a slow sine (t = seconds), downscale.
        mw, mh = ow + 72, oh + 108            # margin to pan within
        bx, by = (mw - ow) / 2, (mh - oh) / 2
        vf = (
            f"{pre}scale={mw}:{mh}:force_original_aspect_ratio=increase,crop={mw}:{mh},"
            f"crop={ow}:{oh}:'{bx}+{ampx*0.83}*sin(2*PI*t/{DRIFT_PERIOD_X})':"
            f"'{by}+{ampy*0.89}*sin(2*PI*t/{DRIFT_PERIOD_Y})',"
            f"scale={w}:{h},fps={fps},trim=duration={duration},setpts=PTS-STARTPTS"
        )
    else:  # none
        vf = (f"{pre}scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
              f"fps={fps},trim=duration={duration},setpts=PTS-STARTPTS")

    out = work / "video.mp4"
    # -stream_loop -1 guarantees we can always fill the duration (and is required when speed>1
    # shortens the material below the target length).
    run(["ffmpeg", "-y", "-stream_loop", "-1", "-i", str(seq), "-vf", vf,
         "-t", str(duration), "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", str(out)])
    return out


# ---------------------------------------------------------------------------
# Stage 6 — audio: pick the hottest section, then mux
# ---------------------------------------------------------------------------
def best_section(track: Path, duration: float, window: float = 5.0) -> float:
    """Return the start time (s) of the most energetic + active `duration`-long window."""
    try:
        import librosa
        import numpy as np
    except Exception:
        print("  librosa unavailable -> audio-start 0.0")
        return 0.0
    y, sr = librosa.load(str(track), sr=22050, mono=True)
    win = int(sr * window)
    onset = librosa.onset.onset_strength(y=y, sr=sr, hop_length=512)
    times, rms, flux = [], [], []
    for s in range(0, max(1, len(y) - win), win):
        seg = onset[int(s / 512):int((s + win) / 512)]
        times.append(s / sr)
        rms.append(float(np.sqrt(np.mean(y[s:s + win] ** 2))))
        flux.append(float(np.mean(seg)) if len(seg) else 0.0)
    mr, mf = max(rms) or 1.0, max(flux) or 1.0
    track_len = len(y) / sr
    scores = [(t, 0.5 * r / mr + 0.5 * f / mf) for t, r, f in zip(times, rms, flux, strict=False)
              if t + duration <= track_len]
    if not scores:
        return 0.0
    start = max(scores, key=lambda x: x[1])[0]
    print(f"  best audio section: {start:.0f}s–{start + duration:.0f}s")
    return start


def extract_audio(track: Path, work: Path, start: float, duration: float) -> Path:
    out = work / "audio.flac"   # FLAC scratch = lossless + lighter than WAV
    run(["ffmpeg", "-y", "-ss", str(start), "-t", str(duration), "-i", str(track), str(out)])
    return out


def mux(video: Path, audio: Path, out: Path) -> None:
    run(["ffmpeg", "-y", "-i", str(video), "-i", str(audio),
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(out)])


# ---------------------------------------------------------------------------
def main() -> None:
    ap = argparse.ArgumentParser(description="Wan clip -> alive YouTube Short (see docs/SHORTS_ANIMATION_PLAYBOOK.md)")
    ap.add_argument("--clip", required=True, type=Path, help="source Wan clip")
    ap.add_argument("--track", required=True, type=Path, help="music track (.wav)")
    ap.add_argument("--out", required=True, type=Path, help="output .mp4")
    ap.add_argument("--duration", type=float, default=15.0)
    ap.add_argument("--fps", type=int, default=60, help="output fps (YouTube Shorts supports up to 60)")
    ap.add_argument("--density", type=int, default=30, help="%% fewer moves vs busy baseline (0/20/25/30/40)")
    ap.add_argument("--sequence", choices=["mycall", "random"], default="mycall")
    ap.add_argument("--seed", type=int, default=11, help="seed for --sequence random")
    ap.add_argument("--speed", type=float, default=1.0, help="OPTIONAL global speed (post effect); 1.0 = locked")
    ap.add_argument("--camera", choices=["pushin", "drift", "none"], default="pushin")
    ap.add_argument("--drift-px", type=float, default=DRIFT_PX, help="handheld drift amplitude (effective px)")
    ap.add_argument("--push-in", type=float, default=PUSH_IN, help="zoom growth over the clip (pushin camera)")
    ap.add_argument("--interp-mode", choices=["blend", "mci"], default=INTERP_MODE,
                    help="96fps frame-bank mode: blend (slow clips, default) | mci (fast/dynamic "
                         "clips — sharper, no ghosting). See SHORTS_ANIMATION_PLAYBOOK.md.")
    # Output size. Default = the 27:40 source aspect of the legacy Wan clips (no crop, no stretch).
    # For a TRUE 9:16 Short pass --width 720 --height 1280: the camera pass cover-CROPS, so a
    # 27:40 source is centre-cropped, never squashed (playbook: "render the source at true 9:16").
    ap.add_argument("--width", type=int, default=864)
    ap.add_argument("--height", type=int, default=1280)
    ap.add_argument("--audio-start", default="auto", help="'auto' (energy pick) or a start time in seconds")
    ap.add_argument("--keep-work", action="store_true", help="keep the intermediate work dir")
    args = ap.parse_args()

    args.out.parent.mkdir(parents=True, exist_ok=True)
    work = args.out.parent / (args.out.stem + "_work")
    work.mkdir(parents=True, exist_ok=True)

    print("1/6 interpolate ->", INTERP_FPS, "fps")
    src = interpolate(args.clip, work, INTERP_FPS, args.interp_mode)
    print("2/6 build moves (density", args.density, "-> wind-up BM", round(bm_for_density(args.density), 3), ")")
    moves = build_move_set(src, work, density=args.density, fps=args.fps)
    print("3/6 sequence (", args.sequence, ")")
    seq = build_sequence(moves, work, mode=args.sequence, seed=args.seed, min_seconds=args.duration)
    print("4/6 camera (", args.camera, ") + speed", args.speed)
    video = camera_pass(seq, work, camera=args.camera, w=args.width, h=args.height, fps=args.fps,
                        duration=args.duration, speed=args.speed, drift_px=args.drift_px,
                        push_in=args.push_in)
    print("5/6 audio")
    start = best_section(args.track, args.duration) if args.audio_start == "auto" else float(args.audio_start)
    audio = extract_audio(args.track, work, start, args.duration)
    print("6/6 mux ->", args.out)
    mux(video, audio, args.out)

    if not args.keep_work:
        shutil.rmtree(work, ignore_errors=True)   # user rule: clean intermediates at every stage
    print(f"done: {args.out}  ({args.width}x{args.height} @ {args.fps}fps, {args.duration:.0f}s) "
          f"-> upscale to 1080x1920 separately for YouTube")


if __name__ == "__main__":
    main()
