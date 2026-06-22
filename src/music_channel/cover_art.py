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
      --title "Neon Reflections" --volume 1 --out output/<ts>/videos/vol1_cover.png \
      --seed 11 "output/<ts>/sa3/Inner Bloom [liquid_dnb_123].wav" ...
Prints `Wrote <path>` for the art still and the composed frame.
"""
import argparse
import colorsys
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

# Supersample factor: the whole frame (geometry, fonts, line widths) is drawn at S x the
# base 1920x1080 layout, so S=2 renders a native 3840x2160 (4K) frame with crisp text/panels
# AND uses the full-resolution art still instead of downscaling it to a ~1248px window. Every
# pixel literal below and in the helpers is scaled by S; bump to 1 for the old 1080p frame.
# 4K matters because YouTube tiers AUDIO quality by video resolution (4K -> better Opus tier).
RENDER_SCALE = 2
S = RENDER_SCALE

CANVAS_W, CANVAS_H = 1920 * S, 1080 * S
MARGIN, PAD = 40 * S, 40 * S     # outer dark margin / inner card padding
# The art window is WIDE -- ~65% of the canvas width (1248/1920 = 0.65) and the full inner
# card height. The illustration is rendered at the matching aspect (art.COVER_W x COVER_H,
# 1.357) so it fills the window with no crop. The tracklist + rotated title compress into
# the remaining ~35% on the right.
WIN_W, WIN_H = 1248 * S, 920 * S

BG = (0, 0, 0)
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
CHAMFER = 46 * S  # corner-cut size giving the card its paneled, non-rounded silhouette

# The frame's colors as a role->RGB dict. The card (light) and ink (dark text) stay fixed so
# the tracklist is always legible; only the three ACCENTS (blue/red/yellow roles) are made
# adaptive to the cover art — see palette_from_image. STATIC_PALETTE reproduces the original
# hardcoded look (used by --static-frame).
STATIC_PALETTE = {
    "card": FRAME_CARD, "ink": FRAME_INK, "bg": BG,
    "blue": FRAME_BLUE, "red": FRAME_RED, "yellow": FRAME_YELLOW,
}


def _luma(rgb: tuple) -> float:
    r, g, b = rgb
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _darken_for_white_text(rgb: tuple, max_luma: float = 120.0) -> tuple:
    """Scale a color toward black until white text reads on it (accents used as panel fills)."""
    l = _luma(rgb)
    if l <= max_luma:
        return rgb
    f = max_luma / l
    return tuple(int(c * f) for c in rgb)


def _brighten(rgb: tuple, min_luma: float = 160.0) -> tuple:
    """Blend a color toward white until it's bright enough to read against dark ink (hazard stripe)."""
    l = _luma(rgb)
    if l >= min_luma:
        return rgb
    f = (min_luma - l) / (255 - l) if l < 255 else 0.0
    return tuple(int(c + (255 - c) * f) for c in rgb)


def _hue_dist(a: float, b: float) -> float:
    """Circular distance between two hues in [0,1)."""
    d = abs(a - b)
    return min(d, 1 - d)


def palette_from_image(art_path: Path, *, base: dict = STATIC_PALETTE) -> dict:
    """Derive an accents-only frame palette from the cover art so the frame harmonizes with it.

    Quantizes the image to a handful of colors, keeps the vivid ones (drops near black/white/
    gray), and picks three hue-separated accents ranked by frequency x saturation. The first two
    map to the blue/red roles (panel fills behind white text -> darkened for contrast); the
    third maps to the yellow role (hazard stripe vs dark ink -> brightened). Card/ink/bg are
    inherited from `base` unchanged, so the tracklist text stays legible on every image.
    """
    img = Image.open(art_path).convert("RGB")
    img.thumbnail((200, 200))
    quant = img.quantize(colors=8, method=Image.Quantize.MEDIANCUT)
    flat = quant.getpalette()
    cand = []  # (count, rgb, hue, sat, val)
    for count, idx in quant.getcolors() or []:
        r, g, b = flat[idx * 3:idx * 3 + 3]
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        cand.append((count, (r, g, b), h, s, v))

    vivid = [c for c in cand if c[3] >= 0.25 and 0.20 <= c[4] <= 0.98] or cand
    vivid.sort(key=lambda c: -(c[0] * (0.3 + c[3])))

    chosen: list = []
    for c in vivid:
        if all(_hue_dist(c[2], o[2]) > 0.12 for o in chosen):
            chosen.append(c)
        if len(chosen) == 3:
            break
    while len(chosen) < 3 and vivid:        # pad if the art is near-monochrome
        chosen.append(vivid[len(chosen) % len(vivid)])
    if not chosen:                          # totally empty/unreadable -> keep the static look
        return dict(base)

    accents = [c[1] for c in chosen]
    pal = dict(base)
    pal["blue"] = _darken_for_white_text(accents[0])
    pal["red"] = _darken_for_white_text(accents[1])
    pal["yellow"] = _brighten(accents[2])
    return pal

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


def _fit_size(text: str, path: Path, max_w: int, start: int, min_size: int = 14 * S) -> int:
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


def _corner_brackets(draw: ImageDraw.ImageDraw, box: tuple, length: int = 28 * S,
                      width: int = 4 * S, gap: int = 10 * S, color: tuple = FRAME_BLUE) -> None:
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


def _rivets(draw: ImageDraw.ImageDraw, poly: list[tuple[int, int]], r: int = 4 * S,
            color: tuple = FRAME_INK) -> None:
    """Small bolt-head dots at each chamfer vertex -- a mobile-suit-panel greeble detail."""
    for x, y in poly:
        draw.ellipse((x - r, y - r, x + r, y + r), fill=color)


def _panel_label(draw: ImageDraw.ImageDraw, x: int, y: int, text: str,
                  font: ImageFont.FreeTypeFont, panel_color: tuple,
                  text_color: tuple = (245, 245, 245), pad: int = 10 * S,
                  chamfer: int = 8 * S, align: str = "left") -> tuple:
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


def _hazard_strip(canvas: Image.Image, box: tuple, stripe_w: int = 16 * S,
                  ink: tuple = FRAME_INK, yellow: tuple = FRAME_YELLOW) -> None:
    """Diagonal yellow/dark caution-tape strip, clipped to `box` -- mecha warning-panel flavor."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    tile = Image.new("RGB", (w, h), ink)
    td = ImageDraw.Draw(tile)
    period = stripe_w * 2
    for i in range(-1, (w + h) // period + 2):
        off = i * period - h
        td.polygon([(off, h), (off + stripe_w, h), (off + stripe_w + h, 0), (off + h, 0)],
                   fill=yellow)
    canvas.paste(tile, (x0, y0))


def _paste_rotated_text(canvas: Image.Image, text: str, font: ImageFont.FreeTypeFont,
                         fill: tuple, angle: float, center: tuple[int, int]) -> None:
    """Render `text` on its own layer, rotate it, and paste centered at `center`."""
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    bbox = probe.textbbox((0, 0), text, font=font)
    w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    layer = Image.new("RGBA", (w + 20 * S, h + 20 * S), (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((10 * S - bbox[0], 10 * S - bbox[1]), text, font=font, fill=fill)
    rotated = layer.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)
    x, y = center[0] - rotated.width // 2, center[1] - rotated.height // 2
    canvas.alpha_composite(rotated, (x, y))


def generate_art(prompt: str, out: Path, seed: int, *, engine: str = "flux",
                  allow_text: bool = False) -> Path:
    """Wide retro-illustration still for the frame's art window (delegates to art.py)."""
    base_negative = art.NEGATIVE_CORE if allow_text else art.NEGATIVE
    return art.generate(
        prompt + RETRO_STYLE, out, seed,
        width=art.COVER_W, height=art.COVER_H,
        negative=base_negative + RETRO_NEGATIVE_ADD,
        engine=engine,
    )


def compose_frame(art_path: Path, volume: int, title: str, tracks: list[Path], out: Path,
                  palette: dict | None = None, tagline: str = TAGLINE) -> Path:
    """Wrap the art still + this video's tracklist in the fixed retro frame template.

    `palette` selects the frame's colors (see STATIC_PALETTE for the role keys). Default
    (None) derives an accents-only palette from the cover art via palette_from_image, so the
    frame's blue/red/yellow accents harmonize with the image while card/ink stay fixed.

    `tagline` is the left-edge vertical strip. Convention: the cover GIRL names the series,
    e.g. "MIRA SOUND SERIES" (see the create-character skill). Defaults to the generic constant.
    """
    if palette is None:
        palette = palette_from_image(art_path)
    card_c, ink, blue, red, yellow, bg = (
        palette["card"], palette["ink"], palette["blue"],
        palette["red"], palette["yellow"], palette["bg"])

    fp = _ffprobe()
    titles = [_title(t) for t in tracks]
    # mirrors video.py's compile_video: each crossfade trims one overlap from the total
    total = sum(_duration(fp, t) for t in tracks) - max(0, len(tracks) - 1) * CROSSFADE_SEC

    canvas = Image.new("RGBA", (CANVAS_W, CANVAS_H), (*bg, 255))
    draw = ImageDraw.Draw(canvas)

    card = (MARGIN, MARGIN, CANVAS_W - MARGIN, CANVAS_H - MARGIN)
    card_poly = _chamfered_rect(card, CHAMFER)
    draw.polygon(card_poly, fill=(*card_c, 255))
    draw.line(card_poly + [card_poly[0]], fill=blue, width=4 * S)
    inset = 14 * S
    inner_poly = _chamfered_rect(
        (card[0] + inset, card[1] + inset, card[2] - inset, card[3] - inset), CHAMFER - inset)
    draw.line(inner_poly + [inner_poly[0]], fill=red, width=2 * S)
    _rivets(draw, card_poly, color=ink)

    win = (card[0] + PAD, card[1] + PAD, card[0] + PAD + WIN_W, card[1] + PAD + WIN_H)
    win_w_px, win_h_px = win[2] - win[0], win[3] - win[1]
    target_ar = win_w_px / win_h_px
    art_img = Image.open(art_path).convert("RGB")
    w, h = art_img.size
    ar = w / h
    if abs(ar - target_ar) > 0.01:  # crop to the window's aspect (handles square or wider art)
        if ar > target_ar:          # art too wide -> trim width, keep the right side (subject
            new_w = int(round(h * target_ar))   # is usually framed right in these renders)
            art_img = art_img.crop((w - new_w, 0, w, h))
        else:                       # art too tall -> trim height, vertically centered
            new_h = int(round(w / target_ar))
            top = (h - new_h) // 2
            art_img = art_img.crop((0, top, w, top + new_h))
    art_img = art_img.resize((win_w_px, win_h_px), Image.Resampling.LANCZOS)
    canvas.paste(art_img, (win[0], win[1]))
    draw.rectangle(win, outline=ink, width=5 * S)
    _corner_brackets(draw, win, color=blue)

    # diagonal caution-stripe strip under the art window -- mecha warning-panel flavor
    _hazard_strip(canvas, (win[0], win[3] + 10 * S, win[0] + 220 * S, win[3] + 28 * S),
                  ink=ink, yellow=yellow)

    # fictional catalog code under the art window (flavor only, no disclaimer text)
    draw.text((win[0] + 240 * S, win[3] + 14 * S), f"CAT. NO. DNB-{volume:03d}-S{volume}",
              font=_font(FONT_MONO, 22 * S), fill=ink)

    # top-right brand wordmark on a colored HUD data-plate panel
    brand_font = _font(FONT_HEAVY, 32 * S)
    _panel_label(draw, card[2] - PAD, card[1] + PAD - 6 * S, BRAND_NAME, brand_font,
                 panel_color=red, align="right")

    # left-edge vertical tagline strip
    _paste_rotated_text(canvas, tagline, _font(FONT_MONO, 26 * S), blue, angle=90,
                        center=(card[0] + 24 * S, (card[1] + card[3]) // 2))

    # big rotated mix title along the card's right edge (the brand wordmark already lives in
    # the top-right panel, so this slot is the mix's own name -- not the brand). The wide art
    # window leaves only ~35% on the right, so the title is smaller than the old square layout.
    title_budget = card[3] - card[1] - 2 * PAD
    title_size = _fit_size(title, FONT_DISPLAY, title_budget, start=90 * S, min_size=46 * S)
    _paste_rotated_text(canvas, title, _font(FONT_DISPLAY, title_size), blue, angle=90,
                        center=(card[2] - PAD - title_size // 2 - 8 * S, (card[1] + card[3]) // 2))

    # tracklist column, between the art window and the rotated title (compact: tighter gaps
    # and number indent so 14 tracks fit the narrow right strip)
    col_x0 = win[2] + 30 * S
    col_x1 = card[2] - PAD - title_size - 30 * S
    col_w = col_x1 - col_x0
    indent = 56 * S

    # start the column BELOW the top-right brand panel so the VOL plate can't overlap it
    track_top = win[1] + 52 * S
    _panel_label(draw, col_x0, track_top, f"VOL. {volume:02d}", _font(FONT_HEAVY, 32 * S),
                 panel_color=blue, align="left")

    y = track_top + 48 * S
    # Flex-start: fixed row height anchored to a FULL 14-track list, so a shorter tracklist
    # packs from the top and leaves space at the bottom instead of stretching to fill the
    # column (the channel tops out at 14 tracks/volume). If a list ever exceeds 14, fit them all.
    REF_TRACKS = 14
    row_h = max(32 * S, (win[3] - 90 * S - y) // max(len(titles), REF_TRACKS))
    num_font = _font(FONT_HEAVY, 26 * S)
    for i, name in enumerate(titles, start=1):
        label = name.lower()
        size = _fit_size(label, FONT_BODY, col_w - indent, start=28 * S, min_size=15 * S)
        # Baseline-align the number and the name on the SAME row: draw both with a left-baseline
        # anchor ("ls") at one shared baseline (row top + the name font's ascent), so the differing
        # numeral/body font metrics can't push the number off the name's line.
        name_font = _font(FONT_BODY, size)
        baseline = y + name_font.getmetrics()[0]
        draw.text((col_x0, baseline), f"{i}.", font=num_font, fill=blue, anchor="ls")
        draw.text((col_x0 + indent, baseline), label, font=name_font, fill=ink, anchor="ls")
        y += row_h

    # Divider + total runtime are PINNED to the BOTTOM of the column (user 2026-06-20): only the
    # tracklist is flex-start at the top, so a short list leaves a gap between it and this footer.
    foot_y = win[3] - 80 * S
    draw.line((col_x0, foot_y, col_x1, foot_y), fill=ink, width=2 * S)
    draw.text((col_x0, foot_y + 14 * S), _fmt(total), font=_font(FONT_HEAVY, 42 * S), fill=blue)

    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out)
    print(f"Wrote {out}")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--art-prompt",
                    help="scene/character description; retro-illustration style is added automatically (omit if --art is given)")
    ap.add_argument("--art", help="path to an already-rendered still to composite directly, skipping generation")
    ap.add_argument("--title", required=True, help="the mix's name, rendered as the big rotated title")
    ap.add_argument("--volume", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--engine", choices=sorted(art.ENGINES), default="flux")
    ap.add_argument("--allow-text", action="store_true",
                     help="drop 'text/watermark/logo/signature' from the negative prompt, "
                          "for renders that want legible text/branding to actually render")
    ap.add_argument("--static-frame", action="store_true",
                     help="use the original fixed frame colors instead of deriving accents from the art")
    ap.add_argument("--tagline", default=TAGLINE,
                     help="left-edge vertical series tagline; convention is '<GIRL> SOUND SERIES' "
                          f"(e.g. 'MIRA SOUND SERIES'). Default '{TAGLINE}'")
    ap.add_argument("tracks", nargs="+", help="mastered WAVs in play order (same order as video.py)")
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
    palette = STATIC_PALETTE if args.static_frame else None
    compose_frame(art_png, args.volume, args.title, [Path(t) for t in args.tracks], out,
                  palette=palette, tagline=args.tagline)


if __name__ == "__main__":
    main()
