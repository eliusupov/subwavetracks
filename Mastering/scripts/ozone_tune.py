"""Tunable Ozone master rig for collaborative by-ear tuning.
Pre-EQ (bass/air shelves) -> Stabilizer -> Spectral Shaper -> Dynamic EQ -> Maximizer -> loudnorm.
Every knob is a CLI flag so each tuning round is one parameter change.
"""
import sys, subprocess, re, os, json, argparse, numpy as np, soundfile as sf
from pedalboard import Pedalboard, load_plugin
from pedalboard.io import AudioFile

VST = "C:/Program Files/Common Files/VST3/iZotope"

ap = argparse.ArgumentParser()
ap.add_argument("inp"); ap.add_argument("out")
ap.add_argument("--stab", type=float, default=55)        # Stabilizer amount (0-100)
ap.add_argument("--tame", type=int, default=1)           # Stabilizer tame-transients 0/1
ap.add_argument("--shaper", type=float, default=35)      # Spectral Shaper amount
ap.add_argument("--shaper-mode", default="Medium")       # Light / Medium / Heavy
ap.add_argument("--dyneq-hi", type=float, default=0)     # Dynamic EQ high-shelf cut dB @10k (0=off); use when shaper can't tame stubborn brightness without squash
ap.add_argument("--dyneq-hi-thresh", type=float, default=-24)  # threshold dBFS (default -24: engages on music, not noise floor)
ap.add_argument("--dyneq-pres", type=float, default=0)   # Dynamic EQ presence/hat cut dB @5k (0=off)
ap.add_argument("--dyneq-pres-thresh", type=float, default=-24)
ap.add_argument("--denoise", type=float, default=0)      # RX 11 Spectral De-noise reduction dB (0=off); 10=gentle, 15=moderate, 20=noticeable
ap.add_argument("--denoise-thresh", type=float, default=0)  # noise threshold offset dB (-6 to +6; raise if over-denoising music)
# --- ESCALATION plugins (Part B): opt-in specialists when the base knobs can't fix an issue (see PLUGIN_TOOLBOX.md) ---
ap.add_argument("--declip", action="store_true")        # RX De-clip: restore clipped peaks (generation distortion); cleanup, first in chain
ap.add_argument("--dereverb", type=float, default=0)    # RX De-reverb reduction dB (0=off): muddy reverb wash
ap.add_argument("--lowendfocus", type=float, default=0) # Ozone Low End Focus contrast (0=off): boom/mud EQ can't tame
ap.add_argument("--deess-rx", type=float, default=0)    # RX De-ess depth dB below the -12 thresh @6k (0=off): sibilance a static bell can't catch
ap.add_argument("--impact", type=float, default=0)      # Ozone Impact multiband transient/punch amount (0=off)
ap.add_argument("--exciter", type=float, default=0)     # Ozone Exciter hi-band harmonic amount (0=off): dull/no-sparkle without a raw air boost
ap.add_argument("--maxdrive", type=float, default=3)     # Maximizer input drive dB
ap.add_argument("--ceiling", type=float, default=-1)     # Maximizer true-peak ceiling
ap.add_argument("--transient", type=float, default=0)    # Maximizer transient shaping (punch/snap)
ap.add_argument("--bass", type=float, default=0)         # low-shelf gain dB
ap.add_argument("--bassfreq", type=float, default=90)    # low-shelf corner Hz
ap.add_argument("--mud", type=float, default=0)          # low-mid bell cut dB (200-400Hz mud)
ap.add_argument("--mudfreq", type=float, default=250)
ap.add_argument("--mudq", type=float, default=1.0)
ap.add_argument("--mid", type=float, default=0)          # MID body/warmth bell dB (~900Hz: vocals/leads body)
ap.add_argument("--midfreq", type=float, default=900)
ap.add_argument("--midq", type=float, default=0.8)
ap.add_argument("--umid", type=float, default=0)         # UPPER-MID bell dB (~2k: attack + main harsh/nasal zone)
ap.add_argument("--umidfreq", type=float, default=2000)
ap.add_argument("--umidq", type=float, default=1.0)
ap.add_argument("--pres", type=float, default=0)         # PRESENCE/clarity bell dB (~3.5k: bite/intelligibility)
ap.add_argument("--presfreq", type=float, default=3500)
ap.add_argument("--presq", type=float, default=0.9)
ap.add_argument("--sib", type=float, default=0)          # DE-ESS / sibilance bell dB (~6.5k: vocal 'sss')
ap.add_argument("--sibfreq", type=float, default=6500)
ap.add_argument("--sibq", type=float, default=2.0)
ap.add_argument("--air", type=float, default=0)          # high-shelf gain dB @10k
ap.add_argument("--hpf", type=float, default=0)          # high-pass rumble cut Hz
ap.add_argument("--lufs", type=float, default=-14)
# --- STEM mode (stem_master.py): process a single stem with NO Maximizer + NO loudnorm, so the
# stem stays at its native level for summing. The limiter/loudnorm happen ONCE on the reassembled
# 2-buss, never per stem. --mono-below sums content below N Hz to mono (the bass club fix). ---
ap.add_argument("--stem", action="store_true")           # skip Maximizer + loudnorm (output at native level)
ap.add_argument("--mono-below", type=float, default=0)   # sum <N Hz to mono (highpass the side channel)
a = ap.parse_args()

def feats(x, sr):
    if x.ndim > 1: x = x.mean(0)
    N, hop = 8192, 4096; nfr = 1 + (len(x) - N)//hop
    out = np.zeros(0)
    P = None
    for s in range(0, nfr, 3000):
        e = min(s+3000, nfr)
        idx = np.arange(N)[None,:] + hop*np.arange(s, e)[:, None]
        p = np.abs(np.fft.rfft(x[idx]*np.hanning(N), axis=1))**2
        P = p if P is None else np.vstack([P, p])
    fr = np.fft.rfftfreq(N, 1/sr)
    def bnd(lo, hi): return 10*np.log10(P[:, (fr>=lo)&(fr<hi)].mean()+1e-12)
    mid = bnd(800, 2500)
    sub = bnd(40, 100) - mid; lowmid = bnd(100, 300) - mid
    pres = bnd(2500, 5000) - mid; airb = bnd(8000, 14000) - mid
    # harsh
    step=2**(1/12); c=2200; hc=[]
    while c<=13000: hc.append(c); c*=step
    hc=np.array(hc); val=[]
    for fc in hc:
        m=(fr>=fc/np.sqrt(step))&(fr<fc*np.sqrt(step))
        val.append(np.percentile(10*np.log10(P[:,m].sum(1)+1e-12),95) if m.any() else -120)
    val=np.array(val); w=13; pad=w//2; apv=np.pad(val,pad,"edge")
    tr=np.array([np.median(apv[i:i+w]) for i in range(len(val))])
    return dict(sub=sub, lowmid=lowmid, pres=pres, air=airb, harsh=float((val-tr).max()))

# 1. pre-EQ shelves (only if nonzero)
src = a.inp
pre = []
if a.hpf: pre.append(f"highpass=f={a.hpf}")
if a.bass: pre.append(f"bass=g={a.bass}:f={a.bassfreq}")
if a.mud: pre.append(f"equalizer=f={a.mudfreq}:t=q:w={a.mudq}:g={a.mud}")
if a.mid: pre.append(f"equalizer=f={a.midfreq}:t=q:w={a.midq}:g={a.mid}")
if a.umid: pre.append(f"equalizer=f={a.umidfreq}:t=q:w={a.umidq}:g={a.umid}")
if a.pres: pre.append(f"equalizer=f={a.presfreq}:t=q:w={a.presq}:g={a.pres}")
if a.sib: pre.append(f"equalizer=f={a.sibfreq}:t=q:w={a.sibq}:g={a.sib}")
if a.air: pre.append(f"treble=g={a.air}:f=10000")
tmp_pre = a.out + ".pre.wav"
if pre:
    subprocess.run(["ffmpeg","-i",a.inp,"-af",",".join(pre),"-c:a","pcm_s24le",tmp_pre,"-y","-loglevel","error"], check=True)
    src = tmp_pre

# 2. Ozone/RX chain — ORDER IS LOAD-BEARING:
#   cleanup (declip → dereverb → denoise) → Stabilizer → Low End Focus → Spectral Shaper →
#   Dynamic EQ → De-ess → Impact → Exciter → Maximizer (limiter LAST, nothing gain-adding after)
plugins = []
# --- cleanup: operate on the raw signal, before any tone shaping ---
if a.declip:
    dc = load_plugin(f"{VST}/RX 11 De-clip.vst3"); dc.quality = "High"
    plugins.append(dc)
if a.dereverb:
    dr = load_plugin(f"{VST}/RX 11 De-reverb.vst3"); dr.reduction = a.dereverb
    plugins.append(dr)
dn_reduction = a.__dict__["denoise"]; dn_thresh = a.__dict__["denoise_thresh"]
if dn_reduction:
    dn = load_plugin(f"{VST}/RX 11 Spectral De-noise.vst3")
    dn.adaptive_learning = True          # automatic mode — no manual noise profile needed
    dn.noise_reduction_db = dn_reduction
    dn.noise_threshold_db = dn_thresh
    dn.artifact_control = 8.0           # high = fewer musical artifacts (scale 0-10)
    dn.masking = 10.0                   # max psychoacoustic masking = most natural
    dn.smoothing = 6.0                  # moderate temporal smoothing
    plugins.append(dn)
# --- tone / dynamics ---
st = load_plugin(f"{VST}/Ozone 12 Stabilizer.vst3"); st.stbl_stereo_main_amount=a.stab; st.stbl_tame_transients_on_off=bool(a.tame)
plugins.append(st)
if a.lowendfocus:
    lef = load_plugin(f"{VST}/Ozone 12 Low End Focus.vst3"); lef.lef_stereo_main_contrast = a.lowendfocus
    plugins.append(lef)
sh = load_plugin(f"{VST}/Ozone 12 Spectral Shaper.vst3"); sh.spshpr_stereo_main_compression_mode=a.__dict__["shaper_mode"]
sh.spshpr_stereo_main_amount=a.shaper; sh.spshpr_aux_amount=a.shaper
plugins.append(sh)
# Dynamic EQ — always in chain; bands only ENABLE when a dyneq flag is nonzero
dq = load_plugin(f"{VST}/Ozone 12 Dynamic EQ.vst3")
dhi = a.__dict__["dyneq_hi"]; dpres = a.__dict__["dyneq_pres"]
if dhi:
    dq.dyneq_stereo_main_enable_6 = True
    dq.dyneq_stereo_main_dyn_trigger_mode_6 = True
    dq.dyneq_stereo_main_gain_6_db = -abs(dhi)
    dq.dyneq_stereo_main_threshold_6_db = a.__dict__["dyneq_hi_thresh"]
if dpres:
    dq.dyneq_stereo_main_enable_5 = True
    dq.dyneq_stereo_main_dyn_trigger_mode_5 = True
    dq.dyneq_stereo_main_gain_5_db = -abs(dpres)
    dq.dyneq_stereo_main_threshold_5_db = a.__dict__["dyneq_pres_thresh"]
plugins.append(dq)
de_rx = a.__dict__["deess_rx"]
if de_rx:
    de = load_plugin(f"{VST}/RX 11 De-ess.vst3"); de.threshold = -12.0 - de_rx; de.cutoff_freq = 6000.0
    plugins.append(de)
if a.impact:
    imp = load_plugin(f"{VST}/Ozone 12 Impact.vst3")
    imp.imp_stereo_main_band_2_amount = a.impact; imp.imp_stereo_main_band_3_amount = a.impact
    plugins.append(imp)
if a.exciter:
    exc = load_plugin(f"{VST}/Ozone 12 Exciter.vst3")
    exc.exc_stereo_main_band_3_amount = a.exciter; exc.exc_stereo_main_band_4_amount = a.exciter
    plugins.append(exc)
if not a.stem:                          # limiter LAST — but never per-stem (only on the reassembled 2-buss)
    mx = load_plugin(f"{VST}/Ozone 12 Maximizer.vst3"); mx.max_output_level=a.ceiling; mx.max_input_gain_db=a.maxdrive; mx.max_character=3.0
    mx.max_transient_shaping_amt = a.transient
    plugins.append(mx)

with AudioFile(src) as f:
    audio=f.read(f.frames); sr=f.samplerate
if a.__dict__["mono_below"] and audio.shape[0] >= 2:     # mono the low end (highpass the side channel)
    from scipy.signal import butter, sosfilt
    L, R = audio[0], audio[1]; mid = 0.5*(L+R); side = 0.5*(L-R)
    sos = butter(4, a.__dict__["mono_below"], btype="high", fs=sr, output="sos")
    side = sosfilt(sos, side)            # remove sub-N-Hz from the side -> below N collapses to mono
    audio = np.stack([mid+side, mid-side])
fin = feats(audio.copy(), sr)
proc = Pedalboard(plugins)(audio, sr)
tmp = a.out + ".tmp.wav"
with AudioFile(tmp, "w", sr, proc.shape[0]) as f: f.write(proc)

# 3. loudnorm (2-buss only) — a STEM is written at native level (no loudnorm), summed later
if a.stem:
    subprocess.run(["ffmpeg","-i",tmp,"-ar","48000","-c:a","pcm_s24le",a.out,"-y","-loglevel","error"], check=True)
else:
    m = subprocess.run(["ffmpeg","-i",tmp,"-af",f"loudnorm=I={a.lufs}:TP=-1:LRA=11:print_format=json","-f","null","-"],capture_output=True,text=True)
    d = json.loads(re.search(r"\{[^{}]*input_i[^{}]*\}", m.stderr, re.S).group(0))
    ln=(f"loudnorm=I={a.lufs}:TP=-1:LRA=11:measured_I={d['input_i']}:measured_TP={d['input_tp']}:"
        f"measured_LRA={d['input_lra']}:measured_thresh={d['input_thresh']}:offset={d['target_offset']}:linear=true")
    subprocess.run(["ffmpeg","-i",tmp,"-af",ln,"-ar","48000","-c:a","pcm_s24le",a.out,"-y","-loglevel","error"], check=True)
os.remove(tmp)
if pre and os.path.exists(tmp_pre): os.remove(tmp_pre)

xo,_=sf.read(a.out, always_2d=True); fo = feats(xo.T.copy(), sr)
dyneq_str = (f" dyneq_hi={dhi}dB@{a.__dict__['dyneq_hi_thresh']}dBFS" if dhi else "") + \
             (f" dyneq_pres={dpres}dB@{a.__dict__['dyneq_pres_thresh']}dBFS" if dpres else "")
dn_str = f" denoise={dn_reduction}dB" if dn_reduction else ""
esc_str = ("".join([" declip" if a.declip else "",
                    f" dereverb={a.dereverb}" if a.dereverb else "",
                    f" lowendfocus={a.lowendfocus}" if a.lowendfocus else "",
                    f" deess-rx={de_rx}" if de_rx else "",
                    f" impact={a.impact}" if a.impact else "",
                    f" exciter={a.exciter}" if a.exciter else ""]))
print(f"settings:{dn_str}{esc_str} stab={a.stab} tame={a.tame} shaper={a.shaper}/{a.__dict__['shaper_mode']}{dyneq_str} "
      f"maxdrive={a.maxdrive} ceil={a.ceiling} bass={a.bass}@{a.bassfreq} air={a.air} lufs={a.lufs}")
print(f"{'band(rel mid)':<14}{'IN':>7}{'OUT':>7}")
for k in ["sub","lowmid","pres","air","harsh"]:
    print(f"{k:<14}{fin[k]:>+7.1f}{fo[k]:>+7.1f}")
print(f"-> {os.path.basename(a.out)}")
