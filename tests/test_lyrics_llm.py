"""Tests for src/music_channel/lyrics_llm.py.

Tests focus on pure logic: text cleaning, response parsing, and the
_already_loaded check — no LM Studio server required.
"""
import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from music_channel import lyrics_llm


# ---------------------------------------------------------------------------
# _clean
# ---------------------------------------------------------------------------

class TestClean:
    def test_strips_code_fences(self):
        text = "```\n[verse]\nhello world\n```"
        result = lyrics_llm._clean(text)
        assert "```" not in result
        assert "[verse]" in result
        assert "hello world" in result

    def test_collapses_multiple_blank_lines(self):
        text = "line one\n\n\n\nline two"
        result = lyrics_llm._clean(text)
        assert "\n\n\n" not in result

    def test_preserves_section_tags(self):
        text = "[verse]\nsome words\n[chorus]\nmore words\n[inst]"
        result = lyrics_llm._clean(text)
        assert "[verse]" in result
        assert "[chorus]" in result
        assert "[inst]" in result

    def test_trailing_newline(self):
        result = lyrics_llm._clean("hello")
        assert result.endswith("\n")

    def test_empty_input_returns_newline(self):
        result = lyrics_llm._clean("")
        assert result == "\n"

    def test_strips_rstrip_per_line(self):
        text = "line one   \nline two\t"
        result = lyrics_llm._clean(text)
        for line in result.splitlines():
            assert line == line.rstrip()


# ---------------------------------------------------------------------------
# generate_names — parsing logic (via mocked HTTP)
# ---------------------------------------------------------------------------

def _make_response(content: str, status: int = 200) -> MagicMock:
    """Build a fake urllib response that returns `content` as JSON."""
    payload = json.dumps({
        "choices": [{"message": {"content": content}}]
    }).encode()
    mock_resp = MagicMock()
    mock_resp.read.return_value = payload
    mock_resp.__enter__ = lambda s: s
    mock_resp.__exit__ = MagicMock(return_value=False)
    # json.load reads from the file-like object
    mock_resp.read = MagicMock(return_value=payload)
    return mock_resp


class TestGenerateNames:
    def _call(self, vibes: list[str], llm_reply: str) -> list:
        response_body = json.dumps({
            "choices": [{"message": {"content": llm_reply}}]
        }).encode()

        class FakeResp:
            def read(self):
                return response_body
            def __enter__(self):
                return self
            def __exit__(self, *a):
                pass

        with patch("urllib.request.urlopen", return_value=FakeResp()):
            return lyrics_llm.generate_names(vibes)

    def test_parses_numbered_list(self):
        vibes = ["moody night", "sunrise warmth"]
        reply = "1. midnight\n2. solstice"
        result = self._call(vibes, reply)
        assert result == ["midnight", "solstice"]

    def test_returns_none_for_missing_entry(self):
        vibes = ["moody night", "sunrise warmth", "deep space"]
        reply = "1. midnight\n3. cosmos"  # #2 missing
        result = self._call(vibes, reply)
        assert result[0] == "midnight"
        assert result[1] is None
        assert result[2] == "cosmos"

    def test_rejects_over_long_titles(self):
        vibes = ["moody night"]
        reply = "1. this is a very long title that should be rejected because it has too many words"
        result = self._call(vibes, reply)
        assert result[0] is None

    def test_rejects_title_over_40_chars(self):
        vibes = ["moody night"]
        long_title = "a" * 41  # 41 chars, 1 word — over character limit
        reply = f"1. {long_title}"
        result = self._call(vibes, reply)
        assert result[0] is None

    def test_empty_vibes_returns_empty(self):
        result = lyrics_llm.generate_names([])
        assert result == []

    def test_returns_all_none_on_connection_error(self):
        import urllib.error
        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("connection refused")):
            result = lyrics_llm.generate_names(["vibe1", "vibe2"])
        assert result == [None, None]

    def test_handles_dot_colon_paren_separators(self):
        vibes = ["one", "two", "three"]
        # mix of separators
        reply = "1. alpha\n2) beta\n3: gamma"
        result = self._call(vibes, reply)
        assert result[0] == "alpha"
        assert result[1] == "beta"
        assert result[2] == "gamma"

    def test_takes_last_line_per_number(self):
        # A thinking model may restate the vibe before the title
        vibes = ["deep space"]
        reply = "1. moody night\n1. cosmos"  # second occurrence wins
        result = self._call(vibes, reply)
        assert result[0] == "cosmos"

    def test_output_aligned_to_input_length(self):
        vibes = ["a", "b", "c", "d", "e"]
        reply = "1. one\n2. two\n3. three\n4. four\n5. five"
        result = self._call(vibes, reply)
        assert len(result) == 5

    def test_empty_completion_returns_all_none(self):
        response_body = json.dumps({
            "choices": [{"message": {"content": ""}}]
        }).encode()

        class FakeResp:
            def read(self):
                return response_body
            def __enter__(self):
                return self
            def __exit__(self, *a):
                pass

        with patch("urllib.request.urlopen", return_value=FakeResp()):
            result = lyrics_llm.generate_names(["vibe1", "vibe2"])
        assert result == [None, None]


# ---------------------------------------------------------------------------
# pick_structure — seeded structure pool (varies the FORM, not just the words)
# ---------------------------------------------------------------------------

class TestPickStructure:
    def test_deterministic_for_a_seed(self):
        assert lyrics_llm.pick_structure(7) == lyrics_llm.pick_structure(7)

    def test_varies_across_seeds(self):
        # A batch of distinct seeds must not all collapse to one form (the whole point).
        picks = {lyrics_llm.pick_structure(s) for s in range(20)}
        assert len(picks) >= 3

    def test_always_in_pool(self):
        for s in range(20):
            assert lyrics_llm.pick_structure(s) in lyrics_llm.LYRIC_STRUCTURES


# ---------------------------------------------------------------------------
# _already_loaded
# ---------------------------------------------------------------------------

class TestAlreadyLoaded:
    def _mock_models_response(self, model_ids: list[str]) -> MagicMock:
        payload = json.dumps({"data": [{"id": m} for m in model_ids]}).encode()

        class FakeResp:
            def read(self):
                return payload
            def __enter__(self):
                return self
            def __exit__(self, *a):
                pass

        return FakeResp()

    def test_returns_true_when_model_loaded(self):
        model = "mythos-nano"
        resp = self._mock_models_response([model, "other-model"])
        with patch("urllib.request.urlopen", return_value=resp):
            assert lyrics_llm._already_loaded(model) is True

    def test_returns_false_when_model_not_loaded(self):
        resp = self._mock_models_response(["different-model"])
        with patch("urllib.request.urlopen", return_value=resp):
            assert lyrics_llm._already_loaded("my-model") is False

    def test_returns_false_on_connection_error(self):
        import urllib.error
        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("unreachable")):
            assert lyrics_llm._already_loaded("any-model") is False


# ---------------------------------------------------------------------------
# _lyrics_system / _name_system / _names_system / _blurb_system
# ---------------------------------------------------------------------------

class TestSystemPrompts:
    def test_lyrics_system_contains_style(self):
        result = lyrics_llm._lyrics_system("vaporwave", "some style", None)
        assert "vaporwave" in result

    def test_lyrics_system_includes_voice(self):
        result = lyrics_llm._lyrics_system("dnb", "style", "breathy female")
        assert "breathy female" in result

    def test_lyrics_system_no_voice_omits_voice_sentence(self):
        result = lyrics_llm._lyrics_system("dnb", "style", None)
        assert "The voice is" not in result

    def test_name_system_contains_style(self):
        result = lyrics_llm._name_system("vaporwave")
        assert "vaporwave" in result

    def test_names_system_numbered_list_instruction(self):
        result = lyrics_llm._names_system("liquid drum and bass")
        assert "N. title" in result

    def test_blurb_system_contains_style(self):
        result = lyrics_llm._blurb_system("liquid drum and bass")
        assert "liquid drum and bass" in result

    def test_blurb_system_asks_for_genre_in_first_two_lines(self):
        # Phase 4 T3: the genre name must be woven into the first two lines, in her voice.
        result = lyrics_llm._blurb_system("liquid drum and bass")
        assert "FIRST TWO SENTENCES" in result
        assert "liquid drum and bass" in result.lower()
