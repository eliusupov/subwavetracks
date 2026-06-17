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
ART_SIZE = 1024          # SDXL native square bucket
MARGIN, PAD = 40, 40     # outer dark margin / inner card padding
WIN_SIZE = 920           # the square art window inside the card

BG = (20, 19, 23)
CARD = (237, 231, 220)
INK = (27, 27, 30)
RED = (177, 45, 38)
CYAN = (28, 130, 161)

RETRO_STYLE = (
    ", 1990s anime movie poster illustration, painted retro sci-fi book cover art, "
    "cel-shaded character illustration, fine ink linework, dramatic cinematic lighting, "
    "muted vintage color grading, retro VHS box art aesthetic, illustrated, not photographic"
)
RETRO_NEGATIVE_ADD = ", photo, 3d render, glossy plastic, modern digital art, smooth airbrush"


def _roman(n: int) -> str:
    vals = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
            (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = []
    for v, sym in vals:
        while n >= v:
            out.append(sym)
            n -= v
    return "".join(out)


def _font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size)


def _fit_size(text: str, path: Path, max_w: int, start: int, min_size: int = 14) -> int:
    """Largest font size <= start that keeps `text` within max_w (never below min_size)."""
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    size = start
    while size > min_size and probe.textlength(text, font=_font(path, size)) > max_w:
        size -= 2
    return size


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


def generate_art(prompt: str, out: Path, seed: int) -> Path:
    """Square retro-illustration still for the frame's art window (delegates to art.py)."""
    return art.generate(
        prompt + RETRO_STYLE, out, seed,
        width=ART_SIZE, height=ART_SIZE,
        negative=art.NEGATIVE + RETRO_NEGATIVE_ADD,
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
    draw.rounded_rectangle(card, radius=32, fill=(*CARD, 255))

    win = (card[0] + PAD, card[1] + PAD, card[0] + PAD + WIN_SIZE, card[1] + PAD + WIN_SIZE)
    art_img = Image.open(art_path).convert("RGB").resize(
        (win[2] - win[0], win[3] - win[1]), Image.Resampling.LANCZOS)
    canvas.paste(art_img, (win[0], win[1]))
    draw.rectangle(win, outline=INK, width=5)

    # fictional catalog code under the art window (flavor only, no disclaimer text)
    draw.text((win[0], win[3] + 14), f"CAT. NO. DNB-{volume:03d}-S{volume}",
              font=_font(FONT_MONO, 22), fill=INK)

    # top-right brand wordmark
    brand_font = _font(FONT_HEAVY, 30)
    bw = draw.textlength(BRAND_NAME, font=brand_font)
    draw.text((card[2] - PAD - bw, card[1] + PAD - 6), BRAND_NAME, font=brand_font, fill=RED)

    # left-edge vertical tagline strip
    _paste_rotated_text(canvas, TAGLINE, _font(FONT_MONO, 26), RED, angle=90,
                        center=(card[0] + 24, (card[1] + card[3]) // 2))

    # big rotated title along the card's right edge
    title_budget = card[3] - card[1] - 2 * PAD
    title_size = _fit_size(BRAND_NAME, FONT_DISPLAY, title_budget, start=160, min_size=60)
    _paste_rotated_text(canvas, BRAND_NAME, _font(FONT_DISPLAY, title_size), CYAN, angle=90,
                        center=(card[2] - PAD - title_size // 2 - 10, (card[1] + card[3]) // 2))

    # tracklist column, between the art window and the rotated title
    col_x0 = win[2] + 50
    col_x1 = card[2] - PAD - title_size - 50
    col_w = col_x1 - col_x0

    draw.text((col_x0, win[1]), f"VOL. {volume:02d}", font=_font(FONT_HEAVY, 34), fill=RED)

    y = win[1] + 80
    row_h = max(40, (win[3] - 120 - y) // max(len(titles), 1))
    num_font = _font(FONT_HEAVY, 30)
    for i, name in enumerate(titles, start=1):
        label = name.lower()
        size = _fit_size(label, FONT_BODY, col_w - 90, start=30, min_size=16)
        draw.text((col_x0, y), _roman(i), font=num_font, fill=CYAN)
        draw.text((col_x0 + 90, y), label, font=_font(FONT_BODY, size), fill=INK)
        y += row_h

    draw.line((col_x0, y + 10, col_x1, y + 10), fill=INK, width=2)
    draw.text((col_x0, y + 24), _fmt(total), font=_font(FONT_HEAVY, 40), fill=CYAN)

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
    ap.add_argument("tracks", nargs="+", help="mastered WAVs in play order (same order as video.py)")
    args = ap.parse_args()

    out = Path(args.out)
    seed = args.seed if args.seed is not None else random.randint(0, 2**31 - 1)
    art_png = out.with_name(out.stem + "_art.png")
    generate_art(args.art_prompt, art_png, seed)
    compose_frame(art_png, args.volume, [Path(t) for t in args.tracks], out)


if __name__ == "__main__":
    main()
