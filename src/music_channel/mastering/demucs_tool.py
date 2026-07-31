"""demucs_tool.py -- objective buried-vocal DETECTOR + stem-rebalance FIX (runs in .venv-demucs).

The one mastering defect we could never fix by EQ is a VOCAL MIXED LOW at generation. demucs
separates the vocal stem from the backing, which lets us both:

  --mode ratio      measure vocal-vs-backing level (RMS dB) + classify. A real, LIFTABLE buried
                    vocal sits a MODERATE amount below the backing (~ -7..-18 dB) AND is voiced.
                    A stem far below (< -18) or non-voiced = INSTRUMENTAL / no usable vocal (don't
                    lift). Returns vocal_ratio_db, voiced_frac, `instrumental`, `buried`. The
                    auto-master engine uses this to DECIDE the fix and to CONFIRM it worked.
  --mode rebalance  the FIX: boost the separated vocal stem by --gain dB and remix with the
                    backing, writing a new SOURCE wav that is then mastered normally. This raises
                    the vocal without touching the rest of the mix's tone.

htdemucs stems = [drums, bass, other, vocals]. Backing = everything but vocals.

USAGE
  DPY=D:/ai-music/.venv-demucs/Scripts/python.exe
  $DPY demucs_tool.py --mode ratio     --in TRACK.wav [--json]
  $DPY demucs_tool.py --mode rebalance --in TRACK.wav --out OUT.wav --gain 4
"""
import os

# Pin caches to NVMe before torch/demucs load (the project's never-use-C: rule).
os.environ.setdefault("TORCH_HOME", r"D:\ai-music\torch-cache")
os.environ.setdefault("HF_HOME", r"D:\ai-music\hf-cache")

import argparse
import json

import numpy as np
import soundfile as sf
import torch

_MODEL = None


def _model():
    global _MODEL
    if _MODEL is None:
        from demucs.pretrained import get_model
        m = get_model("htdemucs")
        m.eval()
        m.to("cuda" if torch.cuda.is_available() else "cpu")
        _MODEL = m
    return _MODEL


def separate(path):
    """Return (stems_dict, sr). stems_dict has 'vocals' and 'backing' as [N, C] float arrays."""
    from demucs.apply import apply_model
    x, sr = sf.read(path, always_2d=True)        # [N, C]
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)              # demucs wants stereo
    wav = torch.tensor(x.T, dtype=torch.float32) # [C, N]
    ref = wav.mean(0)
    wav = (wav - ref.mean()) / (ref.std() + 1e-8)
    m = _model()
    dev = next(m.parameters()).device
    with torch.no_grad():
        out = apply_model(m, wav[None].to(dev), split=True, overlap=0.25, progress=False)[0]
    out = out.cpu() * ref.std() + ref.mean()      # [stems, C, N]
    names = m.sources
    vi = names.index("vocals")
    vocals = out[vi]
    backing = torch.stack([out[i] for i in range(len(names)) if i != vi]).sum(0)
    return {"vocals": vocals.numpy().T, "backing": backing.numpy().T}, sr


def _rms_db(a):
    a = a.mean(1) if a.ndim > 1 else a
    return float(20 * np.log10(np.sqrt(np.mean(a ** 2)) + 1e-12))


def _voiced_frac(y, sr, fmin=80, fmax=1000, thresh=0.5):
    """Fraction of non-silent frames in the separated VOCAL stem that are voiced (pitched).

    Distinguishes a real (even buried) vocal from an INSTRUMENTAL: a real vocal has many voiced
    frames (clear autocorrelation peak in the 80-1000 Hz pitch range); an instrumental's "vocal"
    stem is demucs bleed/noise with near-zero voiced content. FFT autocorrelation on a middle
    excerpt (dependency-free, fast).
    """
    y = y.mean(1) if y.ndim > 1 else y
    y = y / (np.max(np.abs(y)) + 1e-9)
    n = int(45 * sr)
    if len(y) > n:
        s = (len(y) - n) // 2; y = y[s:s + n]
    frame, hop = int(0.04 * sr), int(0.02 * sr)
    lo, hi = int(sr / fmax), int(sr / fmin)
    voiced = total = 0
    for i in range(0, len(y) - frame, hop):
        f = y[i:i + frame]
        if np.sqrt(np.mean(f ** 2)) < 0.02:        # skip near-silent frames
            continue
        total += 1
        f = f - f.mean()
        F = np.fft.rfft(f, 2 * frame)
        ac = np.fft.irfft(F * np.conj(F))[:frame]
        if ac[0] <= 0:
            continue
        ac = ac / ac[0]
        seg = ac[lo:hi]
        if seg.size and seg.max() > thresh:
            voiced += 1
    return voiced / total if total else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["ratio", "rebalance"], required=True)
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out")
    ap.add_argument("--gain", type=float, default=4.0)   # vocal boost dB (rebalance)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    stems, sr = separate(a.inp)
    voc, back = stems["vocals"], stems["backing"]
    voc_db, back_db = _rms_db(voc), _rms_db(back)
    ratio = round(voc_db - back_db, 2)

    if a.mode == "ratio":
        vf = _voiced_frac(voc, sr)
        # A real, LIFTABLE buried vocal sits a MODERATE amount below the backing (window ~ -7..-18)
        # and is voiced. A stem far below the backing (< -18) is no usable vocal -> instrumental, or
        # a generation failure too buried to recover; either way, don't lift (that's regenerate
        # territory, not a master fix). Non-voiced -> instrumental too. (Ratio is the reliable gate;
        # voiced-frac is a secondary guard. Validated: real vocal -13/voiced 0.90; no-vocal -28.6.)
        instrumental = ratio < -18.0 or vf < 0.12
        buried = (not instrumental) and (ratio <= -7.0)
        out = {"vocal_db": round(voc_db, 2), "backing_db": round(back_db, 2),
               "vocal_ratio_db": ratio, "voiced_frac": round(vf, 3),
               "instrumental": bool(instrumental), "buried": bool(buried)}
        label = "INSTRUMENTAL" if instrumental else ("BURIED" if buried else "vocal ok")
        print(json.dumps(out) if a.json else
              f"vocal {voc_db:.1f} dB  backing {back_db:.1f} dB  ratio {ratio:+.1f} dB  "
              f"voiced {vf:.2f}  -> {label}")
        return

    # rebalance: out = backing + vocals * linear_gain  (== full mix with vocal lifted)
    glin = 10 ** (a.gain / 20.0)
    mix = back + voc * glin
    peak = float(np.max(np.abs(mix)))
    if peak > 0.999:                       # guard against clipping the intermediate
        mix = mix / peak * 0.999
    sf.write(a.out, mix, sr, subtype="PCM_24")
    print(f"rebalanced vocal +{a.gain} dB (ratio was {ratio:+.1f}) -> {os.path.basename(a.out)}")


if __name__ == "__main__":
    main()
