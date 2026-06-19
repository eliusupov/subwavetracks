"""Slice the reference mix into the chosen LoRA training tracks.

Reads a downloaded mix (`mix.wav` + `mix.info.json` with chapters) from the
workspace dir, slices the SELECTION of chapters into individual track WAVs in
`dataset/NN_<slug>.wav`, edge-trimming each boundary to skip beatmatched
crossfades. Selection is by chapter index (see `python build_dataset.py --list`).

    PY=D:/ai-music/.venv-baker/Scripts/python.exe
    $PY tuner/build_dataset.py --list          # print the mix tracklist + indices
    $PY tuner/build_dataset.py                 # slice the SELECTION into dataset/

This is the dataset-prep stage of the liquid-DnB LoRA tuner (see tuner/README.md).
"""
import argparse
import json
import re
from pathlib import Path

import soundfile as sf

WORKSPACE = Path(r"D:\ai-music\tuner-workspace")
EDGE_TRIM_SEC = 5.0      # skip crossfade region at each boundary
MIN_SLICE_SEC = 40.0     # warn if a slice is shorter than this after trimming

# Chosen 20: 2 Maduk + 9 vocal + 9 instrumental, spread across the whole mix.
# Decided with the user 2026-06-19 (mix 7j4WQ5qOBZY has only 2 Maduk tracks).
SELECTION = [
    # --- Maduk (both available) ---
    2,    # Maduk - Colours
    55,   # Maduk - Company (feat. Juul)
    # --- vocal (named vocalists) ---
    0,    # Flume ft. Vera Blue - Rushing Back (Ekko & Sidetrack Bootleg)
    5,    # Technimatic - Breathe In
    13,   # Monrroe - Never Too Old (feat. Emily Makis)
    22,   # Andromedik - Won't Let Go (feat. Voicians)
    25,   # Hybrid Minds - Higher Love (feat. Charlotte Haining)
    27,   # Dossa & Locuzzed - Stella (feat. Pat Fulgoni)
    42,   # Grafix - Refuge (feat. Ruth Royall)
    74,   # The Outsiders - Burning (feat. Ida)
    85,   # The Prototypes - Oxygen (ft. Kudu Blue)
    # --- instrumental / rolling ---
    8,    # Sub Focus - Solar System
    10,   # Camo & Krooked - Kallisto
    12,   # Grafix - Radiance
    33,   # Flite - Kairos
    44,   # Camo & Krooked - Loa
    53,   # GLXY - Research & Development
    65,   # Logistics - Rhythm Track
    67,   # Silence Groove - Moon That Never Sets
    76,   # Grafix - Rain Fall Down
]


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


def list_tracks(ws: Path):
    ch, total = load_chapters(ws)
    print(f"mix: {total/60:.1f} min, {len(ch)} chapters\n")
    for i, c in enumerate(ch):
        s = c.get("start_time", 0)
        sel = " *" if i in SELECTION else "  "
        print(f"{sel}{i:02d}  {int(s)//60:>3}:{int(s)%60:02d}  {c.get('title','')}")


def build(ws: Path):
    ch, total = load_chapters(ws)
    wav = ws / "mix.wav"
    info = sf.info(str(wav))
    sr = info.samplerate
    out_dir = ws / "dataset"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.wav"):
        old.unlink()

    written = []
    for n, idx in enumerate(SELECTION, 1):
        c = ch[idx]
        start = float(c.get("start_time", 0))
        end = float(c.get("end_time") or total)
        s = start + EDGE_TRIM_SEC
        e = end - EDGE_TRIM_SEC
        dur = e - s
        title = c.get("title", "")
        if dur < MIN_SLICE_SEC:
            print(f"  [WARN] chapter {idx} '{title}' only {dur:.0f}s after trim")
        data, _ = sf.read(str(wav), start=int(s * sr), stop=int(e * sr))
        out = out_dir / f"{n:02d}_{_slug(title, idx)}.wav"
        sf.write(str(out), data, sr)
        written.append((out.name, title, dur))
        print(f"  {out.name:42s} {dur:5.0f}s  {title}")

    print(f"\n[build] wrote {len(written)} tracks -> {out_dir}")
    return written


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true", help="print mix tracklist + selection")
    ap.add_argument("--workspace", default=str(WORKSPACE))
    args = ap.parse_args()
    ws = Path(args.workspace)
    if args.list:
        list_tracks(ws)
    else:
        build(ws)
