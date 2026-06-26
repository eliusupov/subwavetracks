"""Resume the paused liquid-DnB LoRA v2 training from the latest checkpoint.

Tensors are already preprocessed FULL-LENGTH (tuner-workspace/tensors_xl, max 367s),
so this jumps straight back into training via train.py --resume-from <latest epoch_*>.

Recommended settings (per ACE-Step's LoRA_Training_Tutorial):
  - --epochs 800: the tutorial's 10-20 song reference (v1 plateaued ~0.78 @400; this
    run was already 0.763 @ epoch 100). save-every 50 => plenty of checkpoints to pick
    the best from by ear + chroma-check.
  - --optimizer-type adamw: resume reloads the optimizer state dict, so it MUST match
    the checkpoint's optimizer. The paused run used plain adamw (adamw8bit is the fresh-
    run default and would mismatch). Full-length already fits 16 GB here, so adamw8bit's
    only benefit (VRAM) is moot for this resume.
  - --offload-encoder is inherited (train.py default) for extra headroom.

  D:/ai-music/.venv/Scripts/python.exe tuner/resume_v2.py        # auto-pick latest checkpoint
"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY_ACE15 = r"D:\ai-music\.venv-ace15\Scripts\python.exe"
V2 = Path(r"D:\ai-music\lora\liquid_dnb_v2")
CKPTS = V2 / "checkpoints"


def latest_checkpoint():
    best, best_ep = None, -1
    for d in CKPTS.glob("epoch_*"):
        m = re.match(r"epoch_(\d+)", d.name)
        if m and int(m.group(1)) > best_ep:
            best_ep, best = int(m.group(1)), d
    return best, best_ep


def main():
    ckpt, ep = latest_checkpoint()
    if not ckpt:
        sys.exit(f"no checkpoints in {CKPTS} — nothing to resume")
    print(f"[resume_v2] resuming from epoch {ep}: {ckpt}", flush=True)
    cmd = [PY_ACE15, str(HERE / "train.py"),
           "--output-dir", str(V2), "--resume-from", str(ckpt),
           "--epochs", "800",
           "--optimizer-type", "adamw"]  # MUST match the checkpoint's saved optimizer state
    sys.exit(subprocess.run(cmd, cwd=str(HERE.parent)).returncode)


if __name__ == "__main__":
    main()
