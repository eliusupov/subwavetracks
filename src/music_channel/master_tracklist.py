"""Pre-video mastering for AI-generated tracks — de-resonance + measured tone + leveling.

WHY THIS EXISTS
---------------
ACE-Step / SA3 output has a characteristic defect: sharp, often *sweeping* resonant peaks
in the upper-mids and highs (vocal "bite"/screech, fizzy overtones) that read as
ear-piercing. A static EQ notch can't catch a moving peak, and a broadband treble cut just
makes the whole track dark. The fix that actually works (validated on Mira Vol 1, 14 tracks,
approved by ear 2026-06-23) is a **multiband DYNAMIC de-resonator**: split the harsh zone
(2.2k-12k) into narrow independent bands and compress each so it ducks ONLY when a resonance
spikes through it — steady "air" passes untouched, so nothing goes dark.

On top of that sits a gentle, measurement-derived tone correction (this beat the no-tone
"clean" version in a blind A/B) and standard leveling.

THE CHAIN (per track, originals never modified)
-----------------------------------------------
  HPF 30                                   sub-rumble cut (hygiene)
  +2 @45  -2 @70  -2.5 @300  +2 @2.5k      measured tone: firm sub, cut boom+mud, lift presence
  multiband dynamic de-resonance 2.2-12k   the key fix: duck resonances only where/when they spike
  treble -2.5 @10k                         gentle air tame (shelf, not a hard cut)
  limiter (-1 dBFS)                        peak safety
  loudnorm I=-12 TP=-1 LRA=11 (2-pass)     YouTube-ready level (louder than -14 by user pref;
                                           YT normalizes playback to ~-14 anyway)

KEY LESSONS (see docs/MASTERING_PLAYBOOK.md)
---------------------------------------
* The artifact is a SWEEP, not a fixed tone -> dynamic, not static notch.
* Independent NARROW bands beat one wide band: a 3k spike ducks only the 3k band, leaving
  8-12k air intact (single wide band cost ~2 dB of air; narrow bands cost ~0.5).
* Only treat >=2.2 kHz. Below that, prominent peaks are the MUSIC (melody/vocal fundamentals)
  -- flattening them guts the track. "Fix every peak in every band" is wrong for low-mids.
* Verify by MEASUREMENT: worst harsh-zone peak prominence over local trend, and an air-delta
  guard so the de-resonance never darkens the mix.

USAGE
-----
  PY=D:/ai-music/.venv/Scripts/python.exe
  $PY src/music_channel/master_tracklist.py --src output/<ts>/tracklist_eq --out output/<ts>/tracklist_eq
  # in-place is fine (renders to temp then swaps); or point --out at a copy to keep originals.
  # one-off end trim + fade on a specific file (e.g. a long outro):
  $PY ... --trim "02 resonance:8:3"      # cut 8s from END, 3s fade-out at the new end
  $PY ... --no-tone                      # de-resonance + leveling only (the "clean" variant)
  $PY ... --lufs -14                     # project-standard loudness instead of -12
"""
import argparse
import json
import os
import re
import subprocess

import numpy as np
import soundfile as sf

try:
    from music_channel.session import audio_files
except ImportError:                                       # run as a bare script
    from session import audio_files

# B1 macro-dynamics (dynamics_expand) REMOVED 2026-07-03 — it pumped 9/16 techno masters (flattened
# builds it mistook for low sections). Dynamics come from the arrangement + not over-limiting, not a
# post-hoc envelope ride. See docs/MASTERING_PLAYBOOK.md.

TP, LRA = -1, 11
THR, RAT = 0.018, 4.0                 # per-band dynamic threshold (linear) + ratio
SPLITS = [2200, 2800, 3500, 4400, 5500, 7000, 9000, 11000, 12000]  # <2200 and >12000 pass through
LIM = "alimiter=limit=0.891:attack=5:release=50:level=false"
TONE = ("equalizer=f=45:t=q:w=1.0:g=2,equalizer=f=70:t=q:w=1.2:g=-2,"
        "equalizer=f=300:t=q:w=1.0:g=-2.5,equalizer=f=2500:t=q:w=0.9:g=2")
TREBLE = "treble=g=-2.5:f=10000"


def graph(fade, ln, tone):
    C = f"acompressor=threshold={THR}:ratio={RAT}:attack=1:release=80:knee=4:detection=peak"
    sp = " ".join(str(x) for x in SPLITS); nb = len(SPLITS) + 1
    labels = "".join(f"[b{i}]" for i in range(nb))
    pre = ",".join(x for x in ["highpass=f=30", tone] if x)
    g = f"[0:a]{pre}[pp];[pp]acrossover=split={sp}:order=8th{labels};"
    mix = ["[b0]"]
    for i in range(1, nb - 1):
        g += f"[b{i}]{C}[c{i}];"; mix.append(f"[c{i}]")
    mix.append(f"[b{nb-1}]")                       # >12k passthrough (air)
    g += "".join(mix) + f"amix=inputs={nb}:normalize=0[mx];"
    post = ",".join(x for x in [TREBLE, fade, LIM, ln] if x)
    g += f"[mx]{post}[out]"
    return g


def stft(path):
    x, sr = sf.read(path, always_2d=True); x = x.mean(1)
    N, hop = 4096, 2048; nfr = 1 + (len(x) - N) // hop
    idx = np.arange(N)[None, :] + hop * np.arange(nfr)[:, None]
    P = np.abs(np.fft.rfft(x[idx] * np.hanning(N), axis=1)) ** 2
    return P, np.fft.rfftfreq(N, 1 / sr)


def worst_peak(P, fr, lo=2200, hi=13000):
    """worst 1/12-oct band prominence (95th-pct over time) above its local +-0.5oct trend."""
    step = 2 ** (1 / 12); c = lo; cen = []
    while c <= hi: cen.append(c); c *= step
    cen = np.array(cen); val = []
    for fc in cen:
        m = (fr >= fc / np.sqrt(step)) & (fr < fc * np.sqrt(step))
        val.append(np.percentile(10 * np.log10(P[:, m].sum(1) + 1e-12), 95) if m.any() else -120)
    val = np.array(val); w = 13; pad = w // 2; ap = np.pad(val, pad, "edge")
    trend = np.array([np.median(ap[i:i + w]) for i in range(len(val))])
    k = int(np.argmax(val - trend)); return (val - trend)[k], cen[k]


def air(P, fr):
    a = np.median(P[:, (fr >= 9000) & (fr < 14000)].sum(1))
    r = np.median(P[:, (fr >= 800) & (fr < 2500)].sum(1))
    return 10 * np.log10(a + 1e-12) - 10 * np.log10(r + 1e-12)


def render_one(f, dst, tflag, fade, tone, lufs):
    g1 = graph(fade, f"loudnorm=I={lufs}:TP={TP}:LRA={LRA}:print_format=json", tone)
    r = subprocess.run(["ffmpeg", *tflag, "-i", f, "-filter_complex", g1, "-map", "[out]", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.search(r"\{[^{}]*input_i[^{}]*\}", r.stderr, re.S)
    if not m:
        print("MEASURE FAIL", os.path.basename(f)); print(r.stderr[-300:]); return False
    d = json.loads(m.group(0))
    ln = (f"loudnorm=I={lufs}:TP={TP}:LRA={LRA}:measured_I={d['input_i']}:measured_TP={d['input_tp']}:"
          f"measured_LRA={d['input_lra']}:measured_thresh={d['input_thresh']}:offset={d['target_offset']}:linear=true")
    g2 = graph(fade, ln, tone)
    # codec must match the container: 24-bit FLAC for .flac, 24-bit PCM for legacy .wav.
    codec = (["-c:a", "flac", "-sample_fmt", "s32"] if str(dst).lower().endswith(".flac")
             else ["-c:a", "pcm_s24le"])
    rc = subprocess.run(["ffmpeg", *tflag, "-i", f, "-filter_complex", g2, "-map", "[out]",
                         "-ar", "48000", *codec, dst, "-y", "-loglevel", "error"],
                        capture_output=True, text=True)
    if rc.returncode != 0:
        print("RENDER FAIL", os.path.basename(f)); print(rc.stderr[-300:]); return False
    return True


def main():
    ap = argparse.ArgumentParser(description="Pre-video master AI tracks (de-resonance + tone + level).")
    ap.add_argument("--src", required=True, help="folder of input tracks, .flac + legacy .wav (never modified unless --out == --src)")
    ap.add_argument("--out", required=True, help="output folder (may equal --src for in-place)")
    ap.add_argument("--lufs", type=float, default=-12.0, help="integrated loudness target (default -12)")
    ap.add_argument("--no-tone", action="store_true", help="skip tone bells (de-resonance + leveling only)")
    ap.add_argument("--trim", action="append", default=[],
                    help='one-off "<filename-prefix>:<cut_sec>:<fade_sec>" — cut from END + fade out')
    a = ap.parse_args()
    tone = "" if a.no_tone else TONE
    os.makedirs(a.out, exist_ok=True)
    trims = {}
    for t in a.trim:
        name, cut, fade = t.rsplit(":", 2); trims[name] = (float(cut), float(fade))

    print(f"src={a.src} out={a.out} lufs={a.lufs} tone={'off' if a.no_tone else 'on'}")
    print(f"{'track':<13}{'harshIN':>9}{'@Hz':>7}{'harshOUT':>9}{'@Hz':>7}{'dAir':>7}")
    for f in (str(p) for p in audio_files(a.src)):
        base = os.path.basename(f); tflag, fade = [], ""
        for name, (cut, fd) in trims.items():
            if base.startswith(name):
                d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", f], capture_output=True, text=True).stdout.strip())
                nd = d - cut; tflag = ["-t", f"{nd:.3f}"]; fade = f"afade=t=out:st={nd-fd:.3f}:d={fd}"
        src = f
        Pin, frin = stft(f); wi, fi = worst_peak(Pin, frin); ai = air(Pin, frin)
        # in-place safe: render to temp, then replace
        if os.path.abspath(a.out) == os.path.abspath(a.src):
            # tmp MUST sit on the same drive as the dest — os.replace can't cross drives
            # (output/ is junctioned to D:, system temp is C: → WinError 17). Keep it beside dest.
            tmp = os.path.join(a.out, "__mt_" + base)
            if not render_one(src, tmp, tflag, fade, tone, a.lufs): return
            os.replace(tmp, f); outp = f
        else:
            outp = os.path.join(a.out, base)
            if not render_one(src, outp, tflag, fade, tone, a.lufs): return
        Po, fro = stft(outp); wo, fo = worst_peak(Po, fro); ao = air(Po, fro)
        print(f"{base.split(' [')[0]:<13}{wi:>+9.1f}{fi:>7.0f}{wo:>+9.1f}{fo:>7.0f}{ao-ai:>+7.1f}")
    print("harshIN/OUT = worst harsh-zone (2.2-13k) peak prominence; dAir<0 = slightly darker (keep > -1.5).")


if __name__ == "__main__":
    main()
