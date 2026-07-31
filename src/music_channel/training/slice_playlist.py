"""Slice a folder of FULL studio tracks into <=max-dur training clips (no trimming).

For a PLAYLIST-sourced LoRA dataset (vs build_dataset.py, which slices a single DJ mix
by chapters). Clean studio masters have no beatmatched-crossfade contamination, so there
is NOTHING to edge-trim — the whole song is good training material. The only constraint is
the ACE trainer's per-clip cap (`--max-dur`, default 240s): any track longer than that is
EVEN-SPLIT into back-to-back chunks so the entire song is used; shorter tracks pass through
whole. A too-short trailing chunk (< --min-dur) on a multi-chunk track is dropped.

    PY=D:/ai-music/.venv-baker/Scripts/python.exe
    $PY src/music_channel/training/slice_playlist.py \
        --src D:\ai-music\pendulum-tuner-workspace\sources \
        --out D:\ai-music\pendulum-tuner-workspace\dataset
"""
import argparse
import math
import re
import sys
from pathlib import Path

import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # src/
from music_channel.session import audio_files

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def slug(name: str) -> str:
    # strip trailing " - Pendulum [HQ]" / "[HQ]" noise, then sanitize
    name = re.sub(r"\s*-\s*Pendulum.*$", "", name, flags=re.I)
    name = re.sub(r"\[[^\]]*\]", "", name)
    s = re.sub(r"[^a-zA-Z0-9]+", "_", name).strip("_").lower()[:48]
    return s or "track"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-dur", type=float, default=240.0)
    ap.add_argument("--min-dur", type=float, default=60.0)
    a = ap.parse_args()

    src, out = Path(a.src), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.wav"):
        old.unlink()

    n = 0
    total = 0.0
    for f in audio_files(src):   # source playlist may be FLAC or WAV (CLAUDE.md: FLAC end to end)
        info = sf.info(str(f))
        sr = info.samplerate
        dur = info.frames / sr
        k = max(1, math.ceil(dur / a.max_dur))
        clen = dur / k
        data, _ = sf.read(str(f))
        base = slug(f.stem)
        for i in range(k):
            s = int(i * clen * sr)
            e = int((i + 1) * clen * sr) if i < k - 1 else len(data)
            seg = data[s:e]
            segdur = len(seg) / sr
            if k > 1 and segdur < a.min_dur:
                print(f"  [drop] short tail {base} p{i+1} {segdur:.0f}s")
                continue
            n += 1
            total += segdur
            name = f"{n:02d}_{base}.wav" if k == 1 else f"{n:02d}_{base}_p{i+1}.wav"
            sf.write(str(out / name), seg, sr)
            print(f"  {name:52s} {segdur:5.0f}s")

    print(f"\n[slice] wrote {n} clips -> {out}  (total {total/60:.1f} min)")


if __name__ == "__main__":
    main()
