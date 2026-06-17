"""Vocal stem isolation via Demucs (runs in .venv-ace).

Uses Demucs' low-level API in-process with soundfile I/O so it avoids
torchaudio's torchcodec load/save path (not installed on Windows).
Produces a clean vocals-only stem for the overlay pipeline.
"""
import os
import sys
from pathlib import Path

# Keep Demucs model weights on the fast NVMe, not C:\~\.cache
os.environ.setdefault("TORCH_HOME", r"D:\ai-music\torch-hub")

import numpy as np
import soundfile as sf
import torch
import torchaudio
from demucs.apply import apply_model
from demucs.pretrained import get_model

DEFAULT_MODEL = "htdemucs"


def extract_vocals(input_wav: str | Path, out_dir: str | Path,
                   model_name: str = DEFAULT_MODEL) -> Path:
    """Separate the vocal stem from input_wav. Returns path to <stem>_vocals.wav."""
    input_wav = Path(input_wav)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = get_model(model_name).to(device).eval()

    # Load via soundfile -> [channels, samples] float32, force stereo
    data, sr = sf.read(str(input_wav), always_2d=True, dtype="float32")
    wav = torch.from_numpy(data.T)
    if wav.shape[0] == 1:
        wav = wav.repeat(2, 1)
    elif wav.shape[0] > 2:
        wav = wav[:2]
    if sr != model.samplerate:
        wav = torchaudio.functional.resample(wav, sr, model.samplerate)

    # Demucs normalization
    ref = wav.mean(0)
    wav_n = (wav - ref.mean()) / (ref.std() + 1e-8)

    with torch.no_grad():
        est = apply_model(model, wav_n[None], device=device, progress=True)[0]
    est = est * ref.std() + ref.mean()

    vocals = est[model.sources.index("vocals")]  # [channels, samples]
    out_path = out_dir / f"{input_wav.stem}_vocals.wav"
    sf.write(str(out_path), vocals.cpu().numpy().T, model.samplerate)
    return out_path


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: stems.py <input.wav> [out_dir]")
    src = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else src.parent
    result = extract_vocals(src, out)
    print(f"Wrote {result}")
