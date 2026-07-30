"""Channel identity assets — avatar (profile pic) + banner, retro 80s/90s style.

Pure Pillow, no SDXL: diffusion models render text badly, and a channel
identity needs crisp, exact letters, so these are drawn/composited directly.
Reuses `cover_art.py`'s "house" palette/fonts for one consistent look across
video covers, the avatar, and the banner. Unlike `cover_art.py` (one cover
per video), this is one-time channel setup — re-run only to tweak.

Usage:
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/branding.py \
      --kind avatar --style house --text SWT --out assets/branding/avatar_house.png
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/branding.py \
      --kind banner --style sunset --out assets/branding/banner_sunset.png
Prints `Wrote <path>`.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402

from music_channel.cover_art import (  # noqa: E402
    CARD,
    CYAN,
    FONT_DISPLAY,
    FONT_HEAVY,
    FONT_MONO,
    INK,
    RED,
    _fit_size,
    _font,
)

AVATAR_SIZE = 1024
BANNER_W, BANNER_H = 2560, 1440
# YouTube crops the banner differently per device; only this centered zone is
# guaranteed visible everywhere, so brand text/logo must stay inside it.
SAFE_W, SAFE_H = 1546, 423

PURPLE_TOP = (35, 16, 64)
ORANGE_HORIZON = (255, 145, 60)
SUN = (255, 214, 110)
GLOW = (15, 6, 28)


def _vgrad(w: int, h: int, top: tuple, bottom: tuple) -> Image.Image:
    col = Image.new("RGB", (1, h))
    for y in range(h):
        t = y / max(h - 1, 1)
        col.putpixel((0, y), tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    return col.resize((w, h))


def _horizon(canvas: Image.Image, cx: int, cy: int, r: int, w: int, h: int) -> None:
    """Synthwave sun + receding perspective grid, drawn onto `canvas`."""
    draw = ImageDraw.Draw(canvas, "RGBA")
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=SUN)
    for i, y in enumerate(range(cy, h, max(h // 28, 18))):
        alpha = max(0, 200 - i * 20)
        draw.line((0, y, w, y), fill=(*GLOW, alpha), width=2)
    for x in range(0, w + 1, max(w // 12, 1)):
        draw.line((cx, cy, x, h), fill=(*GLOW, 120), width=2)


def _chrome_text(canvas: Image.Image, text: str, font: ImageFont.FreeTypeFont,
                  center: tuple[int, int], top: tuple, bottom: tuple, glow: tuple) -> None:
    """Gradient-filled letters with a soft dark glow behind, centered at `center`."""
    w, h = canvas.size
    probe = ImageDraw.Draw(canvas)
    bbox = probe.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x, y = center[0] - tw // 2 - bbox[0], center[1] - th // 2 - bbox[1]

    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).text((x, y), text, font=font, fill=255)

    halo = mask.filter(ImageFilter.GaussianBlur(max(w, h) // 90))
    canvas.paste(Image.new("RGB", (w, h), glow), (0, 0), halo)
    canvas.paste(_vgrad(w, h, top, bottom), (0, 0), mask)


def _centered(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont,
              cx: int, cy: int, fill: tuple) -> None:
    bbox = draw.textbbox((0, 0), text, font=font)
    x = cx - (bbox[2] - bbox[0]) // 2 - bbox[0]
    y = cy - (bbox[3] - bbox[1]) // 2 - bbox[1]
    draw.text((x, y), text, font=font, fill=fill)


def generate_avatar(text: str, style: str, out: Path) -> Path:
    size = AVATAR_SIZE
    if style == "sunset":
        canvas = _vgrad(size, size, PURPLE_TOP, ORANGE_HORIZON).convert("RGB")
        _horizon(canvas, size // 2, int(size * 0.6), int(size * 0.32), size, size)
        font = _font(FONT_DISPLAY, _fit_size(text, FONT_DISPLAY, size * 0.62, start=380))
        _chrome_text(canvas, text, font, (size // 2, size // 2),
                    (255, 255, 255), (255, 175, 210), GLOW)
    else:  # house
        canvas = Image.new("RGB", (size, size), CARD)
        draw = ImageDraw.Draw(canvas)
        m = 36
        draw.ellipse((m, m, size - m, size - m), outline=INK, width=10)
        draw.ellipse((m + 22, m + 22, size - m - 22, size - m - 22), outline=RED, width=4)
        font = _font(FONT_HEAVY, _fit_size(text, FONT_HEAVY, size * 0.58, start=420))
        _centered(draw, text, font, size // 2, size // 2, CYAN)

    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)
    print(f"Wrote {out}")
    return out


def generate_banner(brand: str, tagline: str, style: str, out: Path) -> Path:
    w, h = BANNER_W, BANNER_H
    cx, cy = w // 2, h // 2

    if style == "sunset":
        canvas = _vgrad(w, h, PURPLE_TOP, ORANGE_HORIZON).convert("RGB")
        _horizon(canvas, cx, int(h * 0.62), int(h * 0.5), w, h)
        title_font = _font(FONT_DISPLAY, _fit_size(brand, FONT_DISPLAY, SAFE_W * 0.95, start=180))
        _chrome_text(canvas, brand, title_font, (cx, cy - 40),
                    (255, 255, 255), (255, 175, 210), GLOW)
        draw = ImageDraw.Draw(canvas)
        tag_font = _font(FONT_MONO, _fit_size(tagline, FONT_MONO, SAFE_W * 0.8, start=44))
        _centered(draw, tagline, tag_font, cx, cy + 80, (255, 235, 245))
    else:  # house
        canvas = Image.new("RGB", (w, h), CARD)
        draw = ImageDraw.Draw(canvas)
        draw.line((0, cy - SAFE_H // 2 - 18, w, cy - SAFE_H // 2 - 18), fill=INK, width=3)
        draw.line((0, cy + SAFE_H // 2 + 18, w, cy + SAFE_H // 2 + 18), fill=INK, width=3)
        title_font = _font(FONT_DISPLAY, _fit_size(brand, FONT_DISPLAY, SAFE_W * 0.95, start=170))
        _centered(draw, brand, title_font, cx, cy - 100, CYAN)
        tag_font = _font(FONT_MONO, _fit_size(tagline, FONT_MONO, SAFE_W * 0.8, start=42))
        _centered(draw, tagline, tag_font, cx, cy + 90, RED)

    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)
    print(f"Wrote {out}")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", choices=["avatar", "banner"], required=True)
    ap.add_argument("--style", choices=["house", "sunset"], default="house")
    ap.add_argument("--text", default="SWT", help="avatar monogram text")
    ap.add_argument("--brand", default="SUB WAVE TRACKS", help="banner wordmark")
    ap.add_argument("--tagline", default="ATMOSPHERIC SOUND SERIES", help="banner tagline")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out)
    if args.kind == "avatar":
        generate_avatar(args.text.upper(), args.style, out)
    else:
        generate_banner(args.brand.upper(), args.tagline.upper(), args.style, out)


if __name__ == "__main__":
    main()
