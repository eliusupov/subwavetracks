"""master_score.py -- objective quality score for ONE mastered candidate.

The autonomous mastering search (auto_master.py) and the `auto-master` agent use this
to RANK candidates without ears. It is tuned for the MINIMAL-TOUCH philosophy: fix
harshness, hold loudness, preserve dynamics, and change the track's tone/brightness as
LITTLE as possible. Lower score = better (it is a COST).

HONEST LIMIT: it cannot hear a buried vocal, a glassy sheen, or a "lifeless" master the
way a person can -- those stay a HUMAN ear-pick among the shortlist. It also tends to
UNDER-READ perceived harshness (a track can measure harsh~3.3 yet sound very harsh), so
the shortlist must always span light->firm taming and the person chooses. What it does
measure reliably:
  harsh   -- ACE/SA3 upper-mid+high "sweep" prominence (lower better, target <= 3.5)
  crest   -- peak-to-RMS dynamics (over-processing crushes it; preserve vs the raw)
  airdev  -- how far the candidate's top-octave level drifts from the RAW (minimal-touch
             wants it ~unchanged: too low = dull, too high = glassy)
  tonedev -- overall 1/3-oct tonal departure from the raw (minimal-touch = small)

Bands/harsh use the SAME math as ozone_tune.feats so numbers line up. shape/air are
relative-to-mid (self-normalized) and crest is level-independent, so comparing a
loudness-normalized candidate to the un-normalized raw is valid.

USAGE
  MPY=D:/ai-music/.venv-matchering/Scripts/python.exe
  $MPY master_score.py --raw RAW.wav --cand CAND.wav [--json]
"""
import argparse
import json

import numpy as np
import soundfile as sf


def analyze(path):
    x, sr = sf.read(path, always_2d=True); x = x.mean(1)
    # crest: whole-file peak-to-RMS in dB (level-independent dynamics proxy)
    peak = float(np.max(np.abs(x)) + 1e-12)
    rms = float(np.sqrt(np.mean(x**2)) + 1e-12)
    crest = 20*np.log10(peak/rms)
    # spectral power (same framing as ozone_tune.feats / master_measure)
    N, hop = 8192, 4096; nfr = max(1, 1 + (len(x) - N)//hop); P = None
    for s in range(0, nfr, 3000):
        e = min(s+3000, nfr)
        idx = np.arange(N)[None, :] + hop*np.arange(s, e)[:, None]
        idx = np.clip(idx, 0, len(x)-1)
        p = np.abs(np.fft.rfft(x[idx]*np.hanning(N), axis=1))**2
        P = p if P is None else np.vstack([P, p])
    fr = np.fft.rfftfreq(N, 1/sr)
    def bnd(lo, hi): return 10*np.log10(P[:, (fr >= lo) & (fr < hi)].mean()+1e-12)
    mid = bnd(800, 2500)
    air = bnd(8000, 14000) - mid
    # 1/3-octave shape (50..16k), mean-removed (relative tonal balance)
    centers = []; f = 50.0
    while f <= 16000: centers.append(f); f *= 2 ** (1/3)
    centers = np.array(centers)
    shape = np.array([10*np.log10(P[:, (fr >= fc/2**(1/6)) & (fr < fc*2**(1/6))].mean()+1e-12)
                      for fc in centers])
    shape = shape - shape.mean()
    # harsh prominence (the ACE sweep) -- identical to ozone_tune
    step = 2**(1/12); c = 2200; hc = []
    while c <= 13000: hc.append(c); c *= step
    hc = np.array(hc); val = []
    for fc in hc:
        m = (fr >= fc/np.sqrt(step)) & (fr < fc*np.sqrt(step))
        val.append(np.percentile(10*np.log10(P[:, m].sum(1)+1e-12), 95) if m.any() else -120)
    val = np.array(val); w = 13; pad = w//2; apv = np.pad(val, pad, "edge")
    tr = np.array([np.median(apv[i:i+w]) for i in range(len(val))])
    harsh = float((val-tr).max())
    return dict(crest=crest, air=air, shape=shape, harsh=harsh)


def score(raw, cand, harsh_target=3.5, crest_allow=1.5):
    R = analyze(raw); C = analyze(cand)
    harsh_cost = max(0.0, C["harsh"] - harsh_target)
    crest_cost = max(0.0, (R["crest"] - C["crest"]) - crest_allow)
    airdev = abs(C["air"] - R["air"])
    tonedev = float(np.mean(np.abs(C["shape"] - R["shape"])))
    # weights: dynamics + harsh dominate; brightness/tone drift penalized (minimal-touch)
    total = 1.0*harsh_cost + 1.2*crest_cost + 0.6*airdev + 0.5*tonedev
    return dict(score=round(total, 3), harsh=round(C["harsh"], 2),
                crest=round(C["crest"], 2), crest_raw=round(R["crest"], 2),
                airdev=round(airdev, 2), tonedev=round(tonedev, 2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--cand", required=True)
    ap.add_argument("--harsh-target", type=float, default=3.5)
    ap.add_argument("--crest-allow", type=float, default=1.5)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    out = score(a.raw, a.cand, a.harsh_target, a.crest_allow)
    if a.json:
        print(json.dumps(out))
    else:
        for k, v in out.items():
            print(f"{k:10}{v}")


if __name__ == "__main__":
    main()
