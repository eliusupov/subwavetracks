"""Turn a clip into a SEAMLESS comeback (boomerang) loop -- forward + reversed -- so it eases
back to its first frame with the motion's velocity reversing at both ends (a pendulum), with NO
end-snap. Deterministic, CPU-only ffmpeg: far cheaper and more reliable than re-generating a Wan
clip just to close the loop (the model can't hit a seamless return on its own -- measured
first-vs-last frame diff ~6.5 on the wind idles). Use for idle cover animations (wind/breathing)
that don't return to their start frame; NOT for one-shot gestures whose reverse reads wrong.

  D:/ai-music/.venv/Scripts/python.exe src/music_channel/loopify.py in.mp4 out.mp4
"""
import argparse
import shutil
import subprocess
from pathlib import Path

WINGET_FFMPEG = Path(r"C:\Users\elius\AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe")


def _ffmpeg() -> str:
    return shutil.which("ffmpeg") or (str(WINGET_FFMPEG) if WINGET_FFMPEG.exists() else "ffmpeg")


def boomerang(inp: Path, out: Path, *, keep_audio: bool = False, crf: int = 16) -> Path:
    """Forward (frames 0..N-1) then reverse (N-2..0): the reverse's first frame (== forward's
    last) is dropped so the turnaround isn't a 1-frame freeze. Result wraps rest->rest with the
    sway easing out and back -- a velocity-continuous pendulum loop, no positional or velocity
    snap. Re-encodes (libx264 crf 16, near-transparent); arbitrary input resolution."""
    ff = _ffmpeg()
    fc = ("[0:v]split[a][b];"
          "[b]reverse,trim=start_frame=1,setpts=PTS-STARTPTS[r];"
          "[a][r]concat=n=2:v=1[v]")
    cmd = [ff, "-y", "-i", str(inp), "-filter_complex", fc, "-map", "[v]"]
    cmd += [] if keep_audio else ["-an"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
            "-pix_fmt", "yuv420p", str(out)]
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(cmd, check=True)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--keep-audio", action="store_true", help="keep the source audio (default: drop)")
    ap.add_argument("--crf", type=int, default=16)
    args = ap.parse_args()
    boomerang(Path(args.input), Path(args.output), keep_audio=args.keep_audio, crf=args.crf)
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
