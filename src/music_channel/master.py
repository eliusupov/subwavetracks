"""Mastering — final polish on the mixed track via FFmpeg.

A light, transparent chain for a cleaner, louder, more consistent output:
  highpass (remove sub rumble) -> tone shaping (firm lows, tame the harsh upper-mids and
  watery/sizzly highs common in AI audio) -> gentle glue compression -> loudnorm (EBU R128
  to a YouTube-ish -14 LUFS) -> alimiter (catch peaks, no clipping).
  Output is 44.1k/16-bit stereo WAV.

NOTE: mastering is POLISH, not a fix — it cannot repair generation artifacts (smeared
transients, incoherent structure, off vocals). The quality gate + regeneration (quality.py,
run_full_generation.py) does that; this just makes a good take sit better.

Quality over speed: loudnorm runs a two-pass measurement for accuracy. The tone/glue chain
(`PRE_CHAIN`) is applied in BOTH passes so loudnorm measures the same signal it normalizes.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

WINGET_FFMPEG = Path(r"C:\Users\elius\AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe")

TARGET_I = -14.0   # integrated loudness (LUFS) — YouTube normalizes around here
TARGET_TP = -1.0   # true peak ceiling (dBTP)
TARGET_LRA = 11.0  # loudness range

# Tone shaping + glue applied BEFORE loudnorm (in both measurement and render passes).
# Deliberately gentle (±2 dB) — transparent polish, not a sound-design pass.
PRE_CHAIN = (
    "highpass=f=30,"                                # drop sub-30 Hz rumble
    "bass=g=1.5:f=110:width_type=q:w=0.7,"          # firm, controlled low end
    "equalizer=f=4500:width_type=q:w=1.2:g=-2.0,"   # tame harsh AI upper-mids
    "treble=g=-2.0:f=9000:width_type=q:w=0.7,"      # soften watery/sizzly highs
    "acompressor=threshold=-18dB:ratio=2:attack=20:release=250"  # light glue, no makeup
)


def _ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    if WINGET_FFMPEG.exists():
        return str(WINGET_FFMPEG)
    raise FileNotFoundError("ffmpeg not found on PATH or WinGet Links")


def _measure(ff: str, src: Path) -> dict:
    """Pass 1: measure loudness so pass 2 can normalize linearly (cleaner)."""
    flt = (f"{PRE_CHAIN},loudnorm=I={TARGET_I}:TP={TARGET_TP}:LRA={TARGET_LRA}:"
           "print_format=json")
    proc = subprocess.run(
        [ff, "-i", str(src), "-af", flt, "-f", "null", "-"],
        capture_output=True, text=True,
    )
    # loudnorm prints its JSON block at the tail of stderr
    text = proc.stderr
    start = text.rfind("{")
    end = text.rfind("}")
    return json.loads(text[start:end + 1])


def master(src: str | Path, out_path: str | Path | None = None) -> Path:
    ff = _ffmpeg()
    src = Path(src)
    out_path = Path(out_path) if out_path else src.with_name(src.stem + "_master.wav")

    m = _measure(ff, src)
    flt = (
        f"{PRE_CHAIN},"
        f"loudnorm=I={TARGET_I}:TP={TARGET_TP}:LRA={TARGET_LRA}:"
        f"measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
        f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:"
        f"offset={m['target_offset']}:linear=true,"
        "alimiter=limit=0.97:level=false"
    )
    cmd = [ff, "-y", "-i", str(src), "-af", flt,
           "-ar", "44100", "-c:a", "pcm_s16le", str(out_path)]
    subprocess.run(cmd, check=True, capture_output=True)
    return out_path


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: master.py <mix.wav> [out.wav]")
    out = master(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    print(f"Wrote {out}")
