"""master_grade.py -- objective STUDIO-QUALITY master scorecard (no ears needed).

The autonomous STOP-CONDITION for the auto-master loop. Defines "studio-quality" as
*statistically within the envelope of real commercial masters* (dnb_ref_stats.json, learned by
build_reference.py from 20 pro DnB masters) -- NOT hand-guessed thresholds and NOT a single-genre
curve. Emits per-gate PASS/FAIL + verdict + the specific fix for each failing gate.

Gates:
  LEVELS    integrated LUFS on the streaming target, true-peak <= -1 dBTP   (our delivery choice)
  BALANCE   bass/low-mid/body/upper-mid/presence/air each within the         (genre-correct: DnB IS
            commercial corpus range (+/- margin)                              bass-heavy, +14 dB)
  CLEAN     full-range resonance per band <= what real masters carry         (the woody 1-4k knock
            (corpus max + margin) -- not zero! real DnB has body              up to +7.5 is NORMAL)
  DYNAMICS  LRA + crest inside the corpus range                              (not over-squashed)
  MONO      no low-end cancellation summed to mono                           (phase-safe)
  PERCEPT.  Audiobox PQ/CE high + mosqito sharpness low (perceptual.py)      (trained-ear quality)

NOTE (air now lossless-anchored): the 8-14 kHz AIR region survives lossy encoding (codec brickwall
is ~16-20 kHz, above the band) and a lossless rip (Pendulum In Silico for pendulum; Maduk "Satellites"
for general) confirmed the corpus air mean within ~0.2 dB -- so AIR is gated TWO-SIDED, mean-anchored
(pull masters to within AIR_DULL_MARGIN of the genre mean, not the dull edge). bass/mid/dynamics were
always trustworthy from the lossy corpus; only the very top (sizzle/airharsh >16 kHz) stays loose.

USAGE
  MPY=D:/ai-music/.venv-matchering/Scripts/python.exe
  $MPY master_grade.py "master.wav"                       # DSP gates vs the corpus envelope
  $MPY master_grade.py "master.wav" --perceptual          # also run perceptual.py (.venv)
  $MPY master_grade.py "master.wav" --pq 8.0 --ce 7.3 --sharp 1.99 --json
  $MPY master_grade.py "master.wav" --stats dnb_ref_stats.json
"""
import os, sys, re, json, argparse, subprocess
import numpy as np, soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from master_measure import avg_shape, CENTERS
from build_reference import noise_floor, dynamics_stereo   # noise/hiss (info) + transient-punch & stereo-width
VENV_PERCEPTUAL = r"D:/ai-music/.venv/Scripts/python.exe"
VENV_DEMUCS     = r"D:/ai-music/.venv-demucs/Scripts/python.exe"

TGT_LUFS = -14.0
TOL_LUFS = 1.5
MAX_TP   = -0.9
BAL_MARGIN  = 2.0    # dB slack around the commercial corpus range per region
AIR_DULL_MARGIN = 1.5 # air is lossless-anchored now -> pull masters to within this of the genre air MEAN
HARSH_MARGIN = 1.0   # dB slack above the corpus max harshness per band
LRA_MARGIN  = 2.0
CREST_FLOOR = 7.0    # corpus min ~7.7; below this = over-limited even allowing margin
MONO_BASS_MIN = -3.0
PQ_MIN, CE_MIN, SHARP_MAX = 7.8, 7.0, 2.05
VOCAL_MARGIN = 2.5   # dB slack around the commercial vocal-to-backing ratio range
VOCAL_FLOOR  = -18.0 # below this the demucs "vocal" stem is bleed -> instrumental, skip the gate
PUNCH_MARGIN = 1.0   # dB slack around the commercial transient-punch range
WIDTH_MARGIN = 2.5   # dB slack around the commercial stereo-width range

REGIONS = {"bass": (60, 120), "lowmid": (180, 320), "body": (700, 1300),
           "umid": (1600, 3000), "pres": (3000, 5000), "air": (8000, 14000)}
SCAN = {"woody": (800, 2000, "--tame 1 / narrow --mid|--umid cut at peak"),
        "bite": (2000, 4000, "--umid|--pres cut at peak"),
        "presence": (4000, 6000, "--dyneq-pres then static --sib"),
        "sizzle": (6000, 9000, "static --sib @6.5k de-ess"),
        "airharsh": (9000, 14000, "--air down / --dyneq-hi")}


def load_stats(name):
    p = os.path.join(HERE, name)
    return json.load(open(p)) if os.path.exists(p) else None


def loudness(path):
    m = subprocess.run(["ffmpeg", "-i", path, "-af",
                        f"loudnorm=I={TGT_LUFS}:TP=-1:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    d = json.loads(re.search(r"\{[^{}]*input_i[^{}]*\}", m.stderr, re.S).group(0))
    return float(d["input_i"]), float(d["input_tp"]), float(d["input_lra"])


def dsp(path):
    x, sr = sf.read(path, always_2d=True); y = x.mean(1)
    peak = float(np.max(np.abs(y)) + 1e-12); rms = float(np.sqrt(np.mean(y ** 2)) + 1e-12)
    crest = 20 * np.log10(peak / rms)
    mono = 0.0
    if x.shape[1] >= 2:
        L, R = x[:, 0], x[:, 1]; mid = 0.5 * (L + R); N = 1 << 16
        def low(s):
            s = s[:len(s) // N * N].reshape(-1, N)
            F = np.abs(np.fft.rfft(s * np.hanning(N), axis=1)) ** 2
            fr = np.fft.rfftfreq(N, 1 / sr); m = (fr >= 40) & (fr < 250)
            return float(F[:, m].mean() + 1e-12)
        mono = 10 * np.log10(low(mid) / low(L))
    return crest, mono


def perceptual(path):
    r = subprocess.run([VENV_PERCEPTUAL, os.path.join(HERE, "perceptual.py"), "--cands", path, "--json"],
                       capture_output=True, text=True)
    try:
        d = json.loads(r.stdout.strip().splitlines()[-1])[0]; return d["PQ"], d["CE"], d["sharp_p95"]
    except Exception:
        return None, None, None


def vocal_ratio(path):
    """Shell demucs_tool (.venv-demucs) for the vocal-to-backing ratio (dB) + instrumental flag.

    Mastering (EQ/limit) does NOT change this ratio, so measure it ONCE on the source. Returns
    (ratio_db, instrumental) or (None, None) on failure.
    """
    r = subprocess.run([VENV_DEMUCS, os.path.join(HERE, "demucs_tool.py"),
                        "--mode", "ratio", "--in", path, "--json"], capture_output=True, text=True)
    try:
        d = json.loads(r.stdout.strip().splitlines()[-1])
        return d["vocal_ratio_db"], bool(d["instrumental"])
    except Exception:
        return None, None


def grade(path, stats, target_lufs=TGT_LUFS, pq=None, ce=None, sharp=None, vr=None, vr_instr=None):
    shape, hc, prom = avg_shape(path)
    def region(lo, hi):
        m = (CENTERS >= lo) & (CENTERS < hi); return float(shape[m].mean()) if m.any() else 0.0
    def band_harsh(lo, hi):
        m = (hc >= lo) & (hc < hi)
        if not m.any(): return 0.0, 0
        i = int(np.argmax(np.where(m, prom, -1e9))); return float(prom[i]), int(round(hc[i]))
    I, TP, LRA = loudness(path); crest, mono = dsp(path); floor, hfq = noise_floor(path)
    punch, width, width_hi = dynamics_stereo(path)
    gates, fixes, info = [], [], []
    regions_out, harsh_out = {}, {}

    def gate(name, ok, detail, fix=None):
        gates.append((name, ok, detail))
        if not ok and fix: fixes.append(f"{name}: {fix}")

    gate("LEVEL/lufs", abs(I - target_lufs) <= TOL_LUFS, f"{I:+.1f} LUFS", f"--lufs {target_lufs}")
    gate("LEVEL/truepeak", TP <= MAX_TP, f"{TP:+.1f} dBTP", "lower --ceiling/--maxdrive")

    # BALANCE vs commercial corpus range (genre-correct)
    for k, (lo, hi) in REGIONS.items():
        v = region(lo, hi)
        regions_out[k] = round(v, 1)
        if stats:
            s = stats["regions"][k]; lob, hib = s["min"] - BAL_MARGIN, s["max"] + BAL_MARGIN
            if k == "air":  # air is lossless-anchored & trustworthy -> pull toward the genre, not the dull edge
                af = s["mean"] - AIR_DULL_MARGIN
                ok = af <= v <= hib; rng = f"[{af:.1f}..{hib:.1f}]"
                fix = f"--air {'+' if v < af else '-'} (genre air mean {s['mean']:.1f})"
            else:
                ok = lob <= v <= hib; rng = f"[{lob:.1f}..{hib:.1f}]"
                fix = (f"--{ {'bass':'bass','lowmid':'mud','body':'mid','umid':'umid','pres':'pres'}[k] } "
                       f"{'+' if v < lob else '-'} (corpus {s['min']:.1f}..{s['max']:.1f})")
            gate(f"BALANCE/{k}", ok, f"{v:+.1f} dB rel-mid {rng}", fix)
        else:
            info.append(f"{k} {v:+.1f}")

    # BALANCE/vocal: lead-vocal-to-backing ratio within the commercial range (skip instrumentals)
    if vr is not None and stats and stats.get("vocal_ratio") and not vr_instr and vr > VOCAL_FLOOR:
        s = stats["vocal_ratio"]; lo, hi = s["min"] - VOCAL_MARGIN, s["max"] + VOCAL_MARGIN
        fix = (f"demucs rebalance --gain {'-' if vr > hi else '+'}N "
               f"({'too forward' if vr > hi else 'too buried'}; corpus {s['min']:.1f}..{s['max']:.1f}, mean {s['mean']:.1f})")
        gate("BALANCE/vocal", lo <= vr <= hi, f"{vr:+.1f} dB vocal-to-backing [{lo:.1f}..{hi:.1f}]", fix)
    elif vr is not None:
        info.append(f"vocal {vr:+.1f}dB ({'instrumental' if (vr_instr or vr <= VOCAL_FLOOR) else 'no envelope'})")

    # CLEAN: per-band resonance vs what real masters carry (corpus max + margin)
    for k, (lo, hi, tool) in SCAN.items():
        v, fpk = band_harsh(lo, hi)
        harsh_out[k] = {"v": round(v, 1), "hz": fpk}
        if stats:
            cap = stats["harsh"][k]["max"] + HARSH_MARGIN
            gate(f"CLEAN/{k}", v <= cap, f"{v:+.1f} dB @ {fpk}Hz [<= {cap:.1f}]",
                 f"{tool} (at {fpk}Hz; corpus max {stats['harsh'][k]['max']:.1f})")
        else:
            info.append(f"{k} {v:+.1f}@{fpk}")

    if stats:
        lra_lo, lra_hi = stats["lra"]["min"] - LRA_MARGIN, stats["lra"]["max"] + LRA_MARGIN
        gate("DYNAMICS/lra", lra_lo <= LRA <= lra_hi, f"LRA {LRA:.1f} [{lra_lo:.1f}..{lra_hi:.1f}]",
             "ease --maxdrive/--tame")
    gate("DYNAMICS/crest", crest >= CREST_FLOOR, f"crest {crest:.1f} dB [>= {CREST_FLOOR}]",
         "lower --maxdrive (over-limited)")
    if stats and stats.get("punch"):
        s = stats["punch"]; lo, hi = s["min"] - PUNCH_MARGIN, s["max"] + PUNCH_MARGIN
        fix = "--impact + (soft transients)" if punch < lo else "ease --transient/--maxdrive (over-punchy)"
        gate("PUNCH/transient", lo <= punch <= hi, f"{punch:+.1f} dB [{lo:.1f}..{hi:.1f}]", fix)
    gate("MONO/bass", mono >= MONO_BASS_MIN, f"mono low {mono:+.1f} dB", "phase: investigate low end")
    if stats and stats.get("width"):
        s = stats["width"]; lo, hi = s["min"] - WIDTH_MARGIN, s["max"] + WIDTH_MARGIN
        fix = "widen (Ozone Imager)" if width < lo else "narrow (Ozone Imager)"
        gate("STEREO/width", lo <= width <= hi, f"{width:+.1f} dB side/mid [{lo:.1f}..{hi:.1f}]", fix)

    if pq is not None:
        gate("PERCEPT/PQ", pq >= PQ_MIN, f"PQ {pq} [>= {PQ_MIN}]", "low production quality -> regenerate")
        gate("PERCEPT/CE", ce >= CE_MIN, f"CE {ce} [>= {CE_MIN}]", None)
        if sharp is not None:
            gate("PERCEPT/sharp", sharp <= SHARP_MAX, f"sharp_p95 {sharp} [<= {SHARP_MAX}]",
                 "perceived harshness -> de-harsh/regenerate")

    # noise/hiss: INFO only -- our output sits inside the commercial noise range, not a defect to gate
    if stats and stats.get("noise") and hfq > stats["noise"]["hf_quiet"]["max"] + 3:
        info.append(f"noise: HF-in-quiet {hfq:+.1f} > corpus max {stats['noise']['hf_quiet']['max']:+.1f} (check for hiss)")

    failed = [n for n, ok, _ in gates if not ok]
    return {"file": os.path.basename(path), "pass": len(failed) == 0, "gates": gates,
            "failed": failed, "fixes": fixes, "info": info,
            "regions": regions_out, "harsh": harsh_out,
            "metrics": {"lufs": round(I, 1), "tp": round(TP, 1), "lra": round(LRA, 1),
                        "crest": round(crest, 1), "mono": round(mono, 1), "pq": pq, "ce": ce, "sharp": sharp,
                        "floor": round(floor, 1), "hf_quiet": round(hfq, 1), "vocal": vr,
                        "punch": round(punch, 1), "width": round(width, 1), "width_hi": round(width_hi, 1)}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("track")
    ap.add_argument("--stats", default="dnb_ref_stats.json")
    ap.add_argument("--target-lufs", type=float, default=TGT_LUFS)
    ap.add_argument("--pq", type=float); ap.add_argument("--ce", type=float); ap.add_argument("--sharp", type=float)
    ap.add_argument("--perceptual", action="store_true")
    ap.add_argument("--vocal-ratio", type=float)
    ap.add_argument("--vocal", action="store_true")   # auto-measure vocal-to-backing ratio via demucs
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    stats = load_stats(a.stats)
    pq, ce, sharp = a.pq, a.ce, a.sharp
    if a.perceptual and pq is None:
        pq, ce, sharp = perceptual(a.track)
    vr, vr_instr = a.vocal_ratio, None
    if a.vocal and vr is None:
        vr, vr_instr = vocal_ratio(a.track)
    r = grade(a.track, stats, a.target_lufs, pq, ce, sharp, vr, vr_instr)
    if a.json:
        print(json.dumps(r)); return
    print(f"\n=== GRADE: {r['file']}  (envelope: {'dnb_ref_stats n=' + str(stats['n']) if stats else 'NONE'}) ===")
    for n, ok, detail in r["gates"]:
        print(f"  [{'PASS' if ok else 'FAIL'}] {n:<16} {detail}")
    if r["info"]:
        print("  info:", "  ".join(r["info"]))
    print(f"\n  VERDICT: {'*** STUDIO-QUALITY PASS ***' if r['pass'] else 'NEEDS WORK -> ' + ', '.join(r['failed'])}")
    for f in r["fixes"]:
        print(f"    - {f}")


if __name__ == "__main__":
    main()
