"""Build the Mira Vol 1 "alive cover" video: the static framed cover with ONLY its art window
animated (wind continuous + ~7 blinks/min + a gaze glance every ~45s + a flirty wink every 3 min,
static open), muxed to the 14-track crossfaded mix. The gaze glance (eye_glance_4k.mp4) is OPTIONAL
-- if absent the build falls back to wind+blink+wink. Formalized from output/anim_test/_framed_idle2.py
(validated 2026-06-22).
"""
import os
import random
import shutil
import subprocess
import sys
from pathlib import Path

try:
    from music_channel.session import audio_files
except ImportError:                                       # run as a bare script
    from session import audio_files

os.environ["PYTHONUTF8"] = "1"
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

REPO = Path(__file__).resolve().parents[2]   # src/music_channel/ -> repo root
FF = shutil.which("ffmpeg") or r"C:\Users\elius\AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe"
FP = shutil.which("ffprobe") or r"C:\Users\elius\AppData\Local\Microsoft\WinGet\Links\ffprobe.exe"

S = REPO / "output/mira_vol1"
COVER = S / "cover/framed_cover.png"
A = S / "animation"
# Optional CLI: --songs <dir> (audio source, default tracklist/) and --out <path>. Lets the build
# read mastered copies (e.g. tracklist_eq/) without touching the protected originals in tracklist/.
import argparse

_ap = argparse.ArgumentParser()
_ap.add_argument("--songs", default="tracklist")
_ap.add_argument("--out", default="video/SubWaveTracks_Vol1.mp4")
_args, _ = _ap.parse_known_args()
_songs_dir = Path(_args.songs); _songs_dir = _songs_dir if _songs_dir.is_absolute() else S / _songs_dir
OUT = Path(_args.out); OUT = OUT if OUT.is_absolute() else S / _args.out
OUT.parent.mkdir(parents=True, exist_ok=True)
WORK = S / "video/_idle_work"; WORK.mkdir(parents=True, exist_ok=True)
SONGS = audio_files(_songs_dir)                          # flac + legacy wav, NN-prefix order
XF = 0.25
random.seed(7)

WX, WY, WW, WH = 160, 160, 2496, 1840                     # art-window geometry (fixed)
WIN_AR = WW / WH
ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
       "-r", "24", "-an", "-vsync", "cfr"]

WIND1, WIND2 = A / "wind_rand_1_4k.mp4", A / "wind_rand_2_4k.mp4"
BLINK = A / "wink_flirty_1p0s_b_4k.mp4"                   # both-eyes blink
WINK = A / "wink_flirty_1p0s_4k.mp4"                      # one-eye flirty wink
GAZE = A / "eye_glance_4k.mp4"                            # subtle eye-movement; boomeranged -> gaze drifts to the side and eases back to center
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


assert SONGS, "no tracks in tracklist/"
assert COVER.exists() and WIND1.exists(), "missing cover or idle clips"
print(f"{len(SONGS)} tracks | cover {COVER.name}", flush=True)

cw, ch = dims(WIND1)
crop_w = round(ch * WIN_AR); crop_x = cw - crop_w        # keep the RIGHT side
VF = f"crop={crop_w}:{ch}:{crop_x}:0,scale={WW}:{WH},setsar=1"

seg_files, DUR = {}, {}
for name, src in (("blink", BLINK), ("wink", WINK)):     # one-shot (no reverse)
    f = WORK / f"{name}.mp4"; run([FF, "-y", "-i", str(src), "-vf", VF, *ENC, str(f)])
    seg_files[name] = f; DUR[name] = dur(f)
# Boomerang (forward+reverse) clips: wind, and -- if present -- the gaze glance (eyes drift to the
# side, the reverse eases them back to center). Gaze is optional so older sessions still build.
HAS_GAZE = GAZE.exists()
boomerang_srcs = [("wind1", WIND1), ("wind2", WIND2)] + ([("gaze", GAZE)] if HAS_GAZE else [])
for name, src in boomerang_srcs:
    f = WORK / f"{name}.mp4"
    fc = f"[0:v]{VF},split[a][b];[b]reverse,trim=start_frame=1,setpts=PTS-STARTPTS[r];[a][r]concat=n=2:v=1[v]"
    run([FF, "-y", "-i", str(src), "-filter_complex", fc, "-map", "[v]", *ENC, str(f)])
    seg_files[name] = f; DUR[name] = dur(f)
rest = WORK / "rest.png"; run([FF, "-y", "-i", str(WIND1), "-frames:v", "1", str(rest)])
sf = WORK / "static1f.mp4"; run([FF, "-y", "-loop", "1", "-i", str(rest), "-frames:v", "1", "-vf", VF, *ENC, str(sf)])
seg_files["start"] = sf; DUR["start"] = dur(sf)
print("seg durations:", {k: round(v, 3) for k, v in DUR.items()}, flush=True)

total = sum(dur(s) for s in SONGS) - XF * (len(SONGS) - 1)
order, t, wtog = ["start"], DUR["start"], 0
next_wink, next_gaze = WINK_EVERY, GAZE_EVERY
n_blink = n_wink = n_gaze = 0
while t < total + 6:
    for _ in range(random.choice([1, 2])):               # 1-2 wind boomerangs between facial beats
        w = "wind1" if wtog % 2 == 0 else "wind2"; wtog += 1
        order.append(w); t += DUR[w]
    if t >= next_wink:                                    # flirty wink wins (rarest); every 3 min
        order.append("wink"); t += DUR["wink"]; next_wink += WINK_EVERY; n_wink += 1
    elif HAS_GAZE and t >= next_gaze:                     # gaze glance every ~45 s
        order.append("gaze"); t += DUR["gaze"]; next_gaze += GAZE_EVERY; n_gaze += 1
    else:
        order.append("blink"); t += DUR["blink"]; n_blink += 1
print(f"{total:.0f}s mix: {n_blink} blinks (~{n_blink/(t/60.0):.1f}/min), {n_gaze} gazes, {n_wink} winks, {len(order)} segs", flush=True)

listf = WORK / "list.txt"
listf.write_text("".join(f"file '{seg_files[n].as_posix()}'\n" for n in order), encoding="utf-8")
wt_mp4 = WORK / "window_track.mp4"
print("concat window track...", flush=True)
run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(listf),
     "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "24", str(wt_mp4)])

cmd = [FF, "-y", "-loop", "1", "-i", str(COVER)]
for s in SONGS:
    cmd += ["-i", str(s)]
cmd += ["-i", str(wt_mp4)]
wt_idx = 1 + len(SONGS)
seg = ["[0:v]setsar=1[bg]"]
prev = "[1:a]"
for k in range(2, len(SONGS) + 1):
    lbl = "[aout]" if k == len(SONGS) else f"[a{k}]"
    seg.append(f"{prev}[{k}:a]acrossfade=d={XF}:c1=qsin:c2=qsin{lbl}"); prev = lbl
seg.append(f"[{wt_idx}:v]setsar=1[w]")
seg.append(f"[bg][w]overlay={WX}:{WY}:shortest=0[vout]")
# Final encode matches the channel standard (video.py): 4K H.265/HEVC, hvc1 tag, preset medium,
# x265 default crf, AAC 320k. ~half the file of H.264; the 4K resolution secures YouTube's top audio tier.
cmd += ["-filter_complex", ";".join(seg), "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx265", "-tag:v", "hvc1", "-preset", "medium", "-pix_fmt", "yuv420p",
        "-r", "24", "-g", "48", "-c:a", "aac", "-b:a", "320k", "-ar", "44100",
        "-shortest", "-movflags", "+faststart", str(OUT)]
print("compositing 4K (this is the long part)...", flush=True)
subprocess.run(cmd, check=True)
print(f"DONE -> {OUT}", flush=True)
