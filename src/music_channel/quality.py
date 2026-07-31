"""Quality gate for a generated take — the automated "listen and score" step.

AI-generated music sounds "off" at the GENERATION stage (smeared transients, watery
highs, incoherent structure, unstable vocals) — mastering can't fix that, so the real
lever is: generate many, score, keep the best / regenerate the failures. This module is
the scorer the orchestrator gates on.

Two signals, both reference-free (so they work for any `config/genres` profile, not just
baker-derived ones):

1. **Perceptual** — Meta Audiobox Aesthetics (no-reference, MOS-correlated). Returns four
   1-10 scores; we gate on **PQ** (Production Quality — catches artifacts/the "off" sound)
   and **CE** (Content Enjoyment — musicality). PC/CU are logged only.
2. **Sanity** — numpy on the waveform: finite, audible (not silent), not hard-clipped.

This is a reference-free quality gate; a richer CLAP genre-fit battery (which needs a
reference fingerprint) is intentionally NOT duplicated here so this stays a lean dependency
(torch/torchaudio/numpy + audiobox) that imports cleanly in `.venv`.

Thresholds — CALIBRATION (2026-06-17), incl. real generated takes. HISTORICAL: this was
measured while a second engine (SA3, since removed) still generated instrumentals; the
numbers are kept because they are what the gate was validated against:
    real pro DnB tracks : PQ 7.06-7.92 (mean 7.54),  CE 6.68-7.35 (mean 6.97)
    SA3 instrumental    : PQ 7.88,                   CE 6.88   -> PASS (pro-level!)
    ACE-Step vocal take : PQ ~6.0,                   CE ~3.7   -> FAIL
    white noise         : PQ 4.76,                   CE 2.06
    sine tone           : PQ 6.20,                   CE 2.65
The gate (PQ>=6.5, CE>=5.0) is VALIDATED, not arbitrary: a pro-level instrumental cleared
it while sung vocals scored far lower — i.e. the gate correctly flags vocals as the weak
link (matching the human complaint), and it separates real music from noise/tones. So a
vocal take will usually exhaust the attempt budget and ship its best take (best-of-N)
until vocal quality improves. Raise the bar toward pro as engine quality climbs;
qc_report.md logs every score.

    D:/ai-music/.venv/Scripts/python.exe src/music_channel/quality.py <take.wav> [--json]
"""
import argparse
import json
from pathlib import Path

import numpy as np

try:  # pin HF/torch caches to NVMe before the model lib loads (see cache_env.py)
    from music_channel import cache_env  # noqa: F401
except ImportError:
    import cache_env  # noqa: F401

import torch  # noqa: F401  (torchaudio needs it; also surfaces a clear error if venv is wrong)
import torchaudio

PQ_MIN = 6.5      # Production Quality floor (noise 4.76 < tone 6.20 < HERE < pro 7.06)
CE_MIN = 5.0      # Content Enjoyment floor (noise/tone ~2 < HERE < pro 6.68)
SILENCE_DB = -45.0
# NOTE: no clipping gate. The take we score is the MASTERED file, true-peak limited to
# -1 dBTP by master_tracklist.py, so it can't clip; and real full-scale music legitimately peaks at
# 1.0. peak_db is logged for sanity only.

_PREDICTOR = None


def _predictor():
    """Load the Audiobox model once per process (small; reused across takes)."""
    global _PREDICTOR
    if _PREDICTOR is None:
        from audiobox_aesthetics.infer import initialize_predictor
        _PREDICTOR = initialize_predictor()
    return _PREDICTOR


def score_take(path: str | Path) -> dict:
    """Score one wav. Returns aesthetics + sanity + a pass/fail gate with reasons."""
    path = str(path)
    wav, sr = torchaudio.load(path)        # [channels, N]
    mono = wav.mean(0, keepdim=True)       # Audiobox wants a single channel

    aes = _predictor().forward([{"path": mono, "sample_rate": sr}])[0]
    # Free the forward's activation cache (a 4-min clip reserves ~5-10 GiB). The model (~0.5 GiB) stays
    # resident for reuse; without this, the autonomous gate scores IN-PROCESS and the cache starves the
    # next ACE subprocess's `ensure_gpu_free` (needs 12 GiB) → self-deadlock.
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    pq, ce = float(aes["PQ"]), float(aes["CE"])

    y = mono.squeeze(0).numpy()
    peak = float(np.max(np.abs(y))) if y.size else 0.0
    peak_db = 20 * np.log10(peak + 1e-9)
    finite = bool(np.isfinite(y).all())
    audible = bool(peak_db > SILENCE_DB)

    checks = {
        "pq": bool(pq >= PQ_MIN),
        "ce": bool(ce >= CE_MIN),
        "sane": finite and audible,
    }
    passed = all(checks.values())
    reasons = []
    if not checks["pq"]:
        reasons.append(f"PQ {pq:.2f} < {PQ_MIN}")
    if not checks["ce"]:
        reasons.append(f"CE {ce:.2f} < {CE_MIN}")
    if not finite:
        reasons.append("non-finite samples")
    if not audible:
        reasons.append(f"silent (peak {peak_db:.1f} dB)")

    return {
        "file": Path(path).name,
        "passed": passed,
        "PQ": round(pq, 2),
        "CE": round(ce, 2),
        "CU": round(float(aes["CU"]), 2),
        "PC": round(float(aes["PC"]), 2),
        "peak_db": round(peak_db, 1),
        "checks": checks,
        "reasons": reasons,
        # ranking key: prefer the most enjoyable, well-produced take
        "rank_score": round(pq + ce, 3),
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("take", help="path to a (mastered) wav to score")
    ap.add_argument("--json", action="store_true", help="print full JSON")
    args = ap.parse_args()
    r = score_take(args.take)
    if args.json:
        print(json.dumps(r, indent=2))
    else:
        print(f"PQ {r['PQ']}  CE {r['CE']}  CU {r['CU']}  PC {r['PC']}  "
              f"peak {r['peak_db']}dB  ::  {r['file']}")
        if r["reasons"]:
            print("  fail: " + "; ".join(r["reasons"]))
    print("PASS" if r["passed"] else "FAIL")
