"""Shared ffprobe/ffmpeg helpers: crossfade timing math + track title parsing.

Split out of the old video.py (the plain-still compile path, retired — CLAUDE.md forbids it
for shipping mixes) so cover_art.py / metadata.py / release_meta.py can keep using this exact
timestamp math without importing a compile path none of them run.
"""
import re
import shutil
import subprocess
from pathlib import Path

WINGET_FFMPEG = Path(r"C:\Users\elius\AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe")

CROSSFADE_SEC = 0.25  # short equal-power overlap to smooth the seam (0 = hard gapless)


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
