"""Mastering — final polish on the mixed track via FFmpeg.

UNWIRED FROM THE PIPELINE (2026-06-19): the orchestrators (run_full_generation.py,
profile_baker/bake.py + remix.py) no longer master — YouTube re-normalizes loudness on
playback and the chain below was over-processing/coloring the generator output, which
already sounds finished. This module is kept only as a STANDALONE manual tool (run it by
hand on a wav; `--light` does rumble-cut + loudnorm + limiter only, no tone EQ/glue comp).

A light, transparent chain for a cleaner, louder, more consistent output:
  highpass (remove sub rumble) -> tone shaping (firm lows, tame the harsh upper-mids and
  watery/sizzly highs common in AI audio) -> gentle glue compression -> loudnorm (EBU R128
  to ~-15 LUFS, just under YouTube's -14 so we push less into the limiter) -> alimiter
  (catch peaks, no clipping).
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

TARGET_I = -15.0   # integrated loudness (LUFS) — slightly under YouTube's ~-14 so we
                   # push less into the limiter (less squashed/aggressive); YT plays it close
TARGET_TP = -1.0   # true peak ceiling (dBTP)
TARGET_LRA = 13.0  # loudness range — wider = keep more dynamics (was 11, felt over-compressed)

# Tone shaping + glue applied BEFORE loudnorm (in both measurement and render passes).
# Deliberately gentle (±2 dB) — transparent polish, not a sound-design pass.
PRE_CHAIN = (
    "highpass=f=30,"                                # drop sub-30 Hz rumble
    "bass=g=1.5:f=110:width_type=q:w=0.7,"          # firm, controlled low end
    "equalizer=f=4500:width_type=q:w=1.2:g=-2.0,"   # tame harsh AI upper-mids
    "treble=g=-2.0:f=9000:width_type=q:w=0.7,"      # soften watery/sizzly highs
    "acompressor=threshold=-18dB:ratio=1.5:attack=30:release=300"  # gentle glue (lower ratio +
                                                                   # slower attack lets transients through), no makeup
)

# Light pre-chain: rumble-cut ONLY — no tone-shaping EQ, no glue compression. Used when the
# normal master feels too aggressive / over-processed (e.g. auditioning raw LoRA output): we
# want to hear what the generator produced, with just loudness normalization + peak safety
# on top. Wider LRA than the default so loudnorm barely touches the dynamics.
LIGHT_PRE_CHAIN = "highpass=f=30"
LIGHT_LRA = 20.0


def _ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    if WINGET_FFMPEG.exists():
        return str(WINGET_FFMPEG)
    raise FileNotFoundError("ffmpeg not found on PATH or WinGet Links")


def _measure(ff: str, src: Path, pre: str, lra: float) -> dict:
    """Pass 1: measure loudness so pass 2 can normalize linearly (cleaner)."""
    flt = (f"{pre},loudnorm=I={TARGET_I}:TP={TARGET_TP}:LRA={lra}:"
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


def master(src: str | Path, out_path: str | Path | None = None, light: bool = False) -> Path:
    ff = _ffmpeg()
    src = Path(src)
    out_path = Path(out_path) if out_path else src.with_name(src.stem + "_master.wav")

    pre = LIGHT_PRE_CHAIN if light else PRE_CHAIN
    lra = LIGHT_LRA if light else TARGET_LRA
    m = _measure(ff, src, pre, lra)
    flt = (
        f"{pre},"
        f"loudnorm=I={TARGET_I}:TP={TARGET_TP}:LRA={lra}:"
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
    args = [a for a in sys.argv[1:] if a != "--light"]
    light = "--light" in sys.argv[1:]
    if not args:
        sys.exit("usage: master.py <mix.wav> [out.wav] [--light]")
    out = master(args[0], args[1] if len(args) > 1 else None, light=light)
    print(f"Wrote {out}")
