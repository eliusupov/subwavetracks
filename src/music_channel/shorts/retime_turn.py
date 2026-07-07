"""retime_turn.py -- compose-video skill Section A.1 realism-retime, as a tool not just prose.

For a one-way/reversible gesture clip (shoulder turn, head turn, lean) that needs to play out and
come back (pingpong beat in a Short): keep the forward render as-is (already reads natural), then
SYNTHESIZE the return via an arc-length frame remap on an ASYMMETRIC accelerating curve (p=t^2 --
slow start, fast snap back into rest, like a decisive "turn back to re-engage camera"), not a
naive 1:1-speed mirrored reverse. Finishes with a damped bounce/settle so hair/dress momentum
doesn't just stop dead. No re-render -- reorders/blends the clip's OWN frames only.

    python retime_turn.py IN.mp4 OUT.mp4 [--hold-frames 24] [--return-frames 80] [--fps 60]

Always A/B the result against a plain `ffmpeg -vf reverse` concat of the same clip before shipping
(compose-video skill's mandatory A/B) -- keep whichever reads more real for the ask.
"""
import argparse
import subprocess as sp

import cv2
import numpy as np


def load_frames(path):
    cap = cv2.VideoCapture(path)
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(f)
    cap.release()
    if not frames:
        raise ValueError(f"no frames read from {path}")
    return frames


def arclen_curve(frames, crop=(0.05, 0.15, 0.95, 0.85)):
    """Cumulative region-cropped frame-diff, normalized 0..1 (rest -> peak).
    Default crop is a generous torso/hip box; pass a tighter box for a face/head-only gesture."""
    h, w = frames[0].shape[:2]
    x0, y0, x1, y1 = int(crop[0] * w), int(crop[1] * h), int(crop[2] * w), int(crop[3] * h)
    grays = [cv2.cvtColor(f[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY).astype(np.float32) for f in frames]
    diffs = [0.0] + [np.abs(grays[i] - grays[i - 1]).mean() for i in range(1, len(grays))]
    cum = np.cumsum(diffs)
    if cum[-1] == 0:
        raise ValueError("no motion detected in crop region -- widen --crop or check the clip")
    return cum / cum[-1]


def build_return(frames, arclen, n_return):
    """Accelerating return: p=t^2 (slow->fast), arc-length-mapped to source frames."""
    out = []
    for j in range(n_return):
        t = j / (n_return - 1)
        target = 1.0 - t ** 2  # 1 (peak) -> 0 (rest), accelerating
        idx = int(np.searchsorted(arclen, target))
        idx = max(0, min(idx, len(frames) - 1))
        out.append(frames[idx])
    return out


def build_settle(frames, overshoot_idxs=(8, 4, 2), heights=(0.15, 0.06, 0.02), hold_each=5):
    """Damped bounce/settle at rest: blend rest(frame0) with a slightly-later pose at decaying
    amplitude, mimicking momentum carrying just past the stop then settling (not a dead stop)."""
    rest = frames[0].astype(np.float32)
    out = []
    for idx, hgt in zip(overshoot_idxs, heights):
        over = frames[min(idx, len(frames) - 1)].astype(np.float32)
        for k in range(hold_each):
            w = hgt * 0.5 * (1 - np.cos(2 * np.pi * k / hold_each))  # eased bump, not a snap
            blended = rest * (1 - w) + over * w
            out.append(np.clip(blended, 0, 255).astype(np.uint8))
    out.append(frames[0])  # final clean rest frame
    return out


def write_mp4(frames, out_path, fps):
    h, w = frames[0].shape[:2]
    p = sp.Popen(
        ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}",
         "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "16",
         "-pix_fmt", "yuv420p", "-r", str(fps), out_path],
        stdin=sp.PIPE, stderr=sp.DEVNULL)
    for f in frames:
        p.stdin.write(np.ascontiguousarray(f).tobytes())
    p.stdin.close()
    p.wait()


def build_turn(src_path, out_path, hold_frames=24, return_frames=80, fps=60, crop=(0.05, 0.15, 0.95, 0.85)):
    frames = load_frames(src_path)
    arclen = arclen_curve(frames, crop=crop)
    forward = frames                                          # unchanged, keep the as-rendered pacing
    hold = [frames[-1]] * hold_frames                          # clean short hold (not a twitchy micro-loop)
    ret = build_return(frames, arclen, n_return=return_frames)  # accelerating snap-back
    settle = build_settle(frames)                               # damped bounce/settle at rest
    total = forward + hold + ret + settle
    write_mp4(total, out_path, fps)
    print(f"{src_path} -> {out_path}: {len(forward)} fwd + {len(hold)} hold + "
          f"{len(ret)} return + {len(settle)} settle = {len(total)} frames "
          f"({len(total) / fps:.2f}s @ {fps}fps)")
    return total


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clip")
    ap.add_argument("out")
    ap.add_argument("--hold-frames", type=int, default=24, help="frames to hold at the peak pose (default 24 = 0.4s@60fps)")
    ap.add_argument("--return-frames", type=int, default=80, help="output frames for the accelerating return")
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--crop", default="0.05,0.15,0.95,0.95", help="x0,y0,x1,y1 fractions of the motion-diff crop box")
    args = ap.parse_args()
    crop = tuple(float(x) for x in args.crop.split(","))
    build_turn(args.clip, args.out, args.hold_frames, args.return_frames, args.fps, crop)


def _selftest():
    """No frameworks needed -- a runnable check that the arc-length remap + settle behave."""
    import tempfile, os
    frames = []
    for i in range(60):
        img = np.zeros((100, 100, 3), np.uint8)
        x = 10 + i  # a moving block = synthetic "motion"
        img[:, x:x + 5] = 255
        frames.append(img)
    arclen = arclen_curve(frames, crop=(0.0, 0.0, 1.0, 1.0))
    assert arclen[0] == 0.0 and abs(arclen[-1] - 1.0) < 1e-9, "arclen should span 0..1"
    assert all(arclen[i] <= arclen[i + 1] for i in range(len(arclen) - 1)), "arclen must be monotonic"
    ret = build_return(frames, arclen, n_return=20)
    assert len(ret) == 20
    settle = build_settle(frames)
    assert len(settle) > 0 and np.array_equal(settle[-1], frames[0]), "settle must end on a clean rest frame"
    print("selftest OK")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        _selftest()
    else:
        main()
