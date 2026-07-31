"""build_reference.py -- learn the STUDIO-QUALITY envelope from real commercial DnB masters.

Analyses a folder of professional reference masters and emits the statistical envelope the
grader uses to define "balanced / studio-quality": per-band tonal balance (mean + range),
dynamics (LRA / crest), harshness, and mono behaviour that REAL commercial masters exhibit.
A candidate is "studio-quality balanced" if it falls inside this envelope -- a data-driven,
genre-correct definition (not a guessed tolerance, not a single-track curve).

Loudness is intentionally NOT learned as a target (commercial CD masters are hot ~-8 LUFS;
we deliver -14 streaming). Spectral SHAPE, dynamics (crest/LRA) and harshness are
loudness-independent, so those transfer.

USAGE
  MPY=D:/ai-music/.venv-matchering/Scripts/python.exe
  $MPY build_reference.py "D:/ai-music/tuner-workspace/dataset" --out dnb_ref_stats.json [--subset heavy]
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from master_measure import CENTERS, avg_shape  # 1/3-oct shape + full-range harsh scan

# heavier / more Pendulum-like subset of the 20-track DnB set (by filename keyword)
HEAVY_KEYS = ["sub_focus", "camo_krooked", "prototypes", "andromedik", "dossa", "outsiders"]
REGIONS = {"bass": (60, 120), "lowmid": (180, 320), "body": (700, 1300),
           "umid": (1600, 3000), "pres": (3000, 5000), "air": (8000, 14000)}
SCAN = {"woody": (800, 2000), "bite": (2000, 4000), "presence": (4000, 6000),
        "sizzle": (6000, 9000), "airharsh": (9000, 14000)}


def loudness(path):
    m = subprocess.run(["ffmpeg", "-nostdin", "-i", path, "-af",
                        "loudnorm=I=-14:TP=-1:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=120)  # -nostdin + timeout: a corrupt file ERRORS out (caught -> logged ERR), never hangs the pool
    d = json.loads(re.search(r"\{[^{}]*input_i[^{}]*\}", m.stderr, re.S).group(0))
    return float(d["input_i"]), float(d["input_tp"]), float(d["input_lra"])


def noise_floor(path, xsr=None):
    """Quiet-part noise floor (dB below peak) + HF content in the quietest windows (hiss indicator).

    A clean master's quietest moments fall far below peak and are NOT high-frequency heavy;
    broadband hiss/diffusion-wash raises the floor AND tilts the quiet spectrum toward HF.
    """
    x, sr = xsr if xsr is not None else sf.read(path, always_2d=True); y = x.mean(1)
    peak = float(np.max(np.abs(y)) + 1e-12)
    win = int(0.4 * sr); n = len(y) // win
    if n < 4:
        return 0.0, 0.0
    rms = np.array([np.sqrt(np.mean(y[i*win:(i+1)*win] ** 2)) for i in range(n)]) + 1e-12
    rms_db = 20 * np.log10(rms / peak)
    floor = float(np.percentile(rms_db, 5))                # dB below peak at the quietest 5%
    q = np.argsort(rms_db)[:max(1, n // 10)]               # quietest 10% of windows
    hf = []
    for i in q:
        seg = y[i*win:(i+1)*win] * np.hanning(win)
        F = np.abs(np.fft.rfft(seg)) ** 2
        fr = np.fft.rfftfreq(win, 1 / sr)
        hf.append(10 * np.log10(F[fr >= 11000].sum() / (F.sum() + 1e-12) + 1e-12))
    return floor, float(np.median(hf))                     # (floor dB, HF-in-quiet dB)


def dynamics_stereo(path, xsr=None):
    """Transient PUNCH (p90 of positive 10 ms energy jumps, dB) + stereo WIDTH (side/mid dB, full & highs).

    Punch = how hard the drum onsets hit (diffusion can soften them). Width = side-to-mid energy
    (narrow/collapsed vs healthy). These are the 'a real engineer also judges these' dimensions.
    """
    x, sr = xsr if xsr is not None else sf.read(path, always_2d=True)
    L, R = (x[:, 0], x[:, 0]) if x.shape[1] == 1 else (x[:, 0], x[:, 1])
    mid = 0.5 * (L + R); side = 0.5 * (L - R)
    win = int(0.01 * sr); n = len(mid) // win
    e = np.array([np.mean(mid[i*win:(i+1)*win] ** 2) for i in range(n)]) + 1e-12
    j = np.diff(10 * np.log10(e)); j = j[j > 0]
    punch = float(np.percentile(j, 90)) if len(j) else 0.0
    N = 8192; nfr = max(1, 1 + (len(mid) - N) // N)
    idx = np.arange(N)[None, :] + N * np.arange(nfr)[:, None]
    fr = np.fft.rfftfreq(N, 1 / sr); wn = np.hanning(N)
    Pm = np.abs(np.fft.rfft(mid[idx] * wn, axis=1)) ** 2; Ps = np.abs(np.fft.rfft(side[idx] * wn, axis=1)) ** 2
    def wd(lo, hi):
        m = (fr >= lo) & (fr < hi); return float(10 * np.log10((Ps[:, m].mean() + 1e-12) / (Pm[:, m].mean() + 1e-12)))
    return punch, wd(100, 16000), wd(4000, 14000)


def measure(path):
    shape, hc, prom = avg_shape(path)
    def region(lo, hi):
        m = (CENTERS >= lo) & (CENTERS < hi); return float(shape[m].mean()) if m.any() else 0.0
    def band_harsh(lo, hi):
        m = (hc >= lo) & (hc < hi); return float(prom[m].max()) if m.any() else 0.0
    x, sr = sf.read(path, always_2d=True); y = x.mean(1)
    peak = float(np.max(np.abs(y)) + 1e-12); rms = float(np.sqrt(np.mean(y ** 2)) + 1e-12)
    crest = 20 * np.log10(peak / rms)
    floor, hfq = noise_floor(path)
    punch, width, width_hi = dynamics_stereo(path)
    lufs_i, TP, LRA = loudness(path)
    return {"shape": shape,
            "regions": {k: region(*v) for k, v in REGIONS.items()},
            "harsh": {k: band_harsh(*v) for k, v in SCAN.items()},
            "lra": LRA, "crest": crest, "lufs": lufs_i, "floor": floor, "hf_quiet": hfq,
            "punch": punch, "width": width, "width_hi": width_hi}


def measure_safe(f):
    """Picklable worker for the process pool — each track is independent (decode+FFT+loudnorm)."""
    try:
        return f, measure(f), None
    except Exception as e:
        return f, None, str(e)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", nargs="+", help="one or MORE reference folders (a genre's refs may span albums)")
    ap.add_argument("--out", default="dnb_ref_stats.json")
    ap.add_argument("--subset", choices=["all", "heavy"], default="all")
    ap.add_argument("--filter", default=None, help="keep only files whose PATH contains this (case-insensitive), e.g. 'remaster'")
    ap.add_argument("--jobs", type=int, default=min(os.cpu_count() or 4, 16),
                    help="parallel worker processes (tracks are independent; analysis scales near-linearly)")
    a = ap.parse_args()
    files = []
    for fd in a.folder:
        fdir = glob.escape(fd)   # path may contain [] (e.g. "[Forward Music]") which glob reads as a char class
        files += (glob.glob(os.path.join(fdir, "*.wav")) + glob.glob(os.path.join(fdir, "*.flac"))
                  + glob.glob(os.path.join(fdir, "**", "*.wav"), recursive=True)   # nested album/disc dirs
                  + glob.glob(os.path.join(fdir, "**", "*.flac"), recursive=True))
    files = sorted(set(files))
    if a.subset == "heavy":
        files = [f for f in files if any(k in os.path.basename(f).lower() for k in HEAVY_KEYS)]
    if a.filter:
        files = [f for f in files if a.filter.lower() in f.lower()]
    if not files:
        print(f"ERROR: no .wav/.flac found under {a.folder}"
              + (f" matching --filter '{a.filter}'" if a.filter else "")); sys.exit(1)
    jobs = max(1, min(a.jobs, len(files)))
    print(f"analysing {len(files)} reference masters ({a.subset}) on {jobs} workers...", flush=True)
    # POLL-and-watchdog collector (NOT ex.map): libsndfile can HANG on a corrupt FLAC with no timeout,
    # and an ordered collector would block forever on it. Collect futures as they finish; if STALL secs
    # pass with ZERO completions, the rest are hung on bad files -> abandon them and proceed.
    M = []; STALL = 90
    ex = ProcessPoolExecutor(max_workers=jobs)
    futs = {ex.submit(measure_safe, f): f for f in files}
    pending = set(futs); last = time.time()
    while pending:
        done_now = [fu for fu in pending if fu.done()]
        if done_now:
            last = time.time()
            for fu in done_now:
                pending.discard(fu)
                f, res, err = fu.result()
                if err:
                    print(f"  ERR {os.path.basename(f)}: {err}", flush=True)
                else:
                    M.append(res); print(f"  ok  {os.path.basename(f)}", flush=True)
        elif time.time() - last > STALL:
            print(f"  ...{len(pending)} file(s) hung (corrupt) -> abandoned", flush=True); break
        else:
            time.sleep(0.5)
    for p in list(getattr(ex, "_processes", {}).values()):   # kill any hung workers so we don't leak
        try: p.terminate()
        except Exception: pass
    ex.shutdown(wait=False, cancel_futures=True)

    shapes = np.array([m["shape"] for m in M])
    def stat(vals):
        v = np.array(vals, float)
        return {"mean": round(float(v.mean()), 2), "std": round(float(v.std()), 2),
                "min": round(float(v.min()), 2), "max": round(float(v.max()), 2)}
    out = {"n": len(M), "subset": a.subset,
           "ref_shape": [round(float(x), 3) for x in shapes.mean(0)],
           "centers": [round(float(c), 1) for c in CENTERS],
           "regions": {k: stat([m["regions"][k] for m in M]) for k in REGIONS},
           "harsh": {k: stat([m["harsh"][k] for m in M]) for k in SCAN},
           "noise": {"floor": stat([m["floor"] for m in M]), "hf_quiet": stat([m["hf_quiet"] for m in M])},
           "punch": stat([m["punch"] for m in M]), "width": stat([m["width"] for m in M]),
           "width_hi": stat([m["width_hi"] for m in M]),
           "lra": stat([m["lra"] for m in M]), "crest": stat([m["crest"] for m in M]),
           "lufs_commercial": stat([m["lufs"] for m in M])}
    outpath = os.path.join(HERE, a.out)
    if os.path.exists(outpath):                       # preserve demucs-learned vocal balance across rebuilds
        prev = json.load(open(outpath))
        if "vocal_ratio" in prev:
            out["vocal_ratio"] = prev["vocal_ratio"]
    json.dump(out, open(outpath, "w"), indent=2)
    # curve filename tracks --out so a non-DnB profile (e.g. techno_ref_stats.json) doesn't clobber dnb_ref_curve.npy
    curve_name = os.path.splitext(os.path.basename(a.out))[0].replace("_stats", "") + "_curve.npy"
    np.save(os.path.join(HERE, curve_name), shapes.mean(0))

    print(f"\n=== DnB studio envelope (n={len(M)}, {a.subset}) -> {a.out} ===")
    print("region levels (rel mid, dB):  mean [min..max]")
    for k in REGIONS:
        s = out["regions"][k]; print(f"  {k:<7} {s['mean']:+6.1f}  [{s['min']:+.1f} .. {s['max']:+.1f}]")
    print("harshness real masters carry (prominence dB):  mean [min..max]")
    for k in SCAN:
        s = out["harsh"][k]; print(f"  {k:<9} {s['mean']:+5.1f}  [{s['min']:+.1f} .. {s['max']:+.1f}]")
    print(f"LRA   {out['lra']['mean']} [{out['lra']['min']}..{out['lra']['max']}]   "
          f"crest {out['crest']['mean']} [{out['crest']['min']}..{out['crest']['max']}]   "
          f"commercial LUFS {out['lufs_commercial']['mean']}")
    nf = out["noise"]
    print(f"noise floor {nf['floor']['mean']} [{nf['floor']['min']}..{nf['floor']['max']}] dB below peak   "
          f"HF-in-quiet {nf['hf_quiet']['mean']} [{nf['hf_quiet']['min']}..{nf['hf_quiet']['max']}] dB")
    print(f"punch {out['punch']['mean']} [{out['punch']['min']}..{out['punch']['max']}]   "
          f"width {out['width']['mean']} [{out['width']['min']}..{out['width']['max']}]   "
          f"width_hi {out['width_hi']['mean']} [{out['width_hi']['min']}..{out['width_hi']['max']}]")


if __name__ == "__main__":
    main()
