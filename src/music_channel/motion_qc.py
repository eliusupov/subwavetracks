#!/usr/bin/env python
"""motion_qc.py — fast, GPU-free QC of an animation clip's MOTION FEEL.

Frame-diff is cheap (ffmpeg decode + numpy), so this judges what a frame strip can't:
is the motion smooth or ROBOTIC? Robotic motion = constant-speed runs, dead freezes
mid-gesture, and sharp acceleration corners (jerk spikes). Also reports motion presence
(did the beat happen, in the named region) and the loop seam.

    python src/music_channel/motion_qc.py CLIP.mp4 [--region feet] [--json]
    python src/music_channel/motion_qc.py --selftest

Region presets are fractions of the frame (motion is best scored in the moving part —
a global mean can't tell a blink from breathing). Pass --region x0,y0,x1,y1 for a custom box.
Thresholds are tuned to the 320px-wide grayscale diff scale below; tune if your clips differ.
"""
import argparse
import json
import subprocess

import numpy as np

REGIONS = {  # x0,y0,x1,y1 as fractions
    "full":  (0.0, 0.0, 1.0, 1.0),
    "lower": (0.0, 0.5, 1.0, 1.0),
    "feet":  (0.5, 0.5, 1.0, 1.0),   # lower-right (reclining foot/leg beat)
    "face":  (0.22, 0.04, 0.50, 0.42),
    "hands": (0.30, 0.45, 0.75, 0.85),
}
AW = 320  # analysis width; downscale here keeps the thresholds below stable across clips


def speed_curve(path, box):
    """Per-frame mean abs diff (SPEED) of the region, at AW-wide grayscale."""
    pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                         "-show_entries", "stream=width,height,r_frame_rate",
                         "-of", "json", path], capture_output=True, text=True)
    st = json.loads(pr.stdout)["streams"][0]
    num, den = st["r_frame_rate"].split("/")
    fps = float(num) / float(den)
    H = max(2, round(AW * st["height"] / st["width"] / 2) * 2)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf",
                          f"scale={AW}:{H},format=gray", "-f", "rawvideo", "-"],
                         capture_output=True).stdout
    n = len(raw) // (AW * H)
    f = np.frombuffer(raw, np.uint8)[:n * AW * H].reshape(n, H, AW).astype(np.float32)
    x0, y0, x1, y1 = box
    r = f[:, int(y0 * H):int(y1 * H), int(x0 * AW):int(x1 * AW)]
    spd = np.abs(np.diff(r, axis=0)).mean((1, 2))
    seam = float(np.abs(f[0] - f[-1]).mean())
    return spd, fps, n, seam


def _runs(mask, minlen):
    out, i = [], 0
    while i < len(mask):
        if mask[i]:
            j = i
            while j < len(mask) and mask[j]:
                j += 1
            if j - i >= minlen:
                out.append((i, j - 1, j - i))
            i = j
        else:
            i += 1
    return out


def analyze(spd, fps, n, seam):
    acc = np.diff(spd)
    jerk = np.diff(acc)
    moving = spd > 0.6
    peak = float(spd.max())
    low = spd[spd < np.percentile(spd, 40)]
    base = float(low.mean()) if low.size else float(spd.min())
    # robotic signatures (the RELIABLE ones — what a frame-diff can actually prove)
    dead = _runs(spd < 0.15, 4)                                   # frozen runs
    mid_dead = [r for r in dead if r[0] > 3 and r[1] < len(spd) - 4]  # freeze MID-gesture (worst)
    # constant-speed (robotic) via PEAK DWELL: fraction of the MOVE spent near top speed.
    # ~1.0 = the whole move is one speed (robotic); ~0.3 = a proper slow-in/slow-out bell.
    mv = spd[moving]
    peak_dwell = float((mv > 0.85 * peak).mean()) if mv.size and peak > 0 else 0.0
    const_speed = peak_dwell > 0.55
    # jerk spikes are INFO, not a penalty: a bounce/impact SHOULD spike. Only sustained jitter is bad.
    spikes = [(int(i + 1), round(float(j), 2)) for i, j in enumerate(jerk) if abs(j) > 1.5]
    jerk_rms = float(np.sqrt((jerk ** 2).mean()))
    # score from reliable tells only: mid-gesture freeze, constant-speed, loop pop, true jitter.
    score = 3 * len(mid_dead) + 2 * int(const_speed) + int(seam > 1.0) + int(jerk_rms > 1.8)
    verdict = "SMOOTH" if score == 0 else ("SLIGHTLY ROBOTIC" if score <= 2 else "ROBOTIC")
    beat = "yes" if peak > max(2.5, 3 * base) else "WEAK/none"
    return {
        "frames": n, "fps": round(fps, 2), "duration_s": round(n / fps, 2),
        "speed_peak": round(peak, 2), "baseline": round(base, 2), "beat_present": beat,
        "loop_seam": round(seam, 3),
        "mid_gesture_freezes": mid_dead, "end_rest_freezes": [r for r in dead if r not in mid_dead],
        "peak_dwell": round(peak_dwell, 2), "constant_speed": const_speed,
        "jerk_spikes": spikes, "jerk_rms": round(jerk_rms, 3),
        "robotic_score": int(score), "verdict": verdict,
    }


def main():
    ap = argparse.ArgumentParser(description="Fast GPU-free motion-feel QC for a clip.")
    ap.add_argument("clip", nargs="?")
    ap.add_argument("--region", default="full", help="full|lower|feet|face|hands or x0,y0,x1,y1 fractions")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.clip:
        ap.error("clip path required (or --selftest)")
    box = REGIONS.get(a.region) or tuple(float(v) for v in a.region.split(","))
    res = analyze(*speed_curve(a.clip, box))
    if a.json:
        print(json.dumps(res, indent=2)); return
    print(f"== motion QC: {a.clip}  region={a.region} ==")
    for k in ("frames", "fps", "duration_s", "speed_peak", "baseline", "beat_present", "loop_seam",
              "mid_gesture_freezes", "end_rest_freezes", "peak_dwell", "constant_speed",
              "jerk_spikes", "jerk_rms", "robotic_score"):
        print(f"  {k:22} {res[k]}")
    print(f"  VERDICT                {res['verdict']}")
    print("  (jerk_spikes are INFO: a bounce/impact SHOULD spike; only many scattered = jitter)")
    if res["mid_gesture_freezes"]: print("  -> mid-gesture FREEZE = dead hold; use a long-ease-in moving hold")
    if res["constant_speed"]:      print("  -> constant-speed (peak_dwell high) = robotic; ease the speed (slow-in/out)")
    if res["loop_seam"] > 1.0:     print("  -> loop seam pops; start/end on the same rest frame")
    if res["robotic_score"] > 2:   print("  -> retime per docs/ANIMATION_PRINCIPLES.md, then re-QC")


def selftest():
    # a constant-speed move must score MORE robotic than an eased (slow-in/out) one.
    lin = np.full(119, 1.8)                                 # constant speed
    var = 1.9 * np.sin(np.linspace(0, np.pi, 119))          # eased bump: accel + decel, no flat run
    rob = analyze(lin, 60, 120, 0.0)
    smo = analyze(var, 60, 120, 0.0)
    assert rob["constant_speed"], "constant speed should be flagged"
    assert not smo["constant_speed"], "eased motion should NOT be flagged constant-speed"
    assert rob["robotic_score"] > smo["robotic_score"], (rob, smo)
    print("selftest OK: constant={} ({})  eased={} ({})".format(
          rob["robotic_score"], rob["verdict"], smo["robotic_score"], smo["verdict"]))


if __name__ == "__main__":
    main()
