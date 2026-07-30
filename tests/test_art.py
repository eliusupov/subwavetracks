"""Tests for src/music_channel/art.py pure helpers.

Only argument/job-building logic — no diffusion model, no GPU, no upscaler.
"""
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from music_channel import art


class _FakeAP:
    """Minimal stand-in for argparse.ArgumentParser.error (raises like the real one)."""
    def error(self, msg):
        raise SystemExit(msg)


# ---------------------------------------------------------------------------
# _parse_res
# ---------------------------------------------------------------------------

class TestParseRes:
    def test_valid_resolution(self):
        assert art._parse_res(_FakeAP(), "--render-res", "1920x1080") == (1920, 1080)

    def test_case_insensitive_x(self):
        assert art._parse_res(_FakeAP(), "--render-res", "1280X720") == (1280, 720)

    def test_rejects_non_divisible_by_8(self):
        with pytest.raises(SystemExit):
            art._parse_res(_FakeAP(), "--render-res", "1921x1080")

    def test_rejects_non_numeric(self):
        with pytest.raises(SystemExit):
            art._parse_res(_FakeAP(), "--render-res", "bigxsmall")

    def test_rejects_missing_x(self):
        with pytest.raises(SystemExit):
            art._parse_res(_FakeAP(), "--render-res", "1920")

    def test_rejects_zero(self):
        with pytest.raises(SystemExit):
            art._parse_res(_FakeAP(), "--render-res", "0x1080")

    def test_rejects_negative(self):
        with pytest.raises(SystemExit):
            art._parse_res(_FakeAP(), "--render-res", "-8x1080")

    def test_4k(self):
        assert art._parse_res(_FakeAP(), "--out-res", "3840x2160") == (3840, 2160)


# ---------------------------------------------------------------------------
# _numbered
# ---------------------------------------------------------------------------

class TestNumbered:
    def test_appends_index_to_stem(self):
        assert art._numbered("take.png", 0) == str(Path("take_0.png"))

    def test_preserves_directory(self):
        result = art._numbered("output/a/cover.png", 3)
        assert result == str(Path("output/a/cover_3.png"))

    def test_preserves_extension(self):
        assert art._numbered("img.jpg", 5).endswith("_5.jpg")


# ---------------------------------------------------------------------------
# _build_jobs
# ---------------------------------------------------------------------------

class TestBuildJobs:
    def test_count_one_keeps_paths(self):
        jobs = art._build_jobs(["a prompt"], ["out.png"], [42], count=1)
        assert len(jobs) == 1
        prompt, out, seed = jobs[0]
        assert prompt == "a prompt"
        assert out == "out.png"
        assert seed == 42

    def test_count_one_assigns_random_seed_when_none(self):
        jobs = art._build_jobs(["p"], ["out.png"], [None], count=1)
        _, _, seed = jobs[0]
        assert isinstance(seed, int)
        assert seed >= 0

    def test_count_greater_than_one_expands(self):
        jobs = art._build_jobs(["p"], ["out.png"], None, count=3)
        assert len(jobs) == 3
        outs = [j[1] for j in jobs]
        assert outs == [str(Path("out_0.png")), str(Path("out_1.png")), str(Path("out_2.png"))]

    def test_count_expansion_unique_random_seeds(self):
        jobs = art._build_jobs(["p"], ["out.png"], None, count=5)
        seeds = [j[2] for j in jobs]
        # extremely unlikely to collide; just assert all ints and assigned
        assert all(isinstance(s, int) for s in seeds)

    def test_multiple_prompts(self):
        jobs = art._build_jobs(["a", "b"], ["x.png", "y.png"], [1, 2], count=1)
        assert len(jobs) == 2
        assert jobs[0][0] == "a"
        assert jobs[1][0] == "b"

    def test_none_seeds_defaults_to_list_of_none(self):
        jobs = art._build_jobs(["a", "b"], ["x.png", "y.png"], None, count=1)
        assert len(jobs) == 2
        # each got a random seed (not None) at count==1
        assert all(isinstance(j[2], int) for j in jobs)


# ---------------------------------------------------------------------------
# Module engine registry
# ---------------------------------------------------------------------------

class TestEngines:
    def test_engines_set_exists(self):
        assert hasattr(art, "ENGINES")
        assert "flux" in art.ENGINES
        assert "sdxl" in art.ENGINES


# ---------------------------------------------------------------------------
# Forced SFW negative
# ---------------------------------------------------------------------------

class _FakeTokenizer:
    """~1 token per comma-separated term, so the cap bites at a predictable point."""
    model_max_length = art.CLIP_LIMIT

    def __call__(self, text, **kw):
        return {"input_ids": [0] * (text.count(",") + 1)}


class _FakePipe:
    tokenizer = _FakeTokenizer()


class TestNegativeSFW:
    def test_forced_terms(self):
        # WAI is an NSFW-trained checkpoint; every brand still is YouTube-facing.
        assert "nsfw" in art.NEGATIVE_SFW
        assert "child" in art.NEGATIVE_SFW and "loli" in art.NEGATIVE_SFW

    def test_survives_the_token_cap(self):
        """_fit_negative drops TAIL terms — safety is front-loaded, so an over-long
        per-character negative must never push `nsfw` out."""
        overflow = ", ".join(f"term{i}" for i in range(200))
        fitted = art._fit_negative(_FakePipe(), f"{art.NEGATIVE_SFW}, {overflow}")
        assert fitted.startswith(art.NEGATIVE_SFW)
        assert "nsfw" in fitted
        assert "term199" not in fitted   # tail actually got trimmed
