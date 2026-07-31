"""Beat-synced semi-transparent branding intro overlay.

Renders a translucent "SUB WAVE TRACKS" wordmark that dances with the song's beat
for the first ~10-15 s of a video, then fades out. Produces, per style:
  - <style>.mov   -- ProRes 4444 with alpha, to composite over the real video
  - <style>_preview.mp4 -- overlay burned over the cover + real audio, for review

Beat/energy come from librosa (run in .venv-baker). Frames are drawn with PIL and
stitched by ffmpeg. All scratch lives on D: (project rule: never C:).

    D:/ai-music/.venv-baker/Scripts/python.exe src/music_channel/brand_intro.py \
        --audio "output/singles/pendulum_1409339570/lost myself.flac" \
        --cover "output/singles/pendulum_1409339570/lost myself - cover 4k.png" \
        --out   assets/branding/intro

ponytail: one script, 8 styles behind --style (clean, neon, chroma, outline, underline,
chroma_bloom, chroma_glitch, chroma_shake — grown one at a time from review asks; `--styles`
renders whichever subset you name). Add the next one the same way — a branch in render(), not a
new script. `--styles` DEFAULTS to `chroma_glitch`, the only accepted style (docs/BRAND.md);
the other seven are kept for comparison renders but were rejected — don't re-propose them.
"""
from __future__ import annotations

import argparse
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
FONTS = ROOT / "assets" / "fonts"
F_WORD = FONTS / "Orbitron-Black.ttf"      # brand wordmark
F_HANDLE = FONTS / "ShareTechMono-Regular.ttf"
BRAND = "SUB WAVE TRACKS"
HANDLE = "@subwavetracks"
DEFAULT_STYLE = "chroma_glitch"   # the user's pick (docs/BRAND.md 2026-07-07); the rest are rejected

# palette (matches cover_art.py brand roles), rendered light for dark covers
CREAM = (238, 233, 222)
CYAN = (86, 190, 214)
RED = (198, 74, 66)
SCRATCH = Path("D:/ai-music/tmp/brand_intro")


def _energy(audio: Path, fps: int, dur: float, n_bars: int):
    """Return (pulse[frames], bands[frames, n_bars]) in 0..1 from the first `dur` s."""
    import librosa
    y, sr = librosa.load(str(audio), sr=22050, mono=True, duration=dur + 0.5)
    n = int(round(dur * fps))
    times = np.linspace(0, dur, n, endpoint=False)

    # continuous onset envelope -> smoothed per-frame pulse (the "dance")
    env = librosa.onset.onset_strength(y=y, sr=sr)
    env_t = librosa.times_like(env, sr=sr)
    pulse = np.interp(times, env_t, env)
    # sharpen beats a touch, then normalize
    pulse = np.clip(pulse, 0, None) ** 1.3
    pulse = pulse / (np.percentile(pulse, 95) + 1e-9)
    pulse = np.clip(pulse, 0, 1)

    # mel bands -> equalizer bars
    mel = librosa.feature.melspectrogram(y=y, sr=sr, n_mels=n_bars, fmax=8000)
    mel = librosa.power_to_db(mel, ref=np.max)
    mel = (mel - mel.min()) / (mel.ptp() + 1e-9)          # 0..1 per whole clip
    mel_t = librosa.times_like(mel, sr=sr)
    bands = np.stack([np.interp(times, mel_t, mel[b]) for b in range(n_bars)], axis=1)
    # per-bar normalize so quiet high bands still move
    bands = bands / (bands.max(axis=0, keepdims=True) + 1e-9)
    return pulse.astype(np.float32), bands.astype(np.float32)


def _alpha_env(t: float, dur: float, fade_in=0.8, fade_out=2.2) -> float:
    if t < fade_in:
        return t / fade_in
    if t > dur - fade_out:
        return max(0.0, (dur - t) / fade_out)
    return 1.0


def _fit_font(path: Path, text: str, target_w: int, hi=600):
    lo = 8
    while lo < hi:
        mid = (lo + hi + 1) // 2
        f = ImageFont.truetype(str(path), mid)
        if f.getbbox(text)[2] <= target_w:
            lo = mid
        else:
            hi = mid - 1
    return ImageFont.truetype(str(path), lo)


def rng_shake(i: int, axis: int) -> float:
    """Deterministic per-frame jitter in -1..1 (so the shake is reproducible)."""
    return math.sin(i * (12.9898 if axis == 0 else 7.233) + axis * 2.1) \
        * math.cos(i * 0.7 + axis)


def _glow(layer: Image.Image, radius: int) -> Image.Image:
    return layer.filter(ImageFilter.GaussianBlur(radius))


def _text_layer(size, font, text, fill, cx, cy, stroke_w=0, stroke_fill=None):
    """RGBA layer with `text` centered at (cx,cy). Returns (layer, (w,h))."""
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    bb = d.textbbox((0, 0), text, font=font, stroke_width=stroke_w)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    x, y = cx - tw / 2 - bb[0], cy - th / 2 - bb[1]
    d.text((x, y), text, font=font, fill=fill,
           stroke_width=stroke_w, stroke_fill=stroke_fill)
    return layer, (tw, th)


def _scale_about_center(layer, size, scale):
    if scale == 1.0:
        return layer
    W, H = size
    nw, nh = max(1, int(W * scale)), max(1, int(H * scale))
    r = layer.resize((nw, nh), Image.LANCZOS)
    base = Image.new("RGBA", size, (0, 0, 0, 0))
    base.alpha_composite(r, ((W - nw) // 2, (H - nh) // 2))
    return base


def _apply_opacity(layer, op):
    a = layer.split()[3].point(lambda v: int(v * op))
    layer.putalpha(a)
    return layer


def render(style: str, size, fps, dur, pulse, bands, frames_dir: Path):
    """Five center-wordmark treatments; single line of brand text, beat-reactive."""
    W, H = size
    word_f = _fit_font(F_WORD, BRAND, int(W * 0.62))
    cx, cy = W // 2, int(H * 0.48)
    n = len(pulse)

    for i in range(n):
        t = i / fps
        env = _alpha_env(t, dur)
        p = float(pulse[i])
        frame = Image.new("RGBA", size, (0, 0, 0, 0))

        if style == "clean":
            # cream wordmark, soft glow + gentle scale pulse
            txt, _ = _text_layer(size, word_f, BRAND, CREAM + (255,), cx, cy)
            g = Image.blend(Image.new("RGBA", size, (0, 0, 0, 0)),
                            _glow(txt, 18), 0.30 + 0.55 * p)
            frame.alpha_composite(g)
            frame.alpha_composite(txt)
            frame = _scale_about_center(frame, size, 1.0 + 0.05 * p)
            frame = _apply_opacity(frame, 0.60 * env)

        elif style == "neon":
            # cyan neon tube: bright core + two bloom halos that flare on the beat
            core, _ = _text_layer(size, word_f, BRAND, (215, 245, 255, 255), cx, cy)
            for rad, wt in ((12, 0.6), (30, 0.9)):
                halo = Image.new("RGBA", size, (0, 0, 0, 0))
                tint, _ = _text_layer(size, word_f, BRAND, CYAN + (255,), cx, cy)
                halo.alpha_composite(_glow(tint, rad))
                frame.alpha_composite(_apply_opacity(halo, wt * (0.4 + 0.6 * p)))
            frame.alpha_composite(core)
            frame = _apply_opacity(frame, 0.62 * env)

        elif style == "chroma":
            # chromatic-aberration split: red + cyan ghosts pull apart on the beat
            d = int(3 + 16 * p)
            red, _ = _text_layer(size, word_f, BRAND, RED + (200,), cx - d, cy)
            cy_l, _ = _text_layer(size, word_f, BRAND, CYAN + (200,), cx + d, cy)
            white, _ = _text_layer(size, word_f, BRAND, CREAM + (255,), cx, cy)
            frame.alpha_composite(red)
            frame.alpha_composite(cy_l)
            frame.alpha_composite(white)
            frame = _apply_opacity(frame, 0.58 * env)

        elif style == "outline":
            # hollow stroked wordmark that fills with light on the beat
            sw = max(2, W // 430)
            stroke, _ = _text_layer(size, word_f, BRAND, (0, 0, 0, 0), cx, cy,
                                    stroke_w=sw, stroke_fill=CREAM + (255,))
            fill, _ = _text_layer(size, word_f, BRAND, CREAM + (255,), cx, cy)
            frame.alpha_composite(stroke)
            frame.alpha_composite(_apply_opacity(fill, 0.15 + 0.85 * p))
            g = Image.blend(Image.new("RGBA", size, (0, 0, 0, 0)), _glow(stroke, 14), 0.4 * p)
            frame.alpha_composite(g)
            frame = _apply_opacity(frame, 0.60 * env)

        elif style == "underline":
            # cream wordmark with a single beat-reactive underline that grows/brightens
            txt, (tw, th) = _text_layer(size, word_f, BRAND, CREAM + (255,), cx, cy)
            frame.alpha_composite(_apply_opacity(_glow(txt, 12), 0.25 + 0.3 * p))
            frame.alpha_composite(txt)
            d = ImageDraw.Draw(frame)
            half = int(tw * (0.30 + 0.22 * p)) // 2
            uy = cy + th // 2 + int(H * 0.035)
            col = CYAN if i % 2 == 0 else RED   # subtle two-tone flicker on the beat
            a = int(255 * (0.5 + 0.5 * p))
            d.rectangle([cx - half, uy, cx + half, uy + max(3, H // 300)], fill=col + (a,))
            frame = _apply_opacity(frame, 0.60 * env)

        elif style == "chroma_bloom":
            # big RGB split + heavy bloom that flares on the beat + white peak-flash
            d = int(4 + 26 * p)
            red, _ = _text_layer(size, word_f, BRAND, RED + (220,), cx - d, cy)
            cy_l, _ = _text_layer(size, word_f, BRAND, CYAN + (220,), cx + d, cy)
            white, _ = _text_layer(size, word_f, BRAND, CREAM + (255,), cx, cy)
            bloom = Image.new("RGBA", size, (0, 0, 0, 0))
            bloom.alpha_composite(_glow(red, 22)); bloom.alpha_composite(_glow(cy_l, 22))
            bloom.alpha_composite(_glow(white, 30))
            frame.alpha_composite(_apply_opacity(bloom, 0.45 + 0.55 * p))
            frame.alpha_composite(red); frame.alpha_composite(cy_l); frame.alpha_composite(white)
            if p > 0.75:                                    # hard-beat flash
                flash, _ = _text_layer(size, word_f, BRAND, (255, 255, 255, 255), cx, cy)
                frame.alpha_composite(_apply_opacity(flash, (p - 0.75) * 3.0))
            frame = _scale_about_center(frame, size, 1.0 + 0.06 * p)
            frame = _apply_opacity(frame, 0.60 * env)

        elif style == "chroma_glitch":
            # STEADY wordmark for the full 12s (only the fade envelope moves it); the beat
            # adds glitch/glow/split ON TOP so a quiet bar can't make it look like it fades out.
            d = int(10 + 16 * p)                            # split always visible (>=10px)
            # constant dark shadow so the cream text holds contrast over bright cover areas
            shadow, _ = _text_layer(size, word_f, BRAND, (0, 0, 0, 255), cx, cy + max(2, H // 540))
            frame.alpha_composite(_apply_opacity(_glow(shadow, 10), 0.55))
            red, _ = _text_layer(size, word_f, BRAND, RED + (220,), cx - d, cy)
            cy_l, _ = _text_layer(size, word_f, BRAND, CYAN + (220,), cx + d, cy)
            white, _ = _text_layer(size, word_f, BRAND, CREAM + (255,), cx, cy)
            frame.alpha_composite(_apply_opacity(_glow(white, 20), 0.45 + 0.4 * p))  # glow floor 0.45
            frame.alpha_composite(red); frame.alpha_composite(cy_l); frame.alpha_composite(white)
            arr = np.array(frame)
            rng = np.random.default_rng(i)
            if p > 0.30:                                    # shear random horizontal bands
                y0, y1 = int(H * 0.40), int(H * 0.56)
                for _ in range(int(2 + 7 * p)):
                    ys = rng.integers(y0, y1)
                    yh = int(rng.integers(3, 14))
                    dx = int(rng.integers(-40, 40) * p)
                    arr[ys:ys + yh] = np.roll(arr[ys:ys + yh], dx, axis=1)
            arr[::3, :, 3] = (arr[::3, :, 3] * 0.70).astype(arr.dtype)   # scanlines
            frame = Image.fromarray(arr)
            frame = _apply_opacity(frame, 0.70 * env)       # higher, steady base presence

        elif style == "chroma_shake":
            # RGB split + whole-wordmark jitter + motion trail — kinetic
            d = int(4 + 22 * p)
            jx = int(rng_shake(i, 0) * 10 * p)
            jy = int(rng_shake(i, 1) * 8 * p)
            trail, _ = _text_layer(size, word_f, BRAND, CREAM + (120,),
                                   cx + jx - int(14 * p), cy + jy)
            frame.alpha_composite(_apply_opacity(_glow(trail, 10), 0.5))
            red, _ = _text_layer(size, word_f, BRAND, RED + (220,), cx - d + jx, cy + jy)
            cy_l, _ = _text_layer(size, word_f, BRAND, CYAN + (220,), cx + d + jx, cy + jy)
            white, _ = _text_layer(size, word_f, BRAND, CREAM + (255,), cx + jx, cy + jy)
            frame.alpha_composite(_apply_opacity(_glow(white, 24), 0.35 + 0.55 * p))
            frame.alpha_composite(red); frame.alpha_composite(cy_l); frame.alpha_composite(white)
            frame = _scale_about_center(frame, size, 1.0 + 0.05 * p)
            frame = _apply_opacity(frame, 0.60 * env)

        else:
            raise SystemExit(f"unknown style {style}")

        frame.save(frames_dir / f"f{i:05d}.png")
    return n


def encode(style: str, frames_dir: Path, fps, out_dir: Path, cover: Path, audio: Path,
           dur: float, size, preview_pad: float, no_preview: bool = False):
    W, H = size
    mov = out_dir / f"{style}.mov"
    subprocess.run([
        "ffmpeg", "-y", "-framerate", str(fps), "-i", str(frames_dir / "f%05d.png"),
        "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le",
        str(mov)], check=True, capture_output=True)
    if no_preview:                       # production run: just the alpha overlay
        return mov, None

    prev = out_dir / f"{style}_preview.mp4"
    total = dur + preview_pad
    subprocess.run([
        "ffmpeg", "-y",
        "-loop", "1", "-t", f"{total}", "-i", str(cover),
        "-i", str(mov),
        "-t", f"{total}", "-i", str(audio),
        "-filter_complex",
        f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1[bg];"
        f"[bg][1:v]overlay=0:0:eof_action=pass[v]",
        "-map", "[v]", "-map", "2:a",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "medium",
        "-c:a", "aac", "-b:a", "256k", "-shortest", str(prev)],
        check=True, capture_output=True)
    return mov, prev


def _build_parser() -> argparse.ArgumentParser:
    """Split out from main() so tests can inspect real argparse defaults (e.g. --styles)
    without running the render pipeline."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", required=True, type=Path)
    ap.add_argument("--cover", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--duration", type=float, default=12.0, help="intro length incl. fades")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--bars", type=int, default=28)
    ap.add_argument("--preview-pad", type=float, default=5.0,
                    help="extra seconds of clean cover after the intro, in the preview")
    # Default = the ONE accepted style (docs/BRAND.md, user pick 2026-07-07). The old
    # clean,neon,chroma,outline,underline batch is the explicitly REJECTED set — never default to it.
    ap.add_argument("--styles", default=DEFAULT_STYLE,
                    help=f"comma-separated styles to render (default {DEFAULT_STYLE}, the accepted "
                         "brand style; the clean/neon/outline/underline set was rejected)")
    ap.add_argument("--no-preview", action="store_true",
                    help="production run: emit only the alpha .mov overlay, skip the preview mp4")
    return ap


def main():
    args = _build_parser().parse_args()

    W, H = (int(x) for x in args.res.lower().split("x"))
    size = (W, H)
    args.out.mkdir(parents=True, exist_ok=True)
    pulse, bands = _energy(args.audio, args.fps, args.duration, args.bars)

    made = []
    for style in args.styles.split(","):
        style = style.strip()
        fdir = SCRATCH / style
        if fdir.exists():
            shutil.rmtree(fdir)
        fdir.mkdir(parents=True, exist_ok=True)
        print(f"[{style}] rendering {len(pulse)} frames @ {W}x{H} ...", flush=True)
        render(style, size, args.fps, args.duration, pulse, bands, fdir)
        print(f"[{style}] encoding ...", flush=True)
        mov, prev = encode(style, fdir, args.fps, args.out, args.cover, args.audio,
                           args.duration, size, args.preview_pad, args.no_preview)
        shutil.rmtree(fdir)
        made.append((style, mov, prev))
        print(f"[{style}] -> {prev or mov}", flush=True)

    print("\nDONE:")
    for style, mov, prev in made:
        if prev:
            print(f"  {style:14s} preview: {prev}")
        print(f"  {style:14s} overlay: {mov}")


if __name__ == "__main__":
    main()
