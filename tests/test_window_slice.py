"""Self-check for build_dataset.pick_window (energy-centered windowing).

Run with the baker venv (has librosa+numpy):
    D:/ai-music/.venv-baker/Scripts/python.exe tests/test_window_slice.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "music_channel" / "training"))
from build_dataset import pick_window, pick_windows  # noqa: E402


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


def test_two_windows_split_loud_and_quiet():
    sr, dur = 22050, 360
    y = (0.01 * np.random.randn(sr * dur)).astype(np.float32)   # quiet everywhere...
    lo, hi = 200 * sr, 260 * sr                                 # ...loud drop at 200-260s
    t = np.arange(hi - lo) / sr
    y[lo:hi] += (0.5 * np.sin(2 * np.pi * 100 * t)).astype(np.float32)
    wins = pick_windows(y, sr, 150.0, n=2)
    assert len(wins) == 2, wins
    drop, quiet = wins
    assert drop[0] <= 230 <= drop[1], wins                      # w0 = the drop
    assert not (quiet[0] <= 230 <= quiet[1]), wins              # w1 avoids the drop
    for s, e in wins:                                           # both in-bounds ~full windows
        assert 0.0 <= s and e <= dur and abs((e - s) - 150.0) < 0.1, wins  # ~1 frame tol


def test_windows_per_song_one_matches_pick_window():
    sr, dur = 22050, 300
    y = (0.02 * np.random.randn(sr * dur)).astype(np.float32)
    assert pick_windows(y, sr, 150.0, n=1) == [pick_window(y, sr, 150.0)]


if __name__ == "__main__":
    test_window_centers_on_loud_region()
    test_short_file_returns_whole()
    test_two_windows_split_loud_and_quiet()
    test_windows_per_song_one_matches_pick_window()
    print("ok")
