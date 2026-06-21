"""Animate a cover still into a seamless looping parallax clip via DepthFlow (local, GPU).

Runs under `D:\\ai-music\\.venv` (same venv as art.py; `pip install depthflow` added 2026-06-21).
Unlike Wan I2V (`animate_cover.py`), DepthFlow does NOT repaint the image -- it estimates a depth
map and warps the ORIGINAL artwork through a 3D parallax shader. So the hand-drawn lines never
"boil" or melt: the cover stays handcrafted-looking, and the loop is seamless by construction
(motion is a function of `self.cycle`/`self.tau`, which return to their start over one period).

Depth estimator: Depth-Anything-V2 (the only family DepthFlow v1.0.0 ships). Default **Large** --
the sharpest-boundary checkpoint that's publicly released (Giant was never released), best for
clean character/hair edges on an illustration. ~4 GB VRAM, renders in seconds on the 4080.

    # Subtle seamless loop, 4K-ish, from a raw cover still:
    D:/ai-music/.venv/Scripts/python.exe src/music_channel/cover_depth.py \
        --image path/raw_cover.png --out path/cover_loop.mp4 [--time 10] [--preset orbital]

    # Audio-reactive: parallax depth/zoom breathe with the mix (subtle, not a visualizer):
    D:/ai-music/.venv/Scripts/python.exe src/music_channel/cover_depth.py \
        --image cover.png --out loop.mp4 --audio mix.wav --time 12
"""
import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from music_channel import cache_env  # noqa: E402, F401  pin caches to NVMe before model libs

import numpy as np  # noqa: E402
from attrs import define, field  # noqa: E402
from depthflow.scene import DepthScene  # noqa: E402
from depthflow.estimators.anything import DepthAnythingV2  # noqa: E402

FPS = 30
SSAA = 1.5  # supersampling AA (N^2 GPU cost); 1.5 is a good quality/speed point


def audio_envelope(wav: Path, n: int = 1024) -> np.ndarray:
    """Normalized 0..1 RMS-energy envelope of a wav, resampled to `n` points. Indexed by tau
    in update() so the parallax breathes with the music. soundfile only (no librosa needed)."""
    import soundfile as sf
    data, _ = sf.read(str(wav), always_2d=True)
    mono = data.mean(axis=1)
    hop = max(1, len(mono) // n)
    rms = np.sqrt(np.array([np.mean(mono[i:i + hop] ** 2) for i in range(0, len(mono), hop)]))
    rms = np.interp(np.linspace(0, len(rms) - 1, n), np.arange(len(rms)), rms)
    lo, hi = np.percentile(rms, 5), np.percentile(rms, 95)
    return np.clip((rms - lo) / (hi - lo + 1e-9), 0.0, 1.0)


def detect_bpm(wav: Path) -> float:
    """Tempo (BPM) of a wav via librosa beat tracking."""
    import librosa
    y, sr = librosa.load(str(wav), mono=True)
    tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
    return float(np.atleast_1d(tempo)[0])


def snap_to_beats(time: float, bpm: float) -> tuple[float, int]:
    """Snap a requested loop length to a whole number of beats so the loop tiles cleanly with
    the music. Returns (snapped_time_sec, beats_in_loop)."""
    beat = 60.0 / bpm
    beats = max(1, round(time / beat))
    return beats * beat, beats


@define
class CoverScene(DepthScene):
    """Subtle, seamless, handcrafted-feeling motion. `preset` picks the base move; an optional
    audio `envelope` adds a gentle music-driven pulse on top (kept small on purpose)."""
    preset: str = "orbital"
    envelope: np.ndarray | None = field(default=None)
    beats: int = 0          # >0 enables a per-beat motion accent over the loop
    beat_decay: float = 6.0  # higher = snappier beat pulse (sharp attack, fast decay)
    strength: float = 1.0    # global motion-amplitude multiplier (0.5 = subtle, 1.5 = strong)
    crop: float = 0.0        # zoom-in crop (0..0.3): pushes camera in to hide stretchy borders
    postfx: str = ""         # comma list of post-FX to layer: vignette,blur,lens,vivid

    def _pulse(self) -> float:
        if self.envelope is None:
            return 0.0
        idx = int(self.tau * (len(self.envelope) - 1))
        return float(self.envelope[idx])

    def _beat(self) -> float:
        """0..1 accent that spikes on each beat and decays — tempo-synced rhythmic motion.
        Seamless: `beats` whole beats over the loop means the phase wraps cleanly at tau=1."""
        if self.beats <= 0:
            return 0.0
        phase = (self.tau * self.beats) % 1.0
        return float(math.exp(-self.beat_decay * phase))

    def update(self) -> None:
        c = self.cycle
        s = self.strength
        pulse = self._pulse()
        beat = self._beat()
        self.state.steady = 0.30
        if self.preset == "orbital":
            self.state.focus = 0.30
            self.state.zoom = 0.98 - 0.02 * pulse - 0.015 * beat
            self.state.isometric = 0.50 * math.cos(c) + 0.75
            self.state.offset = (0.45 * s * math.sin(c), 0.10 * s * math.sin(c / 2.0) ** 2)
        elif self.preset == "circle":
            self.state.isometric = 0.60
            self.state.offset = (0.45 * s * math.sin(c + math.pi / 2), 0.45 * s * math.sin(c))
        elif self.preset == "breathe":
            # gentle dolly-in/out only -- the most restrained, most "premium" option
            self.state.isometric = 0.50
            self.state.height = 0.18 + 0.10 * s * (math.sin(c) * 0.5 + 0.5) + 0.06 * pulse
        elif self.preset == "vertical":
            self.state.isometric = 0.60
            self.state.offset = (0.0, 0.80 * s * math.sin(c))
        elif self.preset == "horizontal":
            self.state.isometric = 0.60
            self.state.offset = (0.80 * s * math.sin(c), 0.0)
        elif self.preset == "dolly":
            self.state.focus = 0.35
            self.state.zoom = 0.95
            self.state.height = 0.30
            self.state.isometric = 0.5 * s * (1.0 - math.cos(c))
        elif self.preset == "zoom":
            self.state.isometric = 0.50
            self.state.height = 0.8 * s * (math.sin(c / 2.0) ** 2.0)
        elif self.preset == "cinematic":
            # COMBO: slow orbital drift + gentle breathing zoom together (a fuller "alive" feel)
            self.state.focus = 0.30
            self.state.isometric = 0.50 * math.cos(c) + 0.75
            self.state.offset = (0.35 * s * math.sin(c), 0.08 * s * math.sin(c / 2.0) ** 2)
            self.state.zoom = 0.97 - 0.03 * s * (math.sin(c) * 0.5 + 0.5)
            self.state.height = 0.22 + 0.06 * s * (math.sin(c) * 0.5 + 0.5)
        elif self.preset == "dreamy":
            # COMBO: circular drift + subtle zoom pulse together
            self.state.isometric = 0.60
            self.state.offset = (0.30 * s * math.sin(c + math.pi / 2), 0.30 * s * math.sin(c))
            self.state.height = 0.20 + 0.10 * s * (math.sin(c / 2.0) ** 2.0)
        elif self.preset in ("kenburns", "kbpan", "kbzoom"):
            # FLAT plane: depth OFF (height=0) => uniform zoom/pan => ZERO parallax stretching.
            # We zoom IN (zoom<1) so the pan stays inside the texture and never reveals an empty
            # edge. This is classic Ken Burns: clean camera motion on the still, no smearing.
            self.state.height = 0.0
            self.state.isometric = 0.0
            base = 0.82  # zoomed in -> headroom to pan within frame
            if self.preset == "kbzoom":      # zoom only, no pan
                self.state.offset = (0.0, 0.0)
                self.state.zoom = base - 0.10 * s * (math.sin(c) * 0.5 + 0.5)
            elif self.preset == "kbpan":     # pan only, constant zoom
                self.state.zoom = base
                self.state.offset = (0.10 * s * math.sin(c), 0.06 * s * math.cos(c))
            else:                            # kenburns = gentle pan + zoom breathing together
                self.state.zoom = base - 0.06 * s * (math.sin(c) * 0.5 + 0.5)
                self.state.offset = (0.07 * s * math.sin(c), 0.05 * s * math.cos(c))
        else:
            raise SystemExit(f"unknown preset: {self.preset}")
        # audio loudness + tempo-beat accents nudge parallax depth (subtle on purpose)
        self.state.height = getattr(self.state, "height", 0.20) + 0.04 * pulse + 0.05 * beat
        # zoom-in crop: lower zoom = more zoomed in (0.5 shows a quarter), so subtracting `crop`
        # pushes the camera in and pushes the stretchy parallax borders out of frame.
        if self.crop:
            self.state.zoom = self.state.zoom - self.crop
        # post-FX layer (combine on top of any preset)
        if "vignette" in self.postfx:
            self.state.vignette.intensity = 0.35
        if "blur" in self.postfx:  # depth-of-field: background goes soft, subject stays sharp
            self.state.blur.intensity = 0.7
        if "lens" in self.postfx:  # subtle chromatic-aberration / lens distortion at edges
            self.state.lens.intensity = 0.25
        if "vivid" in self.postfx:
            self.state.color.saturation = 120.0
            self.state.color.contrast = 110.0


RES_MAP = {"1080": (1920, 1080), "1440": (2560, 1440), "2160": (3840, 2160), "4k": (3840, 2160)}

PRESETS = ["orbital", "circle", "breathe", "vertical", "horizontal", "dolly", "zoom",
           "kenburns", "kbpan", "kbzoom"]


def render(image: str, out: str, time: float, preset: str, model: str,
           audio: str | None, fps: int, ssaa: float,
           beat_sync: bool = False, bpm: float | None = None,
           strength: float = 1.0, res: str = "1080", postfx: str = "", crop: float = 0.0) -> str:
    env = audio_envelope(Path(audio)) if audio else None
    beats = 0
    if beat_sync:
        if bpm is None:
            if not audio:
                raise SystemExit("--beat-sync needs --audio (to detect tempo) or --bpm")
            bpm = detect_bpm(Path(audio))
        time, beats = snap_to_beats(time, bpm)
        print(f"[cover_depth] beat-sync: {bpm:.1f} BPM -> {beats} beats, loop {time:.2f}s", flush=True)
    w, h = RES_MAP[res]
    scene = CoverScene(backend="headless", preset=preset, envelope=env, beats=beats,
                       strength=strength, postfx=postfx, crop=crop)
    scene.estimator = DepthAnythingV2(model=DepthAnythingV2.Model(model))
    scene.input(image=image)          # estimates depth (GPU) and sizes to the image
    scene.runtime = time              # loop period == export length => seamless wrap
    scene.ffmpeg.h264(preset="slow")  # video.py re-encodes at compile; h264 is the confirmed path
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    scene.main(output=out, time=time, fps=fps, ssaa=ssaa, width=w, height=h)
    print(f"Wrote {out}", flush=True)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", required=True, help="cover still (raw/pre-upscale is fine)")
    ap.add_argument("--out", required=True, help="output mp4 path")
    ap.add_argument("--time", type=float, default=10.0, help="loop length seconds (default 10)")
    ap.add_argument("--preset", default="orbital", choices=PRESETS + ["cinematic", "dreamy"])
    ap.add_argument("--model", default="large", choices=["small", "base", "large"],
                    help="Depth-Anything-V2 size (default large = best available)")
    ap.add_argument("--strength", type=float, default=1.0,
                    help="motion-amplitude multiplier (0.5 subtle, 1.5 strong; default 1.0)")
    ap.add_argument("--res", default="1080", choices=sorted(RES_MAP),
                    help="output resolution (default 1080; 4k = 3840x2160)")
    ap.add_argument("--crop", type=float, default=0.0,
                    help="zoom-in crop 0..0.3 to hide stretchy parallax borders (default 0)")
    ap.add_argument("--postfx", default="", help="comma list of post-FX: vignette,blur,lens,vivid")
    ap.add_argument("--audio", default=None, help="wav to drive a subtle music-reactive pulse")
    ap.add_argument("--beat-sync", action="store_true",
                    help="snap loop length to whole beats + add a per-beat motion accent "
                         "(tempo from --audio via librosa, or pass --bpm)")
    ap.add_argument("--bpm", type=float, default=None,
                    help="known tempo for --beat-sync (skips detection; e.g. profile bpm)")
    ap.add_argument("--fps", type=int, default=FPS)
    ap.add_argument("--ssaa", type=float, default=SSAA)
    args = ap.parse_args()
    render(args.image, args.out, args.time, args.preset, args.model,
           args.audio, args.fps, args.ssaa, beat_sync=args.beat_sync, bpm=args.bpm,
           strength=args.strength, res=args.res, postfx=args.postfx, crop=args.crop)


if __name__ == "__main__":
    main()
