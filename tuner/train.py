"""Launch the liquid-DnB LoRA training with a live % progress bar.

Wraps the vendored ACE-Step trainer with every gotcha we hit baked in, so training
is one command:
  - correct arg order (`--yes --plain fixed ...`),
  - the EXACT checkpoint folder name (`acestep-v15-xl-turbo`) + `--base-model xl_turbo`
    so the LoRA matches what ace15.py runs at inference,
  - cwd set to D:\ai-music so the trainer's path-safety root covers the D: tensors/output,
  - progress streamed from TensorBoard (the trainer doesn't log steps to stdout).

    PY=D:/ai-music/.venv-ace15/Scripts/python.exe
    $PY tuner/train.py                      # defaults: xl_turbo, 400 epochs, save every 50
    $PY tuner/train.py --epochs 600 --adapter lokr   # faster LoKr run

Run under the ace15 venv. Detailed trainer log -> tuner-workspace/train.log.
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

from train_progress import fmt, read_progress  # same dir

ACE_ROOT = Path(r"D:\ai-music\ACE-Step-1.5")
SAFE_ROOT = Path(r"D:\ai-music")              # path-safety root must cover tensors + output
WS = Path(r"D:\ai-music\tuner-workspace")
LOG = WS / "train.log"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset-dir", default=str(WS / "tensors_xl"))
    ap.add_argument("--output-dir", default=r"D:\ai-music\lora\liquid_dnb")
    ap.add_argument("--epochs", type=int, default=400)
    ap.add_argument("--save-every", type=int, default=50)
    ap.add_argument("--adapter", choices=["lora", "lokr"], default="lora")
    ap.add_argument("--rank", type=int, default=64)
    ap.add_argument("--interval", type=int, default=60, help="progress print interval (s)")
    ap.add_argument("--resume-from", default=None,
                    help="checkpoint dir to resume from (e.g. .../liquid_dnb_v2/checkpoints/epoch_150_loss_0.76)")
    args = ap.parse_args()

    cmd = [
        sys.executable, str(ACE_ROOT / "train.py"), "--yes", "--plain", "fixed",
        "--dataset-dir", args.dataset_dir,
        "--output-dir", args.output_dir,
        "--checkpoint-dir", str(ACE_ROOT / "checkpoints"),
        "--model-variant", "acestep-v15-xl-turbo", "--base-model", "xl_turbo",
        "--adapter-type", args.adapter, "--rank", str(args.rank),
        "--epochs", str(args.epochs), "--save-every", str(args.save_every),
    ]
    if args.resume_from:
        cmd += ["--resume-from", args.resume_from]
    runs = str(Path(args.output_dir) / "runs")
    print(f"[tuner] launching training ({args.adapter}, {args.epochs} epochs) -> {LOG}")
    with open(LOG, "w", encoding="utf-8") as logf:
        proc = subprocess.Popen(cmd, cwd=str(SAFE_ROOT), stdout=logf, stderr=subprocess.STDOUT,
                                env={**__import__("os").environ, "PYTHONUTF8": "1"})
        try:
            while proc.poll() is None:
                print(f"[{time.strftime('%H:%M:%S')}] {fmt(read_progress(runs, args.epochs))}", flush=True)
                time.sleep(args.interval)
        except KeyboardInterrupt:
            proc.terminate()
            return 130
    code = proc.returncode
    print(f"[tuner] training exited (code {code}); final: {fmt(read_progress(runs, args.epochs))}")
    if code != 0:
        print(f"[tuner] see {LOG} for the trace")
    return code


if __name__ == "__main__":
    sys.exit(main())
