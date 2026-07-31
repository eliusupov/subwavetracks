"""Tests for src/music_channel/cover_art.py.

The retro box-art / vaporwave-neon-console / win98-media-player framed looks were removed
(2026-07-31 over-engineering cleanup) — the pipeline already defaulted to the plain full-image
cover since 2026-06-29. This covers what's left: font fitting (still exported for branding.py),
the fit/scanline helpers `compose_frame_plain` depends on, and the module identity constants.
No GPU — cover_art imports art.py (torch) but nothing here triggers a model load.
"""
import sys
from pathlib import Path

from PIL import Image

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from music_channel import cover_art as ca

# ---------------------------------------------------------------------------
# _fit_size (still exported — branding.py's avatar/banner use it)
# ---------------------------------------------------------------------------

class TestFitSize:
    def test_returns_start_when_text_fits(self):
        # a very wide budget keeps the starting size
        size = ca._fit_size("hi", ca.FONT_DISPLAY, max_w=10000, start=40 * ca.S)
        assert size == 40 * ca.S

    def test_shrinks_when_text_too_wide(self):
        # a tiny budget forces shrink below start
        size = ca._fit_size("a very long title that will not fit",
                            ca.FONT_DISPLAY, max_w=50, start=40 * ca.S)
        assert size < 40 * ca.S

    def test_never_below_min_size(self):
        size = ca._fit_size("x" * 200, ca.FONT_DISPLAY, max_w=1,
                            start=40 * ca.S, min_size=14 * ca.S)
        assert size >= 14 * ca.S


class TestFont:
    def test_loads_a_truetype_font(self):
        f = ca._font(ca.FONT_DISPLAY, 32)
        assert f.size == 32


# ---------------------------------------------------------------------------
# _fit_image — the plain cover's contain-fit (never crops)
# ---------------------------------------------------------------------------

class TestFitImage:
    def test_contain_fit_letterboxes_without_cropping(self):
        img = Image.new("RGB", (100, 50), (10, 20, 30))
        out = ca._fit_image(img, 200, 200, fill=(0, 0, 0))
        assert out.size == (200, 200)
        # letterbox bars are the fill color; the source pixel survives somewhere in-frame
        assert out.getpixel((100, 100)) == (10, 20, 30)

    def test_crop_fit_when_no_fill_given(self):
        img = Image.new("RGB", (100, 50), (10, 20, 30))
        out = ca._fit_image(img, 60, 60)
        assert out.size == (60, 60)


# ---------------------------------------------------------------------------
# _scanlines — the --crt pass over the whole plain cover
# ---------------------------------------------------------------------------

class TestScanlines:
    def test_darkens_every_gap_th_row_only(self):
        canvas = Image.new("RGBA", (10, 10), (200, 200, 200, 255))
        ca._scanlines(canvas, gap=2, alpha=255, width=1)
        # row 0 gets hit, row 1 stays untouched
        assert canvas.getpixel((0, 0))[0] < 200
        assert canvas.getpixel((0, 1)) == (200, 200, 200, 255)

    def test_box_restricts_the_pass(self):
        canvas = Image.new("RGBA", (10, 10), (200, 200, 200, 255))
        ca._scanlines(canvas, gap=1, alpha=255, width=1, box=(0, 0, 5, 10))
        assert canvas.getpixel((0, 0))[0] < 200      # inside the box
        assert canvas.getpixel((9, 0)) == (200, 200, 200, 255)  # outside the box, untouched


# ---------------------------------------------------------------------------
# compose_frame_plain — the only surviving composer
# ---------------------------------------------------------------------------

class TestComposeFramePlain:
    def test_writes_4k_rgb_no_crop(self, tmp_path):
        art_png = tmp_path / "art.png"
        Image.new("RGB", (ca.art.COVER_W, ca.art.COVER_H), (180, 60, 160)).save(art_png)
        out = tmp_path / "cover.png"
        ca.compose_frame_plain(art_png, 1, "Ignored Title", [], out)
        im = Image.open(out)
        assert im.mode == "RGB"
        assert im.size == (ca.CANVAS_W, ca.CANVAS_H)

    def test_crt_lays_scanlines_over_the_image(self, tmp_path):
        art_png = tmp_path / "art.png"
        Image.new("RGB", (ca.art.COVER_W, ca.art.COVER_H), (50, 50, 50)).save(art_png)
        plain = tmp_path / "plain.png"
        crt = tmp_path / "crt.png"
        ca.compose_frame_plain(art_png, 1, "T", [], plain, crt=False)
        ca.compose_frame_plain(art_png, 1, "T", [], crt, crt=True)
        # the CRT pass darkens some rows, so the two renders must differ
        assert list(Image.open(plain).getdata()) != list(Image.open(crt).getdata())


# ---------------------------------------------------------------------------
# generate_art — no genre styling appended (removed with the framed looks)
# ---------------------------------------------------------------------------

class TestGenerateArt:
    def test_passes_the_prompt_through_unstyled(self, tmp_path, monkeypatch):
        captured = {}

        def fake_generate(prompt, out, seed, **kw):
            captured["prompt"] = prompt
            return out

        monkeypatch.setattr(ca.art, "generate", fake_generate)
        ca.generate_art("a scene", tmp_path / "a.png", 1)
        assert captured["prompt"] == "a scene"


# ---------------------------------------------------------------------------
# Module identity constants
# ---------------------------------------------------------------------------

class TestBrandConstants:
    def test_brand_name(self):
        assert ca.BRAND_NAME == "SUB WAVE TRACKS"

    def test_render_scale_is_two_for_4k(self):
        assert ca.RENDER_SCALE == 2
        assert ca.CANVAS_W == 1920 * 2
        assert ca.CANVAS_H == 1080 * 2

    def test_branding_palette_constants_survive(self):
        # branding.py (avatar/banner) imports these — must not disappear from under it
        for name in ("CARD", "INK", "RED", "CYAN", "FONT_DISPLAY", "FONT_HEAVY", "FONT_MONO"):
            assert hasattr(ca, name)
