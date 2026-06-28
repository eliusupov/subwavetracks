"""Self-check for build_dataset.pick_window (energy-centered windowing).

Run with the baker venv (has librosa+numpy):
    D:/ai-music/.venv-baker/Scripts/python.exe tests/test_window_slice.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "genre-initiator" / "tuner"))
from build_dataset import pick_window  # noqa: E402


def test_window_centers_on_loud_region():
    sr, dur = 22050, 360                      # 6 min of quiet noise...
    y = (0.01 * np.random.randn(sr * dur)).astype(np.float32)
    lo, hi = 200 * sr, 260 * sr               # ...with a loud "drop" at 200-260s
    t = np.arange(hi - lo) / sr
    y[lo:hi] += (0.5 * np.sin(2 * np.pi * 100 * t)).astype(np.float32)
    start, end = pick_window(y, sr, 150.0)
    assert abs((end - start) - 150.0) < 1e-6, (start, end)   # full window
    assert start <= 230 <= end, (start, end)                # contains the drop
    assert 0.0 <= start and end <= dur, (start, end)        # in bounds


def test_short_file_returns_whole():
    sr = 22050
    y = np.random.randn(sr * 100).astype(np.float32)        # 100s < 150
    start, end = pick_window(y, sr, 150.0)
    assert start == 0.0 and abs(end - 100.0) < 0.1, (start, end)


if __name__ == "__main__":
    test_window_centers_on_loud_region()
    test_short_file_returns_whole()
    print("ok")
