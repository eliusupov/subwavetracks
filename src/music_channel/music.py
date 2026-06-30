"""Module A — music generation via Stable Audio 3 (local, GPU).

Stable Audio 3 generates full multi-minute tracks in one pass (8 steps),
which removes the need to stitch short clips together.
"""
import random
import sys
from pathlib import Path

from dotenv import load_dotenv

# Load .env (HF_TOKEN, HF_HOME) BEFORE importing the model lib so the gated
# checkpoint downloads to D: and auth is picked up.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

try:  # pin HF/torch caches to NVMe before torch loads (see cache_env.py)
    from music_channel import cache_env  # noqa: F401
except ImportError:
    import cache_env  # noqa: F401

import torch
import torchaudio
from stable_audio_3 import StableAudioModel

try:  # works both run-as-script and imported as music_channel.music
    from music_channel.profiles import build_prompt, load_genre, pick_duration
except ImportError:
    from profiles import build_prompt, load_genre, pick_duration

SA3_MODEL = "medium"          # medium | small-music | small-sfx
# "medium" is ADVERSARIAL-DISTILLED for ~8 steps; unlike a normal diffusion model, piling on
# steps does NOT raise quality here and can degrade it. So SA3's quality lever is best-of-N
# (the orchestrator generates several seeds and keeps the highest-scoring), not step count.
# --steps is exposed for experimentation only; the default stays at the distilled sweet spot.
DEFAULT_STEPS = 8
PADDING_SEC = 8               # headroom over the model's internal duration padding


def generate_track(genre: dict, out_dir: str | Path, seed: int | None = None,
                   steps: int = DEFAULT_STEPS) -> Path:
    """Generate one full-length track for a genre profile.

    seed=None -> a random seed is drawn (and printed) so each run differs but
    a good one can be pinned later. Output filename includes the seed.
    """
    if seed is None:
        seed = random.randint(0, 2**31 - 1)
    rng = random.Random(seed)

    prompt = build_prompt(genre, rng)
    duration = pick_duration(genre, rng)
    print(f"[seed {seed}] {duration}s :: {prompt}")

    model = StableAudioModel.from_pretrained(SA3_MODEL)
    sr = model.model.sample_rate
    sample_size = int((duration + PADDING_SEC) * sr)  # must exceed default cap for >120s

    audio = model.generate(
        prompt=prompt,
        negative_prompt=genre.get("negative_prompt"),
        duration=duration,
        steps=steps,
        cfg_scale=1.0,
        seed=seed,
        sample_size=sample_size,
    )

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{genre['name']}_{seed}.flac"  # FLAC = lossless + lighter than WAV
    # 24-bit so the float master isn't silently truncated to FLAC's 16-bit default.
    torchaudio.save(str(out_path), audio[0].cpu().float(), sr, bits_per_sample=24)
    return out_path


if __name__ == "__main__":
    import argparse

    try:  # works both run-as-script and imported as music_channel.music
        from music_channel import session
    except ImportError:
        import session

    ap = argparse.ArgumentParser()
    ap.add_argument("genre", nargs="?", default="liquid_dnb")
    ap.add_argument("seed", nargs="?", type=int, default=None)
    ap.add_argument("--out-dir", default=None,
                    help="where to write; default = a new output/<timestamp>/ session")
    ap.add_argument("--steps", type=int, default=DEFAULT_STEPS,
                    help=f"diffusion steps (default {DEFAULT_STEPS}; distilled model — more "
                         "rarely helps, see note in source)")
    args = ap.parse_args()

    out_dir = Path(args.out_dir) if args.out_dir else session.new_session_dir()
    genre = load_genre(args.genre)
    out = generate_track(genre, out_dir, seed=args.seed, steps=args.steps)
    print(f"Wrote {out}")
