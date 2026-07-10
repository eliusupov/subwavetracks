"""dynamics_expand.py -- ADAPTIVE macro-dynamics (the "B1" stage).

AI tracks generate DYNAMICALLY FLAT (LRA ~2.7 vs commercial ~5-9). Mastering (compression) can't add
macro-dynamics -- but AUTOMATION can: this downward-EXPANDS the quiet sections (pulls breakdowns/verses
down, leaves drops/choruses up) to lift the track toward its GENRE's commercial LRA. Length-preserving,
CPU-only, and a NO-OP when the track is already dynamic (never over-expands). Runs BEFORE mastering, so
the master + detail-guardian see real dynamics.

Only ELECTRONIC-safe approach (stem re-arrangement fails on synth material -- see MASTERING_TODO). Genre-
agnostic: it just expands whatever energy contrast exists (drops in techno, chorus/verse in city pop).

USAGE
  MPY=D:/ai-music/.venv-matchering/Scripts/python.exe
  $MPY dynamics_expand.py IN.flac --out OUT.flac --stats techno_ref_stats.json   # target LRA from genre
  $MPY dynamics_expand.py IN.flac --out OUT.flac --target-lra 5.6                 # or explicit
"""
import os, json, subprocess, re, argparse
import numpy as np, soundfile as sf
HERE = os.path.dirname(os.path.abspath(__file__))


def measure_lra(path):
    m = subprocess.run(["ffmpeg", "-nostdin", "-i", path, "-af", "loudnorm=I=-14:TP=-1:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    d = re.search(r'"input_lra"\s*:\s*"([-0-9.]+)"', m.stderr)
    return float(d.group(1)) if d else None


def _env(y, sr, win=0.4, hop=0.1):
    W, H = int(win * sr), int(hop * sr); n = 1 + (len(y) - W) // H
    e = np.array([np.sqrt(np.mean(y[i*H:i*H+W] ** 2) + 1e-12) for i in range(n)])
    return 20 * np.log10(e + 1e-9), H, W


def _smooth(x, k):
    k = max(1, int(k)); return np.convolve(x, np.ones(k) / k, "same")


def expand(x, sr, ratio, ref_pct=75, gain_smooth_s=1.0, env_smooth_s=1.5):
    """Downward-expand: attenuate the sections BELOW the ref_pct percentile by `ratio` of their depth.
    Loud sections (>= ref) untouched. Gain heavily smoothed (~1s) so it rides the arrangement, not transients."""
    y = x.mean(1) if x.ndim > 1 else x
    edb, H, W = _env(y, sr); edb = _smooth(edb, env_smooth_s * sr / H)
    ref = np.percentile(edb, ref_pct)
    gain_db = _smooth(ratio * np.minimum(0.0, edb - ref), gain_smooth_s * sr / H)
    centers = np.arange(len(gain_db)) * H + W // 2
    g = np.interp(np.arange(len(y)), centers, gain_db, left=gain_db[0], right=gain_db[-1])
    lin = (10 ** (g / 20))
    return x * lin[:, None] if x.ndim > 1 else x * lin


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp"); ap.add_argument("--out", required=True)
    ap.add_argument("--stats", default=None, help="genre stats json -> target LRA from its 'lra' mean")
    ap.add_argument("--target-lra", type=float, default=None)
    ap.add_argument("--margin", type=float, default=0.8, help="skip (passthrough) if current LRA >= target - margin")
    ap.add_argument("--max-ratio", type=float, default=0.8, help="GENTLENESS cap: higher = pushes closer to "
                    "the full genre LRA but riskier ('fade' feel) on very flat tracks. 0.8 = gentle default.")
    a = ap.parse_args()

    target = a.target_lra
    if target is None and a.stats:
        target = json.load(open(os.path.join(HERE, a.stats))).get("lra", {}).get("mean")
    if target is None:
        target = 5.5

    cur = measure_lra(a.inp)
    x, sr = sf.read(a.inp, always_2d=True)
    if cur is None or cur >= target - a.margin:                 # already dynamic -> leave it ALONE
        sf.write(a.out, x, sr)
        print(f"passthrough: LRA {cur} already >= target {target}-{a.margin} (no expansion)")
        return

    # proportional 2-pass search: measure at a probe ratio, scale to hit the target
    tmp = a.out + ".it.wav"
    ratio = 0.6
    xe = expand(x, sr, ratio); sf.write(tmp, xe, sr); lra = measure_lra(tmp)
    print(f"  probe ratio {ratio:.2f} -> LRA {lra}")
    if lra is not None and lra > cur and abs(lra - target) > 0.5:   # scale toward target (down on overshoot too)
        ratio = min(a.max_ratio, max(0.05, ratio * (target - cur) / max(lra - cur, 0.3)))
        xe = expand(x, sr, ratio); sf.write(tmp, xe, sr); lra = measure_lra(tmp)
        print(f"  tuned ratio {ratio:.2f} -> LRA {lra}")
    os.remove(tmp)
    sf.write(a.out, xe, sr)
    print(f"expanded: LRA {cur} -> {lra} (target {target}, ratio {ratio:.2f}) -> {os.path.basename(a.out)}")


if __name__ == "__main__":
    main()
