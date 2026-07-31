"""Read the LoRA run's TensorBoard and report training progress as a % bar.

The ACE-Step trainer logs metrics to TensorBoard (not stdout), so progress is read
from the event file. Importable (`read_progress`) and runnable as a CLI with an
optional self-looping `--watch` mode. Run under the ace15 venv (has tensorboard).

    PY=D:/ai-music/.venv-ace15/Scripts/python.exe
    $PY src/music_channel/training/train_progress.py                 # one reading
    $PY src/music_channel/training/train_progress.py --watch 60       # print the bar every 60s until DONE
"""
import argparse
import glob
import os
import time


def read_progress(runs: str, total_epochs: int) -> dict | None:
    """Return {pct, epoch, total, step, loss, epoch_loss, eta_min, done} or None."""
    files = sorted(glob.glob(os.path.join(runs, "events*")), key=os.path.getmtime)
    if not files:
        return None
    from tensorboard.backend.event_processing.event_accumulator import EventAccumulator
    ea = EventAccumulator(files[-1], size_guidance={"scalars": 200000})
    ea.Reload()
    tags = ea.Tags().get("scalars", [])
    if "train/loss" not in tags:
        return None
    loss = ea.Scalars("train/loss")
    ep = ea.Scalars("train/epoch_loss") if "train/epoch_loss" in tags else []
    cur = len(ep)
    dt = loss[-1].wall_time - loss[0].wall_time
    eta = (dt / cur * (total_epochs - cur) / 60) if cur else 0.0
    return {
        "pct": 100 * cur / total_epochs if total_epochs else 0.0,
        "epoch": cur, "total": total_epochs, "step": loss[-1].step,
        "loss": loss[-1].value, "epoch_loss": ep[-1].value if ep else loss[-1].value,
        "eta_min": eta, "done": cur >= total_epochs,
    }


def fmt(p: dict | None) -> str:
    if p is None:
        return "(no TensorBoard data yet — model still loading)"
    filled = int(p["pct"] / 5)
    bar = "#" * filled + "-" * (20 - filled)
    line = (f"[{bar}] {p['pct']:4.1f}%  epoch {p['epoch']}/{p['total']}  "
            f"step {p['step']}  loss {p['loss']:.3f} (epoch {p['epoch_loss']:.3f})  "
            f"ETA ~{p['eta_min']:.0f}m")
    return line + ("  DONE" if p["done"] else "")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default=r"D:\ai-music\lora\liquid_dnb\runs")
    ap.add_argument("--total-epochs", type=int, default=400)
    ap.add_argument("--watch", type=int, default=0,
                    help="loop, printing the bar every N seconds until DONE (0 = one-shot)")
    args = ap.parse_args()

    if not args.watch:
        print(fmt(read_progress(args.runs, args.total_epochs)))
    else:
        while True:
            p = read_progress(args.runs, args.total_epochs)
            print(f"[{time.strftime('%H:%M:%S')}] {fmt(p)}", flush=True)
            if p and p["done"]:
                break
            time.sleep(args.watch)
