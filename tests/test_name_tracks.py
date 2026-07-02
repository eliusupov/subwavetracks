"""Tests for src/music_channel/name_tracks.py.

Tests focus on file-discovery and sanitization logic — no LLM calls.
"""
import sys
from pathlib import Path

import pytest
import yaml

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from music_channel import name_tracks


# ---------------------------------------------------------------------------
# sanitize
# ---------------------------------------------------------------------------

class TestSanitize:
    def test_lowercases(self):
        assert name_tracks.sanitize("SUNBEAM") == "sunbeam"

    def test_strips_surrounding_quotes(self):
        assert name_tracks.sanitize('"midnight"') == "midnight"

    def test_takes_first_line_only(self):
        assert name_tracks.sanitize("nocturne\nsecond line") == "nocturne"

    def test_strips_disallowed_chars(self):
        result = name_tracks.sanitize("hello! world? (test)")
        assert "!" not in result
        assert "?" not in result
        assert "(" not in result
        assert ")" not in result

    def test_allows_hyphen(self):
        assert "-" in name_tracks.sanitize("deep-blue")

    def test_allows_alphanumeric_and_space(self):
        result = name_tracks.sanitize("track 42 mix")
        assert result == "track 42 mix"

    def test_truncates_at_60_chars(self):
        long = "a" * 70
        result = name_tracks.sanitize(long)
        assert len(result) <= 60

    def test_fallback_to_untitled_when_empty(self):
        assert name_tracks.sanitize("!@#$%^&*") == "untitled"

    def test_strips_leading_trailing_whitespace(self):
        assert name_tracks.sanitize("  cosmos  ") == "cosmos"


# ---------------------------------------------------------------------------
# find_tracks
# ---------------------------------------------------------------------------

class TestFindTracks:
    def _make_wav(self, directory: Path, name: str) -> Path:
        p = directory / name
        p.write_bytes(b"RIFF")  # minimal placeholder
        return p

    def test_finds_fresh_master_files(self, tmp_path):
        self._make_wav(tmp_path, "liquid_dnb_12345_master.wav")
        tracks = name_tracks.find_tracks(tmp_path, baked_only=False)
        assert len(tracks) == 1
        profile, seed, path = tracks[0]
        assert profile == "liquid_dnb"
        assert seed == "12345"

    def test_skips_already_named_files(self, tmp_path):
        # renamed files drop the _master suffix entirely (bare "<Name>.wav") -- a re-run
        # naturally can't re-match them, so naming never double-runs on the same file.
        self._make_wav(tmp_path, "nocturne.wav")
        tracks = name_tracks.find_tracks(tmp_path, baked_only=False)
        assert tracks == []

    def test_skips_baked_profiles_in_normal_mode(self, tmp_path):
        self._make_wav(tmp_path, "baked_test_111_master.wav")
        self._make_wav(tmp_path, "liquid_dnb_222_master.wav")
        tracks = name_tracks.find_tracks(tmp_path, baked_only=False)
        profiles = [t[0] for t in tracks]
        assert "liquid_dnb" in profiles
        assert "baked_test" not in profiles

    def test_only_baked_profiles_in_baked_mode(self, tmp_path):
        self._make_wav(tmp_path, "baked_test_111_master.wav")
        self._make_wav(tmp_path, "liquid_dnb_222_master.wav")
        tracks = name_tracks.find_tracks(tmp_path, baked_only=True)
        profiles = [t[0] for t in tracks]
        assert "baked_test" in profiles
        assert "liquid_dnb" not in profiles

    def test_strips_baker_prefix_from_baked_tracks(self, tmp_path):
        self._make_wav(tmp_path, "baker_baked_test_555_master.wav")
        tracks = name_tracks.find_tracks(tmp_path, baked_only=True)
        assert len(tracks) == 1
        profile, _, _ = tracks[0]
        assert profile == "baked_test"

    def test_ignores_non_wav_files(self, tmp_path):
        (tmp_path / "liquid_dnb_000_master.mp3").write_bytes(b"")
        (tmp_path / "notes.txt").write_text("nothing")
        tracks = name_tracks.find_tracks(tmp_path, baked_only=False)
        assert tracks == []

    def test_returns_sorted_by_filename(self, tmp_path):
        self._make_wav(tmp_path, "liquid_dnb_300_master.wav")
        self._make_wav(tmp_path, "liquid_dnb_100_master.wav")
        self._make_wav(tmp_path, "liquid_dnb_200_master.wav")
        tracks = name_tracks.find_tracks(tmp_path, baked_only=False)
        seeds = [t[1] for t in tracks]
        assert seeds == sorted(seeds)

    def test_empty_dir_returns_empty_list(self, tmp_path):
        assert name_tracks.find_tracks(tmp_path, baked_only=False) == []


# ---------------------------------------------------------------------------
# vibe_for  (reads YAML files in config/genres)
# ---------------------------------------------------------------------------

class TestVibeFor:
    def test_returns_music_prompt_from_existing_profile(self, tmp_path, monkeypatch):
        cfg = {"music_prompt": "test prompt", "name": "test_genre"}
        (tmp_path / "test_genre.yaml").write_text(yaml.dump(cfg), encoding="utf-8")
        monkeypatch.setattr(name_tracks, "GENRES", tmp_path)
        assert name_tracks.vibe_for("test_genre") == "test prompt"

    def test_returns_prompt_add_when_present(self, tmp_path, monkeypatch):
        cfg = {"prompt_add": "extra sparkle", "music_prompt": "base prompt"}
        (tmp_path / "fork.yaml").write_text(yaml.dump(cfg), encoding="utf-8")
        monkeypatch.setattr(name_tracks, "GENRES", tmp_path)
        assert name_tracks.vibe_for("fork") == "extra sparkle"

    def test_fallback_to_underscore_replaced_name(self, tmp_path, monkeypatch):
        monkeypatch.setattr(name_tracks, "GENRES", tmp_path)
        assert name_tracks.vibe_for("my_genre_name") == "my genre name"


# ---------------------------------------------------------------------------
# style_for  (walks base: inheritance for display_name)
# ---------------------------------------------------------------------------

class TestStyleFor:
    def test_returns_display_name(self, tmp_path, monkeypatch):
        cfg = {"display_name": "Vaporwave", "name": "vaporwave"}
        (tmp_path / "vaporwave.yaml").write_text(yaml.dump(cfg), encoding="utf-8")
        monkeypatch.setattr(name_tracks, "GENRES", tmp_path)
        assert name_tracks.style_for("vaporwave") == "Vaporwave"

    def test_inherits_from_base(self, tmp_path, monkeypatch):
        base = {"display_name": "Base Genre", "name": "base_genre"}
        fork = {"name": "fork_genre", "base": "base_genre"}
        (tmp_path / "base_genre.yaml").write_text(yaml.dump(base), encoding="utf-8")
        (tmp_path / "fork_genre.yaml").write_text(yaml.dump(fork), encoding="utf-8")
        monkeypatch.setattr(name_tracks, "GENRES", tmp_path)
        assert name_tracks.style_for("fork_genre") == "Base Genre"

    def test_fallback_when_profile_missing(self, tmp_path, monkeypatch):
        monkeypatch.setattr(name_tracks, "GENRES", tmp_path)
        assert name_tracks.style_for("nonexistent") == "liquid drum and bass"

    def test_cycle_protection(self, tmp_path, monkeypatch):
        # A -> B -> A circular base chain should not loop forever
        a = {"name": "genre_a", "base": "genre_b"}
        b = {"name": "genre_b", "base": "genre_a"}
        (tmp_path / "genre_a.yaml").write_text(yaml.dump(a), encoding="utf-8")
        (tmp_path / "genre_b.yaml").write_text(yaml.dump(b), encoding="utf-8")
        monkeypatch.setattr(name_tracks, "GENRES", tmp_path)
        # Should not raise or loop
        result = name_tracks.style_for("genre_a")
        assert isinstance(result, str)
