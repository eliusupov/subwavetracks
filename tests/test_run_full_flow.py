"""Tests for src/music_channel/run_full_flow.py pure helpers.

pick_title (deterministic theme pick) and token_ok (non-interactive token check).
No subprocess dispatch, no GPU, no browser.
"""
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from music_channel import run_full_flow as rff


# ---------------------------------------------------------------------------
# pick_title  — deterministic theme word from the meta profile
# ---------------------------------------------------------------------------

class TestPickTitle:
    def test_deterministic_for_same_volume(self):
        # same volume → same title every time (seeded by volume)
        assert rff.pick_title(1) == rff.pick_title(1)
        assert rff.pick_title(7) == rff.pick_title(7)

    def test_returns_nonempty_string(self):
        assert isinstance(rff.pick_title(3), str)
        assert len(rff.pick_title(3)) > 0

    def test_falls_back_when_profile_missing(self, monkeypatch, tmp_path):
        # point GENRES at an empty dir → OSError path → "Night Drive" fallback
        monkeypatch.setattr(rff, "GENRES", tmp_path)
        assert rff.pick_title(1) == "Night Drive"

    def test_title_is_from_profile_themes(self):
        # the real liquid_dnb profile defines a themes list; the pick must be one of them
        import yaml
        cfg = yaml.safe_load((rff.GENRES / f"{rff.META_PROFILE}.yaml").read_text(encoding="utf-8"))
        themes = cfg.get("themes")
        if themes:  # only assert if the profile actually has themes
            assert rff.pick_title(2) in themes


# ---------------------------------------------------------------------------
# token_ok  — non-interactive upload-token gate
# ---------------------------------------------------------------------------

class TestTokenOk:
    def test_returns_false_when_no_token(self, monkeypatch, tmp_path):
        monkeypatch.setattr(rff, "TOKEN_FILE", tmp_path / "nonexistent.json")
        msgs = []
        assert rff.token_ok(msgs.append) is False

    def test_never_raises_on_bad_token(self, monkeypatch, tmp_path):
        bad = tmp_path / "token.json"
        bad.write_text("{ not valid json", encoding="utf-8")
        monkeypatch.setattr(rff, "TOKEN_FILE", bad)
        msgs = []
        # should swallow the parse error and return False, emitting a note
        result = rff.token_ok(msgs.append)
        assert result is False
        assert any("token check failed" in m for m in msgs)


# ---------------------------------------------------------------------------
# Module config sanity
# ---------------------------------------------------------------------------

class TestConfig:
    def test_meta_profile_defined(self):
        assert hasattr(rff, "META_PROFILE")
        assert isinstance(rff.META_PROFILE, str)

    def test_upload_scopes_defined(self):
        assert hasattr(rff, "UPLOAD_SCOPES")
