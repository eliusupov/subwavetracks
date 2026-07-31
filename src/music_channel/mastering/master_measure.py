"""master_measure.py  --  Measure a track and AUTO-DERIVE a mastering baseline.

The flow:  measure -> auto-baseline -> (you fine-tune by ear with ozone_tune.py).

It compares the track's 1/3-octave tonal-balance SHAPE to a reference curve --
by default `dnb_ref_curve.npy`, the corpus-learned envelope from `build_reference.py`
(resolved via the same `<slug>_ref_curve.npy` ladder every other mastering tool uses) -- and
turns the per-band deviation into a starting set of ozone_tune.py EQ moves. That lands
a track ~80% of the way there automatically; you then tune the last bit by ear.

USAGE
  MPY=D:/ai-music/.venv-matchering/Scripts/python.exe
  $MPY master_measure.py "track.wav"                 # print fingerprint + suggested baseline cmd
  $MPY master_measure.py "track.wav" --render OUT.wav  # also render the baseline

NOTES
  * Uses the SAME band layout / metrics as ozone_tune.py so the numbers line up.
  * The reference is melodic liquid (Maduk/Flite). For harder/brighter profiles
    (pendulum, chester) the baseline is a STARTING point - expect to fine-tune.
  * Harshness (the ACE sweep) and sibilance can't be reliably auto-set from an average
    spectrum, so de-ess starts at 0 and the harsh figure is reported as a flag.
"""
import os
import subprocess
import sys

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
TUNE = os.path.join(HERE, "ozone_tune.py")


def resolve_mastering_file(name):
    """Resolve a mastering-package filename to an existing path: as-given (abs / cwd- or
    repo-relative), under this script's dir, or by basename under this dir. Returns None if none
    exist. The one shared ladder every `<slug>_ref_stats.json` / `<slug>_ref_curve.npy` lookup
    uses (master_grade.py's load_stats/load_curve import this)."""
    for p in (name, os.path.join(HERE, name), os.path.join(HERE, os.path.basename(name))):
        if os.path.exists(p):
            return p
    return None


REF = resolve_mastering_file("dnb_ref_curve.npy") or os.path.join(HERE, "dnb_ref_curve.npy")

CENTERS = []
f = 50.0
while f <= 16000: CENTERS.append(f); f *= 2 ** (1/3)
CENTERS = np.array(CENTERS)

def avg_shape(path, xsr=None):
    x, sr = xsr if xsr is not None else sf.read(path, always_2d=True); x = x.mean(1)
    N, hop = 8192, 4096; nfr = 1 + (len(x) - N)//hop
    P = None
    for s in range(0, nfr, 3000):
        e = min(s+3000, nfr)
        idx = np.arange(N)[None, :] + hop*np.arange(s, e)[:, None]
        p = np.abs(np.fft.rfft(x[idx]*np.hanning(N), axis=1))**2
        P = p if P is None else np.vstack([P, p])
    fr = np.fft.rfftfreq(N, 1/sr)
    avg = np.array([10*np.log10(P[:, (fr >= fc/2**(1/6)) & (fr < fc*2**(1/6))].mean()+1e-12) for fc in CENTERS])
    # resonance/harsh prominence PER 1/12-oct band, scanned across the FULL range (800 Hz..14 kHz)
    # so every harsh zone is caught -- incl. the woody 1-4k "stick on wood" knock the old 2.2k-start
    # scan was blind to. Returns the per-band prominence (peak above local trend) + its centers.
    step = 2**(1/12); c = 800.0; hc = []
    while c <= 14000: hc.append(c); c *= step
    hc = np.array(hc); val = []
    for fc in hc:
        m = (fr >= fc/np.sqrt(step)) & (fr < fc*np.sqrt(step))
        val.append(np.percentile(10*np.log10(P[:, m].sum(1)+1e-12), 95) if m.any() else -120)
    val = np.array(val); w = 13; pad = w//2; ap = np.pad(val, pad, "edge")
    tr = np.array([np.median(ap[i:i+w]) for i in range(len(val))])
    return avg - avg.mean(), hc, val - tr

def region(dev, lo, hi):
    m = (CENTERS >= lo) & (CENTERS < hi)
    return float(dev[m].mean()) if m.any() else 0.0

# Commercial 15-20k sits ~-22 dB below the 1-3k body (Forward Music n=60). The 1/3-oct ref curve tops
# out at 16k so the tilt-match can't see the extreme top; AI runs it flat/hot -> measure it directly.
EXTREME_TOP_TARGET = -22.0
def extreme_top_rel(path):
    x, sr = sf.read(path, always_2d=True); y = x.mean(1)
    N = 16384; hop = N; nfr = 1 + (len(y) - N)//hop
    idx = np.arange(N)[None, :] + hop*np.arange(nfr)[:, None]
    P = (np.abs(np.fft.rfft(y[idx]*np.hanning(N), axis=1))**2).mean(0)
    fr = np.fft.rfftfreq(N, 1/sr)
    body = 10*np.log10(P[(fr >= 1000) & (fr < 3000)].mean() + 1e-12)
    return 10*np.log10(P[(fr >= 16000) & (fr < 20000)].mean() + 1e-12) - body   # 16k+ = above the toproll corner

def r2(x): return round(x*2)/2   # nearest 0.5 dB

def curve_name_for_stats(stats_name):
    """<x>_ref_stats.json -> <x>_ref_curve.npy (same rule build_reference.py uses to name the
    curve it saves alongside each stats file)."""
    return os.path.splitext(os.path.basename(stats_name))[0].replace("_stats", "") + "_curve.npy"

def derive_baseline(track, ref_path=REF, dev=None):
    """Auto-derive the EQ baseline (bass/mud/mid/umid/pres/brilliance/toproll/lowpass) from the
    track's measured deviation vs a reference tonal-balance curve. Pure function extracted from
    main()'s flag-derivation block (identical formulas/caps) so auto_master_loop.py can seed the
    gate loop's START from a measurement instead of a flat start (1d). Pass a precomputed `dev`
    (ref - shape) to skip re-running avg_shape when the caller already has it."""
    if dev is None:
        shape, _, _ = avg_shape(track)
        ref = np.load(ref_path)
        dev = ref - shape
    bass = r2(np.clip(region(dev, 60, 120),  -4, 3))
    mud  = r2(np.clip(region(dev, 180, 320), -6, 1))   # cut-leaning (boom)
    mid  = r2(np.clip(region(dev, 700, 1300), -3, 5))  # body
    umid = r2(np.clip(region(dev, 1600, 3000), -5, 1)) # harsh upper-mid (cut-leaning)
    pres = r2(np.clip(region(dev, 3000, 5000), -4, 4))
    brill = r2(np.clip(region(dev, 6000, 10000), -2, 6))     # 6-10k openness
    hi_excess = region(dev, 11000, 16000)                    # <0 => we have MORE top than real (fizz)
    toproll = r2(np.clip(-hi_excess, 0, 10)) if hi_excess < -1.0 else 0.0
    xtop = extreme_top_rel(track)                            # 16-20k vs body (beyond the ref curve's 16k reach)
    lowpass = 0.0
    if xtop > EXTREME_TOP_TARGET + 2:
        lowpass = float(int(np.clip(16800 - (xtop - EXTREME_TOP_TARGET) * 80, 15800, 16800)))
    return {"bass": bass, "mud": mud, "mid": mid, "umid": umid, "pres": pres,
            "brilliance": brill, "toproll": toproll, "lowpass": lowpass}

def main():
    track = sys.argv[1]
    render = sys.argv[sys.argv.index("--render")+1] if "--render" in sys.argv else None
    # optional denoise passthrough (--denoise N [--denoise-thresh T])
    denoise = float(sys.argv[sys.argv.index("--denoise")+1]) if "--denoise" in sys.argv else 0
    denoise_thresh = float(sys.argv[sys.argv.index("--denoise-thresh")+1]) if "--denoise-thresh" in sys.argv else 0
    shape, hc, prom = avg_shape(track)
    def band_harsh(lo, hi):
        """Peak resonance prominence in [lo,hi) + the frequency it sits at (where to cut)."""
        m = (hc >= lo) & (hc < hi)
        if not m.any(): return 0.0, 0
        sub = np.where(m, prom, -1e9); i = int(np.argmax(sub))
        return float(prom[i]), int(round(hc[i]))
    harsh = band_harsh(2200, 13000)[0]   # legacy aggregate (ACE-sweep range) for the regen flag
    ref_path = os.path.join(HERE, sys.argv[sys.argv.index("--ref")+1]) if "--ref" in sys.argv else REF
    ref = np.load(ref_path)
    ref_name = os.path.splitext(os.path.basename(ref_path))[0].replace("_ref_curve", "").replace("ref_curve", "DnB")
    dev = ref - shape   # +ve => track is deficient (boost); -ve => track has excess (cut)

    # map deviation in each knob's band -> a starting gain, capped so nothing is extreme
    # (TILT-aware top, 2026-07-02: the muffle is a SHAPE problem, not a level one — match the
    # curve's slope, don't lift the whole top. See derive_baseline() for the formulas.)
    baseline = derive_baseline(track, ref_path, dev=dev)
    bass, mud, mid, umid, pres = (baseline["bass"], baseline["mud"], baseline["mid"],
                                   baseline["umid"], baseline["pres"])
    brill, toproll, lowpass = baseline["brilliance"], baseline["toproll"], baseline["lowpass"]

    print(f"\n=== {os.path.basename(track)} ===")
    print(f"tonal deviation vs {ref_name} reference (relative dB; + = track lacks it, - = track has excess):")
    for lbl, _lo, _hi, v in [("bass 60-120", 60, 120, region(dev,60,120)),
                            ("low-mid 180-320", 180, 320, region(dev,180,320)),
                            ("body 700-1.3k", 700, 1300, region(dev,700,1300)),
                            ("upper-mid 1.6-3k", 1600, 3000, region(dev,1600,3000)),
                            ("presence 3-5k", 3000, 5000, region(dev,3000,5000)),
                            ("air 8-14k", 8000, 14000, region(dev,8000,14000))]:
        print(f"  {lbl:<18}{v:>+6.1f}")
    print(f"  harsh prominence : {harsh:+.1f} dB  {'<-- HARSH (regen candidate if > ~3.5)' if harsh > 3.5 else ''}")

    # FULL-RANGE harshness scan: WHERE the harshness lives + which tool fixes each range.
    # Look for harshness at ALL ranges, not just one aggregate number (2026-06-26).
    print("harshness scan (peak resonance per range -> freq -> tool; flag > ~2.5):")
    SCAN = [("woody/low-mid 0.8-2k", 800, 2000,  "--tame 1 (transient knock) or narrow --mid/--umid cut"),
            ("bite 2-4k",            2000, 4000, "--umid (2k) / --pres (3.5k) cut"),
            ("presence 4-6k",        4000, 6000, "--dyneq-pres (dynamic, plateaus ~6) then static --sib"),
            ("sizzle 6-9k",          6000, 9000, "static --sib @6.5k (de-ess); ceiling = dull cymbals"),
            ("air 9-14k",            9000, 14000, "--air down / --dyneq-hi (10k dynamic)")]
    worst = (0.0, "", 0)
    for lbl, lo, hi, tool in SCAN:
        v, fpk = band_harsh(lo, hi)
        flag = f"  <-- {tool}" if v > 2.5 else ""
        print(f"  {lbl:<22}{v:>+6.1f} dB @ {fpk:>5}Hz{flag}")
        if v > worst[0]: worst = (v, lbl, fpk)
    if worst[0] > 2.5:
        print(f"  -> worst resonance: {worst[1]} @ {worst[2]}Hz ({worst[0]:+.1f} dB) -- treat this band FIRST")

    # always-on defaults (ACE/DnB house settings) + derived EQ
    dn_flags = f' --denoise {denoise}' + (f' --denoise-thresh {denoise_thresh}' if denoise_thresh else '') if denoise else ''
    flags = (f'--hpf 30 --bass {bass} --mud {mud} --mid {mid} --umid {umid} '
             f'--pres {pres} --brilliance {brill} --toproll {toproll} --lowpass {lowpass} --tame 1 --transient 0 --maxdrive 3 --lufs -14{dn_flags}')
    cmd = f'"{TUNE}" "{track}" "OUT.wav" {flags}'
    print("\nSUGGESTED BASELINE (then fine-tune by ear):")
    print(f"  {cmd}\n")

    if render:
        out_cmd = [TUNE, track, render, "--hpf","30","--bass",str(bass),"--mud",str(mud),
                   "--mid",str(mid),"--umid",str(umid),"--pres",str(pres),
                   "--brilliance",str(brill),"--toproll",str(toproll),"--lowpass",str(lowpass),
                   "--tame","1","--transient","0","--maxdrive","3","--lufs","-14"]
        if denoise:
            out_cmd += ["--denoise", str(denoise)]
            if denoise_thresh: out_cmd += ["--denoise-thresh", str(denoise_thresh)]
        subprocess.run([sys.executable, *out_cmd], check=True)
        print(f"rendered baseline -> {render}")

if __name__ == "__main__":
    main()
