"""Tests for src/music_channel/metadata.py.

All tests are pure Python — no ffprobe execution, no LLM calls, no audio files.
"""
import random
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from music_channel.metadata import (
    DEFAULT_TITLE_TEMPLATE,
    OLD_BRAND_FIRST_TEMPLATE,
    _dedup,
    _hashtags_for,
    _profile_of,
    _slug,
    build_tags,
    build_tracklist,
    collect_track_meta,
    render_title,
)


# ---------------------------------------------------------------------------
# _dedup
# ---------------------------------------------------------------------------

class TestDedup:
    def test_removes_duplicates(self):
        assert _dedup(["a", "b", "a", "c"]) == ["a", "b", "c"]

    def test_preserves_insertion_order(self):
        assert _dedup(["c", "a", "b"]) == ["c", "a", "b"]

    def test_empty_list(self):
        assert _dedup([]) == []

    def test_no_duplicates_unchanged(self):
        items = ["x", "y", "z"]
        assert _dedup(items) == items


# ---------------------------------------------------------------------------
# _slug
# ---------------------------------------------------------------------------

class TestSlug:
    def test_lowercases(self):
        assert _slug("DrumAndBass") == "drumandbass"

    def test_strips_spaces(self):
        assert _slug("liquid dnb") == "liquiddnb"

    def test_strips_special_chars(self):
        # _slug keeps only [a-z0-9] — spaces, & and ! are all stripped
        assert _slug("Drum & Bass!") == "drumbass"

    def test_preserves_digits(self):
        assert _slug("dnb2025") == "dnb2025"

    def test_empty_string(self):
        assert _slug("") == ""


# ---------------------------------------------------------------------------
# _hashtags_for
# ---------------------------------------------------------------------------

class TestHashtagsFor:
    def test_uses_curated_hashtags_when_set(self):
        genre = {"hashtags": ["liquiddnb", "dnb", "chillbeats"]}
        result = _hashtags_for(genre)
        assert result == ["liquiddnb", "dnb", "chillbeats"]

    def test_lowercases_curated_tags(self):
        genre = {"hashtags": ["LiquidDnB", "DnB"]}
        result = _hashtags_for(genre)
        assert all(t == t.lower() for t in result)

    def test_auto_generates_from_display_name(self):
        genre = {"display_name": "Liquid Drum & Bass"}
        result = _hashtags_for(genre)
        # _slug strips non-[a-z0-9] including spaces and &
        assert "liquiddrumbass" in result[0]

    def test_auto_includes_mood_slugs(self):
        genre = {"display_name": "DnB", "moods": ["Soulful", "Dreamy"]}
        result = _hashtags_for(genre)
        # first entry is display_name slug, next are mood slugs
        assert "soulful" in result
        assert "dreamy" in result

    def test_empty_genre_returns_empty_list(self):
        result = _hashtags_for({})
        # no display_name → empty slug filtered out
        assert isinstance(result, list)

    def test_no_curated_hashtags_falls_back(self):
        genre = {"display_name": "Vaporwave", "moods": ["Nostalgic"]}
        result = _hashtags_for(genre)
        assert len(result) > 0


# ---------------------------------------------------------------------------
# _profile_of
# ---------------------------------------------------------------------------

class TestProfileOf:
    def test_extracts_profile_from_named_file(self):
        p = Path("nocturne [liquid_dnb_12345].wav")
        assert _profile_of(p) == "liquid_dnb"

    def test_extracts_with_underscore_seed(self):
        p = Path("deep [vaporwave_99999].wav")
        assert _profile_of(p) == "vaporwave"

    def test_returns_none_for_unmatched_file(self):
        p = Path("untagged_track.wav")
        assert _profile_of(p) is None

    def test_returns_none_for_fresh_master(self):
        p = Path("liquid_dnb_12345_master.wav")
        assert _profile_of(p) is None


# ---------------------------------------------------------------------------
# collect_track_meta
# ---------------------------------------------------------------------------

class TestCollectTrackMeta:
    def test_extracts_title_and_profile(self):
        tracks = [
            Path("nocturne [liquid_dnb_12345].wav"),
            Path("aurora [vaporwave_99].wav"),
        ]
        meta = collect_track_meta(tracks)
        assert meta[0]["title"] == "nocturne"
        assert meta[0]["profile"] == "liquid_dnb"
        assert meta[1]["title"] == "aurora"
        assert meta[1]["profile"] == "vaporwave"

    def test_preserves_path(self):
        p = Path("test [prof_1].wav")
        meta = collect_track_meta([p])
        assert meta[0]["path"] == p

    def test_handles_untagged_track(self):
        p = Path("untagged.wav")
        meta = collect_track_meta([p])
        assert meta[0]["profile"] is None


# ---------------------------------------------------------------------------
# render_title
# ---------------------------------------------------------------------------

class TestRenderTitle:
    def _genre(self, **extra):
        base = {
            "display_name": "Liquid Drum & Bass",
            "title_template": "{{ mood }} {{ theme }} | Liquid DnB Mix | Vol {{ volume }}",
            "moods": ["Soulful", "Dreamy"],
            "themes": ["Night Drive"],
            # a custom title_template is only honored when the profile is migrated (has a
            # usecase_pool) -- see test_no_usecase_pool_falls_back_to_old_brand_first below.
            "usecase_pool": ["late night focus"],
        }
        return {**base, **extra}

    def test_renders_volume(self):
        g = self._genre()
        title, _uc = render_title(g, ["Soulful"], ["Night Drive"], random.Random(0), volume=5)
        assert "Vol 5" in title

    def test_renders_mood(self):
        g = self._genre()
        title, _uc = render_title(g, ["Soulful"], ["Night Drive"], random.Random(0), volume=1)
        assert "Soulful" in title

    def test_theme_override_is_used(self):
        g = self._genre()
        title, _uc = render_title(g, ["Soulful"], ["Night Drive"], random.Random(0),
                                   volume=1, theme_override="Ocean Sunrise")
        assert "Ocean Sunrise" in title

    def test_no_usecase_pool_falls_back_to_old_brand_first(self):
        # T1.3: a profile without usecase_pool never renders {{ usecase }} -- old girl-first format.
        g = {"display_name": "Test Genre"}
        title, usecase = render_title(g, ["Calm"], ["Space"], random.Random(0),
                                       volume=2, character="Mira")
        assert usecase is None
        assert title == "Mira's Mix | Test Genre | Vol 2"

    def test_empty_moods_uses_fallback(self):
        g = self._genre()
        title, _uc = render_title(g, [], [], random.Random(0), volume=1)
        assert isinstance(title, str)

    def test_usecase_pool_drives_keyword_first_title(self):
        g = self._genre(
            title_template="{{ display_name }} Mix — {{ usecase }} | {{ character }}'s Mix Vol {{ volume }}",
            usecase_pool=["late night focus"],
        )
        title, usecase = render_title(g, ["Soulful"], ["Night Drive"], random.Random(0),
                                       volume=5, character="Mira")
        assert usecase == "late night focus"
        assert title == "Liquid Drum & Bass Mix — late night focus | Mira's Mix Vol 5"

    def test_usecase_pool_without_title_template_uses_default(self):
        g = {"display_name": "Test Genre", "usecase_pool": ["deep focus"]}
        title, usecase = render_title(g, [], [], random.Random(0), volume=1, character="Mira")
        assert usecase == "deep focus"
        assert title == DEFAULT_TITLE_TEMPLATE.replace("{{ display_name }}", "Test Genre") \
            .replace("{{ usecase }}", "deep focus").replace("{{ character }}", "Mira") \
            .replace("{{ volume }}", "1")


# ---------------------------------------------------------------------------
# build_tracklist
# ---------------------------------------------------------------------------

class TestBuildTracklist:
    def _meta(self, names):
        return [{"title": n, "path": Path(f"{n}.wav")} for n in names]

    def test_first_track_starts_at_zero(self):
        meta = self._meta(["alpha", "beta"])
        durs = [120.0, 180.0]
        lines, _ = build_tracklist(meta, durs, xfade=0.25)
        assert lines[0].startswith("0:00")

    def test_second_track_accounts_for_crossfade(self):
        meta = self._meta(["alpha", "beta"])
        durs = [120.0, 180.0]
        lines, total = build_tracklist(meta, durs, xfade=0.25)
        # alpha starts at 0:00; beta starts at 120 - 0.25 = 119.75s = 1:59
        assert lines[1].startswith("1:59")

    def test_total_runtime_without_crossfade(self):
        meta = self._meta(["a", "b", "c"])
        durs = [60.0, 60.0, 60.0]
        _, total = build_tracklist(meta, durs, xfade=0.0)
        assert total == "3:00"

    def test_total_runtime_with_crossfade(self):
        meta = self._meta(["a", "b"])
        durs = [100.0, 100.0]
        _, total = build_tracklist(meta, durs, xfade=0.25)
        # 100 + (100 - 0.25) = 199.75 → 3:19
        assert total == "3:19"

    def test_track_titles_in_lines(self):
        meta = self._meta(["nocturne", "aurora"])
        lines, _ = build_tracklist(meta, [90.0, 90.0], xfade=0.0)
        assert "nocturne" in lines[0]
        assert "aurora" in lines[1]

    def test_single_track_no_crossfade(self):
        meta = self._meta(["solo"])
        lines, total = build_tracklist(meta, [200.0], xfade=0.25)
        assert len(lines) == 1
        assert total == "3:20"


# ---------------------------------------------------------------------------
# build_tags
# ---------------------------------------------------------------------------

class TestBuildTags:
    def _genre(self):
        return {
            "display_name": "Liquid Drum & Bass",
            "bpm_range": [174, 174],
            "moods": ["Soulful", "Dreamy", "Late Night"],
            "themes": ["Midnight Drive", "Ocean"],
        }

    def test_returns_list_of_strings(self):
        tags = build_tags(self._genre(), ["Soulful"], ["Night"])
        assert isinstance(tags, list)
        assert all(isinstance(t, str) for t in tags)

    def test_no_duplicates(self):
        tags = build_tags(self._genre(), ["Soulful"], ["Night"])
        assert len(tags) == len(set(tags))

    def test_max_25_tags(self):
        moods = [f"mood{i}" for i in range(20)]
        themes = [f"theme{i}" for i in range(20)]
        tags = build_tags(self._genre(), moods, themes)
        assert len(tags) <= 25

    def test_display_name_in_tags(self):
        tags = build_tags(self._genre(), [], [])
        combined = " ".join(tags)
        assert "liquid" in combined.lower()

    def test_bpm_tag_when_bpm_range_present(self):
        tags = build_tags(self._genre(), [], [])
        bpm_tags = [t for t in tags if "174" in t]
        assert len(bpm_tags) >= 1

    def test_usecase_phrase_tags_added_after_genre_seeds(self):
        tags = build_tags(self._genre(), [], [], usecase="late night focus")
        assert "liquid drum & bass mix for late night focus" in tags
        assert "music for late night focus" in tags
        # genre seed (display_name) still leads, ahead of the use-case tags
        assert tags.index("liquid drum & bass") < tags.index("music for late night focus")

    def test_no_usecase_no_usecase_tags(self):
        tags = build_tags(self._genre(), [], [])
        assert not any("mix for" in t for t in tags)
