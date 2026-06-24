"""Download the FULL training tracks for the liquid-DnB LoRA (intro + outro intact).

REPLACES the old DJ-mix slicer. We used to cut chapter slices out of one continuous
mix (7j4WQ5qOBZY), but a DJ mix crossfades away every intro/outro — so the LoRA only
ever saw song MIDDLES (~66-145 s). To teach full song structure (intro -> build -> drop
-> outro) we now download each chosen track as a FULL standalone file via yt-dlp search.
No slicing, no edge-trim: the whole song goes into the dataset.

    PY=D:/ai-music/.venv-baker/Scripts/python.exe   # any venv with yt_dlp
    $PY tuner/build_dataset.py --list      # print the tracklist
    $PY tuner/build_dataset.py             # download all -> dataset/NN_<slug>.wav
    $PY tuner/build_dataset.py --redownload # force re-fetch even if a file exists

Heavy audio lives on D: (never C:). Next stage: annotate.py -> preprocess.py -> train.py.
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

import soundfile as sf

WORKSPACE = Path(r"D:\ai-music\tuner-workspace")
WINGET_LINKS = r"C:\Users\elius\AppData\Local\Microsoft\WinGet\Links"

# The same 20 tracks we trained on (2 Maduk + 9 vocal + 9 instrumental), now fetched as
# full songs by search instead of sliced from the mix. Order preserved so annotate.py's
# instrumental slug-matching still lines up. Keep the "Bootleg" qualifier where the DnB
# version IS a bootleg (Flume's original is not DnB).
TRACKS = [
    # --- Maduk ---
    "Maduk - Colours",
    "Maduk - Company feat Juul",
    # --- vocal (named vocalists) ---
    "Flume - Rushing Back Ekko & Sidetrack Bootleg",
    "Technimatic - Breathe In",
    "Monrroe - Never Too Old feat Emily Makis",
    "Andromedik - Won't Let Go feat Voicians",
    "Hybrid Minds - Higher Love feat Charlotte Haining",
    "Dossa & Locuzzed - Stella feat Pat Fulgoni",
    "Grafix - Refuge feat Ruth Royall",
    "The Outsiders - Burning feat Ida",
    "The Prototypes - Oxygen ft Kudu Blue",
    # --- instrumental / rolling ---
    "Sub Focus - Solar System",
    "Camo & Krooked - Kallisto",
    "Grafix - Radiance",
    "Flite - Kairos",
    "Camo & Krooked - Loa",
    "GLXY - Research & Development",
    "Logistics - Rhythm Track",
    "Silence Groove - Moon That Never Sets",
    "Grafix - Rain Fall Down",
]


def _ensure_ffmpeg_on_path() -> None:
    if Path(WINGET_LINKS, "ffmpeg.exe").exists():
        os.environ["PATH"] = WINGET_LINKS + os.pathsep + os.environ.get("PATH", "")


def _slug(text: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_").lower()[:48]


def download(ws: Path, redownload: bool):
    _ensure_ffmpeg_on_path()
    out_dir = ws / "dataset"
    out_dir.mkdir(parents=True, exist_ok=True)

    written, failed = [], []
    for n, query in enumerate(TRACKS, 1):
        stem = f"{n:02d}_{_slug(query)}"
        out = out_dir / f"{stem}.wav"
        if out.exists() and not redownload:
            dur = sf.info(str(out)).duration
            print(f"  {out.name:48s} {dur:5.0f}s  (exists, skip)")
            written.append(out.name)
            continue
        # ytsearch1: grab the single best match for the query (full song, no playlist).
        cmd = [
            sys.executable, "-m", "yt_dlp", "-f", "bestaudio",
            "-x", "--audio-format", "wav", "--no-playlist",
            "--force-overwrites",   # else yt-dlp keeps an existing .wav (slice) instead of the full song
            "-o", str(out_dir / f"{stem}.%(ext)s"), f"ytsearch1:{query}",
        ]
        print(f"[build] {n:02d}/{len(TRACKS)} downloading: {query}")
        proc = subprocess.run(cmd, text=True, encoding="utf-8", errors="replace")
        if proc.returncode != 0 or not out.exists():
            print(f"  [FAIL] could not fetch '{query}'")
            failed.append(query)
            continue
        dur = sf.info(str(out)).duration
        print(f"  {out.name:48s} {dur:5.0f}s")
        written.append(out.name)

    print(f"\n[build] {len(written)} full tracks -> {out_dir}")
    if failed:
        print(f"[build] {len(failed)} FAILED (fetch manually): " + ", ".join(failed))
    return written


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true", help="print the tracklist")
    ap.add_argument("--redownload", action="store_true", help="re-fetch even if a file exists")
    ap.add_argument("--workspace", default=str(WORKSPACE))
    args = ap.parse_args()
    ws = Path(args.workspace)
    if args.list:
        for n, q in enumerate(TRACKS, 1):
            print(f"  {n:02d}  {q}")
    else:
        download(ws, args.redownload)
