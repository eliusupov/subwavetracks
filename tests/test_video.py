"""Tests for src/music_channel/video.py.

All tests are pure Python — no ffmpeg execution, no actual audio/video files.
"""
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from music_channel.video import (
    CROSSFADE_SEC,
    DEFAULT_CODEC,
    DEFAULT_RES,
    RES_MAP,
    CODEC_ARGS,
    _afilter,
    _fmt,
    _title,
)


# ---------------------------------------------------------------------------
# _fmt  — timestamp formatter
# ---------------------------------------------------------------------------

class TestFmt:
    def test_zero_seconds(self):
        assert _fmt(0) == "0:00"

    def test_under_one_minute(self):
        assert _fmt(45) == "0:45"

    def test_exactly_one_minute(self):
        assert _fmt(60) == "1:00"

    def test_mixed_minutes_seconds(self):
        assert _fmt(154) == "2:34"

    def test_exactly_one_hour(self):
        assert _fmt(3600) == "1:00:00"

    def test_over_one_hour(self):
        # 1h 2m 3s
        assert _fmt(3723) == "1:02:03"

    def test_truncates_sub_second(self):
        # float input: 90.9 -> 90s
        assert _fmt(90.9) == "1:30"

    def test_large_mix_runtime(self):
        # 33m 12s typical DnB mix
        assert _fmt(1992) == "33:12"


# ---------------------------------------------------------------------------
# _title  — strip numeric prefix and [profile_seed] tag
# ---------------------------------------------------------------------------

class TestTitle:
    def test_strips_profile_seed_tag(self):
        p = Path("nocturne [liquid_dnb_12345].wav")
        assert _title(p) == "nocturne"

    def test_strips_leading_numeric_prefix_dot(self):
        p = Path("03. sunbeam [liquid_dnb_99].wav")
        assert _title(p) == "sunbeam"

    def test_strips_leading_numeric_prefix_space(self):
        p = Path("01 cascade [vaporwave_77].wav")
        assert _title(p) == "cascade"

    def test_strips_leading_numeric_prefix_underscore(self):
        p = Path("07_cosmos [dnb_55].wav")
        assert _title(p) == "cosmos"

    def test_no_prefix_no_tag(self):
        p = Path("plain track.wav")
        assert _title(p) == "plain track"

    def test_title_with_only_tag(self):
        p = Path("nocturne [profile_000].wav")
        assert _title(p) == "nocturne"

    def test_multiword_title(self):
        p = Path("deep ocean drive [dnb_42].wav")
        assert _title(p) == "deep ocean drive"

    def test_three_digit_prefix(self):
        p = Path("014 aurora [dnb_9].wav")
        assert _title(p) == "aurora"


# ---------------------------------------------------------------------------
# _afilter  — ffmpeg acrossfade chain builder
# ---------------------------------------------------------------------------

class TestAfilter:
    def test_single_track_no_filter(self):
        filt, aout = _afilter(1, CROSSFADE_SEC)
        assert filt == ""
        assert aout == "1:a"

    def test_two_tracks_produces_one_step(self):
        filt, aout = _afilter(2, 0.25)
        assert "acrossfade" in filt
        assert aout == "[aout]"

    def test_three_tracks_produces_two_steps(self):
        filt, aout = _afilter(3, 0.25)
        steps = filt.split(";")
        assert len(steps) == 2
        assert aout == "[aout]"

    def test_n_tracks_produces_n_minus_one_steps(self):
        for n in range(2, 8):
            filt, aout = _afilter(n, 0.25)
            steps = [s for s in filt.split(";") if s]
            assert len(steps) == n - 1

    def test_zero_xfade_uses_concat(self):
        filt, aout = _afilter(3, 0.0)
        assert "concat" in filt
        assert "acrossfade" not in filt
        assert aout == "[aout]"

    def test_negative_xfade_uses_concat(self):
        filt, aout = _afilter(2, -1.0)
        assert "concat" in filt

    def test_crossfade_value_embedded(self):
        filt, _ = _afilter(2, 0.5)
        assert "d=0.5" in filt

    def test_qsin_curves_used(self):
        filt, _ = _afilter(2, 0.25)
        assert "qsin" in filt

    def test_final_label_is_aout(self):
        for n in range(2, 6):
            _, aout = _afilter(n, 0.25)
            assert aout == "[aout]"

    def test_input_indices_correct(self):
        filt, _ = _afilter(3, 0.25)
        assert "[2:a]" in filt
        assert "[3:a]" in filt


# ---------------------------------------------------------------------------
# Constants / configuration sanity
# ---------------------------------------------------------------------------

class TestConstants:
    def test_default_res_is_4k(self):
        assert DEFAULT_RES == "4k"

    def test_res_map_has_4k_entry(self):
        assert "4k" in RES_MAP
        assert RES_MAP["4k"] == (3840, 2160)

    def test_res_map_2160_matches_4k(self):
        assert RES_MAP["2160"] == RES_MAP["4k"]

    def test_default_codec_is_h265(self):
        assert DEFAULT_CODEC == "h265"

    def test_codec_args_have_h264_and_h265(self):
        assert "h264" in CODEC_ARGS
        assert "h265" in CODEC_ARGS

    def test_h264_uses_stillimage_tune(self):
        args = CODEC_ARGS["h264"]
        assert "-tune" in args
        assert "stillimage" in args

    def test_h265_has_hvc1_tag(self):
        args = CODEC_ARGS["h265"]
        assert "hvc1" in args

    def test_crossfade_is_positive(self):
        assert CROSSFADE_SEC > 0
