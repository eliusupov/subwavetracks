"""Download a reference song to <refs>/mix.wav + its metadata to <refs>/mix.json.

Uses yt-dlp (CLI, via the .venv-baker venv) to grab bestaudio and extract a WAV, and
captures the info JSON (title, duration, chapters, description). Helper for remix.py's
input-based inspiration flow (callers pass their own `refs` dir).

    PY=D:/ai-music/.venv-baker/Scripts/python.exe
    $PY src/music_channel/download.py "https://www.youtube.com/watch?v=7j4WQ5qOBZY"

ffmpeg must be on PATH (winget) for the WAV extraction; we add the winget Links
dir to PATH defensively.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

# Default workspace (D: via the output/ junction); remix.py passes its own refs dir.
REFS = Path(__file__).resolve().parents[2] / "output" / "remix" / "inputs"
WINGET_LINKS = r"C:\Users\elius\AppData\Local\Microsoft\WinGet\Links"


def _ensure_ffmpeg_on_path() -> None:
    if Path(WINGET_LINKS, "ffmpeg.exe").exists():
        os.environ["PATH"] = WINGET_LINKS + os.pathsep + os.environ.get("PATH", "")


def download(url: str, refs: Path = REFS) -> tuple[Path, Path]:
    """Download `url` to refs/mix.wav and write refs/mix.json. Returns both paths."""
    _ensure_ffmpeg_on_path()
    refs.mkdir(parents=True, exist_ok=True)
    audio = refs / "mix.flac"   # FLAC = lossless + lighter than WAV
    meta = refs / "mix.json"

    cmd = [
        sys.executable, "-m", "yt_dlp",
        "-f", "bestaudio",
        "-x", "--audio-format", "flac",
        "--write-info-json",
        "--no-playlist",
        "-o", str(refs / "mix.%(ext)s"),
        url,
    ]
    print(f"[download] {url} -> {audio}")
    proc = subprocess.run(cmd, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        sys.exit(f"[download] yt-dlp failed (exit {proc.returncode})")

    # yt-dlp writes mix.info.json; normalize to mix.json with just what we need.
    info_path = refs / "mix.info.json"
    if info_path.exists():
        info = json.loads(info_path.read_text(encoding="utf-8"))
        meta.write_text(json.dumps({
            "id": info.get("id"),
            "title": info.get("title"),
            "uploader": info.get("uploader") or info.get("channel"),
            "duration": info.get("duration"),
            "webpage_url": info.get("webpage_url") or url,
            "chapters": info.get("chapters") or [],
            "description": info.get("description") or "",
        }, indent=2), encoding="utf-8")
        info_path.unlink(missing_ok=True)

    if not audio.exists():
        sys.exit(f"[download] expected {audio} but it is missing")
    chapters = json.loads(meta.read_text(encoding="utf-8")).get("chapters", []) if meta.exists() else []
    print(f"[download] wrote {audio} ({audio.stat().st_size // 1_000_000} MB); "
          f"{len(chapters)} chapter(s) in {meta.name}")
    return audio, meta


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("url", help="YouTube (or other yt-dlp-supported) URL of the mix")
    args = ap.parse_args()
    download(args.url)
