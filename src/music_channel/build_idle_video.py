"""Build the "alive cover" mix video: the static framed cover with ONLY its art window animated
(wind continuous + ~7 blinks/min + a gaze glance every ~45s + a flirty wink every 3 min, static
open), muxed to the crossfaded mastered tracklist. The gaze glance (eye_glance_4k.mp4) is OPTIONAL
-- if absent the build falls back to wind+blink+wink. Formalized from output/anim_test/_framed_idle2.py
(validated 2026-06-22).

Ships the channel standard: **60 fps, 10-bit** 4K H.265. The native-24 Wan segments are RIFE'd to 60
ONCE EACH (interpolate.py -- the only interpolator, CLAUDE.md), before the schedule concatenates them,
so RIFE never touches the full-length window track.
"""
import argparse
import os
import random
import shutil
import subprocess
import sys
from pathlib import Path

try:
    from music_channel.interpolate import rife_to_fps
    from music_channel.session import audio_files
except ImportError:                                       # run as a bare script
    from interpolate import rife_to_fps
    from session import audio_files

REPO = Path(__file__).resolve().parents[2]   # src/music_channel/ -> repo root
FF = shutil.which("ffmpeg") or r"C:\Users\elius\AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe"
FP = shutil.which("ffprobe") or r"C:\Users\elius\AppData\Local\Microsoft\WinGet\Links\ffprobe.exe"

DEFAULT_SESSION = REPO / "output/mira_vol1"
FPS = 60                                                  # YouTube's cap; the channel standard
XF = 0.25
WX, WY, WW, WH = 160, 160, 2496, 1840                     # art-window geometry (fixed)
WIN_AR = WW / WH
# Per-segment intermediates only (re-encoded before delivery): 8-bit x264 is fine here.
ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
       "-r", "24", "-an", "-vsync", "cfr"]
WINK_EVERY = 180.0
GAZE_EVERY = 45.0


def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def dur(p):
    r = subprocess.run([FP, "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", str(p)], capture_output=True, text=True)
    return float(r.stdout.strip())


def dims(p):
    r = subprocess.run([FP, "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height", "-of", "csv=p=0", str(p)],
                       capture_output=True, text=True)
    return tuple(int(x) for x in r.stdout.strip().split(","))


def build_segments(anim: Path, work: Path, fps: int = FPS):
    """Crop every idle clip to the art window, boomerang the loopable ones, RIFE each to `fps`.
    Returns (seg_files, DUR, has_gaze). Interpolating HERE (short segments, once each) is what
    keeps the 60 fps standard cheap -- never RIFE the full-length window track."""
    wind1, wind2 = anim / "wind_rand_1_4k.mp4", anim / "wind_rand_2_4k.mp4"
    blink = anim / "wink_flirty_1p0s_b_4k.mp4"            # both-eyes blink
    wink = anim / "wink_flirty_1p0s_4k.mp4"               # one-eye flirty wink
    gaze = anim / "eye_glance_4k.mp4"                     # subtle eye-movement; boomeranged -> gaze drifts to the side and eases back to center

    cw, ch = dims(wind1)
    crop_w = round(ch * WIN_AR); crop_x = cw - crop_w     # keep the RIGHT side
    vf = f"crop={crop_w}:{ch}:{crop_x}:0,scale={WW}:{WH},setsar=1"

    seg_files, durations = {}, {}
    for name, src in (("blink", blink), ("wink", wink)):  # one-shot (no reverse)
        f = work / f"{name}.mp4"; run([FF, "-y", "-i", str(src), "-vf", vf, *ENC, str(f)])
        seg_files[name] = f
    # Boomerang (forward+reverse) clips: wind, and -- if present -- the gaze glance (eyes drift to the
    # side, the reverse eases them back to center). Gaze is optional so older sessions still build.
    has_gaze = gaze.exists()
    boomerang_srcs = [("wind1", wind1), ("wind2", wind2)] + ([("gaze", gaze)] if has_gaze else [])
    for name, src in boomerang_srcs:
        f = work / f"{name}.mp4"
        fc = f"[0:v]{vf},split[a][b];[b]reverse,trim=start_frame=1,setpts=PTS-STARTPTS[r];[a][r]concat=n=2:v=1[v]"
        run([FF, "-y", "-i", str(src), "-filter_complex", fc, "-map", "[v]", *ENC, str(f)])
        seg_files[name] = f
    for f in seg_files.values():                          # 24 -> 60 fps, in place, mid-pipeline encode
        rife_to_fps(f, fps, delivery=False)

    rest = work / "rest.png"; run([FF, "-y", "-i", str(wind1), "-frames:v", "1", str(rest)])
    sf = work / "static1f.mp4"
    run([FF, "-y", "-loop", "1", "-i", str(rest), "-frames:v", "1", "-vf", vf, *ENC, str(sf)])
    seg_files["start"] = sf                               # single frame -- nothing to interpolate
    for name, f in seg_files.items():
        durations[name] = dur(f)
    return seg_files, durations, has_gaze


def schedule(durations, total, has_gaze, seed=7):
    """Order of segment names covering `total` seconds of audio: wind continuously, blink ~7/min,
    gaze every ~45 s, flirty wink every 3 min."""
    random.seed(seed)
    order, t, wtog = ["start"], durations["start"], 0
    next_wink, next_gaze = WINK_EVERY, GAZE_EVERY
    n_blink = n_wink = n_gaze = 0
    while t < total + 6:
        for _ in range(random.choice([1, 2])):            # 1-2 wind boomerangs between facial beats
            w = "wind1" if wtog % 2 == 0 else "wind2"; wtog += 1
            order.append(w); t += durations[w]
        if t >= next_wink:                                # flirty wink wins (rarest); every 3 min
            order.append("wink"); t += durations["wink"]; next_wink += WINK_EVERY; n_wink += 1
        elif has_gaze and t >= next_gaze:                  # gaze glance every ~45 s
            order.append("gaze"); t += durations["gaze"]; next_gaze += GAZE_EVERY; n_gaze += 1
        else:
            order.append("blink"); t += durations["blink"]; n_blink += 1
    print(f"{total:.0f}s mix: {n_blink} blinks (~{n_blink/(t/60.0):.1f}/min), {n_gaze} gazes, "
          f"{n_wink} winks, {len(order)} segs", flush=True)
    return order


def concat_window_track(seg_files, order, work: Path, fps: int = FPS) -> Path:
    listf = work / "list.txt"
    listf.write_text("".join(f"file '{seg_files[n].as_posix()}'\n" for n in order), encoding="utf-8")
    wt_mp4 = work / "window_track.mp4"
    print("concat window track...", flush=True)
    run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(listf),
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
         "-r", str(fps), str(wt_mp4)])
    return wt_mp4


def final_cmd(cover, songs, wt_mp4, out, fps: int = FPS):
    """The delivery encode: 4K H.265/HEVC, hvc1 tag, **10-bit + 60 fps** -- the same flags as the
    compose-video §A standard (`.claude/skills/compose-video/SKILL.md`) -- plus AAC 320k."""
    cmd = [FF, "-y", "-loop", "1", "-i", str(cover)]
    for s in songs:
        cmd += ["-i", str(s)]
    cmd += ["-i", str(wt_mp4)]
    wt_idx = 1 + len(songs)
    seg = ["[0:v]setsar=1[bg]"]
    prev = "[1:a]"
    for k in range(2, len(songs) + 1):
        lbl = "[aout]" if k == len(songs) else f"[a{k}]"
        seg.append(f"{prev}[{k}:a]acrossfade=d={XF}:c1=qsin:c2=qsin{lbl}"); prev = lbl
    seg.append(f"[{wt_idx}:v]setsar=1[w]")
    seg.append(f"[bg][w]overlay={WX}:{WY}:shortest=0[vout]")
    cmd += ["-filter_complex", ";".join(seg), "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx265", "-tag:v", "hvc1", "-preset", "medium", "-pix_fmt", "yuv420p10le",
            "-r", str(fps), "-g", str(fps * 2), "-c:a", "aac", "-b:a", "320k", "-ar", "44100",
            "-shortest", "-movflags", "+faststart", str(out)]
    return cmd


def build(session: Path, songs_dir: Path, out: Path, fps: int = FPS):
    cover = session / "cover/framed_cover.png"
    anim = session / "animation"
    songs = audio_files(songs_dir)                        # flac + legacy wav, NN-prefix order
    assert songs, f"no tracks in {songs_dir}"
    assert cover.exists() and (anim / "wind_rand_1_4k.mp4").exists(), "missing cover or idle clips"
    out.parent.mkdir(parents=True, exist_ok=True)
    work = session / "video/_idle_work"; work.mkdir(parents=True, exist_ok=True)
    print(f"{len(songs)} tracks | cover {cover.name}", flush=True)

    seg_files, durations, has_gaze = build_segments(anim, work, fps)
    print("seg durations:", {k: round(v, 3) for k, v in durations.items()}, flush=True)
    total = sum(dur(s) for s in songs) - XF * (len(songs) - 1)
    order = schedule(durations, total, has_gaze)
    wt_mp4 = concat_window_track(seg_files, order, work, fps)

    print("compositing 4K (this is the long part)...", flush=True)
    subprocess.run(final_cmd(cover, songs, wt_mp4, out, fps), check=True)
    print(f"DONE -> {out}", flush=True)
    return out


def _resolve(p, session: Path) -> Path:
    p = Path(p)
    return p if p.is_absolute() else session / p


def main(argv=None):
    # --songs/--out are RELATIVE TO the session dir. Lets the build read mastered copies
    # (e.g. tracklist/mastered/) without touching the protected originals in tracklist/.
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--session", default=str(DEFAULT_SESSION), help="output/<session> dir")
    ap.add_argument("--songs", default="tracklist", help="audio source dir (relative to --session)")
    ap.add_argument("--out", default="video/SubWaveTracks_Vol1.mp4", help="relative to --session")
    ap.add_argument("--fps", type=int, default=FPS, help="delivery fps (RIFE target; 60 = YouTube cap)")
    a = ap.parse_args(argv)
    session = Path(a.session)
    return build(session, _resolve(a.songs, session), _resolve(a.out, session), a.fps)


if __name__ == "__main__":
    os.environ["PYTHONUTF8"] = "1"
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
