"""Tests for src/music_channel/cover_art.py pure helpers.

Covers the colour math that keeps the retro frame legible (luma, contrast
adjustment, hue distance), the chamfer geometry, font fitting, and the
palette_from_image accent-derivation. No GPU — cover_art imports art.py (torch)
but nothing here triggers a model load.
"""
import sys
from pathlib import Path

import pytest
from PIL import Image

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from music_channel import cover_art as ca

# ---------------------------------------------------------------------------
# _luma
# ---------------------------------------------------------------------------

class TestLuma:
    def test_black_is_zero(self):
        assert ca._luma((0, 0, 0)) == 0.0

    def test_white_is_255(self):
        assert ca._luma((255, 255, 255)) == pytest.approx(255.0, abs=0.01)

    def test_green_weighted_highest(self):
        # Rec.709: green contributes more than red or blue
        assert ca._luma((0, 255, 0)) > ca._luma((255, 0, 0))
        assert ca._luma((0, 255, 0)) > ca._luma((0, 0, 255))

    def test_blue_weighted_lowest(self):
        assert ca._luma((0, 0, 255)) < ca._luma((255, 0, 0))


# ---------------------------------------------------------------------------
# _darken_for_white_text
# ---------------------------------------------------------------------------

class TestDarkenForWhiteText:
    def test_dark_color_unchanged(self):
        dark = (20, 20, 20)
        assert ca._darken_for_white_text(dark) == dark

    def test_bright_color_darkened(self):
        bright = (255, 255, 255)
        result = ca._darken_for_white_text(bright)
        assert ca._luma(result) <= 121  # at/below the max_luma target

    def test_result_within_max_luma(self):
        for color in [(255, 200, 50), (0, 255, 0), (200, 200, 255)]:
            result = ca._darken_for_white_text(color, max_luma=120.0)
            assert ca._luma(result) <= 121

    def test_preserves_hue_proportions(self):
        # scaling toward black keeps channel ratios
        result = ca._darken_for_white_text((200, 100, 50))
        assert result[0] > result[1] > result[2]


# ---------------------------------------------------------------------------
# _brighten
# ---------------------------------------------------------------------------

class TestBrighten:
    def test_bright_color_unchanged(self):
        bright = (240, 240, 240)
        assert ca._brighten(bright) == bright

    def test_dark_color_brightened(self):
        dark = (10, 10, 10)
        result = ca._brighten(dark, min_luma=160.0)
        assert ca._luma(result) >= 159

    def test_result_meets_min_luma(self):
        for color in [(20, 20, 20), (100, 0, 0), (0, 0, 80)]:
            result = ca._brighten(color, min_luma=160.0)
            assert ca._luma(result) >= 159


# ---------------------------------------------------------------------------
# _hue_dist
# ---------------------------------------------------------------------------

class TestHueDist:
    def test_same_hue_zero(self):
        assert ca._hue_dist(0.5, 0.5) == 0.0

    def test_wraps_around_circle(self):
        # 0.95 and 0.05 are 0.1 apart on the circle, not 0.9
        assert ca._hue_dist(0.95, 0.05) == pytest.approx(0.1, abs=1e-9)

    def test_max_distance_is_half(self):
        assert ca._hue_dist(0.0, 0.5) == pytest.approx(0.5)

    def test_symmetric(self):
        assert ca._hue_dist(0.2, 0.7) == ca._hue_dist(0.7, 0.2)


# ---------------------------------------------------------------------------
# _chamfered_rect
# ---------------------------------------------------------------------------

class TestChamferedRect:
    def test_returns_eight_points(self):
        poly = ca._chamfered_rect((0, 0, 100, 100), cut=10)
        assert len(poly) == 8

    def test_all_points_within_box(self):
        poly = ca._chamfered_rect((0, 0, 100, 100), cut=10)
        for x, y in poly:
            assert 0 <= x <= 100
            assert 0 <= y <= 100

    def test_corners_are_cut(self):
        # No exact corner (0,0) should appear — it's chamfered
        poly = ca._chamfered_rect((0, 0, 100, 100), cut=10)
        assert (0, 0) not in poly
        assert (100, 100) not in poly

    def test_cut_size_respected(self):
        poly = ca._chamfered_rect((0, 0, 100, 100), cut=10)
        # top edge starts at x = 0 + cut = 10
        assert (10, 0) in poly
        assert (90, 0) in poly


# ---------------------------------------------------------------------------
# _fit_size
# ---------------------------------------------------------------------------

class TestFitSize:
    def test_returns_start_when_text_fits(self):
        # a very wide budget keeps the starting size
        size = ca._fit_size("hi", ca.FONT_BODY, max_w=10000, start=40 * ca.S)
        assert size == 40 * ca.S

    def test_shrinks_when_text_too_wide(self):
        # a tiny budget forces shrink below start
        size = ca._fit_size("a very long title that will not fit",
                            ca.FONT_BODY, max_w=50, start=40 * ca.S)
        assert size < 40 * ca.S

    def test_never_below_min_size(self):
        size = ca._fit_size("x" * 200, ca.FONT_BODY, max_w=1,
                            start=40 * ca.S, min_size=14 * ca.S)
        assert size >= 14 * ca.S


# ---------------------------------------------------------------------------
# palette_from_image
# ---------------------------------------------------------------------------

class TestPaletteFromImage:
    def _solid(self, tmp_path, rgb, name="art.png"):
        p = tmp_path / name
        Image.new("RGB", (64, 64), rgb).save(p)
        return p

    def test_returns_all_role_keys(self, tmp_path):
        img = self._solid(tmp_path, (180, 40, 40))
        pal = ca.palette_from_image(img)
        for key in ("card", "ink", "bg", "blue", "red", "yellow"):
            assert key in pal

    def test_card_ink_bg_inherited_from_base(self, tmp_path):
        img = self._solid(tmp_path, (40, 120, 200))
        pal = ca.palette_from_image(img)
        assert pal["card"] == ca.STATIC_PALETTE["card"]
        assert pal["ink"] == ca.STATIC_PALETTE["ink"]
        assert pal["bg"] == ca.STATIC_PALETTE["bg"]

    def test_accents_are_rgb_tuples(self, tmp_path):
        img = self._solid(tmp_path, (200, 100, 30))
        pal = ca.palette_from_image(img)
        for role in ("blue", "red", "yellow"):
            assert isinstance(pal[role], tuple)
            assert len(pal[role]) == 3
            assert all(0 <= c <= 255 for c in pal[role])

    def test_blue_red_legible_for_white_text(self, tmp_path):
        # blue/red roles are panel fills behind white text → must be dark enough
        img = self._solid(tmp_path, (255, 240, 50))  # bright yellow art
        pal = ca.palette_from_image(img)
        assert ca._luma(pal["blue"]) <= 121
        assert ca._luma(pal["red"]) <= 121

    def test_yellow_bright_enough_for_hazard_stripe(self, tmp_path):
        img = self._solid(tmp_path, (10, 10, 40))  # dark art
        pal = ca.palette_from_image(img)
        assert ca._luma(pal["yellow"]) >= 159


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

    def test_static_palette_has_all_roles(self):
        for key in ("card", "ink", "bg", "blue", "red", "yellow"):
            assert key in ca.STATIC_PALETTE


# ---------------------------------------------------------------------------
# vaporwave frame — style registry & palette
# ---------------------------------------------------------------------------

class TestVaporwaveRegistry:
    def test_both_styles_registered(self):
        assert set(ca.STYLE_PROMPTS) == {"boxart", "vaporwave", "win98"}
        assert set(ca.STYLE_COMPOSERS) == {"boxart", "vaporwave", "win98", "plain"}

    def test_composers_point_at_right_functions(self):
        assert ca.STYLE_COMPOSERS["boxart"] is ca.compose_frame
        assert ca.STYLE_COMPOSERS["vaporwave"] is ca.compose_frame_vaporwave

    def test_every_variation_has_all_roles(self):
        assert len(ca.VAPOR_PALETTES) >= 3
        assert ca.VAPOR_PALETTE in ca.VAPOR_PALETTES.values()
        for pal in ca.VAPOR_PALETTES.values():
            for key in ("bg", "ink", "primary", "secondary", "warm", "chrome_glow"):
                assert len(pal[key]) == 3
            assert len(pal["sun"]) >= 2  # gradient stops

    def test_vapor_fonts_exist(self):
        assert ca.FONT_NEON.exists()
        assert ca.FONT_TERM.exists()


# ---------------------------------------------------------------------------
# vaporwave drawing helpers (pure, no GPU)
# ---------------------------------------------------------------------------

class TestVaporHelpers:
    def test_vgradient_hits_endpoints(self):
        g = ca._vgradient(4, 100, [(0.0, (0, 0, 0)), (1.0, (255, 255, 255))])
        assert g.size == (4, 100)
        assert g.getpixel((0, 0)) == (0, 0, 0)
        assert g.getpixel((0, 99)) == (255, 255, 255)

    def test_sun_is_rgba_square_with_transparency(self):
        sun = ca._vapor_sun(60, ca.VAPOR_PALETTE["sun"])
        assert sun.size == (60, 60) and sun.mode == "RGBA"
        # corners outside the disc are transparent
        assert sun.getpixel((0, 0))[3] == 0

    def test_grid_is_full_canvas_rgba(self):
        layer = ca._vapor_grid(200, 120, 80, (66, 232, 245, 200), spacing=20)
        assert layer.size == (200, 120) and layer.mode == "RGBA"

    def test_neon_layer_returns_layer_and_positive_pad(self):
        layer, pad = ca._neon_layer("HI", ca._font(ca.FONT_NEON, 40), (255, 72, 180), blur=6)
        assert layer.mode == "RGBA" and pad > 0

    def test_chrome_layer_returns_layer_and_positive_pad(self):
        layer, pad = ca._chrome_layer("HI", ca._font(ca.FONT_DISPLAY, 40), (130, 214, 255), blur=6)
        assert layer.mode == "RGBA" and pad > 0


# ---------------------------------------------------------------------------
# generate_art style selection & end-to-end vaporwave compose
# ---------------------------------------------------------------------------

class TestVaporAdaptivePalette:
    def _solid(self, tmp_path, rgb):
        p = tmp_path / "art.png"
        Image.new("RGB", (64, 64), rgb).save(p)
        return p

    def test_neonize_boosts_sat_and_value(self):
        import colorsys
        out = ca._neonize((80, 60, 70))  # dull, dark
        h, s, v = colorsys.rgb_to_hsv(*[c / 255 for c in out])
        assert s >= 0.58 and v >= 0.91  # boosted to near-neon (allowing 8-bit rounding)

    def test_keeps_base_and_returns_all_roles(self, tmp_path):
        pal = ca.vapor_palette_from_image(self._solid(tmp_path, (40, 200, 180)),
                                          base=ca.VAPOR_PALETTES["ice"])
        for key in ("bg", "ink", "primary", "secondary", "warm", "chrome_glow", "sun"):
            assert key in pal
        # base (non-adaptive) parts are preserved
        assert pal["bg"] == ca.VAPOR_PALETTES["ice"]["bg"]
        assert pal["sun"] == ca.VAPOR_PALETTES["ice"]["sun"]

    def test_primary_tracks_image_hue(self, tmp_path):
        import colorsys
        # a teal-dominant image -> primary accent should land in the cyan/green hue band
        pal = ca.vapor_palette_from_image(self._solid(tmp_path, (30, 210, 190)))
        h, _, _ = colorsys.rgb_to_hsv(*[c / 255 for c in pal["primary"]])
        assert 0.40 <= h <= 0.60  # cyan-ish


class TestVaporGenerateAndCompose:
    def test_style_picks_prompt_suffix(self, tmp_path, monkeypatch):
        captured = {}

        def fake_generate(prompt, out, seed, **kw):
            captured["prompt"], captured["negative"] = prompt, kw.get("negative", "")
            return out

        monkeypatch.setattr(ca.art, "generate", fake_generate)
        ca.generate_art("a scene", tmp_path / "a.png", 1, style="vaporwave")
        assert ca.VAPOR_STYLE in captured["prompt"]
        assert ca.RETRO_STYLE not in captured["prompt"]

    def test_compose_vaporwave_writes_4k_rgb(self, tmp_path, monkeypatch):
        art_png = tmp_path / "art.png"
        Image.new("RGB", (ca.art.COVER_W, ca.art.COVER_H), (180, 60, 160)).save(art_png)
        monkeypatch.setattr(ca, "_ffprobe", lambda: "ffprobe")
        monkeypatch.setattr(ca, "_duration", lambda fp, t: 195.0)
        monkeypatch.setattr(ca, "_title", lambda t: Path(t).stem)
        tracks = [tmp_path / f"T{i} [vaporwave_{i}].wav" for i in range(6)]
        out = tmp_path / "vapor.png"
        ca.compose_frame_vaporwave(art_png, 1, "Sunset Memories", tracks, out)
        im = Image.open(out)
        assert im.mode == "RGB"
        assert im.size == (ca.CANVAS_W, ca.CANVAS_H)
