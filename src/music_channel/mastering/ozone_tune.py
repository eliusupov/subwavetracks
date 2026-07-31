"""Tunable Ozone master rig — CLI + importable core.
Pre-EQ (ffmpeg shelves) -> Ozone/RX chain (pedalboard) -> narrow_high/soft-clip -> Maximizer -> loudnorm.

Importable core (shared with master_session.py so the warm live-tuner matches the final render EXACTLY):
  preeq_filters(p)          -> ffmpeg -af pre-EQ list from a params dict
  configure_chain(p, cache) -> (ordered [plugins], maximizer) ; loads each VST ONCE into `cache` (warm)
  run_chain(src, p, cache)  -> (processed audio [ch,n], sr) ; everything EXCEPT loudnorm/write
`p` is a params dict (vars(args)). Pass a persistent `cache` to keep the VSTs hot across recipes.
"""
import argparse
import json
import os
import re
import subprocess

import numpy as np
from pedalboard import Pedalboard, load_plugin
from pedalboard.io import AudioFile

VST = "C:/Program Files/Common Files/VST3/iZotope"


def build_parser():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp"); ap.add_argument("out")
    ap.add_argument("--stab", type=float, default=55)        # Stabilizer amount (0-100)
    ap.add_argument("--tame", type=int, default=1)           # Stabilizer tame-transients 0/1
    ap.add_argument("--shaper", type=float, default=35)      # Spectral Shaper amount
    ap.add_argument("--shaper-mode", default="Medium")       # Light / Medium / Heavy
    ap.add_argument("--dyneq-hi", type=float, default=0)     # Dynamic EQ high-shelf cut dB @10k (0=off)
    ap.add_argument("--dyneq-hi-thresh", type=float, default=-24)
    ap.add_argument("--dyneq-pres", type=float, default=0)   # Dynamic EQ presence/hat cut dB @5k (0=off)
    ap.add_argument("--dyneq-pres-thresh", type=float, default=-24)
    ap.add_argument("--denoise", type=float, default=0)      # RX Spectral De-noise reduction dB (0=off)
    ap.add_argument("--denoise-thresh", type=float, default=0)
    ap.add_argument("--declip", action="store_true")         # RX De-clip
    ap.add_argument("--dereverb", type=float, default=0)     # RX De-reverb reduction dB
    ap.add_argument("--lowendfocus", type=float, default=0)  # Ozone Low End Focus contrast
    ap.add_argument("--deess-rx", type=float, default=0)     # RX De-ess depth dB
    ap.add_argument("--impact", type=float, default=0)       # Ozone Impact transient/punch
    ap.add_argument("--exciter", type=float, default=0)      # Ozone Exciter hi-band harmonics
    # --- density / loudness + imaging (opt-in, 0=off) ---
    ap.add_argument("--comp", type=float, default=0)         # Ozone Dynamics MULTIBAND glue comp
    ap.add_argument("--tape", type=float, default=0)         # Ozone Vintage Tape saturation drive dB
    ap.add_argument("--clip", type=float, default=0)         # soft-clip drive dB pre-limiter
    ap.add_argument("--widen", type=float, default=0)        # Ozone Imager band width %
    ap.add_argument("--unlimiter", type=float, default=0)    # Ozone Unlimiter dynamics-RESTORE
    ap.add_argument("--maxdrive", type=float, default=3)     # Maximizer input drive dB
    ap.add_argument("--ceiling", type=float, default=-1)     # Maximizer true-peak ceiling
    ap.add_argument("--transient", type=float, default=0)    # Maximizer transient shaping
    ap.add_argument("--bass", type=float, default=0)         # low-shelf gain dB
    ap.add_argument("--bassfreq", type=float, default=90)
    ap.add_argument("--mud", type=float, default=0); ap.add_argument("--mudfreq", type=float, default=250); ap.add_argument("--mudq", type=float, default=1.0)
    ap.add_argument("--mid", type=float, default=0); ap.add_argument("--midfreq", type=float, default=900); ap.add_argument("--midq", type=float, default=0.8)
    ap.add_argument("--umid", type=float, default=0); ap.add_argument("--umidfreq", type=float, default=2000); ap.add_argument("--umidq", type=float, default=1.0)
    ap.add_argument("--pres", type=float, default=0); ap.add_argument("--presfreq", type=float, default=3500); ap.add_argument("--presq", type=float, default=0.9)
    ap.add_argument("--sib", type=float, default=0); ap.add_argument("--sibfreq", type=float, default=6500); ap.add_argument("--sibq", type=float, default=2.0)
    ap.add_argument("--air", type=float, default=0)          # high-shelf @10k (lifts all >10k incl fizz -- prefer --brilliance)
    ap.add_argument("--brilliance", type=float, default=0)   # OPENNESS bell (~8.5k) decoupled from the >15k fizz
    ap.add_argument("--brilliancefreq", type=float, default=8500); ap.add_argument("--brillianceq", type=float, default=0.7)
    ap.add_argument("--toproll", type=float, default=0)      # high-shelf CUT dB above --toprollfreq
    ap.add_argument("--toprollfreq", type=float, default=17000)
    ap.add_argument("--lowpass", type=float, default=0)      # steep 2nd-order rolloff for the >16k ultrasonic
    ap.add_argument("--hpf", type=float, default=0)
    ap.add_argument("--lufs", type=float, default=-14)
    ap.add_argument("--stem", action="store_true")           # skip Maximizer + loudnorm (native level for summing)
    ap.add_argument("--mono-below", type=float, default=0)   # sum <N Hz to mono
    ap.add_argument("--narrow-high", type=float, default=0)  # reduce stereo width above --narrow-high-freq by N dB
    ap.add_argument("--narrow-high-freq", type=float, default=3500)
    return ap


def preeq_filters(p):
    """The pre-EQ shelves/bells as an ffmpeg -af filter list (order = load-bearing)."""
    pre = []
    if p["hpf"]: pre.append(f"highpass=f={p['hpf']}")
    if p["bass"]: pre.append(f"bass=g={p['bass']}:f={p['bassfreq']}")
    if p["mud"]: pre.append(f"equalizer=f={p['mudfreq']}:t=q:w={p['mudq']}:g={p['mud']}")
    if p["mid"]: pre.append(f"equalizer=f={p['midfreq']}:t=q:w={p['midq']}:g={p['mid']}")
    if p["umid"]: pre.append(f"equalizer=f={p['umidfreq']}:t=q:w={p['umidq']}:g={p['umid']}")
    if p["pres"]: pre.append(f"equalizer=f={p['presfreq']}:t=q:w={p['presq']}:g={p['pres']}")
    if p["sib"]: pre.append(f"equalizer=f={p['sibfreq']}:t=q:w={p['sibq']}:g={p['sib']}")
    if p["brilliance"]: pre.append(f"equalizer=f={p['brilliancefreq']}:t=q:w={p['brillianceq']}:g={p['brilliance']}")
    if p["air"]: pre.append(f"treble=g={p['air']}:f=10000")
    if p["toproll"]: pre.append(f"treble=g={-abs(p['toproll'])}:f={p['toprollfreq']}")   # shelf CUT above corner
    if p["lowpass"]: pre.append(f"lowpass=f={p['lowpass']}")                              # steep ultrasonic rolloff
    return pre


def configure_chain(p, cache):
    """Return (ordered plugins, maximizer|None). Loads each VST ONCE into `cache` and mutates its params
    per call -> a persistent cache keeps the plugins WARM. ORDER: cleanup -> Unlimiter -> Stabilizer ->
    LowEndFocus -> Shaper -> DynamicEQ -> De-ess -> Comp -> Tape -> Impact -> Exciter -> Imager. Maximizer
    is returned separately (applied LAST, after soft-clip). Always-on plugins have ALL state reset each
    call (warm-cache correctness: a prior recipe's enables must not persist)."""
    def get(name):
        if name not in cache: cache[name] = load_plugin(f"{VST}/{name}.vst3")
        return cache[name]
    pl = []
    if p["declip"]:
        dc = get("RX 11 De-clip"); dc.quality = "High"; pl.append(dc)
    if p["dereverb"]:
        dr = get("RX 11 De-reverb"); dr.reduction = p["dereverb"]; pl.append(dr)
    if p["denoise"]:
        dn = get("RX 11 Spectral De-noise"); dn.adaptive_learning = True
        dn.noise_reduction_db = p["denoise"]; dn.noise_threshold_db = p["denoise_thresh"]
        dn.artifact_control = 8.0; dn.masking = 10.0; dn.smoothing = 6.0; pl.append(dn)
    if p["unlimiter"]:
        ul = get("Ozone 12 Unlimiter"); ul.unlimiter_amount = p["unlimiter"]; pl.append(ul)
    st = get("Ozone 12 Stabilizer"); st.stbl_stereo_main_amount = p["stab"]; st.stbl_tame_transients_on_off = bool(p["tame"]); pl.append(st)
    if p["lowendfocus"]:
        lef = get("Ozone 12 Low End Focus"); lef.lef_stereo_main_contrast = p["lowendfocus"]; pl.append(lef)
    sh = get("Ozone 12 Spectral Shaper"); sh.spshpr_stereo_main_compression_mode = p["shaper_mode"]
    sh.spshpr_stereo_main_amount = p["shaper"]; sh.spshpr_aux_amount = p["shaper"]; pl.append(sh)
    dq = get("Ozone 12 Dynamic EQ")
    dq.dyneq_stereo_main_enable_6 = bool(p["dyneq_hi"]); dq.dyneq_stereo_main_enable_5 = bool(p["dyneq_pres"])  # RESET (warm)
    if p["dyneq_hi"]:
        dq.dyneq_stereo_main_dyn_trigger_mode_6 = True; dq.dyneq_stereo_main_gain_6_db = -abs(p["dyneq_hi"]); dq.dyneq_stereo_main_threshold_6_db = p["dyneq_hi_thresh"]
    if p["dyneq_pres"]:
        dq.dyneq_stereo_main_dyn_trigger_mode_5 = True; dq.dyneq_stereo_main_gain_5_db = -abs(p["dyneq_pres"]); dq.dyneq_stereo_main_threshold_5_db = p["dyneq_pres_thresh"]
    pl.append(dq)
    if p["deess_rx"]:
        de = get("RX 11 De-ess"); de.threshold = -12.0 - p["deess_rx"]; de.cutoff_freq = 6000.0; pl.append(de)
    if p["comp"]:
        cp = get("Ozone 12 Dynamics")
        for b in (1, 2, 3, 4):
            setattr(cp, f"dyn_stereo_main_band_{b}_comp_threshold", -(10.0 + p["comp"] * 2.0))
            setattr(cp, f"dyn_stereo_main_band_{b}_comp_ratio", 2.0)
        pl.append(cp)
    if p["tape"]:
        tp = get("Ozone 12 Vintage Tape"); tp.vtape_input_drive = p["tape"]; tp.vtape_harmonics = min(10.0, p["tape"] * 0.6); pl.append(tp)
    if p["impact"]:
        imp = get("Ozone 12 Impact"); imp.imp_stereo_main_band_2_amount = p["impact"]; imp.imp_stereo_main_band_3_amount = p["impact"]; pl.append(imp)
    if p["exciter"]:
        exc = get("Ozone 12 Exciter"); exc.exc_stereo_main_band_3_amount = p["exciter"]; exc.exc_stereo_main_band_4_amount = p["exciter"]; pl.append(exc)
    if p["widen"]:
        im = get("Ozone 12 Imager")
        for b in (2, 3, 4): setattr(im, f"img_stereo_main_band_{b}_width_percent", p["widen"])
        pl.append(im)
    mx = None
    if not p["stem"]:
        mx = get("Ozone 12 Maximizer"); mx.max_output_level = p["ceiling"]; mx.max_input_gain_db = p["maxdrive"]
        mx.max_character = 3.0; mx.max_transient_shaping_amt = p["transient"]
    return pl, mx


def _ms_narrow(proc, freq, db, sr):
    from scipy.signal import butter, sosfilt
    L, R = proc[0], proc[1]; mid = 0.5 * (L + R); side = 0.5 * (L - R)
    side_hi = sosfilt(butter(2, freq, btype="high", fs=sr, output="sos"), side)
    side = side + (10 ** (-abs(db) / 20) - 1) * side_hi
    return np.stack([mid + side, mid - side]).astype(proc.dtype)


def run_chain(src, p, cache):
    """pre-EQ -> load -> mono-below -> VST chain -> narrow_high -> soft-clip -> maximizer.
    Returns (proc [ch,n], sr). NO loudnorm/write. Shared by main() and master_session (warm cache)."""
    pre = preeq_filters(p)
    work = None
    if pre:
        work = p["out"] + ".pre.wav"
        subprocess.run(["ffmpeg", "-i", src, "-af", ",".join(pre), "-c:a", "pcm_s24le", work, "-y", "-loglevel", "error"], check=True)
        src = work
    with AudioFile(src) as f:
        audio = f.read(f.frames); sr = f.samplerate
    if p["mono_below"] and audio.shape[0] >= 2:
        from scipy.signal import butter, sosfilt
        L, R = audio[0], audio[1]; mid = 0.5 * (L + R); side = 0.5 * (L - R)
        side = sosfilt(butter(4, p["mono_below"], btype="high", fs=sr, output="sos"), side)
        audio = np.stack([mid + side, mid - side])
    plugins, mx = configure_chain(p, cache)
    proc = Pedalboard(plugins)(audio, sr)
    if p["narrow_high"] and proc.shape[0] >= 2:
        proc = _ms_narrow(proc, p["narrow_high_freq"], p["narrow_high"], sr)
    if p["clip"]:
        g = 10 ** (abs(p["clip"]) / 20.0); proc = (np.tanh(proc * g) / g).astype(proc.dtype)
    if mx is not None:
        proc = Pedalboard([mx])(proc, sr)
    if work and os.path.exists(work): os.remove(work)
    return proc, sr


def render_file(p, cache):
    """Full render to p['out']: run_chain -> write -> loudnorm finalize (or stem passthrough).
    Pass a PERSISTENT `cache` dict to keep the VSTs warm across recipes -- the auto-master loop
    reuses one cache for all iterations so plugins load from disk ONCE, not per candidate."""
    proc, sr = run_chain(p["inp"], p, cache)
    tmp = p["out"] + ".tmp.wav"
    with AudioFile(tmp, "w", sr, proc.shape[0]) as f: f.write(proc)
    if p["stem"]:
        subprocess.run(["ffmpeg", "-i", tmp, "-ar", "48000", "-c:a", "pcm_s24le", p["out"], "-y", "-loglevel", "error"], check=True)
    else:
        # FINALIZE loudness. The Maximizer already true-peak-limited to `ceil`; measure the render's
        # loudness + true-peak, then apply a single TRANSPARENT flat gain to hit target LUFS -- CLAMPED
        # so the peak can never be lifted back above the ceiling. (The old code used loudnorm linear=true
        # with a hardcoded TP=-1, which re-lifted the limited peak and OVERSHOT the ceiling. Extra
        # loudness must come from --maxdrive pre-limiting, not from re-lifting the finalized peak.)
        ceil = p["ceiling"]
        m = subprocess.run(["ffmpeg", "-i", tmp, "-af", f"loudnorm=I={p['lufs']}:TP={ceil}:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True)
        d = json.loads(re.search(r"\{[^{}]*input_i[^{}]*\}", m.stderr, re.S).group(0))
        gain = min(p["lufs"] - float(d["input_i"]), ceil - float(d["input_tp"]))
        subprocess.run(["ffmpeg", "-i", tmp, "-af", f"volume={gain}dB", "-ar", "48000", "-c:a", "pcm_s24le", p["out"], "-y", "-loglevel", "error"], check=True)
    os.remove(tmp)


def main():
    p = vars(build_parser().parse_args())
    render_file(p, {})
    def on(k): return f" {k}={p[k]}" if p[k] else ""
    print("settings:" + "".join(on(k) for k in ["denoise", "declip", "dereverb", "lowendfocus", "deess_rx", "impact",
          "exciter", "comp", "tape", "clip", "widen", "unlimiter", "brilliance", "toproll", "lowpass", "narrow_high", "mono_below", "air"])
          + f" stab={p['stab']} tame={p['tame']} shaper={p['shaper']}/{p['shaper_mode']} maxdrive={p['maxdrive']} ceil={p['ceiling']} bass={p['bass']}@{p['bassfreq']} lufs={p['lufs']}")
    print(f"-> {os.path.basename(p['out'])}")


if __name__ == "__main__":
    main()
