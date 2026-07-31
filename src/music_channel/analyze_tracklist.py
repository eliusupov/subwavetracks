"""Quick audio analysis for mix ordering — BPM, energy, key, brightness.

Usage: python analyze_tracklist.py <folder>
"""
import os
import sys

import librosa
import numpy as np

try:
    from music_channel.session import audio_files
except ImportError:                                       # run as a bare script
    from session import audio_files

# src/music_channel/ -> repo root (script moved into the package 2026-07-02)
_REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TRACKLIST = sys.argv[1] if len(sys.argv) > 1 else os.path.join(_REPO, "output", "mira_vol1", "tracklist")

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

def estimate_key(y, sr):
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
    chroma_mean = chroma.mean(axis=1)
    major_profile = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
    minor_profile = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
    major_profile /= major_profile.sum()
    minor_profile /= minor_profile.sum()
    chroma_norm = chroma_mean / (chroma_mean.sum() + 1e-8)
    best_score, best_key = -np.inf, "?"
    for i in range(12):
        rotated = np.roll(chroma_norm, -i)
        maj = np.corrcoef(rotated, major_profile)[0, 1]
        mino = np.corrcoef(rotated, minor_profile)[0, 1]
        if maj > best_score:
            best_score, best_key = maj, f"{NOTE_NAMES[i]} maj"
        if mino > best_score:
            best_score, best_key = mino, f"{NOTE_NAMES[i]} min"
    return best_key

def analyze(path):
    y, sr = librosa.load(path, sr=22050, mono=True, duration=120)  # first 2 min is enough
    tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
    rms = float(librosa.feature.rms(y=y).mean())
    spectral_centroid = float(librosa.feature.spectral_centroid(y=y, sr=sr).mean())
    # energy envelope std = how dynamic/varied the track is
    rms_std = float(librosa.feature.rms(y=y).std())
    key = estimate_key(y, sr)
    return {
        "bpm": float(tempo),
        "rms": rms,
        "rms_std": rms_std,
        "brightness": spectral_centroid,
        "key": key,
    }

files = [str(p) for p in audio_files(TRACKLIST)]
print(f"{'File':<55} {'BPM':>6} {'RMS':>7} {'RMS_std':>8} {'Brightness':>11} {'Key'}")
print("-" * 100)
results = []
for f in files:
    name = os.path.basename(f)
    r = analyze(f)
    results.append((name, r))
    print(f"{name:<55} {r['bpm']:>6.1f} {r['rms']:>7.4f} {r['rms_std']:>8.4f} {r['brightness']:>11.1f}  {r['key']}")
