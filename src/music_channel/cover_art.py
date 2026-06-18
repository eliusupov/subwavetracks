"""Retro box-art cover frame — AI art + tracklist composited into one template.

Runs under `.venv` (Pillow + the SDXL pipeline from `art.py` are already there;
no new venv). Produces the looping background image for a mix video: a fixed
90s/80s game-box-style FRAME (card, brand wordmark, vertical tagline, big
rotated title) wraps a per-video square AI illustration and that video's own
tracklist + total runtime. The frame template (layout/fonts/colors/brand text)
stays identical across videos on purpose — only the art and the track data
change. To rebrand, edit BRAND_NAME / TAGLINE below; every future video then
inherits the change for free.

Usage:
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/cover_art.py \
      --art-prompt "lone figure on a rain-slick rooftop, neon city below" \
      --volume 1 --out output/<ts>/videos/vol1_cover.png --seed 11 \
      "output/<ts>/sa3/Inner Bloom [liquid_dnb_123].wav" ...
Prints `Wrote <path>` for the art still and the composed frame.
"""
import argparse
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from music_channel import cache_env  # noqa: F401  pins HF cache to NVMe (import before model libs)
from music_channel import art
from music_channel.video import CROSSFADE_SEC, _duration, _ffprobe, _fmt, _title

from PIL import Image, ImageDraw, ImageFont

ASSETS = Path(__file__).resolve().parents[2] / "assets" / "fonts"
FONT_DISPLAY = ASSETS / "Audiowide-Regular.ttf"   # big rotated title
FONT_HEAVY = ASSETS / "Orbitron-Black.ttf"        # brand wordmark / volume / numerals / runtime
FONT_BODY = ASSETS / "Orbitron-Bold.ttf"          # track titles
FONT_MONO = ASSETS / "ShareTechMono-Regular.ttf"  # tagline / catalog code

# ---- fixed template identity — edit these to rebrand; not exposed as flags ----
BRAND_NAME = "SUB WAVE TRACKS"  # @subwavetracks — the channel handle/name
TAGLINE = "ATMOSPHERIC SOUND SERIES"

CANVAS_W, CANVAS_H = 1920, 1080
ART_SIZE = 1024          # native square bucket for both art.py engines (flux/sdxl)
MARGIN, PAD = 40, 40     # outer dark margin / inner card padding
WIN_SIZE = 920           # the square art window inside the card

BG = (20, 19, 23)
CARD = (237, 231, 220)
INK = (27, 27, 30)
RED = (177, 45, 38)
CYAN = (28, 130, 161)

# Frame-only palette (distinct from CARD/INK/RED/CYAN above, which branding.py
# also imports for the avatar/banner — keep those untouched). White-plating /
# cobalt-blue / red / sparing-yellow accents, a mobile-suit-UI-influenced take
# rather than the cream/cyan box-art look, so the video frame reads as its own
# distinct identity.
FRAME_CARD = (240, 241, 238)
FRAME_INK = (28, 31, 38)
FRAME_BLUE = (41, 92, 163)
FRAME_RED = (188, 44, 36)
FRAME_YELLOW = (227, 174, 41)
CHAMFER = 46  # corner-cut size giving the card its paneled, non-rounded silhouette

RETRO_STYLE = (
    ", 90s anime poster illustration influence, cel-shaded character art, fine ink linework, "
    "bright airy lighting, light cream and white tones, warm rust-orange accents, "
    "faded weathered paper texture, slightly scuffed and worn, retro VHS box art aesthetic, "
    "illustrated, not photographic"
)
RETRO_NEGATIVE_ADD = (
    ", photo, 3d render, glossy plastic, modern digital art, smooth airbrush, "
    "purple, violet, magenta, dark moody lighting, neon purple glow"
)


def _font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size)


def _fit_size(text: str, path: Path, max_w: int, start: int, min_size: int = 14) -> int:
    """Largest font size <= start that keeps `text` within max_w (never below min_size)."""
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    size = start
    while size > min_size and probe.textlength(text, font=_font(path, size)) > max_w:
        size -= 2
    return size


def _chamfered_rect(box: tuple, cut: int) -> list[tuple[int, int]]:
    """Octagon-ish polygon: box with each corner cut at 45deg by `cut` px."""
    x0, y0, x1, y1 = box
    return [
        (x0 + cut, y0), (x1 - cut, y0), (x1, y0 + cut),
        (x1, y1 - cut), (x1 - cut, y1), (x0 + cut, y1),
        (x0, y1 - cut), (x0, y0 + cut),
    ]


def _corner_brackets(draw: ImageDraw.ImageDraw, box: tuple, length: int = 28,
                      width: int = 4, gap: int = 10, color: tuple = FRAME_BLUE) -> None:
    """Small HUD-style viewfinder corner marks just outside `box`."""
    x0, y0, x1, y1 = box
    corners = [
        ((x0 - gap, y0 - gap), (1, 0), (0, 1)),    # top-left
        ((x1 + gap, y0 - gap), (-1, 0), (0, 1)),   # top-right
        ((x0 - gap, y1 + gap), (1, 0), (0, -1)),   # bottom-left
        ((x1 + gap, y1 + gap), (-1, 0), (0, -1)),  # bottom-right
    ]
    for (cx, cy), (dx, _), (_, dy) in corners:
        draw.line([(cx, cy), (cx + dx * length, cy)], fill=color, width=width)
        draw.line([(cx, cy), (cx, cy + dy * length)], fill=color, width=width)


def _rivets(draw: ImageDraw.ImageDraw, poly: list[tuple[int, int]], r: int = 4) -> None:
    """Small bolt-head dots at each chamfer vertex -- a mobile-suit-panel greeble detail."""
    for x, y in poly:
        draw.ellipse((x - r, y - r, x + r, y + r), fill=FRAME_INK)


def _panel_label(draw: ImageDraw.ImageDraw, x: int, y: int, text: str,
                  font: ImageFont.FreeTypeFont, panel_color: tuple,
                  text_color: tuple = (245, 245, 245), pad: int = 10,
                  chamfer: int = 8, align: str = "left") -> tuple:
    """A small colored HUD readout panel (chamfered, like a mecha data plate) behind `text`."""
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    if align == "right":
        box = (x - tw - 2 * pad, y - pad, x, y + th + pad)
        tx = x - tw - pad - bbox[0]
    else:
        box = (x, y - pad, x + tw + 2 * pad, y + th + pad)
        tx = x + pad - bbox[0]
    ty = y - bbox[1]
    draw.polygon(_chamfered_rect(box, chamfer), fill=panel_color)
    draw.text((tx, ty), text, font=font, fill=text_color)
    return box


def _hazard_strip(canvas: Image.Image, box: tuple, stripe_w: int = 16) -> None:
    """Diagonal yellow/dark caution-tape strip, clipped to `box` -- mecha warning-panel flavor."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    tile = Image.new("RGB", (w, h), FRAME_INK)
    td = ImageDraw.Draw(tile)
    period = stripe_w * 2
    for i in range(-1, (w + h) // period + 2):
        off = i * period - h
        td.polygon([(off, h), (off + stripe_w, h), (off + stripe_w + h, 0), (off + h, 0)],
                   fill=FRAME_YELLOW)
    canvas.paste(tile, (x0, y0))


def _paste_rotated_text(canvas: Image.Image, text: str, font: ImageFont.FreeTypeFont,
                         fill: tuple, angle: float, center: tuple[int, int]) -> None:
    """Render `text` on its own layer, rotate it, and paste centered at `center`."""
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    bbox = probe.textbbox((0, 0), text, font=font)
    w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    layer = Image.new("RGBA", (w + 20, h + 20), (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((10 - bbox[0], 10 - bbox[1]), text, font=font, fill=fill)
    rotated = layer.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)
    x, y = center[0] - rotated.width // 2, center[1] - rotated.height // 2
    canvas.alpha_composite(rotated, (x, y))


def generate_art(prompt: str, out: Path, seed: int, *, engine: str = "flux") -> Path:
    """Square retro-illustration still for the frame's art window (delegates to art.py)."""
    return art.generate(
        prompt + RETRO_STYLE, out, seed,
        width=ART_SIZE, height=ART_SIZE,
        negative=art.NEGATIVE + RETRO_NEGATIVE_ADD,
        engine=engine,
    )


def compose_frame(art_path: Path, volume: int, tracks: list[Path], out: Path) -> Path:
    """Wrap the art still + this video's tracklist in the fixed retro frame template."""
    fp = _ffprobe()
    titles = [_title(t) for t in tracks]
    # mirrors video.py's compile_video: each crossfade trims one overlap from the total
    total = sum(_duration(fp, t) for t in tracks) - max(0, len(tracks) - 1) * CROSSFADE_SEC

    canvas = Image.new("RGBA", (CANVAS_W, CANVAS_H), (*BG, 255))
    draw = ImageDraw.Draw(canvas)

    card = (MARGIN, MARGIN, CANVAS_W - MARGIN, CANVAS_H - MARGIN)
    card_poly = _chamfered_rect(card, CHAMFER)
    draw.polygon(card_poly, fill=(*FRAME_CARD, 255))
    draw.line(card_poly + [card_poly[0]], fill=FRAME_BLUE, width=4)
    inset = 14
    inner_poly = _chamfered_rect(
        (card[0] + inset, card[1] + inset, card[2] - inset, card[3] - inset), CHAMFER - inset)
    draw.line(inner_poly + [inner_poly[0]], fill=FRAME_RED, width=2)
    _rivets(draw, card_poly)

    win = (card[0] + PAD, card[1] + PAD, card[0] + PAD + WIN_SIZE, card[1] + PAD + WIN_SIZE)
    art_img = Image.open(art_path).convert("RGB").resize(
        (win[2] - win[0], win[3] - win[1]), Image.Resampling.LANCZOS)
    canvas.paste(art_img, (win[0], win[1]))
    draw.rectangle(win, outline=FRAME_INK, width=5)
    _corner_brackets(draw, win)

    # diagonal caution-stripe strip under the art window -- mecha warning-panel flavor
    _hazard_strip(canvas, (win[0], win[3] + 10, win[0] + 220, win[3] + 28))

    # fictional catalog code under the art window (flavor only, no disclaimer text)
    draw.text((win[0] + 240, win[3] + 14), f"CAT. NO. DNB-{volume:03d}-S{volume}",
              font=_font(FONT_MONO, 22), fill=FRAME_INK)

    # top-right brand wordmark on a colored HUD data-plate panel
    brand_font = _font(FONT_HEAVY, 30)
    _panel_label(draw, card[2] - PAD, card[1] + PAD - 6, BRAND_NAME, brand_font,
                 panel_color=FRAME_RED, align="right")

    # left-edge vertical tagline strip
    _paste_rotated_text(canvas, TAGLINE, _font(FONT_MONO, 26), FRAME_BLUE, angle=90,
                        center=(card[0] + 24, (card[1] + card[3]) // 2))

    # big rotated title along the card's right edge
    title_budget = card[3] - card[1] - 2 * PAD
    title_size = _fit_size(BRAND_NAME, FONT_DISPLAY, title_budget, start=160, min_size=60)
    _paste_rotated_text(canvas, BRAND_NAME, _font(FONT_DISPLAY, title_size), FRAME_BLUE, angle=90,
                        center=(card[2] - PAD - title_size // 2 - 10, (card[1] + card[3]) // 2))

    # tracklist column, between the art window and the rotated title
    col_x0 = win[2] + 50
    col_x1 = card[2] - PAD - title_size - 50
    col_w = col_x1 - col_x0

    _panel_label(draw, col_x0, win[1], f"VOL. {volume:02d}", _font(FONT_HEAVY, 34),
                 panel_color=FRAME_BLUE, align="left")

    y = win[1] + 80
    row_h = max(40, (win[3] - 120 - y) // max(len(titles), 1))
    num_font = _font(FONT_HEAVY, 30)
    for i, name in enumerate(titles, start=1):
        label = name.lower()
        size = _fit_size(label, FONT_BODY, col_w - 90, start=30, min_size=16)
        draw.text((col_x0, y), f"{i}.", font=num_font, fill=FRAME_BLUE)
        draw.text((col_x0 + 90, y), label, font=_font(FONT_BODY, size), fill=FRAME_INK)
        y += row_h

    draw.line((col_x0, y + 10, col_x1, y + 10), fill=FRAME_INK, width=2)
    draw.text((col_x0, y + 24), _fmt(total), font=_font(FONT_HEAVY, 40), fill=FRAME_BLUE)

    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out)
    print(f"Wrote {out}")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--art-prompt", required=True,
                    help="scene/character description; retro-illustration style is added automatically")
    ap.add_argument("--volume", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--engine", choices=sorted(art.ENGINES), default="flux")
    ap.add_argument("tracks", nargs="+", help="mastered WAVs in play order (same order as video.py)")
    args = ap.parse_args()

    out = Path(args.out)
    seed = args.seed if args.seed is not None else random.randint(0, 2**31 - 1)
    art_png = out.with_name(out.stem + "_art.png")
    generate_art(args.art_prompt, art_png, seed, engine=args.engine)
    compose_frame(art_png, args.volume, [Path(t) for t in args.tracks], out)


if __name__ == "__main__":
    main()
