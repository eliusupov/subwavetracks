"""perceptual.py -- the agent's learned + psychoacoustic "ears" (runs in .venv).

Scores N candidate masters (Audiobox loads once). Three perceptual layers that crude FFT can't give:

  Audiobox PQ/CE  -- Meta Audiobox Aesthetics (MOS-correlated). PQ = production quality
                     (catches artifacts/the "off" sound), CE = enjoyment. Reuses
                     src/music_channel/quality_gate.py's Audiobox predictor (loads the model once).
  sharpness       -- mosqito Zwicker SHARPNESS (acum). PERCEIVED brightness/harshness -- the exact
                     thing the raw `harsh` FFT metric under-reads. mean + p95 (spikes fatigue the ear).
                     MULTI-WINDOW (2026-07-08, Phase 3.5): up to 3x 30s windows (start/middle/end)
                     instead of one middle 45s slice, so a harsh intro/drop/outro outside the old
                     middle excerpt can't hide from the gate. sharp_p95 = MAX across windows (the
                     worst window governs -- that's the fatigue the gate protects against);
                     sharp_mean = mean of window means. Tracks < 100s keep the old single middle
                     window (3 windows wouldn't fit without heavy overlap). mosqito cost: ~3x30s vs
                     the old 1x45s -- roughly 2x runtime, absorbed by the resident daemon.
  centroid/onset  -- librosa spectral centroid (brightness proxy, Hz) + onset strength (punch).
                     Still the single middle window (cheap consistency check, not a gate).

Output: JSON list, one dict per candidate.

DAEMON MODE (2026-07-03) -- loading Audiobox on the GPU per call is the bottleneck when many
auto-master agents run at once (each spawns its own perceptual subprocess -> N model copies ->
GPU clog / "always waiting"). Instead, the PARENT session runs ONE resident model:

  PY=D:/ai-music/.venv/Scripts/python.exe
  $PY perceptual.py --serve            # loads Audiobox ONCE, listens on 127.0.0.1:8765, stays up
  $PY perceptual.py --cands a.wav ...  # normal call: auto-routes to the daemon if it's up

Every existing caller (master_grade.py --perceptual, master_try.py) is UNCHANGED -- the `--cands`
path transparently forwards to the daemon when reachable, and falls back to loading the model
locally when it isn't. The daemon serializes GPU work behind one model (a global lock), so any
number of agents can run concurrently without each paying the load or fighting for VRAM.

USAGE
  $PY perceptual.py --cands a.wav b.wav ... [--json]
  $PY perceptual.py --serve [--port 8765]
"""
import argparse
import json
import os
import socket
import socketserver
import sys
import threading
from pathlib import Path

import numpy as np
import soundfile as sf

# reuse the project's Audiobox scorer (loads the model once, caches globally). Path insert is cheap
# and needed by score_one's lazy import below; the import itself (torch, ~10-30s) stays OUT of the
# module top so a --cands call that routes to the daemon never pays it.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))   # src/

EXCERPT_SEC = 45   # centroid/onset: representative middle slice (speed, not a gate)
SHARP_WIN_SEC = 30   # sharpness: up to 3 windows of this length (start/middle/end) -- see score_one

DAEMON_HOST = "127.0.0.1"
DAEMON_PORT = int(os.environ.get("PERCEPTUAL_PORT", "8765"))   # client + daemon agree on this w/o env


def _excerpt(path):
    x, sr = sf.read(path, always_2d=True); y = x.mean(1)
    n = int(EXCERPT_SEC * sr)
    if len(y) > n:
        s = (len(y) - n) // 2
        y = y[s:s + n]
    return y.astype(np.float64), sr


def _full(path):
    """Whole-track mono decode (for sharpness windowing -- needs the full duration, not just the
    old middle excerpt)."""
    x, sr = sf.read(path, always_2d=True)
    return x.mean(1).astype(np.float64), sr


def _sharp_windows(y, sr):
    """Up to 3 non-overlapping SHARP_WIN_SEC windows (start ~10%, middle, end ~90%-win) so a harsh
    intro/drop/outro can't hide outside a single middle excerpt. < 100 s tracks -> one middle
    window (3 windows wouldn't fit without heavy overlap, same as the old behavior)."""
    dur = len(y) / sr
    win = min(int(SHARP_WIN_SEC * sr), len(y))
    if dur < 100 or win <= 0:
        s = max(0, (len(y) - win) // 2)
        return [y[s:s + win]]
    starts = [dur * 0.10, dur * 0.50, max(0.0, dur * 0.90 - SHARP_WIN_SEC)]
    seen, windows = set(), []
    for st in starts:
        s = max(0, min(int(st * sr), len(y) - win))
        if s in seen:          # dedupe overlapping/clipped starts (short tracks near the 100s edge)
            continue
        seen.add(s); windows.append(y[s:s + win])
    return windows


def _sharpness_multi(y, sr):
    """SHARPNESS gate over _sharp_windows: sharp_mean = mean of window means; sharp_p95 = MAX of
    window p95s -- the worst window governs (the fatigue the gate protects against), not the
    average."""
    means, p95s = [], []
    for w in _sharp_windows(y, sr):
        sm, sp = _sharpness(w, sr)
        means.append(sm); p95s.append(sp)
    return float(np.mean(means)), float(np.max(p95s))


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
    from music_channel.quality import score_take  # lazy: torch only when scoring locally
    aes = score_take(path)                       # PQ/CE/CU/PC (+ sane checks)
    yf, srf = _full(path)
    sm, sp95 = _sharpness_multi(yf, srf)          # multi-window (Phase 3.5) -- worst window governs
    y, sr = _excerpt(path)                        # centroid/onset: still the middle slice (cheap, not a gate)
    cent, onset = _librosa_feats(y, sr)
    return {
        "file": Path(path).name,
        "PQ": aes["PQ"], "CE": aes["CE"], "CU": aes["CU"], "PC": aes["PC"],
        "sharp_mean": round(sm, 3), "sharp_p95": round(sp95, 3),
        "centroid_hz": round(cent, 1), "onset": round(onset, 3),
    }


# ---------------------------------------------------------------------------
# Client: route --cands through the resident daemon when it's up (else None).
# ---------------------------------------------------------------------------
def _score_via_daemon(paths, connect_timeout=1.0, eval_timeout=600.0):
    """Ask the daemon to score each path. Returns the list of dicts, or None if the daemon is
    unreachable / errors (caller then scores locally). Same dict shape as score_one."""
    try:
        s = socket.create_connection((DAEMON_HOST, DAEMON_PORT), timeout=connect_timeout)
    except OSError:
        return None
    try:
        s.settimeout(eval_timeout)
        f = s.makefile("rwb")
        out = []
        for p in paths:
            f.write((os.path.abspath(p) + "\n").encode("utf-8")); f.flush()
            line = f.readline()
            if not line:
                return None                       # daemon dropped -> full local fallback
            d = json.loads(line.decode("utf-8"))
            if "error" in d:
                return None                       # let the caller recompute locally
            out.append(d)
        return out
    except Exception:
        return None
    finally:
        try: s.close()
        except Exception: pass


# ---------------------------------------------------------------------------
# Daemon: one resident Audiobox model, GPU work serialized behind a lock.
# ---------------------------------------------------------------------------
_MODEL_LOCK = threading.Lock()


class _Handler(socketserver.StreamRequestHandler):
    def handle(self):
        while True:
            line = self.rfile.readline()
            if not line:
                break
            path = line.decode("utf-8").strip()
            if not path:
                break
            try:
                with _MODEL_LOCK:                 # one GPU eval at a time (model is shared)
                    resp = json.dumps(score_one(path))
            except Exception as e:
                resp = json.dumps({"error": str(e), "file": os.path.basename(path)})
            self.wfile.write((resp + "\n").encode("utf-8")); self.wfile.flush()


class _Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def _warmup():
    """Force the Audiobox model to load now (so the first real request is fast + READY is truthful)."""
    p = r"D:\ai-music\tmp\_perc_warmup.wav"
    os.makedirs(os.path.dirname(p), exist_ok=True)
    sr = 48000; t = np.arange(int(2 * sr)) / sr
    y = (0.03 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    sf.write(p, np.stack([y, y], axis=1), sr)
    try:
        score_one(p)
    finally:
        try: os.remove(p)
        except Exception: pass


def serve(port):
    _warmup()
    srv = _Server((DAEMON_HOST, port), _Handler)
    print(f"perceptual daemon READY on {DAEMON_HOST}:{port} (Audiobox resident, GPU-serialized)", flush=True)
    try:
        srv.serve_forever()
    finally:
        srv.server_close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cands", nargs="+")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--serve", action="store_true", help="run as a persistent Audiobox daemon")
    ap.add_argument("--port", type=int, default=DAEMON_PORT)
    a = ap.parse_args()

    if a.serve:
        serve(a.port)
        return
    if not a.cands:
        ap.error("--cands is required unless --serve")

    out = _score_via_daemon(a.cands)             # resident daemon if up ...
    if out is None:
        out = [score_one(p) for p in a.cands]    # ... else load the model in-process (original behavior)

    if a.json:
        print(json.dumps(out))
    else:
        for r in out:
            print(f"{r['file']:36} PQ {r['PQ']:>4} CE {r['CE']:>4}  sharp {r['sharp_mean']:.2f}/"
                  f"{r['sharp_p95']:.2f}  cent {r['centroid_hz']:.0f}Hz  onset {r['onset']:.2f}")


if __name__ == "__main__":
    main()
