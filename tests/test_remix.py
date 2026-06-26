"""Tests for the remix pure-logic helpers (no CLAP, no librosa audio, no GPU).

Covers build_combined_report.batch_name. (remix.py / clap_util / features pull heavy
audio deps, so they're exercised by the live remix flow, not here.)
"""
import sys
from pathlib import Path

# build_combined_report is stdlib-only, importable directly from the package dir.
PKG = Path(__file__).resolve().parents[1] / "src" / "music_channel"
if str(PKG) not in sys.path:
    sys.path.insert(0, str(PKG))

import build_combined_report as bcr


class TestBatchName:
    def test_basic_stem(self):
        assert bcr.batch_name("track.wav") == "track"

    def test_strips_non_word_chars(self):
        assert bcr.batch_name("my track (live).wav") == "my_track_live"

    def test_truncates_to_last_24_chars(self):
        result = bcr.batch_name("a_very_long_source_filename_that_exceeds_limit.wav")
        assert len(result) <= 24

    def test_path_with_directory(self):
        assert bcr.batch_name("refs/tracks/01_intro.wav") == "01_intro"

    def test_empty_or_symbols_fallback(self):
        assert bcr.batch_name("!!!.wav") == "input"

    def test_strips_leading_trailing_underscores(self):
        result = bcr.batch_name("__weird__.wav")
        assert not result.startswith("_")
        assert not result.endswith("_")
