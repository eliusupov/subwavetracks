"""Split refs/mix.wav into individual songs -> refs/tracks/NN_<slug>.wav.

Boundary source, in order of preference (the user's choice: tracklist first):
  1. yt-dlp chapters (refs/mix.json "chapters") — exact, when present.
  2. a timestamped tracklist parsed from the description.
  3. audio-novelty segmentation (librosa) — fallback when neither exists.

We trim a small margin at each boundary to skip beatmatched crossfades, and drop
very short slices. Slices feed analyze.py (we only need representative audio per
song, not frame-exact cuts).
"""
import argparse
import json
import re
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
REFS = HERE / "refs"

EDGE_TRIM_SEC = 5.0      # skip crossfade region at each boundary
MIN_SLICE_SEC = 45.0     # ignore intro shout-outs / fragments shorter than this

# matches "1:23", "01:23", "1:02:03" optionally followed by the title
_TS = re.compile(r"(?:^|\s)((?:\d{1,2}:)?\d{1,2}:\d{2})\s*[-–.)]*\s*(.*)")


def _slug(text: str, idx: int) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_").lower()[:40]
    return s or f"track_{idx:02d}"


def _ts_to_sec(ts: str) -> int:
    parts = [int(p) for p in ts.split(":")]
    while len(parts) < 3:
        parts.insert(0, 0)
    h, m, s = parts
    return h * 3600 + m * 60 + s


def boundaries_from_chapters(meta: dict) -> list[tuple[float, float, str]]:
    out = []
    for ch in meta.get("chapters") or []:
        start, end = ch.get("start_time"), ch.get("end_time")
        if start is None or end is None:
            continue
        out.append((float(start), float(end), str(ch.get("title", ""))))
    return out


def boundaries_from_description(meta: dict, total: float) -> list[tuple[float, float, str]]:
    starts = []
    for line in (meta.get("description") or "").splitlines():
        m = _TS.search(line)
        if m:
            starts.append((_ts_to_sec(m.group(1)), m.group(2).strip()))
    # keep ascending, de-dup
    starts = [s for i, s in enumerate(starts) if i == 0 or s[0] > starts[i - 1][0]]
    out = []
    for i, (st, title) in enumerate(starts):
        end = starts[i + 1][0] if i + 1 < len(starts) else total
        out.append((float(st), float(end), title))
    return out


def boundaries_from_audio(wav: Path) -> list[tuple[float, float, str]]:
    """Fallback: structural novelty segmentation via librosa."""
    import librosa
    y, sr = librosa.load(str(wav), sr=22050, mono=True)
    total = len(y) / sr
    # agglomerative segmentation on a chroma+MFCC feature stack
    feat = np.vstack([
        librosa.feature.chroma_cqt(y=y, sr=sr),
        librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13),
    ])
    k = max(2, int(round(total / 240)))   # ~one boundary per 4 min as a starting guess
    bounds = librosa.segment.agglomerative(feat, k)
    times = librosa.frames_to_time(bounds, sr=sr)
    edges = [0.0, *sorted(t for t in times if 0 < t < total), total]
    return [(edges[i], edges[i + 1], "") for i in range(len(edges) - 1)]


def segment(refs: Path = REFS) -> list[Path]:
    wav = refs / "mix.wav"
    meta = json.loads((refs / "mix.json").read_text(encoding="utf-8"))
    info = sf.info(str(wav))
    total = info.frames / info.samplerate

    bounds = boundaries_from_chapters(meta)
    src = "chapters"
    if not bounds:
        bounds = boundaries_from_description(meta, total)
        src = "description tracklist"
    if not bounds:
        bounds = boundaries_from_audio(wav)
        src = "audio novelty (fallback)"
    print(f"[segment] {len(bounds)} boundaries from {src}; mix {total/60:.1f} min")

    tracks_dir = refs / "tracks"
    tracks_dir.mkdir(parents=True, exist_ok=True)
    for old in tracks_dir.glob("*.wav"):
        old.unlink()

    sr = info.samplerate
    written: list[Path] = []
    idx = 0
    for (start, end, title) in bounds:
        s = start + EDGE_TRIM_SEC
        e = end - EDGE_TRIM_SEC
        if e - s < MIN_SLICE_SEC:
            continue
        idx += 1
        data, _ = sf.read(str(wav), start=int(s * sr), stop=int(e * sr))
        out = tracks_dir / f"{idx:02d}_{_slug(title, idx)}.wav"
        sf.write(str(out), data, sr)
        written.append(out)
        print(f"  {out.name}  [{s/60:.1f}-{e/60:.1f} min]")

    print(f"[segment] wrote {len(written)} track slices -> {tracks_dir}")
    return written


if __name__ == "__main__":
    argparse.ArgumentParser(description="split refs/mix.wav into per-song slices").parse_args()
    segment()
