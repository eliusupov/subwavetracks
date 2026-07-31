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
  PERCEPT.  mosqito sharpness low (perceptual.py)                            (the harshness the master steers;
                                                                              Audiobox PQ/CE measured + printed but
                                                                              NOT gated — generation traits, inert to mastering)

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
import argparse
import json
import os
import re
import subprocess
import sys

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_reference import (  # noise/hiss (info) + transient-punch & stereo-width
    dynamics_stereo,
    noise_floor,
)
from master_measure import (
    CENTERS,
    EXTREME_TOP_TARGET,
    avg_shape,
    curve_name_for_stats,
    extreme_top_rel,
)

VENV_PERCEPTUAL = r"D:/ai-music/.venv/Scripts/python.exe"
VENV_DEMUCS     = r"D:/ai-music/.venv-demucs/Scripts/python.exe"

TGT_LUFS = -14.0
LOUD_AIM = -6.0      # loudness AIM for the optimizer: hotter than ANY genre norm on purpose, so the crest
                     # detail-guardian (not a genre cap) is what stops the push -> "as loud as detail allows"
TOL_LUFS = 1.5
MAX_TP   = -1.0    # -1 dBTP: matches the stated delivery choice + leaves headroom for lossy transcode (YouTube AAC/Opus grows inter-sample peaks)
BAL_MARGIN  = 2.0    # dB slack around the commercial corpus range per region
AIR_DULL_MARGIN = 1.5 # air is lossless-anchored now -> pull masters to within this of the genre air MEAN
HARSH_MARGIN = 1.0   # dB slack above the corpus max harshness per band
LRA_MARGIN  = 2.0
CREST_FLOOR = 7.0    # corpus min ~7.7; below this = over-limited even allowing margin
MONO_BASS_MIN = -3.0
SHARP_MAX = 2.05   # PQ & CE both DROPPED from master grading — Audiobox generation traits, inert to mastering
                   # (proven 2026-07-03: on static PQ 8.18->8.17 across mastering; iron head-to-head, demoting PQ
                   # leaves the winning master IDENTICAL — the crest brake steers, not PQ). Measured + printed as
                   # diagnostics only. The GENERATION gate (quality_gate.py) still owns the per-genre PQ floor.
                   # Sharpness (mosqito) is the ONE perceptual lane mastering actually steers -> kept as gate+score.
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
    # resolve robustly: as-given (abs / cwd-relative), under the script dir, or by basename under it.
    # (A bare filename, a full path, AND a repo-relative path like "src/music_channel/mastering/x.json" all work —
    #  the old os.path.join(HERE, name) double-joined a dir'd path and silently returned None.)
    for p in (name, os.path.join(HERE, name), os.path.join(HERE, os.path.basename(name))):
        if os.path.exists(p):
            d = json.load(open(p))
            d["_ref_curve"] = load_curve(name)   # None if no matching curve -> SHAPE lane skips (1c)
            return d
    return None


def load_curve(stats_name):
    """<x>_ref_stats.json -> <x>_ref_curve.npy, same resolution ladder as load_stats. Returns the
    loaded array, or None when no matching curve exists (e.g. dnb_ref_stats_pendulum.json has no
    curve yet) -- the SHAPE lane then skips itself, never crashes."""
    curve_name = curve_name_for_stats(stats_name)
    for p in (curve_name, os.path.join(HERE, curve_name), os.path.join(HERE, os.path.basename(curve_name))):
        if os.path.exists(p):
            return np.load(p)
    return None


def loudness(path):
    m = subprocess.run(["ffmpeg", "-i", path, "-af",
                        f"loudnorm=I={TGT_LUFS}:TP=-1:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    d = json.loads(re.search(r"\{[^{}]*input_i[^{}]*\}", m.stderr, re.S).group(0))
    return float(d["input_i"]), float(d["input_tp"]), float(d["input_lra"])


def dsp(path, xsr=None):
    x, sr = xsr if xsr is not None else sf.read(path, always_2d=True); y = x.mean(1)
    peak = float(np.max(np.abs(y)) + 1e-12); rms = float(np.sqrt(np.mean(y ** 2)) + 1e-12)
    crest = 20 * np.log10(peak / rms)
    # MICRO-DYNAMICS: median short-window (50 ms) crest -> LOCAL punch that whole-track crest misses;
    # limiting flattens moment-to-moment level, so this drops before whole-track crest does.
    W = max(1, int(0.05 * sr)); n = len(y) // W
    if n >= 4:
        seg = y[:n * W].reshape(n, W)
        wpk = np.abs(seg).max(1) + 1e-9; wrms = np.sqrt((seg ** 2).mean(1)) + 1e-9
        micro = float(np.median(20 * np.log10(wpk / wrms)))
    else:
        micro = crest
    # DISTORTION proxy: fraction of samples pushed into the top 10% of amplitude (flat-topping from hard
    # limiting/clipping). Rough (not true THD -- perceptual sharp/PQ catch the audible part), but it rises
    # with limiting drive, so it flags a candidate that got loud by squashing peaks into the ceiling.
    dist = float(np.mean(np.abs(y) > 0.9 * peak))
    mono = 0.0
    if x.shape[1] >= 2:
        L, R = x[:, 0], x[:, 1]; mid = 0.5 * (L + R); N = 1 << 16
        def low(s):
            s = s[:len(s) // N * N].reshape(-1, N)
            F = np.abs(np.fft.rfft(s * np.hanning(N), axis=1)) ** 2
            fr = np.fft.rfftfreq(N, 1 / sr); m = (fr >= 40) & (fr < 250)
            return float(F[:, m].mean() + 1e-12)
        mono = 10 * np.log10(low(mid) / low(L))
    return crest, mono, micro, dist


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
    xsr = sf.read(path, always_2d=True)   # ONE decode shared by every numpy analyzer below (was 4 separate reads)
    shape, hc, prom = avg_shape(path, xsr)
    def region(lo, hi):
        m = (CENTERS >= lo) & (CENTERS < hi); return float(shape[m].mean()) if m.any() else 0.0
    def band_harsh(lo, hi):
        m = (hc >= lo) & (hc < hi)
        if not m.any(): return 0.0, 0
        i = int(np.argmax(np.where(m, prom, -1e9))); return float(prom[i]), int(round(hc[i]))
    lufs_i, TP, LRA = loudness(path); crest, mono, micro, dist = dsp(path, xsr); floor, hfq = noise_floor(path, xsr)
    punch, width, width_hi = dynamics_stereo(path, xsr)
    gates, fixes, info = [], [], []
    regions_out, harsh_out = {}, {}

    def gate(name, ok, detail, fix=None):
        gates.append((name, ok, detail))
        if not ok and fix: fixes.append(f"{name}: {fix}")

    gate("LEVEL/lufs", abs(lufs_i - target_lufs) <= TOL_LUFS, f"{lufs_i:+.1f} LUFS", f"--lufs {target_lufs}")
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

    # SHAPE (1c): curve-aware tilt lane. Region AVERAGES above gate on WIDE bands (e.g. air
    # 8-14k), which can hide a tilt that cancels to a passing mean (2026-07-02 audit: dark 6-10k +
    # hot >14k averaged to a pass). dev = ref_curve - measured shape, mean-relative on the same
    # CENTERS grid the tonal-balance gates use above -- reuses the avg_shape() already computed,
    # no extra FFT. xtop covers 16-20k, beyond the curve's 16k reach (measured directly, as
    # master_measure.py does for the baseline). Missing/mismatched curve -> skip, never crash.
    ref_curve = stats.get("_ref_curve") if stats else None
    shape_open = shape_top = xtop = None
    if ref_curve is not None and len(ref_curve) == len(CENTERS):
        sdev = np.asarray(ref_curve, dtype=float) - shape
        m_open = (CENTERS >= 6000) & (CENTERS < 10000); shape_open = float(sdev[m_open].mean()) if m_open.any() else 0.0
        m_top = (CENTERS >= 10000) & (CENTERS < 16000); shape_top = float(sdev[m_top].mean()) if m_top.any() else 0.0
        xtop = extreme_top_rel(path)
        # ONE hard gate for gross tilt only (guardrail, not a target) -- everything subtler stays
        # soft-score-only (soft_score() below). Deficit = track lacks 6-10k openness vs the
        # reference (muffle); xtop hot = raw-AI ultrasonic fizz the curve can't see.
        open_bad = shape_open > 3.5; xtop_bad = xtop > EXTREME_TOP_TARGET + 8
        fix = (f"--brilliance + (6-10k deficit {shape_open:+.1f} dB > 3.5)" if open_bad
               else f"--lowpass (16-20k {xtop:+.1f} dB > target {EXTREME_TOP_TARGET + 8:+.1f})" if xtop_bad else None)
        gate("SHAPE/tilt", not (open_bad or xtop_bad),
             f"open-dev {shape_open:+.1f}dB top-dev {shape_top:+.1f}dB xtop {xtop:+.1f}dB (target {EXTREME_TOP_TARGET:+.1f})", fix)
    elif ref_curve is not None:
        info.append(f"SHAPE lane skipped: curve/CENTERS length mismatch ({len(ref_curve)} vs {len(CENTERS)})")
    else:
        info.append("SHAPE lane skipped: no ref curve for this stats file")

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

    # PQ & CE are Audiobox generation traits — measured + printed (below) but NOT gated: mastering can't move
    # them, so the gen gate (quality_gate.py) owns them. Sharpness is the perceptual lane mastering DOES steer.
    if sharp is not None:
        gate("PERCEPT/sharp", sharp <= SHARP_MAX, f"sharp_p95 {sharp} [<= {SHARP_MAX}]",
             "perceived harshness -> de-harsh")

    # noise/hiss: INFO only -- our output sits inside the commercial noise range, not a defect to gate
    if stats and stats.get("noise") and hfq > stats["noise"]["hf_quiet"]["max"] + 3:
        info.append(f"noise: HF-in-quiet {hfq:+.1f} > corpus max {stats['noise']['hf_quiet']['max']:+.1f} (check for hiss)")

    failed = [n for n, ok, _ in gates if not ok]
    return {"file": os.path.basename(path), "pass": len(failed) == 0, "gates": gates,
            "failed": failed, "fixes": fixes, "info": info,
            "regions": regions_out, "harsh": harsh_out,
            "metrics": {"lufs": round(lufs_i, 1), "tp": round(TP, 1), "lra": round(LRA, 1),
                        "crest": round(crest, 1), "mono": round(mono, 1), "pq": pq, "ce": ce, "sharp": sharp,
                        "floor": round(floor, 1), "hf_quiet": round(hfq, 1), "vocal": vr,
                        "punch": round(punch, 1), "width": round(width, 1), "width_hi": round(width_hi, 1),
                        "micro": round(micro, 1), "dist": round(dist, 4),
                        "shape_open": round(shape_open, 2) if shape_open is not None else None,
                        "shape_top": round(shape_top, 2) if shape_top is not None else None,
                        "xtop": round(xtop, 2) if xtop is not None else None}}


def soft_score(res, stats, target_lufs=LOUD_AIM):
    """Continuous 0-100 quality score (higher=better) + per-lane loss breakdown, for the agent-driven
    optimizer. PHILOSOPHY: **guardrails, not targets** — each song is treated as UNIQUE. Tone/width/punch
    cost NOTHING inside the range real records actually occupy ([min..max] per band); a penalty appears ONLY
    when a band leaves that range (a defect: boom, harsh, over-narrow). So the optimizer does NOT homogenize
    songs toward an average — it only pulls a band back when it's genuinely out of bounds, and otherwise
    leaves the song's own character alone. What DRIVES the master inside the guardrails: sharpness (the harshness
    lane mastering steers; PQ + CE are measured but NOT scored — generation traits, inert to mastering) + loudness
    (push toward the hot ceiling, braked by the crest detail-guardian). The `worst`
    list tells the agent which guardrail (if any) is breached. MAXIMIZE this."""
    reg = res["regions"]; hh = res["harsh"]; m = res["metrics"]; loss = {}
    def rng(v, lo, hi, w, soft=3.0, margin=1.0):
        # GUARDRAIL: 0 inside [lo-margin, hi+margin] (freedom to be unique); quadratic BEYOND the edge.
        d = (lo - margin) - v if v < lo - margin else (v - (hi + margin) if v > hi + margin else 0.0)
        return float(w * min(1.0, (d / soft) ** 2))
    if stats:
        for k in REGIONS:                    # tonal shape: free inside the real-master range, penalized only outside
            s = stats["regions"][k]; loss[f"tone/{k}"] = rng(reg[k], s["min"], s["max"], 6.0)
        for k in SCAN:                        # harshness: penalize only ABOVE the corpus ceiling (already a guardrail)
            over = hh[k]["v"] - (stats["harsh"][k]["max"] + HARSH_MARGIN)
            loss[f"harsh/{k}"] = 3.0 * (min(1.0, over / 3.0) if over > 0 else 0.0)
        # LOUDNESS BRAKE (the detail guardian): penalize CREST falling below the genre's COMMERCIAL mean
        # (convex — a minor crush is ~free, steep as it deepens) → the loudness push stops at the good-loud
        # knee (verified: static peaks −10). References COMMERCIAL crest = the release target. (A multi-metric
        # variant vs the track's OWN source was tested 2026-07-03 and REMOVED: it over-braked → masters too
        # quiet, wrong for a loud release. micro/dist stay as reported diagnostics.)
        cm = stats["crest"]["mean"]
        loss["dyn/crest"] = 12.0 * min(1.0, (max(0.0, cm - m["crest"]) / 4.0) ** 2)
        if stats.get("punch"):
            s = stats["punch"]; loss["dyn/punch"] = rng(m["punch"], s["min"], s["max"], 5.0)
        s = stats["width"]; loss["width/full"] = rng(m["width"], s["min"], s["max"], 3.0)
        if stats.get("width_hi"):
            s = stats["width_hi"]; loss["width/high"] = rng(m["width_hi"], s["min"], s["max"], 3.0)
        # SHAPE (1c): dead zone +/-2 dB around the curve (0 cost inside -- guardrail, not a target),
        # quadratic beyond. Weights open 5 / top 3 / xtop 3 (<=11 pts total -- refines, cannot
        # dominate the crest/sharp lanes above). Two-sided (rng already penalizes both directions).
        if m.get("shape_open") is not None:
            loss["shape/open"] = rng(m["shape_open"], 0.0, 0.0, 5.0, soft=3.0, margin=2.0)
        if m.get("shape_top") is not None:
            loss["shape/top"] = rng(m["shape_top"], 0.0, 0.0, 3.0, soft=3.0, margin=2.0)
        if m.get("xtop") is not None:
            loss["shape/xtop"] = rng(m["xtop"], EXTREME_TOP_TARGET, EXTREME_TOP_TARGET, 3.0, soft=3.0, margin=2.0)
    # LOUDNESS = a continuous REWARD toward a HOT absolute aim (target_lufs = LOUD_AIM -6, hotter than any
    # genre norm ON PURPOSE): there is ALWAYS a pull to push LOUDER, at every level, right up to -6. So NOTHING
    # caps loudness at the genre number -- the CONVEX crest detail-guardian above is the ONLY brake. Result:
    # each song goes AS LOUD AS ITS DETAIL ALLOWS, for every genre -- a dense track that stays punchy at -8
    # goes there (past the -11 norm); a dynamic city-pop track brakes early and stays open. Genre-appropriate
    # loudness EMERGES from the detail brake, it is not imposed. The crest guardian's scale (4) + weight (12)
    # is the "how much crush is acceptable" dial -- tune it by ear, per genre if wanted.
    loss["loudness"] = 14.0 * min(1.0, max(0.0, (target_lufs - m["lufs"]) / 8.0))
    loss["mono"] = 4.0 * (0.0 if m["mono"] >= MONO_BASS_MIN else min(1.0, (MONO_BASS_MIN - m["mono"]) / 3.0))
    if m.get("sharp") is not None:           # sharpness = the ONE perceptual lane that STEERS the master (harshness).
        # PQ & CE are generation traits — measured + printed, NOT scored (proven inert: demoting PQ left the winner unchanged).
        loss["perc/sharp"] = 10.0 * min(1.0, max(0.0, (m["sharp"] - 1.95) / 0.10))
    score = max(0.0, 100.0 - sum(loss.values()))
    worst = [(k, round(v, 1)) for k, v in sorted(loss.items(), key=lambda kv: -kv[1])[:6] if v > 0.1]
    return {"score": round(score, 1), "worst": worst, "loss": {k: round(v, 2) for k, v in loss.items()}}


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
    ap.add_argument("--score", action="store_true")   # continuous 0-100 quality score (implies perceptual) for the optimizer
    ap.add_argument("--score-lufs", type=float, default=LOUD_AIM, help="soft-score loudness AIM (default LOUD_AIM "
                    "-6 = hot, so the optimizer PUSHES as loud as detail allows). NOT the render level; cap a genre lower if wanted.")
    a = ap.parse_args()
    stats = load_stats(a.stats)
    if stats is None:                                       # FAIL LOUD — grading with no envelope silently
        sys.stderr.write(f"ERROR: --stats '{a.stats}' not found (tried as-given, under {HERE}, and by "     # drops the corpus BALANCE/CLEAN/DYNAMICS gates AND the crest detail-guardian, which lets the
                         f"basename). Refusing to grade with NO envelope. Pass a valid stats filename, "     # loudness optimizer climb unbounded. Better to stop than mis-grade.
                         f"e.g. techno_ref_stats.json.\n")
        sys.exit(2)
    pq, ce, sharp = a.pq, a.ce, a.sharp
    if (a.perceptual or a.score) and pq is None:
        pq, ce, sharp = perceptual(a.track)
    vr, vr_instr = a.vocal_ratio, None
    if a.vocal and vr is None:
        vr, vr_instr = vocal_ratio(a.track)
    r = grade(a.track, stats, a.target_lufs, pq, ce, sharp, vr, vr_instr)
    if a.score:
        sc = soft_score(r, stats, a.score_lufs)                # aim HOT (LOUD_AIM); crest-vs-commercial-mean brake
        sc["pass"] = r["pass"]; sc["failed"] = r["failed"]
        print(json.dumps(sc)); return
    if a.json:
        print(json.dumps(r, default=lambda o: o.item() if hasattr(o, "item") else str(o))); return  # coerce numpy bool/float scalars
    env = f"{a.stats.replace(chr(92), '/').split('/')[-1]} n={stats['n']}" if stats else "NONE"
    print(f"\n=== GRADE: {r['file']}  (envelope: {env}) ===")
    for n, ok, detail in r["gates"]:
        print(f"  [{'PASS' if ok else 'FAIL'}] {n:<16} {detail}")
    if r["info"]:
        print("  info:", "  ".join(r["info"]))
    print(f"\n  VERDICT: {'*** STUDIO-QUALITY PASS ***' if r['pass'] else 'NEEDS WORK -> ' + ', '.join(r['failed'])}")
    for f in r["fixes"]:
        print(f"    - {f}")


if __name__ == "__main__":
    main()
