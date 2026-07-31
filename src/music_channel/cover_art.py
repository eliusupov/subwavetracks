"""Cover art for a mix video — AI still, no frame (she IS the brand).

Runs under `.venv` (Pillow + the SDXL/FLUX pipeline from `art.py` are already there; no new
venv). Produces the looping background image for a mix video: the full girl illustration,
edge-to-edge, contain-fit so nothing is cropped. `--crt` lays CRT scanlines over the whole
image (vaporwave look). The retro box-art / vaporwave-neon-console / win98-media-player framed
looks that used to live here were removed (2026-07-31, over-engineering cleanup) — the pipeline
had already defaulted to the plain full-image cover since 2026-06-29.

Usage:
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/cover_art.py \
      --art-prompt "lone figure on a rain-slick rooftop, neon city below" \
      --title "Neon Reflections" --volume 1 --out output/<ts>/videos/vol1_cover.png \
      --seed 11 "output/<ts>/ace15/Inner Bloom [liquid_dnb_123].flac" ...
Prints `Wrote <path>` for the art still and the composed cover.
"""
import argparse
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image, ImageDraw, ImageFont

from music_channel import (
    art,
    cache_env,  # noqa: F401  pins HF cache to NVMe (import before model libs)
)

# Fonts kept only because branding.py (avatar/banner) still imports FONT_DISPLAY/FONT_HEAVY/
# FONT_MONO/_font/_fit_size from here — this module itself draws no text anymore.
ASSETS = Path(__file__).resolve().parents[2] / "assets" / "fonts"
FONT_DISPLAY = ASSETS / "Audiowide-Regular.ttf"
FONT_HEAVY = ASSETS / "Orbitron-Black.ttf"
FONT_MONO = ASSETS / "ShareTechMono-Regular.ttf"

# ---- fixed template identity — edit these to rebrand; not exposed as flags ----
BRAND_NAME = "SUB WAVE TRACKS"  # @subwavetracks — the channel handle/name
TAGLINE = "ATMOSPHERIC SOUND SERIES"

# Supersample factor: the cover is rendered at S x the base 1920x1080, so S=2 renders a native
# 3840x2160 (4K) still. 4K matters because YouTube tiers AUDIO quality by video resolution
# (4K -> better Opus tier).
RENDER_SCALE = 2
S = RENDER_SCALE

CANVAS_W, CANVAS_H = 1920 * S, 1080 * S

# Kept only because branding.py imports these for the avatar/banner palette.
CARD = (237, 231, 220)
INK = (27, 27, 30)
RED = (177, 45, 38)
CYAN = (28, 130, 161)


def _font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size)


def _fit_size(text: str, path: Path, max_w: int, start: int, min_size: int = 14 * S) -> int:
    """Largest font size <= start that keeps `text` within max_w (never below min_size)."""
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    size = start
    while size > min_size and probe.textlength(text, font=_font(path, size)) > max_w:
        size -= 2
    return size


def generate_art(prompt: str, out: Path, seed: int, *, engine: str = "flux",
                  allow_text: bool = False) -> Path:
    """Wide illustration still for the cover (delegates to art.py). No genre styling is
    appended — the scene/style lives in `prompt` itself (see craft-image-prompt)."""
    base_negative = art.NEGATIVE_CORE if allow_text else art.NEGATIVE
    return art.generate(
        prompt, out, seed,
        width=art.COVER_W, height=art.COVER_H,
        negative=base_negative,
        engine=engine,
    )


def _fit_image(img, w, h, fill=None):
    """Fit `img` to w x h. Default = crop-fit (bias up to keep faces). If `fill` is given,
    CONTAIN-fit instead: scale the whole image in and letterbox the remainder with `fill`, so
    nothing is cropped (the plain cover always passes `fill`, so nothing of her is ever cut)."""
    iw, ih = img.size
    if fill is not None:
        scale = min(w / iw, h / ih)
        nw, nh = round(iw * scale), round(ih * scale)
        canvas = Image.new("RGB", (w, h), fill)
        canvas.paste(img.resize((nw, nh), Image.Resampling.LANCZOS), ((w - nw) // 2, (h - nh) // 2))
        return canvas
    tar, ar = w / h, iw / ih
    if ar > tar:
        nw = round(ih * tar)
        img = img.crop(((iw - nw) // 2, 0, (iw - nw) // 2 + nw, ih))
    else:
        nh = round(iw / tar)
        top = max(0, (ih - nh) // 3)
        img = img.crop((0, top, iw, top + nh))
    return img.resize((w, h), Image.Resampling.LANCZOS)


def _scanlines(canvas, gap=4, alpha=42, box=None, width=1):
    """Dark CRT scanlines, a `width`-px line every `gap` px. `box`=(x0,y0,x1,y1) restricts the pass
    to a region, aligned to the global y-grid. Coarser gap + thicker width survives downscale (a
    1px/3px pattern aliases away at 720p); the picture uses a chunky pass so the CRT actually reads."""
    ov = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    x0, y0, x1, y1 = box if box else (0, 0, canvas.size[0], canvas.size[1])
    for y in range(y0 - (y0 % gap), y1, gap):
        if y >= y0:
            d.rectangle([x0, y, x1, y + width - 1], fill=(0, 0, 0, alpha))
    canvas.alpha_composite(ov)


def compose_frame_plain(art_path: Path, volume: int, title: str, tracks: list[Path], out: Path,
                        palette=None, tagline=TAGLINE, crt=False):
    """No frame at all — the cover IS the full girl image (she's the brand). 4K, contain-fit so
    nothing is cropped. `crt=True` lays the same coarse CRT scanline pass over the whole image
    (vaporwave look). volume/title/tracks/tagline ignored (no chrome to draw them on)."""
    w, h = 1920 * S, 1080 * S
    img = _fit_image(Image.open(art_path).convert("RGB"), w, h, fill=(0, 0, 0))
    if crt:
        canvas = img.convert("RGBA")
        _scanlines(canvas, gap=5 * S, alpha=69, width=1 * S)
        img = canvas.convert("RGB")
    img.save(out)
    print(f"Wrote {out}")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--art-prompt",
                    help="scene/character description (omit if --art is given)")
    ap.add_argument("--art", help="path to an already-rendered still to composite directly, skipping generation")
    ap.add_argument("--title", required=True, help="the mix's name (unused — no chrome to draw it on; kept for call-site compatibility)")
    ap.add_argument("--volume", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--engine", choices=sorted(art.ENGINES), default="flux")
    ap.add_argument("--allow-text", action="store_true",
                     help="drop 'text/watermark/logo/signature' from the negative prompt, "
                          "for renders that want legible text/branding to actually render")
    ap.add_argument("--crt", action="store_true",
                     help="lay CRT scanlines over the whole image (vaporwave look)")
    ap.add_argument("--tagline", default=TAGLINE, help="unused (no chrome); kept for call-site compatibility")
    ap.add_argument("tracks", nargs="+", help="mastered WAVs in play order (unused — no tracklist to draw)")
    args = ap.parse_args()
    if not args.art and not args.art_prompt:
        ap.error("either --art-prompt or --art is required")

    out = Path(args.out)
    if args.art:
        art_png = Path(args.art)
    else:
        seed = args.seed if args.seed is not None else random.randint(0, 2**31 - 1)
        art_png = out.with_name(out.stem + "_art.png")
        generate_art(args.art_prompt, art_png, seed, engine=args.engine, allow_text=args.allow_text)
    compose_frame_plain(art_png, args.volume, args.title, [Path(t) for t in args.tracks], out,
                        tagline=args.tagline, crt=args.crt)


if __name__ == "__main__":
    main()
