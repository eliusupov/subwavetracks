"""Tests for src/music_channel/run_full_generation.py pure-logic helpers.

No subprocess, no engine, no GPU — only the parsing + report functions.
"""
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from music_channel import run_full_generation as rfg


# ---------------------------------------------------------------------------
# _wrote_paths  — extract "Wrote <path>.wav" lines from engine stdout
# ---------------------------------------------------------------------------

class TestWrotePaths:
    def test_extracts_single_path(self):
        stdout = "loading model...\nWrote output/liquid_dnb_123.wav\ndone"
        paths = rfg._wrote_paths(stdout)
        assert len(paths) == 1
        assert paths[0] == Path("output/liquid_dnb_123.wav")

    def test_extracts_multiple_paths(self):
        stdout = "Wrote a/x_1.wav\nWrote a/y_2.wav\nWrote a/z_3.wav"
        paths = rfg._wrote_paths(stdout)
        assert len(paths) == 3

    def test_ignores_non_wrote_lines(self):
        stdout = "12.5 it/s\nhf_xet downloading\nWrote out.wav\nXet noise"
        paths = rfg._wrote_paths(stdout)
        assert paths == [Path("out.wav")]

    def test_empty_stdout_returns_empty(self):
        assert rfg._wrote_paths("") == []

    def test_only_matches_wav(self):
        stdout = "Wrote report.md\nWrote track.wav"
        paths = rfg._wrote_paths(stdout)
        assert paths == [Path("track.wav")]

    def test_strips_trailing_whitespace(self):
        stdout = "Wrote output/track_1.wav   "
        paths = rfg._wrote_paths(stdout)
        assert paths[0] == Path("output/track_1.wav")


# ---------------------------------------------------------------------------
# _profile_of  — map a wav stem back to the longest matching profile
# ---------------------------------------------------------------------------

class TestProfileOf:
    def test_simple_profile(self):
        profiles = ["liquid_dnb", "vaporwave"]
        p = rfg._profile_of(Path("liquid_dnb_12345.wav"), profiles)
        assert p == "liquid_dnb"

    def test_longest_match_wins(self):
        # both "liquid_dnb" and "liquid_dnb_vocal" prefix the stem; pick the longest
        profiles = ["liquid_dnb", "liquid_dnb_vocal"]
        p = rfg._profile_of(Path("liquid_dnb_vocal_999.wav"), profiles)
        assert p == "liquid_dnb_vocal"

    def test_shorter_profile_for_shorter_stem(self):
        profiles = ["liquid_dnb", "liquid_dnb_vocal"]
        p = rfg._profile_of(Path("liquid_dnb_999.wav"), profiles)
        assert p == "liquid_dnb"

    def test_no_match_returns_none(self):
        profiles = ["liquid_dnb"]
        assert rfg._profile_of(Path("unknown_123.wav"), profiles) is None

    def test_requires_digit_seed(self):
        # stem must be <profile>_<digits>; a non-numeric tail doesn't match
        profiles = ["liquid_dnb"]
        assert rfg._profile_of(Path("liquid_dnb_master.wav"), profiles) is None

    def test_vaporwave_fork(self):
        profiles = ["vaporwave", "vaporwave_citypop", "vaporwave_mallsoft"]
        p = rfg._profile_of(Path("vaporwave_citypop_42.wav"), profiles)
        assert p == "vaporwave_citypop"


# ---------------------------------------------------------------------------
# write_qc_report  — markdown report builder
# ---------------------------------------------------------------------------

class TestWriteQcReport:
    def test_scored_report_has_gate_header(self, tmp_path):
        rows = [{
            "engine": "ace15", "profile": "liquid_dnb", "attempt": 1, "kind": "instr",
            "file": "track.wav", "passed": True, "PQ": 7.5, "CE": 6.8, "CU": 7.0, "PC": 6.5,
        }]
        rfg.write_qc_report(tmp_path, rows)
        text = (tmp_path / "qc_report.md").read_text(encoding="utf-8")
        assert "Quality gate" in text
        assert "PASS" in text

    def test_unscored_report_says_scoring_skipped(self, tmp_path):
        rows = [{
            "engine": "ace15", "profile": "liquid_dnb", "attempt": 1, "kind": "vocal",
            "file": "track.wav",
        }]
        rfg.write_qc_report(tmp_path, rows)
        text = (tmp_path / "qc_report.md").read_text(encoding="utf-8")
        assert "Scoring skipped" in text

    def test_report_lists_each_row(self, tmp_path):
        rows = [
            {"engine": "ace15", "profile": "a", "attempt": 1, "kind": "instr", "file": "a.wav"},
            {"engine": "ace15", "profile": "b", "attempt": 2, "kind": "vocal", "file": "b.wav"},
        ]
        rfg.write_qc_report(tmp_path, rows)
        text = (tmp_path / "qc_report.md").read_text(encoding="utf-8")
        assert "a.wav" in text
        assert "b.wav" in text

    def test_fail_marker_for_failed_take(self, tmp_path):
        rows = [{
            "engine": "ace15", "profile": "x", "attempt": 1, "kind": "instr",
            "file": "x.wav", "passed": False, "PQ": 5.0, "CE": 3.0, "CU": 4.0, "PC": 4.0,
        }]
        rfg.write_qc_report(tmp_path, rows)
        text = (tmp_path / "qc_report.md").read_text(encoding="utf-8")
        assert "fail" in text

    def test_missing_optional_fields_render_dash(self, tmp_path):
        rows = [{"engine": "ace15", "profile": "x", "attempt": 1, "file": "x.wav"}]
        rfg.write_qc_report(tmp_path, rows)
        text = (tmp_path / "qc_report.md").read_text(encoding="utf-8")
        # kind / PQ / CE absent → "-" placeholders
        assert "| - |" in text

    def test_empty_rows_still_writes_file(self, tmp_path):
        rfg.write_qc_report(tmp_path, [])
        assert (tmp_path / "qc_report.md").exists()


# ---------------------------------------------------------------------------
# Module constants / config sanity
# ---------------------------------------------------------------------------

class TestConstants:
    def test_default_engines(self):
        assert rfg.DEFAULT_ENGINES == ["sa3", "ace15"]

    def test_vocal_takes_is_two(self):
        assert rfg.VOCAL_TAKES == 2

    def test_engines_table_has_both(self):
        assert "sa3" in rfg.ENGINES
        assert "ace15" in rfg.ENGINES

    def test_ace15_is_multi(self):
        assert rfg.ENGINES["ace15"]["multi"] is True

    def test_sa3_is_not_multi(self):
        assert rfg.ENGINES["sa3"]["multi"] is False


# ---------------------------------------------------------------------------
# run_engine_gated — the two gate shapes (mock generate + scorer, no models/IO)
# ---------------------------------------------------------------------------

class TestRunEngineGated:
    def _wire(self, monkeypatch, tmp_path, pq_seq):
        """Mock generate() to emit one fake take per count, and quality_gate.score_take to
        return PQ values from `pq_seq` (consumed in order). Returns the qc rows list."""
        from music_channel import quality_gate
        counter = {"n": 0}

        def fake_generate(engine, profiles, sub, seed, *, vocal=False, lora_scale=None,
                          lyrics_file=None, score_min=None, count=1):
            out = []
            for _ in range(count):
                counter["n"] += 1
                out.append(tmp_path / f"{profiles[0]}_{counter['n']}.flac")   # never actually created
            return out

        pqs = iter(pq_seq)
        def fake_score(path, genre=None):
            pq = next(pqs)
            return {"PQ": pq, "CE": 6.0, "CU": 6.0, "PC": 6.0, "veto": False, "veto_reason": ""}

        monkeypatch.setattr(rfg, "generate", fake_generate)
        monkeypatch.setattr(quality_gate, "score_take", fake_score)
        return []

    def test_instrumental_count_stops_at_target(self, monkeypatch, tmp_path):
        # floor 7.5 (unknown genre). fail, pass, pass -> 2 passers, 3 gens.
        rows = self._wire(monkeypatch, tmp_path, [5.0, 9.0, 9.0])
        kept = rfg.run_engine_gated("ace15", ["gtest"], tmp_path, None, target=2, rows=rows,
                                    max_rounds=0, batch=1)
        assert kept == 2
        assert sum(r["passed"] for r in rows) == 2 and len(rows) == 3

    def test_vocal_slot_one_passer_per_lyric_with_retry(self, monkeypatch, tmp_path):
        # 2 distinct lyrics. slot1: fail then pass; slot2: pass -> kept 2, one PASS per slot.
        rows = self._wire(monkeypatch, tmp_path, [5.0, 9.0, 9.0])
        kept = rfg.run_engine_gated("ace15", ["gtest"], tmp_path, None, target=99, rows=rows,
                                    max_rounds=0, vocal=True, lyrics_files=["a.txt", "b.txt"])
        assert kept == 2                          # exactly one per distinct lyric, never more
        assert sum(r["passed"] for r in rows) == 2

    def test_vocal_slot_skips_when_maxrounds_cap_hit(self, monkeypatch, tmp_path):
        # max_rounds=1 caps each slot to one take; both fail -> nothing kept, slots skipped.
        rows = self._wire(monkeypatch, tmp_path, [5.0, 5.0])
        kept = rfg.run_engine_gated("ace15", ["gtest"], tmp_path, None, target=99, rows=rows,
                                    max_rounds=1, vocal=True, lyrics_files=["a.txt", "b.txt"])
        assert kept == 0 and sum(r["passed"] for r in rows) == 0
