"""Resume the paused liquid-DnB LoRA v2 training from the latest checkpoint.

Tensors are already preprocessed (tuner-workspace/tensors_xl), so this jumps straight
back into training via train.py --resume-from <latest epoch_* checkpoint>.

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
           "--output-dir", str(V2), "--resume-from", str(ckpt)]
    sys.exit(subprocess.run(cmd, cwd=str(HERE.parent)).returncode)


if __name__ == "__main__":
    main()
