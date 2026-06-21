"""Tests for profile_baker pure-logic helpers (no CLAP, no librosa audio, no GPU).

Covers:
  - engine_specs.profile_name
  - build_combined_report.batch_name
  - segment._slug / _ts_to_sec / boundaries_from_chapters / boundaries_from_description
"""
import sys
from pathlib import Path

import pytest

# profile_baker modules are flat (they do `import score`, `import engine_specs`),
# so put the package dir on sys.path.
BAKER = Path(__file__).resolve().parents[1] / "profile_baker"
if str(BAKER) not in sys.path:
    sys.path.insert(0, str(BAKER))

import engine_specs
import build_combined_report as bcr
import segment


# ---------------------------------------------------------------------------
# engine_specs.profile_name
# ---------------------------------------------------------------------------

class TestProfileName:
    def test_sa3(self):
        assert engine_specs.profile_name("kairos", "sa3") == "baked_kairos_sa3"

    def test_ace15(self):
        assert engine_specs.profile_name("liquid_baked", "ace15") == "baked_liquid_baked_ace15"

    def test_specs_table_has_both_engines(self):
        assert "sa3" in engine_specs.SPECS
        assert "ace15" in engine_specs.SPECS

    def test_sa3_tweak_field(self):
        assert engine_specs.SPECS["sa3"]["tweak_field"] == "music_prompt"

    def test_ace15_tweak_field(self):
        assert engine_specs.SPECS["ace15"]["tweak_field"] == "display_name"

    def test_ace15_ignores_music_prompt(self):
        # ACE keys off display_name/bpm/vocal/effects, NOT music_prompt
        assert "music_prompt" not in engine_specs.SPECS["ace15"]["consumes"]
        assert "display_name" in engine_specs.SPECS["ace15"]["consumes"]


# ---------------------------------------------------------------------------
# build_combined_report.batch_name
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# segment._slug
# ---------------------------------------------------------------------------

class TestSegmentSlug:
    def test_basic(self):
        assert segment._slug("Inner Bloom", 1) == "inner_bloom"

    def test_lowercases(self):
        assert segment._slug("LOUD TITLE", 1) == "loud_title"

    def test_strips_special_chars(self):
        assert segment._slug("Flite - Kairos!", 1) == "flite_kairos"

    def test_truncates_to_40(self):
        result = segment._slug("x" * 60, 1)
        assert len(result) <= 40

    def test_empty_falls_back_to_index(self):
        assert segment._slug("", 5) == "track_05"

    def test_symbols_only_falls_back(self):
        assert segment._slug("!!!@@@", 3) == "track_03"


# ---------------------------------------------------------------------------
# segment._ts_to_sec
# ---------------------------------------------------------------------------

class TestTsToSec:
    def test_mm_ss(self):
        assert segment._ts_to_sec("1:23") == 83

    def test_hh_mm_ss(self):
        assert segment._ts_to_sec("1:02:03") == 3723

    def test_zero(self):
        assert segment._ts_to_sec("0:00") == 0

    def test_leading_zeros(self):
        assert segment._ts_to_sec("01:05") == 65

    def test_exactly_one_hour(self):
        assert segment._ts_to_sec("1:00:00") == 3600


# ---------------------------------------------------------------------------
# segment.boundaries_from_chapters
# ---------------------------------------------------------------------------

class TestBoundariesFromChapters:
    def test_extracts_chapters(self):
        meta = {"chapters": [
            {"start_time": 0.0, "end_time": 180.0, "title": "Track One"},
            {"start_time": 180.0, "end_time": 360.0, "title": "Track Two"},
        ]}
        bounds = segment.boundaries_from_chapters(meta)
        assert len(bounds) == 2
        assert bounds[0] == (0.0, 180.0, "Track One")

    def test_skips_chapter_missing_times(self):
        meta = {"chapters": [
            {"start_time": 0.0, "end_time": 180.0, "title": "Good"},
            {"start_time": None, "end_time": 360.0, "title": "Bad"},
        ]}
        bounds = segment.boundaries_from_chapters(meta)
        assert len(bounds) == 1

    def test_no_chapters_returns_empty(self):
        assert segment.boundaries_from_chapters({}) == []

    def test_missing_title_defaults_empty(self):
        meta = {"chapters": [{"start_time": 0.0, "end_time": 100.0}]}
        bounds = segment.boundaries_from_chapters(meta)
        assert bounds[0][2] == ""


# ---------------------------------------------------------------------------
# segment.boundaries_from_description
# ---------------------------------------------------------------------------

class TestBoundariesFromDescription:
    def test_parses_timestamped_tracklist(self):
        meta = {"description": "0:00 Intro\n3:00 Middle\n6:00 Outro"}
        bounds = segment.boundaries_from_description(meta, total=540.0)
        assert len(bounds) == 3
        assert bounds[0][0] == 0.0
        assert bounds[0][1] == 180.0  # next start

    def test_last_track_ends_at_total(self):
        meta = {"description": "0:00 Intro\n3:00 Outro"}
        bounds = segment.boundaries_from_description(meta, total=400.0)
        assert bounds[-1][1] == 400.0

    def test_dedups_non_ascending(self):
        # repeated/out-of-order timestamps are filtered to strictly ascending
        meta = {"description": "0:00 A\n0:00 A dup\n3:00 B"}
        bounds = segment.boundaries_from_description(meta, total=400.0)
        starts = [b[0] for b in bounds]
        assert starts == sorted(set(starts))

    def test_empty_description_returns_empty(self):
        assert segment.boundaries_from_description({}, total=100.0) == []

    def test_captures_titles(self):
        meta = {"description": "0:00 First Track\n2:30 Second Track"}
        bounds = segment.boundaries_from_description(meta, total=300.0)
        assert bounds[0][2] == "First Track"
        assert bounds[1][2] == "Second Track"


# ---------------------------------------------------------------------------
# segment constants
# ---------------------------------------------------------------------------

class TestSegmentConstants:
    def test_edge_trim_positive(self):
        assert segment.EDGE_TRIM_SEC > 0

    def test_min_slice_reasonable(self):
        # we drop fragments shorter than this many seconds
        assert segment.MIN_SLICE_SEC >= 30
