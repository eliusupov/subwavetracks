"""brand_intro.py's --styles default must be the ACCEPTED brand style, not the rejected batch.

docs/BRAND.md locks `chroma_glitch` (user pick 2026-07-07) and marks
`clean`/`neon`/`outline`/`underline` (+ chroma_bloom/chroma_shake) "Rejected — don't re-propose".
A no-flag run used to render four of the rejected ones. No ffmpeg, no rendering here.
"""
import inspect
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from music_channel import brand_intro

REJECTED = {"clean", "neon", "chroma", "outline", "underline", "chroma_bloom", "chroma_shake"}


_REQUIRED = ["--audio", "a.flac", "--cover", "c.png", "--out", "o"]


def _styles_default() -> str:
    """The --styles value argparse ACTUALLY produces for a no-flag run — parses real args
    rather than trusting the constant name appears near the argparse call."""
    return brand_intro._build_parser().parse_args(_REQUIRED).styles


def test_default_style_is_the_accepted_one():
    assert brand_intro.DEFAULT_STYLE == "chroma_glitch"


def test_styles_default_renders_only_the_accepted_style():
    assert [s.strip() for s in _styles_default().split(",")] == ["chroma_glitch"]


def test_no_rejected_style_is_a_default():
    assert REJECTED.isdisjoint(_styles_default().split(","))


def test_default_style_is_a_real_dispatch_branch():
    # not just a doc name — render() must actually branch on it
    assert f'style == "{brand_intro.DEFAULT_STYLE}"' in inspect.getsource(brand_intro.render)
