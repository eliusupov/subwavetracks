"""spectrogram.py -- render a labeled mel-spectrogram PNG so the agent can SEE the audio.

The single best work-around for "an LLM can't hear": a spectrogram turns the sound into an image
the agent's VISION can read. Frequency (y) vs time (x), loudness as colour. What it reveals at a
glance:
  * bright horizontal bands in 2-12 kHz  -> the harsh/sweep resonance (the band is marked)
  * a hot, wide low end                  -> boom/mud
  * a low-level wash after the music ends -> the diffusion noise TAIL
  * regular vertical gaps / level pumping -> over-compression
  * a faint mid band (~1-4 kHz formants)  -> a buried vs forward vocal

USAGE
  PY=D:/ai-music/.venv/Scripts/python.exe
  $PY spectrogram.py IN.wav OUT.png [--title "label"]
"""
import argparse

import matplotlib
import numpy as np

matplotlib.use("Agg")
import librosa
import librosa.display
import matplotlib.pyplot as plt


def render(inp, out, title=None):
    y, sr = librosa.load(inp, sr=None, mono=True)
    fmax = min(sr / 2, 16000)
    S = librosa.feature.melspectrogram(y=y, sr=sr, n_mels=128, fmax=fmax)
    SdB = librosa.power_to_db(S, ref=np.max)

    fig, ax = plt.subplots(figsize=(13, 5))
    img = librosa.display.specshow(SdB, sr=sr, x_axis="time", y_axis="mel", fmax=fmax,
                                   ax=ax, cmap="magma")
    fig.colorbar(img, ax=ax, format="%+2.0f dB")
    # mark the harsh/sweep band (2-12 kHz) the de-resonance/shaper target
    for f in (2000, 12000):
        ax.axhline(f, color="cyan", ls="--", lw=0.8, alpha=0.7)
    ax.text(0.005, 12000, " harsh band 2-12k", color="cyan", fontsize=8, va="bottom",
            transform=ax.get_yaxis_transform())
    ax.set_title(title or inp)
    fig.tight_layout()
    fig.savefig(out, dpi=110)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp")
    ap.add_argument("out")
    ap.add_argument("--title", default=None)
    a = ap.parse_args()
    render(a.inp, a.out, a.title)
    print(f"spectrogram -> {a.out}")


if __name__ == "__main__":
    main()
