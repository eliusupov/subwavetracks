"""Shared CLAP helpers — load the music checkpoint once, embed audio + text.

Used by analyze.py (reference tags + embeddings) and score.py (genre-fit
similarity). The music checkpoint is HTSAT-base with fusion OFF; loading with any
other config shape-mismatches.
"""
import os
import warnings
from pathlib import Path

# Pin caches to the fast NVMe drives before laion_clap/transformers load — CLAP's
# text branch (roberta) otherwise downloads to C:\...\.cache and hammers C: I/O.
# setdefault respects an explicit override if one is already set.
# Inlined rather than `from music_channel import cache_env` on purpose: callers such as
# src/music_channel/mastering/detect_genre.py import this module DIRECTLY (src/music_channel on
# sys.path, no package), so the package import isn't available here. Keep in sync with
# cache_env.py — and keep it ABOVE the imports below; that ordering is the whole point.
os.environ.setdefault("HF_HOME", r"D:\ai-music\hf-cache")
os.environ.setdefault("HF_HUB_CACHE", r"D:\ai-music\hf-cache\hub")
os.environ.setdefault("TORCH_HOME", r"D:\ai-music\torch-cache")
os.environ.setdefault("TORCHINDUCTOR_CACHE_DIR", r"E:\ai-cache\torchinductor")
os.environ.setdefault("TRITON_CACHE_DIR", r"E:\ai-cache\triton")

import numpy as np

warnings.filterwarnings("ignore")

CKPT = Path(r"D:\ai-music\clap-models\music_audioset_epoch_15_esc_90.14.pt")

# Zero-shot vocabulary, grouped so analyze.py can pick top tags per category and
# map them onto profile pools (lead_pool / mood_pool / effects_pool, vocals).
VOCAB = {
    "lead": [
        "warm Rhodes electric piano melody", "soulful grand piano riff",
        "smooth saxophone lead", "plucked acoustic guitar licks",
        "shimmering bells and mallets", "bright synth plucks",
        "sweeping string section", "ethereal wordless vocal-like synth lead",
    ],
    "mood": [
        "rainy late-night and introspective", "uplifting sunrise warmth",
        "weightless and deep, drifting through space", "nostalgic and bittersweet",
        "euphoric and emotional", "calm meditative and serene",
        "driving rolling and relentless", "cinematic and widescreen",
        "dark and moody", "aggressive and heavy",
    ],
    "texture": [
        "rolling amen breakbeat", "warm rounded sub bass", "lush jazzy chord progressions",
        "reverse reverb swells", "chopped vocal samples", "atmospheric dreamy pads",
        "vinyl crackle and warmth", "liquid drum and bass groove",
    ],
    "vocals": [
        "clear female vocals singing", "male vocals singing", "instrumental with no vocals",
    ],
}

_MODEL = None


def load_clap():
    """Load (once) and return the CLAP module."""
    global _MODEL
    if _MODEL is None:
        import laion_clap
        m = laion_clap.CLAP_Module(enable_fusion=False, amodel="HTSAT-base")
        m.load_ckpt(str(CKPT))
        _MODEL = m
    return _MODEL


CLAP_SR = 48000
WIN_SEC = 10
MAX_WINDOWS = 6


def embed_file_pooled(path: str) -> np.ndarray:
    """Track-level L2-normalized embedding (512,).

    CLAP (no-fusion) only encodes a 10s window, so for a multi-minute track we cut
    up to MAX_WINDOWS evenly-spaced 10s windows, embed them as a batch, and
    mean-pool — a far better characterization than the first 10s alone.
    """
    import librosa
    y, _ = librosa.load(path, sr=CLAP_SR, mono=True)
    win = WIN_SEC * CLAP_SR
    if len(y) <= win:
        windows = [np.pad(y, (0, win - len(y)))]
    else:
        n = min(MAX_WINDOWS, max(1, len(y) // win))
        starts = np.linspace(0, len(y) - win, n).astype(int)
        windows = [y[s:s + win] for s in starts]
    batch = np.stack(windows).astype(np.float32)
    m = load_clap()
    emb = np.asarray(m.get_audio_embedding_from_data(x=batch, use_tensor=False))
    return _norm(emb.mean(axis=0))


def embed_text(texts: list[str]) -> np.ndarray:
    """L2-normalized text embeddings -> (N, 512)."""
    m = load_clap()
    emb = m.get_text_embedding(list(texts), use_tensor=False)
    return _norm(np.asarray(emb))


def _norm(x: np.ndarray) -> np.ndarray:
    return x / (np.linalg.norm(x, axis=-1, keepdims=True) + 1e-9)
