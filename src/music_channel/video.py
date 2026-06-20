"""Compile a mix video — ordered tracks + one looping still -> MP4 (FFmpeg).

Crossfades the given mastered WAVs into one continuous mix (equal-power, so no
mid-transition volume dip), loops the background image under them, and renders a
3840x2160 (4K/UHD, default) H.265/AAC MP4 sized for YouTube — 4K so YouTube serves the
better Opus audio tier instead of the crushed ~126k AAC one. Also writes a `<out>.tracklist.md`
with per-track start timestamps for the video description.

Tracks are given in play order; the on-screen image is static. Default codec is H.265/HEVC
(--codec, ~half the file of H.264 at the same quality, no audio impact); h264 keeps the
x264 `-tune stillimage` optimization (x265 has no such tune).

Usage:
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/video.py \
      --image bg.png --out vol1.mp4 [--crossfade 4] "Track A.wav" "Track B.wav" ...
"""
import argparse
import re
import shutil
import subprocess
from pathlib import Path

WINGET_FFMPEG = Path(r"C:\Users\elius\AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe")

CROSSFADE_SEC = 0.25  # short equal-power overlap to smooth the seam (0 = hard gapless)

# Output resolution. YouTube tiers AUDIO quality by video resolution: 4K (2160p) gets
# served on the high-bitrate Opus path (~160-256k) while 1440p/1080p land on the crushed
# AAC ~126k tier. We default to 4K so a static-image music video gets the best audio YT
# will give it; the cover still is Real-ESRGAN x4 upscaled (4096px+) so it fills 2160p
# with pixels to spare. (default 4k, 2026-06-20)
RES_MAP = {"1440": (2560, 1440), "2160": (3840, 2160), "4k": (3840, 2160)}
DEFAULT_RES = "4k"

# Video codec. Default H.265/HEVC (2026-06-21): ~half the file size of H.264 at equivalent
# quality for the large 4K static-image upload, with ZERO audio impact (audio is a separate
# AAC stream, set below) and no delivered-quality change (YouTube re-encodes on upload anyway;
# the audio tier is resolution-driven, not codec-driven). libx265 has no 'stillimage' tune
# (that's x264-only), so the still-image psychovisual optimization is h264-only; the hvc1 tag
# keeps the HEVC MP4 broadly playable (Apple/QuickTime). libx265 encodes slower than libx264.
CODEC_ARGS = {
    "h264": ["-c:v", "libx264", "-tune", "stillimage"],
    "h265": ["-c:v", "libx265", "-tag:v", "hvc1"],
}
DEFAULT_CODEC = "h265"


def _ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    if WINGET_FFMPEG.exists():
        return str(WINGET_FFMPEG)
    raise FileNotFoundError("ffmpeg not found on PATH or WinGet Links")


def _ffprobe() -> str:
    exe = shutil.which("ffprobe")
    if exe:
        return exe
    cand = WINGET_FFMPEG.with_name("ffprobe.exe")
    if cand.exists():
        return str(cand)
    raise FileNotFoundError("ffprobe not found")


def _duration(ff: str, path: Path) -> float:
    out = subprocess.run(
        [ff, "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(out.stdout.strip())


def _title(path: Path) -> str:
    """Human title = filename minus an optional leading 'NN ' running-order prefix, the
    '[profile_seed]' tag, and extension. The numeric prefix (e.g. '03 sunbeam [...]') sets
    the play order via sorted() WITHOUT polluting the displayed/spoken title."""
    name = path.stem.split(" [")[0].strip()
    return re.sub(r"^\d{1,3}[ ._-]+", "", name).strip()


def _fmt(sec: float) -> str:
    m, s = divmod(int(sec), 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def _afilter(n: int, xfade: float) -> tuple[str, str]:
    """Build the acrossfade chain: image is input 0, tracks are inputs 1..n.

    Equal-power (qsin) curves keep loudness constant through each overlap. Returns
    (filter_complex, final_audio_label). With a hard cut (xfade<=0) we concat instead.
    """
    if n == 1:
        return "", "1:a"
    if xfade <= 0:
        joined = "".join(f"[{i}:a]" for i in range(1, n + 1))
        return f"{joined}concat=n={n}:v=0:a=1[aout]", "[aout]"
    steps, prev = [], "[1:a]"
    for k in range(2, n + 1):
        label = "[aout]" if k == n else f"[a{k}]"
        steps.append(f"{prev}[{k}:a]acrossfade=d={xfade}:c1=qsin:c2=qsin{label}")
        prev = label
    return ";".join(steps), "[aout]"


def compile_video(image: Path, tracks: list[Path], out: Path,
                  xfade: float = CROSSFADE_SEC, res: str = DEFAULT_RES,
                  codec: str = DEFAULT_CODEC) -> Path:
    ff, fp = _ffmpeg(), _ffprobe()
    w, h = RES_MAP[res]

    # Per-track start times for the description. A crossfade overlaps the tail of one
    # track with the head of the next, so each successive track starts `xfade` earlier.
    durs = [_duration(fp, trk) for trk in tracks]
    starts, t = [], 0.0
    for i, d in enumerate(durs):
        starts.append(t)
        t += d - (xfade if i < len(durs) - 1 else 0.0)
    total = t

    filt, aout = _afilter(len(tracks), xfade)

    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ff, "-y", "-loop", "1", "-i", str(image)]
    for trk in tracks:
        cmd += ["-i", str(trk)]
    if filt:
        cmd += ["-filter_complex", filt]
    cmd += [
        "-map", "0:v", "-map", aout,
        "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,"
               f"crop={w}:{h},setsar=1",
        *CODEC_ARGS[codec], "-preset", "medium",
        "-pix_fmt", "yuv420p", "-r", "24", "-g", "48",
        "-c:a", "aac", "-b:a", "320k", "-ar", "44100",
        "-shortest", "-movflags", "+faststart",
        str(out),
    ]
    subprocess.run(cmd, check=True)

    # Tracklist sidecar for the YouTube description.
    md = out.with_suffix(".tracklist.md")
    lines = [f"# {out.stem}", "", "## Tracklist", ""]
    for start, trk in zip(starts, tracks):
        lines.append(f"{_fmt(start)} {_title(trk)}")
    lines += ["", f"_Total: {_fmt(total)}_"]
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {out}")
    print(f"Wrote {md}")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--crossfade", type=float, default=CROSSFADE_SEC,
                    help="overlap seconds between tracks (0 = hard gapless)")
    ap.add_argument("--res", choices=sorted(RES_MAP), default=DEFAULT_RES,
                    help="output resolution; 4k/2160 gets YouTube's better audio tier (default 4k)")
    ap.add_argument("--codec", choices=sorted(CODEC_ARGS), default=DEFAULT_CODEC,
                    help="video codec; h265 ~halves the file at equal quality, no audio impact (default h265)")
    ap.add_argument("tracks", nargs="+")
    args = ap.parse_args()
    compile_video(Path(args.image), [Path(t) for t in args.tracks], Path(args.out),
                  xfade=args.crossfade, res=args.res, codec=args.codec)


if __name__ == "__main__":
    main()
