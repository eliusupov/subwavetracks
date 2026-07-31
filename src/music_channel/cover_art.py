"""Retro box-art cover frame — AI art + tracklist composited into one template.

Runs under `.venv` (Pillow + the SDXL pipeline from `art.py` are already there;
no new venv). Produces the looping background image for a mix video: a fixed
90s/80s game-box-style FRAME (card, brand wordmark, vertical tagline, big
rotated title) wraps a per-video square AI illustration and that video's own
tracklist + total runtime. The frame template (layout/fonts/colors/brand text)
stays identical across videos on purpose — only the art and the track data
change. To rebrand, edit BRAND_NAME / TAGLINE below; every future video then
inherits the change for free.

Two frame styles, selected with --style (default boxart):
  boxart    — the original retro VHS / mobile-suit-UI cream card.
  vaporwave — a neon-sunset synthwave frame (perspective grid, chrome title,
              CRT-terminal tracklist) for the vaporwave genre; uses Monoton +
              VT323 + chrome-Audiowide and its own fixed neon palette.

Usage:
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/cover_art.py \
      --art-prompt "lone figure on a rain-slick rooftop, neon city below" \
      --title "Neon Reflections" --volume 1 --out output/<ts>/videos/vol1_cover.png \
      --seed 11 "output/<ts>/ace15/Inner Bloom [liquid_dnb_123].flac" ...
  # vaporwave frame:
  ... --style vaporwave --art-prompt "marble bust among palms, sunset grid" ...
Prints `Wrote <path>` for the art still and the composed frame.
"""
import argparse
import colorsys
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from music_channel import (
    art,
    cache_env,  # noqa: F401  pins HF cache to NVMe (import before model libs)
)
from music_channel.video import CROSSFADE_SEC, _duration, _ffprobe, _fmt, _title

ASSETS = Path(__file__).resolve().parents[2] / "assets" / "fonts"
FONT_DISPLAY = ASSETS / "Audiowide-Regular.ttf"   # big rotated title (boxart) / chrome numerals (vaporwave)
FONT_HEAVY = ASSETS / "Orbitron-Black.ttf"        # brand wordmark / volume / numerals / runtime
FONT_BODY = ASSETS / "Orbitron-Bold.ttf"          # track titles
FONT_MONO = ASSETS / "ShareTechMono-Regular.ttf"  # tagline / catalog code
# vaporwave faces (selected to fit the genre — neon-tube logo + CRT-terminal body)
FONT_NEON = ASSETS / "Monoton-Regular.ttf"        # neon-tube brand wordmark (vaporwave hero)
FONT_TERM = ASSETS / "VT323-Regular.ttf"          # CRT-terminal tagline / tracklist / catalog
# Windows-98 chrome fonts (this project is Windows-only; Tahoma ships with the OS).
WIN_FONTS = Path(r"C:\Windows\Fonts")
F_UI, F_UIB = WIN_FONTS / "tahoma.ttf", WIN_FONTS / "tahomabd.ttf"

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
    luma = _luma(rgb)
    if luma <= max_luma:
        return rgb
    f = max_luma / luma
    return tuple(int(c * f) for c in rgb)


def _brighten(rgb: tuple, min_luma: float = 160.0) -> tuple:
    """Blend a color toward white until it's bright enough to read against dark ink (hazard stripe)."""
    luma = _luma(rgb)
    if luma >= min_luma:
        return rgb
    f = (min_luma - luma) / (255 - luma) if luma < 255 else 0.0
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

# ---- vaporwave frame: a second, genre-fit style selectable via --style vaporwave ----
# A neon, CRT/terminal look (vs the boxart frame's cream mecha-UI) on a BLACK field
# (no magenta/pink). Each palette is functional, not literal: `primary` is the dominant
# neon (brand/grid/numerals), `secondary` the structural accent (borders/dividers),
# `warm` the horizon glow, `sun` the disc gradient. Pick one with --vapor-palette;
# the genre look is fixed, so palette_from_image is ignored.
VAPOR_PALETTES = {
    # cyan + electric-blue, amber sun — the cleanest cool default
    "ice": {
        "bg": (8, 9, 14), "ink": (236, 240, 246),
        "primary": (70, 226, 238), "secondary": (104, 150, 255), "warm": (255, 178, 92),
        "chrome_glow": (130, 214, 255),
        "sun": [(0.0, (255, 226, 150)), (0.5, (255, 170, 88)), (1.0, (255, 122, 70))],
    },
    # teal/green + cyan, gold->teal sun — cooler, "deep dive" feel
    "aqua": {
        "bg": (7, 13, 13), "ink": (234, 244, 240),
        "primary": (64, 232, 182), "secondary": (84, 206, 245), "warm": (255, 206, 120),
        "chrome_glow": (150, 236, 212),
        "sun": [(0.0, (255, 238, 180)), (0.5, (236, 206, 120)), (1.0, (96, 226, 184))],
    },
    # periwinkle/violet + cyan, pale-blue "moon" — nocturnal, no magenta
    "indigo": {
        "bg": (7, 8, 16), "ink": (232, 236, 248),
        "primary": (140, 142, 255), "secondary": (82, 214, 245), "warm": (176, 198, 255),
        "chrome_glow": (160, 180, 255),
        "sun": [(0.0, (226, 238, 255)), (0.5, (150, 180, 255)), (1.0, (92, 120, 224))],
    },
    # warm gold brand/grid + cyan accents, orange sun — outrun look (still magenta-free)
    "gold": {
        "bg": (12, 10, 8), "ink": (246, 242, 234),
        "primary": (255, 192, 104), "secondary": (84, 214, 242), "warm": (255, 150, 80),
        "chrome_glow": (255, 214, 156),
        "sun": [(0.0, (255, 230, 150)), (0.5, (255, 154, 74)), (1.0, (255, 104, 62))],
    },
    # silver/white chrome neon + cyan — minimal, lots of chrome, very clean on black
    "chrome": {
        "bg": (9, 10, 13), "ink": (238, 242, 248),
        "primary": (216, 232, 245), "secondary": (96, 206, 240), "warm": (210, 224, 245),
        "chrome_glow": (190, 220, 255),
        "sun": [(0.0, (240, 246, 255)), (0.5, (190, 214, 245)), (1.0, (120, 156, 220))],
    },
}
VAPOR_PALETTE = VAPOR_PALETTES["ice"]   # default base
VAPOR_SKY_STOPS = [   # essentially black, with a faint warm lift only near the horizon
    (0.00, (4, 5, 9)), (0.55, (8, 10, 16)), (0.82, (16, 14, 22)), (1.00, (30, 20, 26)),
]
CHROME_STOPS = [   # vertical silver->white->blue chrome for the title / runtime
    (0.00, (150, 165, 205)), (0.45, (244, 248, 255)), (0.50, (255, 255, 255)),
    (0.56, (120, 142, 196)), (1.00, (58, 86, 158)),
]
VAPOR_STYLE = (
    ", 1980s vaporwave aesthetic, retro synthwave illustration, vivid neon magenta and cyan, "
    "glossy chrome, classical marble Roman statue, palm trees, gradient sunset sky, "
    "retro perspective grid, airbrushed 80s sci-fi, dreamy nostalgic, highly stylized digital illustration"
)
VAPOR_NEGATIVE_ADD = (
    ", muted, grayscale, desaturated, gritty, dark moody lighting, photo, realistic, "
    "modern minimalism"
)

# style name -> (art-prompt suffix, negative-prompt suffix) for generate_art
STYLE_PROMPTS = {
    "boxart": (RETRO_STYLE, RETRO_NEGATIVE_ADD),
    "vaporwave": (VAPOR_STYLE, VAPOR_NEGATIVE_ADD),
    "win98": ("", ""),  # the frame is genre-neutral chrome; normally fed a rendered girl via --art
}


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
                  allow_text: bool = False, style: str = "boxart") -> Path:
    """Wide illustration still for the frame's art window (delegates to art.py).

    `style` picks the appended look: "boxart" (retro VHS illustration) or "vaporwave"
    (neon synthwave) — see STYLE_PROMPTS.
    """
    style_add, neg_add = STYLE_PROMPTS[style]
    base_negative = art.NEGATIVE_CORE if allow_text else art.NEGATIVE
    return art.generate(
        prompt + style_add, out, seed,
        width=art.COVER_W, height=art.COVER_H,
        negative=base_negative + neg_add,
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


# ----------------------------------------------------------------------------- #
#  Vaporwave frame helpers                                                       #
# ----------------------------------------------------------------------------- #
def _vgradient(w: int, h: int, stops: list) -> Image.Image:
    """Vertical RGB gradient from (t, rgb) stops with t in [0,1] (built 1px-tall, stretched)."""
    base = Image.new("RGB", (1, h))
    px = base.load()
    st = sorted(stops)
    for y in range(h):
        t = y / max(h - 1, 1)
        c = st[-1][1]
        for i in range(len(st) - 1):
            t0, c0 = st[i]
            t1, c1 = st[i + 1]
            if t0 <= t <= t1:
                f = 0.0 if t1 <= t0 else (t - t0) / (t1 - t0)
                c = tuple(round(c0[j] + (c1[j] - c0[j]) * f) for j in range(3))
                break
        px[0, y] = c
    return base.resize((w, h))


def _vapor_sun(diam: int, stops: list) -> Image.Image:
    """A retro sun disc: vertical gradient circle with widening scanline gaps in its lower half."""
    grad = _vgradient(diam, diam, stops).convert("RGBA")
    mask = Image.new("L", (diam, diam), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, diam - 1, diam - 1), fill=255)
    sun = Image.new("RGBA", (diam, diam), (0, 0, 0, 0))
    sun.paste(grad, (0, 0), mask)
    cut = ImageDraw.Draw(sun)
    y = diam * 0.55
    gap = max(3 * S, diam // 90)
    while y < diam:
        cut.rectangle((0, int(y), diam, int(y + gap)), fill=(0, 0, 0, 0))
        y += gap * 2.2
        gap += 1.4 * S
    return sun


def _vapor_grid(w: int, h: int, horizon: int, color: tuple, spacing: int) -> Image.Image:
    """Neon perspective grid floor: verticals fanning from a horizon vanishing point + receding rows."""
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, lw = w // 2, max(2, 2 * S)
    for x in range(-w, 2 * w + 1, spacing):
        d.line([(cx, horizon), (x, h)], fill=color, width=lw)
    y, gap = float(horizon), 4.0 * S
    while y < h:
        d.line([(0, int(y)), (w, int(y))], fill=color, width=lw)
        y += gap
        gap *= 1.22
    return layer


def _neon_layer(text: str, font: ImageFont.FreeTypeFont, color: tuple, blur: int) -> tuple:
    """Glowing 'neon tube' text on a transparent layer; returns (layer, pad) for pad-aware blits."""
    bb = ImageDraw.Draw(Image.new("RGBA", (1, 1))).textbbox((0, 0), text, font=font)
    pad = int(blur * 3) + 8
    w, h = bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad
    ox, oy = pad - bb[0], pad - bb[1]
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(glow).text((ox, oy), text, font=font, fill=(*color, 255))
    glow = glow.filter(ImageFilter.GaussianBlur(blur))
    layer = Image.alpha_composite(glow, glow)  # double the halo for intensity
    core = tuple(int(c + (255 - c) * 0.65) for c in color)  # bright inner tube
    ImageDraw.Draw(layer).text((ox, oy), text, font=font, fill=(*core, 255))
    return layer, pad


def _chrome_layer(text: str, font: ImageFont.FreeTypeFont, glow: tuple, blur: int) -> tuple:
    """Chrome-gradient text (silver->white->blue) with a soft glow; returns (layer, pad)."""
    bb = ImageDraw.Draw(Image.new("RGBA", (1, 1))).textbbox((0, 0), text, font=font)
    pad = int(blur * 3) + 8
    w, h = bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad
    ox, oy = pad - bb[0], pad - bb[1]
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).text((ox, oy), text, font=font, fill=255)
    chrome = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    chrome.paste(_vgradient(w, h, CHROME_STOPS).convert("RGBA"), (0, 0), mask)
    halo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(halo).text((ox, oy), text, font=font, fill=(*glow, 255))
    halo = halo.filter(ImageFilter.GaussianBlur(blur))
    return Image.alpha_composite(halo, chrome), pad


def _blit(canvas: Image.Image, layer_pad: tuple, x: int, y: int) -> None:
    """Paste a (layer, pad) so the text's visual top-left lands at (x, y), glow extending past it."""
    layer, pad = layer_pad
    canvas.alpha_composite(layer, (x - pad, y - pad))


def _blit_mid(canvas: Image.Image, layer_pad: tuple, cx: int, cy: int) -> None:
    """Paste a (layer, pad) centered at (cx, cy) (layer is glow-symmetric)."""
    layer, _ = layer_pad
    canvas.alpha_composite(layer, (cx - layer.width // 2, cy - layer.height // 2))


def _blit_rotated(canvas: Image.Image, layer_pad: tuple, angle: float, center: tuple) -> None:
    layer, _ = layer_pad
    rot = layer.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)
    canvas.alpha_composite(rot, (center[0] - rot.width // 2, center[1] - rot.height // 2))


def _neon_border(canvas: Image.Image, box: tuple, outer: tuple, inner: tuple) -> None:
    """Double neon rectangle (outer + inset inner) with a blurred glow under the sharp lines."""
    line = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(line)
    ld.rectangle(box, outline=(*outer, 255), width=4 * S)
    ins = 8 * S
    ld.rectangle((box[0] + ins, box[1] + ins, box[2] - ins, box[3] - ins),
                 outline=(*inner, 255), width=2 * S)
    canvas.alpha_composite(line.filter(ImageFilter.GaussianBlur(6 * S)))
    canvas.alpha_composite(line)


def _neon_hline(canvas: Image.Image, x0: int, x1: int, y: int, color: tuple) -> None:
    line = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(line).line([(x0, y), (x1, y)], fill=(*color, 255), width=3 * S)
    canvas.alpha_composite(line.filter(ImageFilter.GaussianBlur(4 * S)))
    canvas.alpha_composite(line)


def _neonize(rgb: tuple, min_sat: float = 0.6, min_val: float = 0.92) -> tuple:
    """Push a color up to neon strength (high saturation + brightness) so it reads on black."""
    h, s, v = colorsys.rgb_to_hsv(*[c / 255 for c in rgb])
    r, g, b = colorsys.hsv_to_rgb(h, max(s, min_sat), max(v, min_val))
    return (round(r * 255), round(g * 255), round(b * 255))


def vapor_palette_from_image(art_path: Path, base: dict = VAPOR_PALETTE) -> dict:
    """Derive the vaporwave frame's neon ACCENTS (primary/secondary) from the cover art.

    Mirrors palette_from_image (the boxart frame's adaptive accents) but for the neon-on-black
    look: the base (bg / ink / warm / sun / chrome_glow) stays fixed so the frame keeps its
    chosen identity and the text stays legible, while the grid/brand and the borders take the
    image's two dominant, hue-separated colors — neon-boosted to glow on black. Falls back to
    the base's own primary/secondary when the art is near-monochrome.
    """
    img = Image.open(art_path).convert("RGB")
    img.thumbnail((200, 200))
    quant = img.quantize(colors=8, method=Image.Quantize.MEDIANCUT)
    flat = quant.getpalette()
    cand = []
    for count, idx in quant.getcolors() or []:
        r, g, b = flat[idx * 3:idx * 3 + 3]
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        cand.append((count, (r, g, b), h, s, v))
    vivid = [c for c in cand if c[3] >= 0.22 and 0.15 <= c[4] <= 0.99] or cand
    vivid.sort(key=lambda c: -(c[0] * (0.3 + c[3])))

    chosen: list = []
    for c in vivid:
        if all(_hue_dist(c[2], o[2]) > 0.12 for o in chosen):
            chosen.append(c)
        if len(chosen) == 2:
            break

    pal = dict(base)
    if chosen:
        pal["primary"] = _neonize(chosen[0][1])
        pal["secondary"] = _neonize(chosen[1][1]) if len(chosen) > 1 else base["secondary"]
    return pal


def compose_frame_vaporwave(art_path: Path, volume: int, title: str, tracks: list[Path],
                            out: Path, palette: dict | None = None,
                            tagline: str = TAGLINE, *, now_playing: int = 0) -> Path:
    """Vaporwave cover frame: neon-sunset scene + chrome title + CRT-terminal tracklist console.

    Same call contract as compose_frame (so the dispatcher/pipeline is uniform). Default
    (palette=None) derives the neon accents from the art via vapor_palette_from_image (keeping
    the default base's bg/ink/sun fixed), so — like the boxart frame — the colors shift to match
    each image. Pass an explicit VAPOR_PALETTES base to pin a fixed, non-adaptive look.

    `now_playing` (0-based) is the highlighted/selected track — render one frame per track and the
    console scrolls to keep it in view (same model as the win98 frame), so a 30+ track mix shows
    the selection walking the list. Default 0 = track 1 (the still cover / "just pressed play").
    """
    pal = palette if palette is not None else vapor_palette_from_image(art_path, VAPOR_PALETTE)
    bg, ink = pal["bg"], pal["ink"]
    primary, secondary, warm, glow_c = pal["primary"], pal["secondary"], pal["warm"], pal["chrome_glow"]

    fp = _ffprobe()
    titles = [_title(t) for t in tracks]
    # mirrors video.py's compile_video: each crossfade trims one overlap from the total
    total = sum(_duration(fp, t) for t in tracks) - max(0, len(tracks) - 1) * CROSSFADE_SEC

    W, H = CANVAS_W, CANVAS_H
    horizon = int(0.875 * H)  # grid floor / sun horizon, down in the footer strip

    # ---- scene: sunset sky + stars + retro sun + neon grid floor + horizon glow ----
    canvas = _vgradient(W, H, VAPOR_SKY_STOPS).convert("RGBA")
    rnd = random.Random(volume * 97 + 7)
    sd = ImageDraw.Draw(canvas)
    for _ in range(W * H // 80000):
        sx, sy = rnd.randint(0, W), rnd.randint(0, int(horizon * 0.55))
        r = rnd.choice([1, 1, 1, 2]) * S
        sd.ellipse((sx, sy, sx + r, sy + r), fill=(255, 255, 255, rnd.randint(70, 190)))
    sun_d = int(0.30 * H)
    canvas.alpha_composite(_vapor_sun(sun_d, pal["sun"]), (W // 2 - sun_d // 2, horizon - sun_d // 2))
    grid = _vapor_grid(W, H, horizon, (*primary, 170), spacing=70 * S)
    canvas.alpha_composite(grid.filter(ImageFilter.GaussianBlur(7 * S)))
    canvas.alpha_composite(grid)
    _neon_hline(canvas, 0, W, horizon, warm)

    # outer neon border just inside the canvas edge
    M = 30 * S
    _neon_border(canvas, (M, M, W - M, H - M), secondary, primary)

    # ---- layout: brand band on top, art window left + tracklist console right, footer strip ----
    content_top, content_bot = 150 * S, 936 * S
    win = (54 * S, content_top, 1092 * S, content_bot)
    panel = (1126 * S, content_top, 1886 * S, content_bot)

    # art window, cropped to the window aspect, neon-framed
    win_w, win_h = win[2] - win[0], win[3] - win[1]
    target_ar = win_w / win_h
    img = Image.open(art_path).convert("RGB")
    iw, ih = img.size
    ar = iw / ih
    if abs(ar - target_ar) > 0.01:
        if ar > target_ar:                      # too wide -> trim width, keep the right side
            nw = int(round(ih * target_ar))
            img = img.crop((iw - nw, 0, iw, ih))
        else:                                   # too tall -> trim height, vertically centered
            nh = int(round(iw / target_ar))
            top = (ih - nh) // 2
            img = img.crop((0, top, iw, top + nh))
    canvas.paste(img.resize((win_w, win_h), Image.Resampling.LANCZOS), (win[0], win[1]))
    _neon_border(canvas, win, primary, secondary)

    # translucent console panel behind the tracklist (legibility over the busy scene)
    pov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(pov).rectangle(panel, fill=(*bg, 210))
    canvas.alpha_composite(pov)
    _neon_border(canvas, panel, secondary, primary)

    # brand hero (Monoton neon) centered in the top band
    bsize = _fit_size(BRAND_NAME, FONT_NEON, W - 2 * (M + 40 * S), start=72 * S, min_size=38 * S)
    _blit_mid(canvas, _neon_layer(BRAND_NAME, _font(FONT_NEON, bsize), primary, blur=12 * S),
              W // 2, content_top // 2)

    # vertical tagline strip in the gap left of the art window (CRT-terminal VT323)
    _blit_rotated(canvas, _neon_layer(tagline, _font(FONT_TERM, 24 * S), secondary, blur=4 * S),
                  angle=90, center=((M + win[0]) // 2, (content_top + content_bot) // 2))

    # ---- console contents ----
    ipad = 34 * S
    ix0, ix1 = panel[0] + ipad, panel[2] - ipad
    inner_w = ix1 - ix0
    iy = panel[1] + ipad

    # mix title (chrome Audiowide), fit to the panel width
    tsize = _fit_size(title, FONT_DISPLAY, inner_w, start=54 * S, min_size=26 * S)
    _blit(canvas, _chrome_layer(title, _font(FONT_DISPLAY, tsize), glow_c, blur=7 * S), ix0, iy)
    iy += int(tsize * 1.45)
    _neon_hline(canvas, ix0, ix1, iy, primary)
    iy += 20 * S

    # VOL plate (VT323 neon)
    _blit(canvas, _neon_layer(f"VOL. {volume:02d}", _font(FONT_TERM, 34 * S), secondary, blur=5 * S), ix0, iy)
    iy += 56 * S

    # tracklist — FIXED visible window (a readable full 14-row height) that SCROLLS for >14 tracks,
    # instead of shrinking row_h to cram every row in. So 30+ track videos keep identical readable
    # rows and the list scrolls to keep `now_playing` in view. Mirrors the win98 frame's playlist
    # (shared `_scroll_window`); the now-playing row is recolored to the neon accent + a ▸ marker.
    foot_y = content_bot - 78 * S
    REF_TRACKS = 14
    indent = 66 * S
    n = len(titles)
    row_h = max(30 * S, (foot_y - 24 * S - iy) // REF_TRACKS)
    offset, now_playing = _scroll_window(n, now_playing, REF_TRACKS)
    draw = ImageDraw.Draw(canvas)
    num_font = _font(FONT_TERM, 30 * S)
    y = iy
    for i in range(offset, min(offset + REF_TRACKS, n)):
        name = titles[i]
        sel = (i == now_playing)
        label = ("▸ " if sel else "") + name.upper()  # ▸ marks now-playing; VT323 caps = CRT listing
        size = _fit_size(label, FONT_TERM, inner_w - indent, start=32 * S, min_size=18 * S)
        name_font = _font(FONT_TERM, size)
        baseline = y + name_font.getmetrics()[0]
        draw.text((ix0, baseline), f"{i+1:02d}", font=num_font, fill=warm if sel else primary, anchor="ls")
        draw.text((ix0 + indent, baseline), label, font=name_font, fill=warm if sel else ink, anchor="ls")
        y += row_h
    if n > REF_TRACKS:  # scroll-position cue (this frame has no scrollbar): "track / total"
        draw.text((ix1, iy - 12 * S), f"{now_playing + 1:02d}/{n:02d}",
                  font=_font(FONT_TERM, 24 * S), fill=secondary, anchor="rs")

    # footer divider + total runtime (chrome), pinned to the panel bottom
    _neon_hline(canvas, ix0, ix1, foot_y, secondary)
    _blit(canvas, _chrome_layer(_fmt(total), _font(FONT_DISPLAY, 40 * S), glow_c, blur=7 * S),
          ix0, foot_y + 14 * S)

    # footer strip flavor: catalog code (left) + channel handle (right), on the grid
    _blit(canvas, _neon_layer(f"CAT.NO. SWT-{volume:03d}", _font(FONT_TERM, 26 * S), primary, blur=4 * S),
          win[0], content_bot + 28 * S)
    handle = "@subwavetracks"
    hw = draw.textlength(handle, font=_font(FONT_TERM, 26 * S))
    _blit(canvas, _neon_layer(handle, _font(FONT_TERM, 26 * S), secondary, blur=4 * S),
          int(panel[2] - hw), content_bot + 28 * S)

    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out)
    print(f"Wrote {out}")
    return out


# ----------------------------------------------------------------------------- #
#  Windows-98 frame: the cover styled as a retro OS media-player window           #
#  (girl picture box left + listbox tracklist right + title bar/menu/status/      #
#  taskbar), accent ADAPTED from the art. Three --flair tiers: clean / flashy /   #
#  thumb. All literals are tuned for the 4K canvas (RENDER_SCALE=2).              #
# ----------------------------------------------------------------------------- #
def blend(a: tuple, b: tuple, t: float) -> tuple:
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _win98_doms(art_path: Path, n: int = 2) -> list:
    """Top-n vivid, hue-separated dominant colors from the art (drives the adaptive accent).
    ponytail: same quantize pattern as palette_from_image / vapor_palette_from_image, kept
    separate (those return role-palettes, this returns raw dominants)."""
    img = Image.open(art_path).convert("RGB")
    img.thumbnail((200, 200))
    quant = img.quantize(colors=8, method=Image.Quantize.MEDIANCUT)
    flat = quant.getpalette()
    cand = []
    for count, idx in quant.getcolors() or []:
        r, g, b = flat[idx * 3:idx * 3 + 3]
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        cand.append((count, (r, g, b), h, s, v))
    vivid = [c for c in cand if c[3] >= 0.25 and 0.2 <= c[4] <= 0.98] or cand
    vivid.sort(key=lambda c: -(c[0] * (0.3 + c[3])))
    chosen: list = []
    for c in vivid:
        if all(_hue_dist(c[2], o[2]) > 0.12 for o in chosen):
            chosen.append(c)
        if len(chosen) == n:
            break
    while len(chosen) < n and vivid:
        chosen.append(vivid[len(chosen) % len(vivid)])
    return [c[1] for c in chosen] or [(60, 160, 220), (220, 90, 160)]


def _win98_autopick(art_path: Path) -> tuple[str, str]:
    """Pick the win98 preset that best fits the art (the two the user keeps): bright/soft art ->
    light 'fixed' (classic + clean); dark OR very vivid art -> dark 'thumb' (bios + thumb), whose
    dark chrome harmonizes and whose color punch lifts a dim image."""
    img = Image.open(art_path).convert("RGB")
    img.thumbnail((160, 160))
    px = list(img.getdata())
    n = max(len(px), 1)
    luma = sum(0.2126 * r + 0.7152 * g + 0.0722 * b for r, g, b in px) / n
    sat = sum((max(p) - min(p)) / 255 for p in px) / n
    preset = ("bios", "thumb") if (luma < 138 or sat >= 0.42) else ("classic", "clean")
    print(f"win98 auto-pick: {preset[1]} ({preset[0]})  [luma={luma:.0f} sat={sat:.2f}]")
    return preset


def _bevel(d, box, raised, hi, lt, sh, dk, t=5):
    """Win98 double-line 3D edge. raised: hi/lt top-left, sh/dk bottom-right (sunken inverts)."""
    x0, y0, x1, y1 = box
    o_tl, i_tl, i_br, o_br = (hi, lt, sh, dk) if raised else (dk, sh, lt, hi)
    for k in range(t):
        d.line([(x0 + k, y0 + k), (x1 - k, y0 + k)], fill=o_tl)
        d.line([(x0 + k, y0 + k), (x0 + k, y1 - k)], fill=o_tl)
        d.line([(x1 - k, y0 + k), (x1 - k, y1 - k)], fill=o_br)
        d.line([(x0 + k, y1 - k), (x1 - k, y1 - k)], fill=o_br)
    for k in range(t, 2 * t):
        d.line([(x0 + k, y0 + k), (x1 - k, y0 + k)], fill=i_tl)
        d.line([(x0 + k, y0 + k), (x0 + k, y1 - k)], fill=i_tl)
        d.line([(x1 - k, y0 + k), (x1 - k, y1 - k)], fill=i_br)
        d.line([(x0 + k, y1 - k), (x1 - k, y1 - k)], fill=i_br)


def _ctrl_button(d, box, glyph, th):
    """Title-bar window control (minimize / maximize / close), drawn shapes."""
    d.rectangle(box, fill=th["face"])
    _bevel(d, box, True, th["hi"], th["lt"], th["sh"], th["dk"], t=4)
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    w = (x1 - x0) // 5
    ink = th["ink"]
    if glyph == "min":
        d.rectangle((cx - w, cy + w - 8, cx + w, cy + w), fill=ink)
    elif glyph == "max":
        d.rectangle((cx - w, cy - w, cx + w, cy + w), outline=ink, width=4)
        d.rectangle((cx - w, cy - w, cx + w, cy - w + 8), fill=ink)
    elif glyph == "x":
        d.line((cx - w, cy - w, cx + w, cy + w), fill=ink, width=6)
        d.line((cx - w, cy + w, cx + w, cy - w), fill=ink, width=6)


def _scroll_tri(d, box, dirn, color):
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    s = (x1 - x0) // 4
    pts = {"up": [(cx, cy - s), (cx - s, cy + s), (cx + s, cy + s)],
           "dn": [(cx, cy + s), (cx - s, cy - s), (cx + s, cy - s)]}[dirn]
    d.polygon(pts, fill=color)


# system-tray glyphs (original, drawn — no real MS/vendor icons)
def _ic_speaker(d, cx, cy, col, s=24):
    d.rectangle((cx - s, cy - s // 3, cx - s // 3, cy + s // 3), fill=col)
    d.polygon([(cx - s // 3, cy - s // 3), (cx - s // 3, cy + s // 3),
               (cx + s // 5, cy + s // 2), (cx + s // 5, cy - s // 2)], fill=col)
    d.arc((cx, cy - s // 2, cx + s, cy + s // 2), -60, 60, fill=col, width=3)
    d.arc((cx + 4, cy - s, cx + s + s // 2, cy + s), -55, 55, fill=col, width=3)


def _ic_net(d, cx, cy, col, s=22):
    d.rectangle((cx - s, cy - 2, cx, cy + s // 2), outline=col, width=3)
    d.rectangle((cx - 4, cy - s // 2, cx + s, cy + 4), outline=col, width=3)


def _ic_eq(d, cx, cy, col, s=22):
    for i, hh in enumerate([s, int(s * 0.55), int(s * 0.85), int(s * 0.4)]):
        x = cx - s + i * (s // 2 + 2)
        d.rectangle((x, cy + s // 2 - hh, x + s // 4, cy + s // 2), fill=col)


def _fit_image(img, w, h, fill=None):
    """Fit `img` to w x h. Default = crop-fit (bias up to keep faces). If `fill` is given,
    CONTAIN-fit instead: scale the whole image in and letterbox the remainder with `fill`, so
    nothing is cropped (used for the win98 picture box where the foot must stay in frame)."""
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


WIN98_THEMES = {
    "classic": dict(  # authentic grey Win98, teal desktop
        face=(195, 195, 188), hi=(255, 255, 255), lt=(223, 223, 216), sh=(128, 128, 128),
        dk=(0, 0, 0), ink=(10, 10, 10), desktop=("solid", (0, 128, 128)),
        tb_base=((0, 0, 128), (16, 132, 208)), tb_tint=0.35, tb_text=(255, 255, 255),
        list_bg=(255, 255, 255), list_ink=(20, 20, 20),
    ),
    "bios": dict(  # dark BIOS / memory-card, neon on near-black
        face=(46, 48, 58), hi=(96, 100, 116), lt=(66, 68, 80), sh=(24, 25, 32),
        dk=(0, 0, 0), ink=(225, 230, 240), desktop=("grid", (8, 9, 16)),
        tb_base=((10, 14, 34), (16, 60, 110)), tb_tint=0.55, tb_text=(235, 240, 250),
        list_bg=(14, 16, 24), list_ink=(210, 218, 232),
    ),
}


def _win98_desktop(kind, val, accent):
    c = Image.new("RGB", (CANVAS_W, CANVAS_H))
    c.paste(val, (0, 0, CANVAS_W, CANVAS_H))
    if kind == "grid":
        d = ImageDraw.Draw(c)
        hor = int(CANVAS_H * 0.62)
        for x in range(-CANVAS_W, 2 * CANVAS_W, 150):
            d.line([(CANVAS_W // 2, hor), (x, CANVAS_H)], fill=blend(val, accent, 0.4), width=2)
        y, g = float(hor), 18.0
        while y < CANVAS_H:
            d.line([(0, int(y)), (CANVAS_W, int(y))], fill=blend(val, accent, 0.4), width=2)
            y += g
            g *= 1.18
    return c.convert("RGBA")


def _win98_flair(canvas, flair, accent, win, pic):
    """Neon juice over the finished window: outer halo + glowing picture keyline (flashy/thumb)."""
    if flair == "clean":
        return
    glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.rectangle(win, outline=(*accent, 200), width=16)
    pe = (pic[0] - 7, pic[1] - 7, pic[2] + 7, pic[3] + 7)  # frame glow OUTSIDE the art, never over her
    gd.rectangle(pe, outline=(*accent, 220), width=10)
    canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(24)))
    ImageDraw.Draw(canvas).rectangle(pe, outline=(*accent, 255), width=4)


def _win98_thumb(canvas):
    """Thumbnail crank: global saturation/contrast/brightness punch only — nothing is drawn
    over the girl's picture (no scrim/title/badge/vignette), so her art stays uncovered."""
    rgb = canvas.convert("RGB")
    rgb = ImageEnhance.Color(rgb).enhance(1.32)
    rgb = ImageEnhance.Contrast(rgb).enhance(1.14)
    rgb = ImageEnhance.Brightness(rgb).enhance(1.03)
    return rgb.convert("RGBA")


def _scroll_window(n: int, now_playing: int, visible: int) -> tuple[int, int]:
    """Top row index (offset) of the visible playlist window that keeps `now_playing` in view, plus
    the clamped now_playing. Centers the playing row with lead-in context above it, clamped so the
    window never overscrolls past either end. All tracks fit (offset 0) when n <= visible."""
    now_playing = max(0, min(now_playing, max(0, n - 1)))
    offset = 0 if n <= visible else min(max(0, now_playing - visible // 2), n - visible)
    return offset, now_playing


def compose_frame_win98(art_path: Path, volume: int, title: str, tracks: list[Path], out: Path,
                        palette: dict | None = None, tagline: str = TAGLINE,
                        *, theme: str = "classic", flair: str = "clean", now_playing: int = 0) -> Path:
    """The cover as a Windows-98 media-player window. `palette` is unused (the accent is derived
    from the art); `theme` picks the chrome (classic/bios), `flair` the intensity (clean/flashy/thumb).
    `now_playing` (0-based) is the highlighted/selected track — render one frame per track and the
    video stage cuts between them at each track boundary; the list SCROLLS to keep it in view, so
    30+ track videos work. Default 0 = the "just pressed play" still/thumbnail state."""
    W, H = CANVAS_W, CANVAS_H
    if flair == "auto":  # pick the fits-the-image preset: (classic,clean) or (bios,thumb)
        theme, flair = _win98_autopick(art_path)
    th = WIN98_THEMES[theme]
    doms = _win98_doms(art_path, 2)
    accent, accent2 = _neonize(doms[0]), _neonize(doms[1])
    sel = accent

    canvas = _win98_desktop(*th["desktop"], accent)
    d = ImageDraw.Draw(canvas)

    # ---- window ---- (bottom pulled up to clear the taller taskbar)
    win = (70, 56, 3770, 2008)
    d.rectangle(win, fill=th["face"])
    _bevel(d, win, True, th["hi"], th["lt"], th["sh"], th["dk"], t=6)

    # ---- title bar (image-tinted gradient) ----
    tb = (win[0] + 12, win[1] + 12, win[2] - 12, win[1] + 128)
    c0 = blend(th["tb_base"][0], doms[0], th["tb_tint"] * 0.6)
    c1 = blend(th["tb_base"][1], accent, th["tb_tint"])
    grad = Image.new("RGB", (tb[2] - tb[0], 1))
    for x in range(grad.width):
        grad.putpixel((x, 0), blend(c0, c1, x / grad.width))
    canvas.paste(grad.resize((tb[2] - tb[0], tb[3] - tb[1])), (tb[0], tb[1]))
    tmy = (tb[1] + tb[3]) // 2
    ir = 36  # CD icon, vertically centered
    ic = (tb[0] + 22, tmy - ir, tb[0] + 22 + 2 * ir, tmy + ir)
    d.ellipse(ic, fill=accent2, outline=(255, 255, 255), width=4)
    d.ellipse((ic[0] + 24, ic[1] + 24, ic[2] - 24, ic[3] - 24), fill=th["tb_text"])
    d.text((tb[0] + 116, tmy), f"{title} — SubWave Player",
           font=_font(F_UIB, 56), fill=th["tb_text"], anchor="lm")
    # window controls — Win98 order left->right: minimize, maximize, close (close far right)
    bs, by0, by1 = 92, tmy - 42, tmy + 42
    for i, g in enumerate(["x", "max", "min"]):  # i=0 rightmost
        bx1 = tb[2] - 16 - i * (bs + 8)
        _ctrl_button(d, (bx1 - bs, by0, bx1, by1), g, th)

    # ---- menu bar ----
    mb_y = tb[3] + 10
    mf = _font(F_UI, 40)
    mx = win[0] + 28
    for item in ["File", "Edit", "View", "Play", "Help"]:
        d.text((mx, mb_y + 8), item, font=mf, fill=th["ink"])
        mx += d.textlength(item, font=mf) + 56
    d.line((win[0] + 14, mb_y + 64, win[2] - 14, mb_y + 64), fill=th["sh"], width=2)
    d.line((win[0] + 14, mb_y + 66, win[2] - 14, mb_y + 66), fill=th["hi"], width=2)
    content_top = mb_y + 80

    # ---- girl picture box (sunken), left ---- 16:9 so a 16:9 render fills it edge-to-edge (no
    # letterbox); the playlist takes whatever's left on the right. fill= still keeps a non-16:9 art
    # uncropped (thin bars) rather than cropping it.
    pic_top, pic_bot = content_top, win[3] - 96
    pic_w = round((pic_bot - pic_top - 16) * 16 / 9) + 16  # +16 = the 8px inner pad on each side
    pic = (win[0] + 28, pic_top, win[0] + 28 + pic_w, pic_bot)
    im = _fit_image(Image.open(art_path).convert("RGB"), pic[2] - pic[0] - 16, pic[3] - pic[1] - 16,
                    fill=th["dk"])
    canvas.paste(im, (pic[0] + 8, pic[1] + 8))
    _bevel(d, pic, False, th["hi"], th["lt"], th["sh"], th["dk"], t=5)

    # ---- tracklist group, right ----
    gx0, gx1 = pic[2] + 40, win[2] - 28  # playlist fills the space right of the 16:9 picture box
    d.text((gx0, content_top - 4), f"Playlist — Vol. {volume:02d}", font=_font(F_UIB, 46), fill=th["ink"])
    lb = (gx0, content_top + 64, gx1, win[3] - 200)
    d.rectangle(lb, fill=th["list_bg"])
    _bevel(d, lb, False, th["hi"], th["lt"], th["sh"], th["dk"], t=5)
    sb_w = 70  # scrollbar
    sb = (lb[2] - sb_w - 8, lb[1] + 8, lb[2] - 8, lb[3] - 8)
    d.rectangle(sb, fill=blend(th["face"], th["lt"], 0.5))
    up = (sb[0], sb[1], sb[2], sb[1] + sb_w)
    dn = (sb[0], sb[3] - sb_w, sb[2], sb[3])
    _bevel(d, up, True, th["hi"], th["lt"], th["sh"], th["dk"], t=4); _scroll_tri(d, up, "up", th["ink"])
    _bevel(d, dn, True, th["hi"], th["lt"], th["sh"], th["dk"], t=4); _scroll_tri(d, dn, "dn", th["ink"])

    fp = _ffprobe()
    titles = [_title(t) for t in tracks]
    total = sum(_duration(fp, t) for t in tracks) - max(0, len(tracks) - 1) * CROSSFADE_SEC
    tx0 = lb[0] + 28
    tw = sb[0] - 24 - tx0
    rows_top = lb[1] + 22
    n = len(titles)
    # FIXED visible window (the design's readable 12-row height) + SCROLL for >12 tracks, instead
    # of shrinking row_h to cram every row in. So 30+ track videos keep identical, readable rows;
    # the list scrolls to keep `now_playing` in view (a row of lead-in context above it when room).
    VISIBLE = 12
    row_h = (lb[3] - 30 - rows_top) // VISIBLE
    offset, now_playing = _scroll_window(n, now_playing, VISIBLE)
    for slot, i in enumerate(range(offset, min(offset + VISIBLE, n))):
        name = titles[i]
        mid = rows_top + slot * row_h + row_h // 2
        label = f"{i+1:>2}.  {name}"   # absolute track number (not the on-screen slot)
        size = _fit_size(label, F_UI, tw, 44, min_size=24)
        ink = th["list_ink"]
        if i == now_playing:  # selected row, Win98 navy-selection -> adaptive accent
            # Bar HUGS the text with even padding (capped to the row), centred on it — consistent
            # at any track count now that row_h is fixed (no balloon/shrink across counts).
            bar_h = min(size + 28, row_h)
            hl = (lb[0] + 8, mid - bar_h // 2, sb[0] - 8, mid + bar_h // 2)
            if flair != "clean":  # neon bloom behind the selection
                bloom = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
                ImageDraw.Draw(bloom).rectangle(hl, fill=(*sel, 255))
                canvas.alpha_composite(bloom.filter(ImageFilter.GaussianBlur(20)))
                d = ImageDraw.Draw(canvas)
            d.rectangle(hl, fill=sel)
            ink = (0, 0, 0)
        d.text((tx0, mid), label, font=_font(F_UIB if i == now_playing else F_UI, size),
               fill=ink, anchor="lm")

    # Scrollbar thumb reflects real scroll position + fraction visible (fills the groove when all
    # tracks fit). The thumb advances down the bar as `now_playing` walks the playlist in the video.
    trk_y0, trk_y1 = sb[1] + sb_w + 6, sb[3] - sb_w - 6
    trk_h = trk_y1 - trk_y0
    if n <= VISIBLE:
        thumb_y0, thumb_h = trk_y0, trk_h
    else:
        thumb_h = max(120, int(trk_h * VISIBLE / n))
        thumb_y0 = trk_y0 + int((trk_h - thumb_h) * offset / (n - VISIBLE))
    _bevel(d, (sb[0], thumb_y0, sb[2], thumb_y0 + thumb_h), True,
           th["hi"], th["lt"], th["sh"], th["dk"], t=4)

    # runtime readout under the list (sunken mini-panel)
    rt = (gx0, lb[3] + 16, gx1, win[3] - 96)
    d.rectangle(rt, fill=th["list_bg"])
    _bevel(d, rt, False, th["hi"], th["lt"], th["sh"], th["dk"], t=4)
    rmy = (rt[1] + rt[3]) // 2
    d.text((rt[0] + 24, rmy), "TOTAL", font=_font(F_UI, 38), fill=th["list_ink"], anchor="lm")
    d.text((rt[2] - 24, rmy), _fmt(total), font=_font(F_UIB, 58),
           fill=accent if theme != "classic" else (0, 0, 128), anchor="rm")

    # ---- status bar ----
    st = (win[0] + 18, win[3] - 80, win[2] - 18, win[3] - 18)
    panels = [f"Vol. {volume:02d}", f"{len(tracks)} tracks", tagline, "@subwavetracks"]
    widths = [380, 380, 1500, 9999]
    px = st[0]
    for i, (txt, pw) in enumerate(zip(panels, widths, strict=False)):
        px1 = min(st[2], px + pw) if i < len(panels) - 1 else st[2]
        seg = (px, st[1], px1, st[3])
        _bevel(d, seg, False, th["hi"], th["lt"], th["sh"], th["dk"], t=3)
        d.text((seg[0] + 18, (seg[1] + seg[3]) // 2), txt, font=_font(F_UI, 34), fill=th["ink"], anchor="lm")
        px = px1 + 8

    # ---- desktop taskbar (taller; original wordmark, no MS logo) ----
    task_h, tpad = 124, 16
    ty = H - task_h
    d.rectangle((0, ty, W, H), fill=th["face"])
    _bevel(d, (0, ty, W, H + task_h), True, th["hi"], th["lt"], th["sh"], th["dk"], t=4)
    start = (tpad, ty + tpad, tpad + 360, H - tpad)
    smy = (start[1] + start[3]) // 2
    _bevel(d, start, True, th["hi"], th["lt"], th["sh"], th["dk"], t=4)
    d.ellipse((start[0] + 20, smy - 24, start[0] + 68, smy + 24), fill=accent2, outline=(255, 255, 255), width=3)
    d.text((start[0] + 86, smy), "SubWave", font=_font(F_UIB, 46), fill=th["ink"], anchor="lm")
    # system tray (sunken): volume + network + EQ icons, divider, clock
    tray = (W - 760, ty + tpad, W - tpad, H - tpad)
    _bevel(d, tray, False, th["hi"], th["lt"], th["sh"], th["dk"], t=3)
    cmy = (tray[1] + tray[3]) // 2
    ix = tray[0] + 56
    _ic_speaker(d, ix, cmy, th["ink"]); ix += 96
    _ic_net(d, ix, cmy, th["ink"]); ix += 96
    _ic_eq(d, ix, cmy, accent2)
    d.line((tray[2] - 240, tray[1] + 12, tray[2] - 240, tray[3] - 12), fill=th["sh"], width=2)
    d.line((tray[2] - 238, tray[1] + 12, tray[2] - 238, tray[3] - 12), fill=th["hi"], width=2)
    d.polygon([(tray[2] - 210, cmy - 14), (tray[2] - 210, cmy + 14), (tray[2] - 184, cmy)], fill=th["ink"])
    d.text((tray[2] - 24, cmy), "19:98", font=_font(F_UI, 40), fill=th["ink"], anchor="rm")

    _win98_flair(canvas, flair, accent, win, pic)
    base_sl = {"clean": 52, "flashy": 70, "thumb": 92}[flair]
    _scanlines(canvas, gap=3, alpha=base_sl)
    # strong CRT on the picture itself: coarse + thick so it survives downscale (3px lines every
    # 8px, ~40% stronger alpha). Restricted to the image rect; chrome keeps the fine global pass.
    _scanlines(canvas, gap=10, alpha=round(base_sl * 0.75), width=2,
               box=(pic[0] + 8, pic[1] + 8, pic[2] - 8, pic[3] - 8))
    if flair == "thumb":
        canvas = _win98_thumb(canvas)

    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out)
    print(f"Wrote {out}")
    return out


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


# style name -> (compose function) for the dispatcher in main()
STYLE_COMPOSERS = {"boxart": compose_frame, "vaporwave": compose_frame_vaporwave,
                   "win98": compose_frame_win98, "plain": compose_frame_plain}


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
    ap.add_argument("--style", choices=sorted(STYLE_COMPOSERS), default="boxart",
                     help="frame look: 'boxart' (retro VHS mecha-UI), 'vaporwave' (neon synthwave), "
                          "or 'win98' (retro OS media-player window)")
    ap.add_argument("--flair", choices=["clean", "flashy", "thumb", "auto"], default="clean",
                     help="--style win98 intensity: clean (faithful), flashy (neon juice), "
                          "thumb (color-punch, YouTube-thumbnail pop), or auto (pick the fits-the-"
                          "image preset: classic+clean for bright/soft art, bios+thumb for dark/vivid)")
    ap.add_argument("--win98-theme", choices=sorted(WIN98_THEMES), default="classic",
                     help="--style win98 chrome: classic (grey) or bios (dark)")
    ap.add_argument("--now-playing", type=int, default=0,
                     help="--style win98: 0-based index of the highlighted/selected track. The "
                          "list scrolls to keep it visible. Render one frame per track (0..N-1) "
                          "and composite them in the video to advance the now-playing row.")
    ap.add_argument("--vapor-palette", choices=sorted(VAPOR_PALETTES), default="ice",
                     help="base palette for --style vaporwave (default ice); accents still adapt "
                          "to the art unless --static-frame is given")
    ap.add_argument("--allow-text", action="store_true",
                     help="drop 'text/watermark/logo/signature' from the negative prompt, "
                          "for renders that want legible text/branding to actually render")
    ap.add_argument("--static-frame", action="store_true",
                     help="use the original fixed frame colors instead of deriving accents from the art")
    ap.add_argument("--crt", action="store_true",
                     help="--style plain: lay CRT scanlines over the whole image (vaporwave look)")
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
        generate_art(args.art_prompt, art_png, seed, engine=args.engine,
                     allow_text=args.allow_text, style=args.style)
    # boxart/vaporwave adapt accents to the art by default; --static-frame pins the chosen base.
    extra: dict = {}
    if args.style == "vaporwave":
        base = VAPOR_PALETTES[args.vapor_palette]
        palette = base if args.static_frame else vapor_palette_from_image(art_png, base)
        extra = dict(now_playing=args.now_playing)   # per-track selection (same as win98)
        extra = dict(now_playing=args.now_playing)
    elif args.style == "win98":
        palette = None  # win98 derives its accent from the art directly
        extra = dict(theme=args.win98_theme, flair=args.flair, now_playing=args.now_playing)
    elif args.style == "plain":
        palette = None  # no chrome
        extra = dict(crt=args.crt)
    else:
        palette = STATIC_PALETTE if args.static_frame else None
    STYLE_COMPOSERS[args.style](
        art_png, args.volume, args.title, [Path(t) for t in args.tracks], out,
        palette=palette, tagline=args.tagline, **extra)


if __name__ == "__main__":
    main()
