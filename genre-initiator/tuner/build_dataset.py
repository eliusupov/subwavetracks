"""Generic, spec-driven LoRA dataset builder for ANY genre.

A genre-parameterized port of `tuner/build_dataset.py` (which is hardcoded to
liquid-DnB). Reads a genre spec (see genre-initiator/templates/genre_spec.template.yaml),
optionally downloads the reference mix, and slices the selected chapters into per-track
training WAVs under the spec's workspace `dataset/` dir (edge-trimming each boundary to
skip beatmatched crossfades).

    PY=D:/ai-music/.venv-baker/Scripts/python.exe
    $PY genre-initiator/tuner/build_dataset.py --spec genre-initiator/specs/<genre>.yaml --download
    $PY genre-initiator/tuner/build_dataset.py --spec ...                 --list
    $PY genre-initiator/tuner/build_dataset.py --spec ...                            # slice

Heavy audio lives on D: per the spec's `workspace` (never C:). See the genre-initiator
playbook. The next stage is annotate.py.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import soundfile as sf
import yaml

# Windows cp1252 stdout crashes when printing non-cp1252 chapter titles (e.g. Japanese
# vaporwave track names) — the channel's documented gotcha (see remix.py). Reconfigure to UTF-8.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

WINGET_LINKS = r"C:\Users\elius\AppData\Local\Microsoft\WinGet\Links"


def _ensure_ffmpeg_on_path() -> None:
    if Path(WINGET_LINKS, "ffmpeg.exe").exists():
        os.environ["PATH"] = WINGET_LINKS + os.pathsep + os.environ.get("PATH", "")


def load_spec(path: str) -> dict:
    spec = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    for req in ("genre", "workspace", "source_url"):
        if not spec.get(req):
            sys.exit(f"[build] spec missing required key: {req}")
    return spec


def download(spec: dict, ws: Path) -> None:
    """yt-dlp the reference mix to <workspace>/mix.wav + mix.info.json (kept for chapters)."""
    _ensure_ffmpeg_on_path()
    ws.mkdir(parents=True, exist_ok=True)
    wav = ws / "mix.wav"
    if wav.exists():
        print(f"[build] {wav} already present — skipping download")
        return
    cmd = [
        sys.executable, "-m", "yt_dlp", "-f", "bestaudio",
        "-x", "--audio-format", "wav", "--write-info-json", "--no-playlist",
        "-o", str(ws / "mix.%(ext)s"), spec["source_url"],
    ]
    print(f"[build] downloading {spec['source_url']} -> {wav}")
    proc = subprocess.run(cmd, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        sys.exit(f"[build] yt-dlp failed (exit {proc.returncode})")
    if not wav.exists():
        sys.exit(f"[build] expected {wav} but it is missing")


def _slug(text: str, idx: int) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_").lower()[:48]
    return s or f"track_{idx:02d}"


def load_chapters(ws: Path):
    info = json.loads((ws / "mix.info.json").read_text(encoding="utf-8"))
    ch = info.get("chapters") or []
    total = float(info.get("duration") or 0)
    for i, c in enumerate(ch):
        if i + 1 < len(ch) and not c.get("end_time"):
            c["end_time"] = ch[i + 1].get("start_time")
    return ch, total


def selection_indices(spec: dict, ch: list) -> list[int]:
    sel = spec.get("selection", "all")
    if sel == "all" or sel is None:
        return list(range(len(ch)))
    return [int(i) for i in sel]


def list_tracks(ws: Path, spec: dict):
    ch, total = load_chapters(ws)
    sel = set(selection_indices(spec, ch))
    print(f"mix: {total/60:.1f} min, {len(ch)} chapters  (selection: {len(sel)})\n")
    for i, c in enumerate(ch):
        s = c.get("start_time", 0)
        mark = " *" if i in sel else "  "
        print(f"{mark}{i:02d}  {int(s)//60:>3}:{int(s)%60:02d}  {c.get('title','')}")


def build(ws: Path, spec: dict):
    ch, total = load_chapters(ws)
    sel = selection_indices(spec, ch)
    edge = float(spec.get("edge_trim_sec", 5.0))
    min_slice = float(spec.get("min_slice_sec", 40.0))
    wav = ws / "mix.wav"
    sr = sf.info(str(wav)).samplerate
    out_dir = ws / "dataset"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.wav"):
        old.unlink()

    written = []
    for n, idx in enumerate(sel, 1):
        c = ch[idx]
        start = float(c.get("start_time", 0))
        end = float(c.get("end_time") or total)
        s = start + edge
        e = end - edge
        dur = e - s
        title = c.get("title", "")
        if dur < min_slice:
            print(f"  [WARN] chapter {idx} '{title}' only {dur:.0f}s after trim")
        data, _ = sf.read(str(wav), start=int(s * sr), stop=int(e * sr))
        out = out_dir / f"{n:02d}_{_slug(title, idx)}.wav"
        sf.write(str(out), data, sr)
        written.append((out.name, title, dur))
        print(f"  {out.name:44s} {dur:5.0f}s  {title}")

    print(f"\n[build] wrote {len(written)} tracks -> {out_dir}")
    return written


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True, help="path to the genre spec yaml")
    ap.add_argument("--download", action="store_true", help="download the mix first")
    ap.add_argument("--list", action="store_true", help="print mix tracklist + selection")
    args = ap.parse_args()
    spec = load_spec(args.spec)
    ws = Path(spec["workspace"])
    if args.download:
        download(spec, ws)
    if args.list:
        list_tracks(ws, spec)
    else:
        build(ws, spec)
