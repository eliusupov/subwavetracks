"""librosa feature extraction shared by analyze.py (reference) and score.py (takes).

Everything here is computed the SAME way for reference tracks and generated takes,
so the "is this take like the reference / not boring" comparisons are apples-to-apples.
"""
import warnings

import librosa
import numpy as np

warnings.filterwarnings("ignore")

SR = 22050

# Krumhansl-Schmuckler key profiles (major / minor), normalized.
_MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
_MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
_NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def load(path: str) -> tuple[np.ndarray, int]:
    y, sr = librosa.load(path, sr=SR, mono=True)
    return y, sr


def estimate_key(y: np.ndarray, sr: int = SR) -> tuple[str, float]:
    """Best (key+mode, confidence) via correlation of mean chroma to K-S profiles."""
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr).mean(axis=1)
    best = ("", -1.0)
    for mode, prof in (("major", _MAJ), ("minor", _MIN)):
        for i in range(12):
            rolled = np.roll(prof, i)
            c = float(np.corrcoef(chroma, rolled)[0, 1])
            if c > best[1]:
                best = (f"{_NOTES[i]} {mode}", c)
    return best


def features(y: np.ndarray, sr: int = SR) -> dict:
    """The full feature set used for analysis AND the anti-boring scoring battery."""
    dur = len(y) / sr
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr)
    tempo = float(np.atleast_1d(tempo)[0])
    key, key_conf = estimate_key(y, sr)

    rms = librosa.feature.rms(y=y)[0]
    rms_db = librosa.amplitude_to_db(rms + 1e-9)
    centroid = librosa.feature.spectral_centroid(y=y, sr=sr)[0]
    onset_env = librosa.onset.onset_detect(y=y, sr=sr, units="time")

    # structural novelty on BEAT-SYNCHRONOUS MFCC: a few hundred frames instead of
    # thousands, so the O(n^2) self-similarity stays cheap and memory-light.
    try:
        mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)
        if len(beats) > 4:
            mfcc = librosa.util.sync(mfcc, beats)
        n_seg = int(len(librosa.segment.agglomerative(mfcc, min(8, mfcc.shape[1] // 8 + 2))))
        # mean off-diagonal self-similarity (repetition: higher = more repetitive)
        S = librosa.segment.cross_similarity(mfcc, mfcc, mode="affinity")
        repetition = float(np.mean(S[~np.eye(S.shape[0], dtype=bool)])) if S.size else 0.0
    except Exception:
        n_seg, repetition = 0, 0.0

    return {
        "duration_sec": round(dur, 1),
        "bpm": round(tempo, 1),
        "key": key,
        "key_confidence": round(key_conf, 3),
        # anti-boring battery inputs:
        "dynamic_range_db": round(float(np.percentile(rms_db, 95) - np.percentile(rms_db, 5)), 2),
        "spectral_movement": round(float(np.std(centroid)), 1),
        "onset_density_hz": round(len(onset_env) / dur, 2) if dur else 0.0,
        "segments": n_seg,
        "repetition": round(repetition, 3),
    }
