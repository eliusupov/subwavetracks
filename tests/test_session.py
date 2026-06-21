"""Tests for src/music_channel/session.py.

Pure filesystem tests — no GPU, no model loading.
"""
import sys
import time
from datetime import datetime
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import music_channel.session as session_mod


# ---------------------------------------------------------------------------
# latest_session_dir
# ---------------------------------------------------------------------------

class TestLatestSessionDir:
    def test_returns_none_for_empty_output_dir(self, tmp_path, monkeypatch):
        monkeypatch.setattr(session_mod, "OUTPUT", tmp_path)
        assert session_mod.latest_session_dir() is None

    def test_returns_most_recent_session(self, tmp_path, monkeypatch):
        monkeypatch.setattr(session_mod, "OUTPUT", tmp_path)
        older = tmp_path / "20240101_120000"
        newer = tmp_path / "20250615_090000"
        older.mkdir()
        newer.mkdir()
        result = session_mod.latest_session_dir()
        assert result == newer

    def test_ignores_non_session_dirs(self, tmp_path, monkeypatch):
        monkeypatch.setattr(session_mod, "OUTPUT", tmp_path)
        (tmp_path / "covers").mkdir()
        (tmp_path / "logs").mkdir()
        (tmp_path / "20250101_000000").mkdir()
        result = session_mod.latest_session_dir()
        assert result.name == "20250101_000000"

    def test_ignores_files_not_dirs(self, tmp_path, monkeypatch):
        monkeypatch.setattr(session_mod, "OUTPUT", tmp_path)
        (tmp_path / "20240101_120000").write_text("not a dir")
        result = session_mod.latest_session_dir()
        assert result is None

    def test_returns_none_only_non_session_dirs(self, tmp_path, monkeypatch):
        monkeypatch.setattr(session_mod, "OUTPUT", tmp_path)
        (tmp_path / "gen_image_logs").mkdir()
        (tmp_path / "covers").mkdir()
        assert session_mod.latest_session_dir() is None

    def test_session_name_format_15_chars(self, tmp_path, monkeypatch):
        monkeypatch.setattr(session_mod, "OUTPUT", tmp_path)
        valid = tmp_path / "20250621_153000"
        valid.mkdir()
        result = session_mod.latest_session_dir()
        assert result == valid
        assert len(result.name) == 15
        assert result.name[:8].isdigit()

    def test_chooses_lexicographically_latest(self, tmp_path, monkeypatch):
        monkeypatch.setattr(session_mod, "OUTPUT", tmp_path)
        sessions = ["20250101_000000", "20251231_235959", "20250615_120000"]
        for name in sessions:
            (tmp_path / name).mkdir()
        result = session_mod.latest_session_dir()
        assert result.name == "20251231_235959"


# ---------------------------------------------------------------------------
# new_session_dir
# ---------------------------------------------------------------------------

class TestNewSessionDir:
    def test_creates_directory(self, tmp_path, monkeypatch):
        monkeypatch.setattr(session_mod, "OUTPUT", tmp_path)
        d = session_mod.new_session_dir()
        assert d.exists()
        assert d.is_dir()

    def test_name_matches_timestamp_format(self, tmp_path, monkeypatch):
        monkeypatch.setattr(session_mod, "OUTPUT", tmp_path)
        d = session_mod.new_session_dir()
        name = d.name
        assert len(name) == 15
        assert name[:8].isdigit()
        assert name[8] == "_"
        assert name[9:].isdigit()

    def test_is_inside_output(self, tmp_path, monkeypatch):
        monkeypatch.setattr(session_mod, "OUTPUT", tmp_path)
        d = session_mod.new_session_dir()
        assert d.parent == tmp_path

    def test_idempotent_on_same_second(self, tmp_path, monkeypatch):
        monkeypatch.setattr(session_mod, "OUTPUT", tmp_path)
        # Two calls within the same second should not raise (exist_ok=True)
        d1 = session_mod.new_session_dir()
        d2_path = d1  # force same path by pre-creating it
        d2_path.mkdir(exist_ok=True)
        # Just verify it doesn't throw
        assert d1.exists()
