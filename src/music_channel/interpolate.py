#!/usr/bin/env python
"""interpolate.py — smooth/normalize a clip's framerate with RIFE, NO diffusion re-render.

Torch-free (just ffmpeg + rife-ncnn-vulkan on the 4080's Vulkan), so it's the light, canonical
interpolation step for the VIDEO-COMPOSITION pipeline — bring a QC-passed clip/loop up to a target
fps. **YouTube serves up to 60 fps; we cap at 60.** rife-v4.6 takes an arbitrary `-n` frame target,
so it hits a non-integer factor like 24→60 (×2.5) exactly.

    python src/music_channel/interpolate.py CLIP.mp4 [--fps 60] [--out OUT.mp4]

`animate_cover.rife_interpolate` delegates here (one RIFE implementation, not two).
"""
import argparse
import shutil
import subprocess as sp
import tempfile
from pathlib import Path

RIFE_EXE = Path(r"D:\ai-music\tools\rife-ncnn-vulkan-20221029-windows\rife-ncnn-vulkan.exe")
RIFE_MODEL = "rife-v4.6"   # arbitrary -n target (any factor); anime-capable
YT_FPS_CAP = 60            # YouTube tops out at 60 fps — never deliver more


def _probe(clip: Path):
    out = sp.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
                  "-show_entries", "stream=r_frame_rate,nb_read_frames",
                  "-of", "default=nk=1:nw=1", str(clip)], capture_output=True, text=True).stdout.split()
    num, den = out[0].split("/")
    return float(num) / float(den), int(out[1])


def rife_to_fps(clip, target_fps: int = 60, out=None, cap: int = YT_FPS_CAP, delivery: bool = True) -> str:
    """Interpolate `clip` to `target_fps` (same duration, smoother) with RIFE. Returns the out path.
    Caps at `cap` (60). No-op if the source is already at/above target. In-place when `out` is None.
    `delivery=True` encodes H.265 (shipped files); False encodes libx264 (throwaway intermediates)."""
    clip = Path(clip)
    out = Path(out) if out else clip
    target_fps = min(target_fps, cap)
    if not RIFE_EXE.exists():
        print(f"[interpolate] RIFE missing at {RIFE_EXE}; passing through", flush=True)
        if out != clip:
            shutil.copy(clip, out)
        return str(out)
    src_fps, n_in = _probe(clip)
    if src_fps >= target_fps - 0.5:
        print(f"[interpolate] {src_fps:.1f}fps already >= {target_fps}; no-op", flush=True)
        if out != clip:
            shutil.copy(clip, out)
        return str(out)
    target_frames = max(2, round(n_in * target_fps / src_fps))   # preserve duration
    work = Path(tempfile.mkdtemp(prefix="rife_"))
    fin, fout = work / "in", work / "out"
    fin.mkdir(); fout.mkdir()
    try:
        sp.run(["ffmpeg", "-y", "-v", "error", "-i", str(clip), str(fin / "%06d.png")], check=True)
        sp.run([str(RIFE_EXE), "-i", str(fin), "-o", str(fout), "-m", RIFE_MODEL, "-n", str(target_frames)],
               check=True, capture_output=True)
        enc = (["-c:v", "libx265", "-tag:v", "hvc1", "-crf", "18", "-pix_fmt", "yuv420p10le"] if delivery
               else ["-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p"])
        sp.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(target_fps),
                "-i", str(fout / "%08d.png"), *enc, str(out)], check=True)
        print(f"[interpolate] RIFE {src_fps:.1f}->{target_fps}fps: {n_in}->{target_frames} frames -> {out}", flush=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return str(out)


def main():
    ap = argparse.ArgumentParser(description="RIFE-interpolate a clip to a target fps (cap 60, YouTube max).")
    ap.add_argument("clip")
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--out", default=None, help="default: in-place")
    ap.add_argument("--intermediate", action="store_true", help="encode libx264 (mid-pipeline, not a delivered file)")
    a = ap.parse_args()
    rife_to_fps(a.clip, a.fps, a.out, delivery=not a.intermediate)


if __name__ == "__main__":
    main()
