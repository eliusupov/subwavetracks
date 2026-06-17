"""Overlay (Module B-pre) — mix an SA3 instrumental with an isolated vocal stem.

v1: level-balanced overlay via FFmpeg, trimmed to the instrumental's length.
Tempo is matched by generating both at the same BPM (170-175). Key alignment
(pitch-matching the vocal to the instrumental) is a planned refinement.
"""
import shutil
import subprocess
import sys
from pathlib import Path

WINGET_FFMPEG = Path(
    r"C:\Users\elius\AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe"
)


def _ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    if WINGET_FFMPEG.exists():
        return str(WINGET_FFMPEG)
    raise FileNotFoundError("ffmpeg not found on PATH or WinGet Links")


def overlay(instrumental: str | Path, vocal: str | Path, out_path: str | Path,
            vocal_gain: float = 0.9) -> Path:
    """Mix vocal over instrumental, trimmed to the instrumental length."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        _ffmpeg(), "-y",
        "-i", str(instrumental),
        "-i", str(vocal),
        "-filter_complex",
        f"[1:a]volume={vocal_gain}[v];"
        f"[0:a][v]amix=inputs=2:duration=first:normalize=0[a]",
        "-map", "[a]", "-c:a", "pcm_s16le",
        str(out_path),
    ]
    subprocess.run(cmd, check=True)
    return out_path


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("usage: mix.py <instrumental.wav> <vocal_stem.wav> [out.wav]")
    instrumental, vocal = Path(sys.argv[1]), Path(sys.argv[2])
    out = Path(sys.argv[3]) if len(sys.argv) > 3 else \
        instrumental.parent / f"{instrumental.stem}__{vocal.stem}.wav"
    print(f"Wrote {overlay(instrumental, vocal, out)}")
