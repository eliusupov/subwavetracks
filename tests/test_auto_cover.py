"""Tests for src/music_channel/auto_cover.py QC scoring logic.

The vision-QC score post-processing (cap rules + defect penalties) and the
ranking key are the channel's quality guardrails — locked down here. The one
HTTP call is mocked; no LM Studio, no GPU.
"""
import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from music_channel import auto_cover as ac


# ---------------------------------------------------------------------------
# _verdict_key  — ranking: safe > guardrails > sexy > score
# ---------------------------------------------------------------------------

class TestVerdictKey:
    def test_safe_beats_unsafe(self):
        safe = {"safe_ok": True, "anatomy_ok": False, "car_ok": False,
                "pose_ok": False, "sexy_score": 0, "score": 0}
        unsafe = {"safe_ok": False, "anatomy_ok": True, "car_ok": True,
                  "pose_ok": True, "sexy_score": 10, "score": 10}
        assert ac._verdict_key(safe) > ac._verdict_key(unsafe)

    def test_defect_free_beats_defective(self):
        clean = {"safe_ok": True, "anatomy_ok": True, "car_ok": True,
                 "pose_ok": True, "sexy_score": 1, "score": 1}
        flawed = {"safe_ok": True, "anatomy_ok": False, "car_ok": True,
                  "pose_ok": True, "sexy_score": 10, "score": 10}
        assert ac._verdict_key(clean) > ac._verdict_key(flawed)

    def test_sexy_score_breaks_tie(self):
        a = {"safe_ok": True, "anatomy_ok": True, "car_ok": True, "pose_ok": True,
             "sexy_score": 8, "score": 5}
        b = {"safe_ok": True, "anatomy_ok": True, "car_ok": True, "pose_ok": True,
             "sexy_score": 6, "score": 9}
        assert ac._verdict_key(a) > ac._verdict_key(b)

    def test_safe_ok_defaults_true(self):
        # missing safe_ok key should be treated as safe
        v = {"anatomy_ok": True, "car_ok": True, "pose_ok": True}
        assert ac._verdict_key(v)[0] is True

    def test_used_as_sort_key(self):
        verdicts = [
            {"safe_ok": True, "anatomy_ok": False, "car_ok": True, "pose_ok": True,
             "sexy_score": 9, "score": 9},
            {"safe_ok": True, "anatomy_ok": True, "car_ok": True, "pose_ok": True,
             "sexy_score": 5, "score": 5},
        ]
        best = max(verdicts, key=ac._verdict_key)
        assert best["anatomy_ok"] is True  # defect-free wins despite lower sexy/score


# ---------------------------------------------------------------------------
# _inspect_once  — score capping / defect penalties (HTTP mocked)
# ---------------------------------------------------------------------------

class TestInspectOnce:
    def _call(self, verdict_json: dict):
        body = json.dumps({
            "choices": [{"message": {"content": json.dumps(verdict_json)}}]
        }).encode()

        class FakeResp:
            def read(self_inner):
                return body
            def __enter__(self_inner):
                return self_inner
            def __exit__(self_inner, *a):
                pass

        with patch("urllib.request.urlopen", return_value=FakeResp()):
            return ac._inspect_once("fakeb64", "instruction", timeout=5.0)

    def test_clean_high_score_preserved(self):
        v, _raw = self._call({"anatomy_ok": True, "car_ok": True, "pose_ok": True,
                              "safe_ok": True, "defects": [], "sexy_score": 8, "score": 9})
        assert v["score"] == 9.0

    def test_anatomy_fail_caps_at_4(self):
        v, _ = self._call({"anatomy_ok": False, "car_ok": True, "pose_ok": True,
                           "safe_ok": True, "defects": [], "score": 9})
        assert v["score"] <= 4.0

    def test_car_fail_caps_at_4(self):
        v, _ = self._call({"anatomy_ok": True, "car_ok": False, "pose_ok": True,
                           "safe_ok": True, "defects": [], "score": 9})
        assert v["score"] <= 4.0

    def test_pose_fail_caps_at_6(self):
        v, _ = self._call({"anatomy_ok": True, "car_ok": True, "pose_ok": False,
                           "safe_ok": True, "defects": [], "score": 9})
        assert v["score"] <= 6.0

    def test_unsafe_caps_hardest_at_1(self):
        v, _ = self._call({"anatomy_ok": True, "car_ok": True, "pose_ok": True,
                           "safe_ok": False, "defects": [], "score": 10})
        assert v["score"] <= 1.0

    def test_defects_subtract_half_each(self):
        v, _ = self._call({"anatomy_ok": True, "car_ok": True, "pose_ok": True,
                           "safe_ok": True, "defects": ["a", "b"], "score": 8})
        # 8 - 2*0.5 = 7.0
        assert v["score"] == 7.0

    def test_score_never_negative(self):
        v, _ = self._call({"anatomy_ok": True, "car_ok": True, "pose_ok": True,
                           "safe_ok": True, "defects": ["a"] * 30, "score": 5})
        assert v["score"] >= 0.0

    def test_empty_completion_returns_none(self):
        body = json.dumps({"choices": [{"message": {"content": ""}}]}).encode()

        class FakeResp:
            def read(self_inner):
                return body
            def __enter__(self_inner):
                return self_inner
            def __exit__(self_inner, *a):
                pass

        with patch("urllib.request.urlopen", return_value=FakeResp()):
            v, raw = ac._inspect_once("b64", "inst", 5.0)
        assert v is None

    def test_prose_without_json_returns_none(self):
        v, _ = self._call_raw("I think this image looks great, no JSON here")
        assert v is None

    def _call_raw(self, raw_text: str):
        body = json.dumps({
            "choices": [{"message": {"content": raw_text}}]
        }).encode()

        class FakeResp:
            def read(self_inner):
                return body
            def __enter__(self_inner):
                return self_inner
            def __exit__(self_inner, *a):
                pass

        with patch("urllib.request.urlopen", return_value=FakeResp()):
            return ac._inspect_once("b64", "inst", 5.0)

    def test_json_embedded_in_prose_is_parsed(self):
        v, _ = self._call_raw('Here is my verdict: {"anatomy_ok": true, "car_ok": true, '
                              '"pose_ok": true, "safe_ok": true, "defects": [], "score": 7}')
        assert v is not None
        assert v["score"] == 7.0


# ---------------------------------------------------------------------------
# inspect_image  — retry + never-raise contract (HTTP mocked)
# ---------------------------------------------------------------------------

class TestInspectImage:
    def test_returns_zero_verdict_after_all_failures(self, tmp_path):
        png = tmp_path / "x.png"
        png.write_bytes(b"\x89PNG\r\n")
        # urlopen always raises → every attempt fails
        import urllib.error
        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("down")):
            verdict = ac.inspect_image(png, "inst", timeout=1.0, attempts=2)
        assert verdict["score"] == 0
        assert verdict["anatomy_ok"] is False
        assert "no_verdict" in verdict["defects"]

    def test_returns_good_verdict_on_success(self, tmp_path):
        png = tmp_path / "x.png"
        png.write_bytes(b"\x89PNG\r\n")
        good = json.dumps({"anatomy_ok": True, "car_ok": True, "pose_ok": True,
                           "safe_ok": True, "defects": [], "score": 8})
        body = json.dumps({"choices": [{"message": {"content": good}}]}).encode()

        class FakeResp:
            def read(self_inner):
                return body
            def __enter__(self_inner):
                return self_inner
            def __exit__(self_inner, *a):
                pass

        with patch("urllib.request.urlopen", return_value=FakeResp()):
            verdict = ac.inspect_image(png, "inst", timeout=1.0, attempts=3)
        assert verdict["score"] == 8.0


# ---------------------------------------------------------------------------
# Module config sanity
# ---------------------------------------------------------------------------

class TestConfig:
    def test_sdxl_score_floor_defined(self):
        assert hasattr(ac, "SDXL_SCORE_FLOOR")
        assert ac.SDXL_SCORE_FLOOR > 0

    def test_jdm_cars_listed(self):
        assert hasattr(ac, "JDM_CARS")
        assert len(ac.JDM_CARS) > 0
