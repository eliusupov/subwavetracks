"""perceptual.py -- the agent's learned + psychoacoustic "ears" (runs in .venv).

Scores N candidate masters in ONE process (Audiobox loads once). Three perceptual layers
that crude FFT can't give:

  Audiobox PQ/CE  -- Meta Audiobox Aesthetics (MOS-correlated, our generation gate). PQ =
                     production quality (catches artifacts/the "off" sound), CE = enjoyment.
                     Reuses src/music_channel/quality.py:score_take (loads the model once).
  sharpness       -- mosqito Zwicker SHARPNESS (acum). This is PERCEIVED brightness/harshness
                     -- the exact thing the raw `harsh` FFT metric under-reads. mean + p95
                     (the spikes are what fatigue the ear).
  centroid/onset  -- librosa spectral centroid (brightness proxy, Hz) + onset strength (punch).

Output: JSON list, one dict per candidate. The agent + auto_master fold this in with the DSP
cost (master_score.py) and the CLAP/demucs signals.

USAGE
  PY=D:/ai-music/.venv/Scripts/python.exe
  $PY perceptual.py --cands a.wav b.wav ... [--json]
"""
import os, sys, json, argparse
from pathlib import Path
import numpy as np, soundfile as sf

# reuse the project's Audiobox scorer (loads the model once, caches globally)
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from music_channel.quality import score_take   # noqa: E402

EXCERPT_SEC = 45   # psychoacoustic + librosa metrics on a representative middle slice (speed)


def _excerpt(path):
    x, sr = sf.read(path, always_2d=True); y = x.mean(1)
    n = int(EXCERPT_SEC * sr)
    if len(y) > n:
        s = (len(y) - n) // 2
        y = y[s:s + n]
    return y.astype(np.float64), sr


def _sharpness(y, sr):
    from mosqito.sq_metrics import sharpness_din_perseg
    res = sharpness_din_perseg(y, sr)
    S = res[0] if isinstance(res, tuple) else res
    S = np.asarray(S, dtype=float)
    S = S[np.isfinite(S)]
    if S.size == 0:
        return 0.0, 0.0
    return float(np.mean(S)), float(np.percentile(S, 95))


def _librosa_feats(y, sr):
    import librosa
    yf = y.astype(np.float32)
    cent = float(np.mean(librosa.feature.spectral_centroid(y=yf, sr=sr)))
    onset = float(np.mean(librosa.onset.onset_strength(y=yf, sr=sr)))
    return cent, onset


def score_one(path):
    aes = score_take(path)                       # PQ/CE/CU/PC (+ sane checks)
    y, sr = _excerpt(path)
    sm, sp95 = _sharpness(y, sr)
    cent, onset = _librosa_feats(y, sr)
    return {
        "file": Path(path).name,
        "PQ": aes["PQ"], "CE": aes["CE"], "CU": aes["CU"], "PC": aes["PC"],
        "sharp_mean": round(sm, 3), "sharp_p95": round(sp95, 3),
        "centroid_hz": round(cent, 1), "onset": round(onset, 3),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cands", nargs="+", required=True)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    out = [score_one(p) for p in a.cands]
    if a.json:
        print(json.dumps(out))
    else:
        for r in out:
            print(f"{r['file']:36} PQ {r['PQ']:>4} CE {r['CE']:>4}  sharp {r['sharp_mean']:.2f}/"
                  f"{r['sharp_p95']:.2f}  cent {r['centroid_hz']:.0f}Hz  onset {r['onset']:.2f}")


if __name__ == "__main__":
    main()
