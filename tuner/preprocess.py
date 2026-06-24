"""Preprocess the FULL-SONG dataset into training tensors — WITHOUT truncating outros.

The ACE-Step preprocessor truncates every track to --max-duration seconds (default 240),
cutting the end (outro) off anything longer (see acestep .../preprocess_audio.py). Now that
we train on full songs, that default would silently chop the outro off any track over 4 min.
This wrapper auto-sets --max-duration to the LONGEST track in the dataset (rounded up), so
every intro AND outro survives into the tensors. It also clears tensors_xl first — the
trainer SKIPS any track whose .pt already exists, so a stale tensor dir would keep the old
truncated encodings.

    PY=D:/ai-music/.venv-ace15/Scripts/python.exe
    $PY tuner/preprocess.py
    $PY tuner/preprocess.py --max-duration 360   # override the auto value

VRAM note: training cost scales with track length. Full songs (~3-6 min) make far longer
latent sequences than the old ~95 s slices, so if `train.py` OOMs, drop the longest few
tracks (or pass a smaller --max-duration, accepting the outro is clipped on those).
Run under the ace15 venv. Detailed log -> tuner-workspace/preprocess.log.
"""
import argparse
import math
import shutil
import subprocess
import sys
from pathlib import Path

import soundfile as sf

ACE_ROOT = Path(r"D:\ai-music\ACE-Step-1.5")
SAFE_ROOT = Path(r"D:\ai-music")
WS = Path(r"D:\ai-music\tuner-workspace")
LOG = WS / "preprocess.log"


def auto_max_duration(dataset: Path) -> float:
    wavs = sorted(dataset.glob("*.wav"))
    if not wavs:
        sys.exit(f"no wavs in {dataset} — run build_dataset.py first")
    longest = max(sf.info(str(w)).duration for w in wavs)
    md = math.ceil(longest) + 1
    print(f"[preprocess] {len(wavs)} tracks, longest {longest:.0f}s -> --max-duration {md}")
    return float(md)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset-dir", default=str(WS / "dataset"))
    ap.add_argument("--tensor-output", default=str(WS / "tensors_xl"))
    ap.add_argument("--max-duration", type=float, default=None,
                    help="seconds; default = longest track (so nothing is truncated)")
    args = ap.parse_args()

    dataset = Path(args.dataset_dir)
    tensors = Path(args.tensor_output)
    md = args.max_duration if args.max_duration is not None else auto_max_duration(dataset)

    # ACE skips tracks whose .pt already exists -> nuke stale (truncated) tensors first.
    if tensors.exists():
        print(f"[preprocess] clearing stale tensors {tensors}")
        shutil.rmtree(tensors)

    cmd = [
        sys.executable, str(ACE_ROOT / "train.py"), "--yes", "--plain", "fixed",
        "--preprocess",
        "--dataset-json", str(dataset / "dataset.json"),
        "--tensor-output", str(tensors),
        "--dataset-dir", str(tensors),    # required by `fixed` argparse; unused in preprocess mode
        "--output-dir", r"D:\ai-music\lora\liquid_dnb",   # required by `fixed`; unused (exits after preprocess)
        "--checkpoint-dir", str(ACE_ROOT / "checkpoints"),
        "--model-variant", "acestep-v15-xl-turbo", "--base-model", "xl_turbo",
        "--max-duration", str(md),
    ]
    print(f"[preprocess] max-duration={md}s -> {tensors}  (log: {LOG})")
    with open(LOG, "w", encoding="utf-8") as logf:
        import os
        proc = subprocess.run(cmd, cwd=str(SAFE_ROOT), stdout=logf, stderr=subprocess.STDOUT,
                              env={**os.environ, "PYTHONUTF8": "1"})
    code = proc.returncode
    print(f"[preprocess] exited (code {code})" + ("" if code == 0 else f"; see {LOG}"))
    return code


if __name__ == "__main__":
    sys.exit(main())
