"""Launch the liquid-DnB LoRA training with a live % progress bar.

Wraps the vendored ACE-Step (Side-Step) trainer with every gotcha baked in, so
training is one command:
  - correct arg order (`--yes --plain fixed ...`),
  - the EXACT checkpoint folder name (`acestep-v15-xl-turbo`) + `--base-model xl_turbo`
    so the LoRA matches what ace15.py runs at inference,
  - cwd set to D:\\ai-music so the trainer's path-safety root covers the D: tensors/output,
  - progress streamed from TensorBoard (the trainer doesn't log steps to stdout).

Tuned defaults for our 20-song liquid-DnB set on the 16 GB 4080 (per ACE-Step's
LoRA_Training_Tutorial + the Side-Step docs):
  - `fixed` = corrected mode: continuous logit-normal timesteps + 15% CFG dropout
    (matches how the model was trained; `vanilla` is the bugged legacy path),
  - 800 epochs (the tutorial's 10-20 song reference; save-every 50 => 16 checkpoints
    to pick the best from by ear + chroma-check),
  - adamw8bit optimizer + --offload-encoder so FULL-LENGTH tracks fit 16 GB without
    truncating outros (gradient-checkpointing is already on by default upstream).
Every other knob (lr / scheduler / warmup / grad-accum / alpha / dropout / cfg-ratio /
sample-every) is exposed at Side-Step's default, so it's tunable without code edits.

NOTE on resume: resuming reloads the optimizer state (`optimizer.load_state_dict`),
so the optimizer-type MUST match the checkpoint. A past paused v2 run was trained with
plain adamw, so resuming it needed `--optimizer-type adamw`. Fresh runs use adamw8bit.

    PY=D:/ai-music/.venv-ace15/Scripts/python.exe
    $PY src/music_channel/training/train.py                      # defaults: xl_turbo, 800 epochs, save every 50
    $PY src/music_channel/training/train.py --epochs 600 --adapter lokr   # faster LoKr run

Run under the ace15 venv. Detailed trainer log -> tuner-workspace/train.log.
"""
import argparse
import os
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
    ap.add_argument("--epochs", type=int, default=800)
    ap.add_argument("--save-every", type=int, default=50)
    ap.add_argument("--adapter", choices=["lora", "lokr"], default="lora")
    # LoRA hyperparams (Side-Step defaults = ACE's recommended rank 64 / alpha 128).
    ap.add_argument("--rank", type=int, default=64)
    ap.add_argument("--alpha", type=int, default=128)
    ap.add_argument("--dropout", type=float, default=0.1)
    # Optimization (all Side-Step defaults, now passthrough-tunable).
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--gradient-accumulation", type=int, default=4)
    ap.add_argument("--warmup-steps", type=int, default=100)
    ap.add_argument("--weight-decay", type=float, default=0.01)
    ap.add_argument("--scheduler-type", default="cosine",
                    choices=["cosine", "cosine_restarts", "linear", "constant", "constant_with_warmup"])
    ap.add_argument("--optimizer-type", default="adamw8bit",
                    choices=["adamw", "adamw8bit", "adafactor", "prodigy"],
                    help="fresh runs default to adamw8bit (-~30%% optim VRAM); resume MUST match the checkpoint")
    ap.add_argument("--offload-encoder", action=argparse.BooleanOptionalAction, default=True,
                    help="move encoder/VAE to CPU after setup (saves ~2-4GB VRAM)")
    ap.add_argument("--cfg-ratio", type=float, default=0.15,
                    help="CFG dropout probability (fixed/corrected mode)")
    ap.add_argument("--sample-every", type=int, default=0,
                    help="generate an audio sample every N epochs (0=off) to catch overfit mid-train")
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
        "--lr", str(args.lr),
        "--gradient-accumulation", str(args.gradient_accumulation),
        "--warmup-steps", str(args.warmup_steps),
        "--weight-decay", str(args.weight_decay),
        "--scheduler-type", args.scheduler_type,
        "--optimizer-type", args.optimizer_type,
        "--cfg-ratio", str(args.cfg_ratio),
        "--sample-every-n-epochs", str(args.sample_every),
    ]
    cmd += ["--offload-encoder"] if args.offload_encoder else ["--no-offload-encoder"]
    if args.adapter == "lora":      # alpha/dropout only apply to LoRA, not LoKr
        cmd += ["--alpha", str(args.alpha), "--dropout", str(args.dropout)]
    if args.resume_from:
        cmd += ["--resume-from", args.resume_from]
    runs = str(Path(args.output_dir) / "runs")
    print(f"[tuner] launching training ({args.adapter}, {args.epochs} epochs, "
          f"{args.optimizer_type}, offload={'on' if args.offload_encoder else 'off'}) -> {LOG}")
    with open(LOG, "w", encoding="utf-8") as logf:
        proc = subprocess.Popen(cmd, cwd=str(SAFE_ROOT), stdout=logf, stderr=subprocess.STDOUT,
                                env={**os.environ, "PYTHONUTF8": "1"})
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
