"""Key-align a vocal stem to an instrumental by a chroma-optimized pitch shift.

The vocal and instrumental are generated independently (so the vocal sings
clearly), then we pick the semitone shift that maximizes harmonic overlap
(chroma correlation) between the two and pitch-shift the vocal there. This
avoids relying on a single fragile key label and removes the off-key clash
while keeping full singing. Runs in .venv-ace (librosa + soundfile).
"""
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
import librosa

SR = 22050


def _chroma(y: np.ndarray) -> np.ndarray:
    c = librosa.feature.chroma_cqt(y=y, sr=SR).mean(axis=1)
    return c / (np.linalg.norm(c) + 1e-9)


def best_shift(inst_path: str | Path, voc_path: str | Path,
               lo: int = -5, hi: int = 6) -> tuple[int, float]:
    """Semitone shift (and score) that best aligns the vocal to the instrumental."""
    ci = _chroma(librosa.load(str(inst_path), sr=SR, mono=True)[0])
    cv = _chroma(librosa.load(str(voc_path), sr=SR, mono=True)[0])
    best = None
    for s in range(lo, hi + 1):
        score = float(np.dot(ci, np.roll(cv, s)))
        # prefer smaller shifts on near-ties (less pitch-shift artifacting)
        score -= 0.001 * abs(s)
        if best is None or score > best[1]:
            best = (s, score)
    return best


def align(inst_path: str | Path, voc_path: str | Path,
          out_path: str | Path | None = None, shift: int | None = None) -> Path:
    if shift is None:
        shift, score = best_shift(inst_path, voc_path)
        print(f"[align] best semitone shift = {shift:+d} (chroma match {score:.3f})")
    voc_path = Path(voc_path)
    y, sr = sf.read(str(voc_path), always_2d=True)  # [frames, channels]
    if shift != 0:
        y = np.stack([
            librosa.effects.pitch_shift(y[:, c].astype("float32"), sr=sr, n_steps=shift)
            for c in range(y.shape[1])
        ], axis=1)
    out_path = Path(out_path) if out_path else \
        voc_path.with_name(voc_path.stem + f"_align{shift:+d}.wav")
    sf.write(str(out_path), y, sr)
    return out_path


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("usage: align.py <instrumental.wav> <vocal_stem.wav> [out.wav]")
    out = align(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    print(f"Wrote {out}")
