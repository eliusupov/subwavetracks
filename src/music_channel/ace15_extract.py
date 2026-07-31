"""Engine: ACE-Step 1.5 XL **BASE** native stem EXTRACTION (local, GPU).

ACE's own source separation: feed a full mix, get back an isolated track
(vocals / drums / bass / guitar / synth / ...). The `extract` task_type is **BASE/SFT-only** —
the turbo DiT (our default render engine) cannot do it (`TASK_TYPES_TURBO` excludes
extract/lego/complete), so this rides the same non-distilled XL base model as
`ace15_base.py` (`init_models_base`, CPU offload to fit 16 GB).

Key property: unlike generation, **extract SKIPS the LM** internally — the instruction
("Extract the VOCALS track from the audio:") + the source audio fully condition the DiT
(`inference.py` skip_lm_tasks). So the result is independent of the liquid_dnb **turbo**
LoRA: it works on an already-rendered mix without our trained sound, because the mix it
pulls apart already carries it. That's why base-without-LoRA is fine here (it would be
"alien noise" for *generation*, but extract isn't generating — it's separating).

This is an ALTERNATIVE separator to `src/music_channel/mastering/demucs_tool.py` (htdemucs). Use it
where ACE's own VAE-domain separation is cleaner than demucs for the vocal level-seat or a
gated vocal-stem master fix. It is NOT a generation engine — text2music stays on `ace15.py`
(turbo) / `ace15_base.py` (base CFG).

Valid tracks (ACE `constants.TRACK_NAMES`): woodwinds brass fx synth strings percussion
keyboard guitar bass drums backing_vocals vocals.

Stems are emitted at TRUE level (`enable_normalization=False`) by default so they sum back toward
the source for stem mastering (`src/music_channel/mastering/stem_master.py`). `--normalize` peak-normalizes
each stem to -1 dB instead (nicer for auditioning a single stem on its own).

Runs under D:\\ai-music\\.venv-ace15 (same env as ace15.py / ace15_base.py):
  D:/ai-music/.venv-ace15/Scripts/python.exe src/music_channel/ace15_extract.py \
      SRC.wav [--tracks vocals drums] [--out-dir DIR] [--steps 32] [--guidance 7.0] [--shift 3.0]
Prints `Wrote <path>` per extracted stem (`<src_stem>__<track>.wav`).
"""
import argparse
import os
import sys
import time
from pathlib import Path

# FFmpeg shared DLLs (defensive: only used if a torchaudio fallback fires).
_FF = r"D:\ai-music\ffmpeg-shared\ex71\ffmpeg-n7.1-latest-win64-gpl-shared-7.1\bin"
if os.path.isdir(_FF):
    os.add_dll_directory(_FF)
    os.environ["PATH"] = _FF + os.pathsep + os.environ.get("PATH", "")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from music_channel import (
    cache_env,  # noqa: F401  pins HF/torch/acestep caches to NVMe (import before model libs)
)
from music_channel.ace15_base import init_models_base

# ACE's supported separable tracks (acestep.constants.TRACK_NAMES).
VALID_TRACKS = {
    "woodwinds", "brass", "fx", "synth", "strings", "percussion",
    "keyboard", "guitar", "bass", "drums", "backing_vocals", "vocals",
}

# extract is a reconstruction task on the base DiT (CFG path). These mirror ace15_base's
# SAFE base recipe — moderate CFG, ode, no ADG/DCW (each aliens the fragile base path).
STEPS = 32
GUIDANCE = 7.0
SHIFT = 3.0


def extract_one(dit, llm, src: Path, track: str, out_dir: Path, *,
                steps: int = STEPS, guidance: float = GUIDANCE, shift: float = SHIFT,
                normalize: bool = False) -> Path:
    """Isolate one `track` from `src` and write `<src_stem>__<track>.wav`. Returns the path.

    `normalize=False` (default) emits the stem at its TRUE level (no peak-normalize) so stems sum
    back toward the source for stem mastering. `normalize=True` peak-normalizes to -1 dB (nicer for
    standalone auditioning of a single stem)."""
    from acestep.inference import GenerationConfig, GenerationParams, generate_music

    instr = f"Extract the {track.upper()} track from the audio:"   # TASK_INSTRUCTIONS['extract'] formatted
    params = GenerationParams(
        task_type="extract", instruction=instr,
        caption=track,           # ACE's UI sets caption = track name in Extract mode
        lyrics="", src_audio=str(src), instrumental=False,
        thinking=False,          # extract skips the LM internally anyway (duration locked to source)
        inference_steps=steps, guidance_scale=guidance, shift=shift,
        infer_method="ode", use_adg=False, dcw_enabled=False, seed=42,
        enable_normalization=normalize,   # OFF by default -> true-level stems for lossless reassembly
    )
    config = GenerationConfig(batch_size=1, audio_format="flac")  # FLAC = lossless + lighter than WAV
    result = generate_music(dit, llm, params=params, config=config, save_dir=str(out_dir))
    if not result.success:
        raise RuntimeError(result.status_message)
    written = Path(result.audios[0]["path"])      # ACE writes a uuid filename
    dst = out_dir / f"{src.stem}__{track}.flac"   # rename to our convention
    written.replace(dst)
    return dst


def main() -> None:
    ap = argparse.ArgumentParser(description="ACE-Step 1.5 XL base native stem extraction.")
    ap.add_argument("src", nargs="+", help="source mix wav/flac file(s) to separate")
    ap.add_argument("--tracks", nargs="+", default=["vocals"],
                    help=f"track(s) to isolate (default: vocals). Valid: {', '.join(sorted(VALID_TRACKS))}")
    ap.add_argument("--out-dir", default=None,
                    help="output dir for ALL sources (default: each source's own sibling <src_dir>/stems)")
    ap.add_argument("--steps", type=int, default=STEPS)
    ap.add_argument("--guidance", type=float, default=GUIDANCE)
    ap.add_argument("--shift", type=float, default=SHIFT)
    ap.add_argument("--normalize", action="store_true",
                    help="peak-normalize each stem to -1 dB (default OFF = true level for reassembly).")
    args = ap.parse_args()

    bad = [t for t in args.tracks if t not in VALID_TRACKS]
    if bad:
        ap.error(f"invalid track(s) {bad}; valid: {', '.join(sorted(VALID_TRACKS))}")

    srcs = [Path(s) for s in args.src]
    for s in srcs:
        if not s.exists():
            ap.error(f"source not found: {s}")

    print("[ace15_extract] loading XL base model (extract is base/SFT-only)...", flush=True)
    t0 = time.time()
    dit, llm = init_models_base()
    print(f"[ace15_extract] model ready in {time.time() - t0:.0f}s | sources={len(srcs)} "
          f"tracks={args.tracks} steps={args.steps} cfg={args.guidance} shift={args.shift}", flush=True)

    for src in srcs:
        # per-source default: its OWN sibling stems/ dir (matches stem_master.ensure_stems);
        # an explicit --out-dir is shared by every source (naming already prefixes src_stem).
        out_dir = Path(args.out_dir) if args.out_dir else src.parent / "stems"
        out_dir.mkdir(parents=True, exist_ok=True)
        for track in args.tracks:
            t1 = time.time()
            try:
                dst = extract_one(dit, llm, src, track, out_dir,
                                  steps=args.steps, guidance=args.guidance, shift=args.shift,
                                  normalize=args.normalize)
                print(f"Wrote {dst}  ({time.time() - t1:.0f}s)", flush=True)
            except Exception as e:
                print(f"FAILED {src.name}/{track}: {e}", flush=True)


if __name__ == "__main__":
    main()
