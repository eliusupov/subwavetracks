"""Scroll-window math for the win98 playlist (compose_frame_win98). Guards the >12-track scroll:
the visible window must keep now_playing in view and never overscroll. Run: python tests/test_win98_scroll.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from music_channel.cover_art import _scroll_window

V = 12

def visible(n, npi):
    off, npc = _scroll_window(n, npi, V)
    # the playing row must land inside the rendered window [off, off+V)
    assert off <= npc < off + V, f"now_playing {npc} not in window [{off},{off+V}) for n={n}"
    assert 0 <= off and off <= max(0, n - V), f"offset {off} overscrolls for n={n}"
    return off

# small lists fit entirely -> never scroll
for npi in range(7):
    assert visible(7, npi) == 0
assert visible(12, 11) == 0                 # exactly full, still no scroll

# 30 tracks: scrolls, clamps at both ends, centers in the middle
assert visible(30, 0) == 0                  # top: no lead-in to show
assert visible(30, 29) == 30 - V            # bottom: clamp, don't run off the end (==18)
assert visible(30, 15) == 15 - V // 2       # middle: 6 rows of lead-in context (==9)
assert visible(30, 6) == 0                  # near top: clamp to 0 (6-6==0)

# out-of-range now_playing is clamped, not crashing
assert _scroll_window(30, 99, V)[1] == 29
assert _scroll_window(30, -5, V)[1] == 0
assert _scroll_window(0, 0, V) == (0, 0)    # empty list degenerate-safe

print("OK: win98 scroll window keeps now_playing visible + clamps at both ends")

# both cover frames expose the now_playing selection (win98 V=12 + vaporwave V=14), sharing _scroll_window
import inspect

from music_channel.cover_art import compose_frame_vaporwave, compose_frame_win98

for fn in (compose_frame_win98, compose_frame_vaporwave):
    assert "now_playing" in inspect.signature(fn).parameters, f"{fn.__name__} missing now_playing"
for npi in range(30):                            # vaporwave's 14-row window keeps the playing row visible
    off, npc = _scroll_window(30, npi, 14)
    assert off <= npc < off + 14
print("OK: both covers accept now_playing; vaporwave 14-row window keeps it visible")
