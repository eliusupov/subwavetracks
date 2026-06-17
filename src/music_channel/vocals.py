"""Module A (vocals) — sung-lyric generation via ACE-Step (local, GPU).

Runs in the isolated .venv-ace environment (ACE-Step has its own pinned deps).
Produces a full track with real sung words from a sound profile.

Profiles support inheritance: a fork sets `base: <name>` and only states its
differences (`prompt_add` is appended to the base prompt; other keys override).
"""
import random
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

import torch
import torchaudio
import soundfile as sf

# torchaudio 2.12 routes save() through torchcodec, which isn't installed on
# Windows (and would also need FFmpeg shared DLLs). ACE-Step calls
# torchaudio.save internally; redirect it to soundfile, which is installed.
def _save_via_soundfile(uri, src, sample_rate, channels_first=True, **kwargs):
    arr = src.detach().cpu().to(torch.float32).numpy()
    if channels_first:
        arr = arr.T  # [channels, frames] -> [frames, channels]
    sf.write(str(uri), arr, int(sample_rate))


# audio2audio loads the reference via torchaudio.load (same torchcodec problem);
# redirect to soundfile, returning [channels, frames] like torchaudio does.
def _load_via_soundfile(uri, *args, **kwargs):
    arr, sr = sf.read(str(uri), dtype="float32", always_2d=True)  # [frames, channels]
    return torch.from_numpy(arr.T).contiguous(), sr


torchaudio.save = _save_via_soundfile
torchaudio.load = _load_via_soundfile

import yaml
from acestep.pipeline_ace_step import ACEStepPipeline

try:  # works both run-as-script and imported as music_channel.vocals
    from music_channel import lyrics_llm
except ImportError:
    import lyrics_llm

# Keep the ~3.5B checkpoint on the fast NVMe, not C:\~\.cache
CHECKPOINT_DIR = r"D:\ai-music\ace-checkpoints"
PROFILE_DIR = Path(__file__).resolve().parents[2] / "config" / "vocals"


def load_profile(name: str) -> dict:
    """Load a profile, resolving `base:` inheritance and `prompt_add` merging."""
    with open(PROFILE_DIR / f"{name}.yaml", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    parent_name = cfg.get("base")
    if not parent_name:
        return cfg
    parent = load_profile(parent_name)
    prompt_add = cfg.pop("prompt_add", None)
    merged = {**parent, **cfg}
    if prompt_add:
        merged["prompt"] = parent["prompt"] + ", " + prompt_add
    merged.pop("base", None)
    return merged


def build_lyrics(cfg: dict, rng: random.Random) -> str:
    """Assemble random lyrics from the profile's verse/chorus pools.

    Falls back to the profile's fixed `lyrics` if no pools are defined. Sparse
    structure (verse / chorus / inst, repeating chorus) so the voice comes in
    here and there rather than wall-to-wall. This is the offline fallback for
    when the local LLM (see make_lyrics) isn't reachable.
    """
    verses = cfg.get("verse_lines")
    chorus = cfg.get("chorus_lines")
    if not verses or not chorus:
        return cfg["lyrics"]
    v = rng.sample(verses, min(2, len(verses)))
    c = "\n".join(rng.sample(chorus, min(2, len(chorus))))
    return (
        f"[verse]\n{v[0]}\n\n"
        f"[chorus]\n{c}\n\n"
        f"[inst]\n\n"
        f"[verse]\n{v[1]}\n\n"
        f"[chorus]\n{c}\n\n"
        f"[inst]\n"
    )


def analyze_ref(path: str | Path) -> tuple[str | None, int | None]:
    """Detect (key, bpm) of the reference instrumental so lyrics can be shaped
    by the melody's real properties. Returns (None, None) if librosa is absent."""
    try:
        import numpy as np
        import librosa
    except ImportError:
        return None, None
    y, sr = librosa.load(str(path), sr=22050, mono=True)
    keys = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
    maj = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
    minr = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr).mean(axis=1)
    best = None
    for i in range(12):
        for prof, mode in ((maj, "major"), (minr, "minor")):
            score = np.corrcoef(np.roll(prof, i), chroma)[0, 1]
            if best is None or score > best[0]:
                best = (score, f"{keys[i]} {mode}")
    tempo = float(np.atleast_1d(librosa.beat.beat_track(y=y, sr=sr)[0])[0])
    return best[1], (int(round(tempo)) if tempo else None)


def make_lyrics(cfg: dict, rng: random.Random, bpm: int | None = None,
                key: str | None = None, seed: int | None = None,
                use_llm: bool = True) -> str:
    """Fresh lyrics each run: local LLM (guideline + measured key/bpm), with the
    pooled/fixed lyrics as fallback when the LLM server isn't reachable."""
    if use_llm:
        guideline = cfg.get(
            "lyric_guideline",
            "Mood: warm, intimate, nocturnal, tender. Theme: being close to someone late at night.",
        )
        model = cfg.get("lyrics_model", lyrics_llm.DEFAULT_MODEL)
        text = lyrics_llm.generate_lyrics(guideline, bpm=bpm, key=key, seed=seed, model=model)
        lyrics_llm.unload_model(model)  # free VRAM before ACE loads, regardless
        if text:
            return text
    return build_lyrics(cfg, rng)


def generate_vocal(cfg: dict, out_dir: str | Path, seed: int | None = None,
                   ref_audio: str | Path | None = None,
                   ref_strength: float = 0.5, use_llm: bool = True,
                   infer_step: int | None = None) -> Path:
    if seed is None:
        seed = random.randint(0, 2**31 - 1)
    rng = random.Random(seed)

    prompt = cfg["prompt"]
    bpm_range = cfg.get("bpm_range")
    bpm = rng.randint(int(bpm_range[0]), int(bpm_range[1])) if bpm_range else None

    # With a reference instrumental, span its full length and shape the lyrics
    # by its measured key/BPM; otherwise pick a random duration from the range.
    key = None
    if ref_audio is not None:
        info = sf.info(str(ref_audio))
        duration = info.frames / info.samplerate
        key, det_bpm = analyze_ref(ref_audio)
        if det_bpm:
            bpm = det_bpm
    else:
        dur_range = cfg.get("audio_duration_range")
        duration = rng.randint(int(dur_range[0]), int(dur_range[1])) if dur_range \
            else float(cfg.get("audio_duration", 180))

    if bpm:
        prompt += f", {bpm} bpm"

    lyrics = make_lyrics(cfg, rng, bpm=bpm, key=key, seed=seed, use_llm=use_llm)

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    suffix = f"_ref{int(ref_strength*100)}" if ref_audio is not None else ""
    out_path = out_dir / f"{cfg['name']}_{seed}{suffix}.wav"

    print(f"[seed {seed}] {duration:.0f}s key={key} ref={ref_audio} strength={ref_strength} :: {prompt}")
    print(f"[lyrics]\n{lyrics}")

    pipe = ACEStepPipeline(checkpoint_dir=CHECKPOINT_DIR, dtype="bfloat16", torch_compile=False)
    pipe(
        format="wav",
        audio_duration=float(duration),
        prompt=prompt,
        lyrics=lyrics,
        infer_step=int(infer_step if infer_step is not None else cfg.get("infer_step", 60)),
        guidance_scale=float(cfg.get("guidance_scale", 15.0)),
        manual_seeds=[seed],
        save_path=str(out_path),
        audio2audio_enable=ref_audio is not None,
        ref_audio_input=str(ref_audio) if ref_audio is not None else None,
        ref_audio_strength=float(ref_strength),
    )
    return out_path


if __name__ == "__main__":
    import argparse

    root = Path(__file__).resolve().parents[2]
    ap = argparse.ArgumentParser()
    ap.add_argument("profile", nargs="?", default="vocal_base")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--ref", default=None,
                    help="instrumental .wav to condition the vocal on (audio2audio)")
    ap.add_argument("--strength", type=float, default=0.5,
                    help="ref influence 0-1; higher stays closer to the instrumental")
    ap.add_argument("--no-llm", action="store_true",
                    help="skip the local LLM; use the pooled/fixed lyrics instead")
    ap.add_argument("--steps", type=int, default=None,
                    help="ACE inference steps; higher = cleaner/slower (profile default otherwise)")
    args = ap.parse_args()

    cfg = load_profile(args.profile)
    out = generate_vocal(cfg, root / "output", seed=args.seed,
                         ref_audio=args.ref, ref_strength=args.strength,
                         use_llm=not args.no_llm, infer_step=args.steps)
    print(f"Wrote {out}")
