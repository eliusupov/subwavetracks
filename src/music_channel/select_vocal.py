"""Seed-search to reliably get a MALE vocal take from ACE-Step.

ACE-Step's gender varies by seed, so generate N candidates for a profile,
isolate each with Demucs, score "maleness" by pitch, keep the best, discard
the rest. Usage: select_vocal.py <profile> [n]
"""
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import librosa

from music_channel.vocals import load_profile, generate_vocal
from music_channel.stems import extract_vocals

MALE_MAX_HZ = 165.0


def maleness(stem_wav: Path) -> tuple[float, float]:
    """Return (fraction of voiced frames in male range, median f0)."""
    y, sr = librosa.load(str(stem_wav), sr=22050, mono=True)
    f0, _, _ = librosa.pyin(y, fmin=65, fmax=320, sr=sr)
    voiced = f0[~np.isnan(f0)]
    if len(voiced) == 0:
        return 0.0, 0.0
    return float(np.mean(voiced < MALE_MAX_HZ)), float(np.median(voiced))


def main(profile: str, n: int = 5):
    cfg = load_profile(profile)
    out_dir = Path(__file__).resolve().parents[2] / "output"

    candidates = []
    for i in range(n):
        track = generate_vocal(cfg, out_dir)          # random seed each call
        stem = extract_vocals(track, out_dir)
        frac, med = maleness(stem)
        candidates.append({"frac": frac, "med": med, "track": track, "stem": stem})
        print(f"cand {i}: frac_male={frac:.2f} median={med:5.1f}Hz -> {stem.name}")

    # Most male = highest fraction in male range, tie-break on lowest median.
    candidates.sort(key=lambda c: (-c["frac"], c["med"]))
    best = candidates[0]

    # Clean up the rejected takes.
    for c in candidates[1:]:
        c["track"].unlink(missing_ok=True)
        c["stem"].unlink(missing_ok=True)

    print(f"BEST [{profile}]: {best['stem'].name}  frac_male={best['frac']:.2f} median={best['med']:.1f}Hz")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: select_vocal.py <profile> [n]")
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 5)
