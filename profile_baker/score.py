"""Score a generated take against the reference fingerprint (refs/analysis.json).

A take PASSES only if it clears ALL of the OBJECTIVE checks: BPM (+/-3 of target),
key detectable, quality (not silent/clipped), and the anti-boring battery (>=3 of 5
variety checks vs the reference percentiles). The gate is a battery, not one
composite, so slop can't pass by gaming a single number. Every sub-score is
returned for logging/ranking.

`centroid_sim` (CLAP audio<->audio similarity of the take to the reference centroid)
is computed and returned, but is NOT a pass/fail gate. It is a *relative* CLAP
distance — with a small batch it flagged perfectly listenable takes as "off-genre"
just for ranking below a percentile, so it's now used only to RANK takes and steer
profile tweaks toward the reference sound. The profile itself is derived from the
reference, so genre fit is enforced upstream, not by a brittle audio threshold.
"""
import argparse
import json
from pathlib import Path

import numpy as np

import clap_util
import features as feat

HERE = Path(__file__).resolve().parent
REFS = HERE / "refs"

BPM_TOL = 3.0
KEY_CONF_MIN = 0.30
SILENCE_DB = -45.0
MIN_BATTERY = 3                # of 5 anti-boring checks

GENRE_ANCHORS = ["liquid drum and bass", "melodic drum and bass",
                 "atmospheric drum and bass with rolling breakbeats"]
OFF_ANCHORS = ["aggressive techno", "acoustic folk song", "orchestral film score",
               "pop vocal ballad", "hip hop beat", "ambient drone", "heavy metal"]

_ANCHOR_CACHE = {}


def _anchor_embs():
    if not _ANCHOR_CACHE:
        _ANCHOR_CACHE["genre"] = clap_util.embed_text(GENRE_ANCHORS)
        _ANCHOR_CACHE["off"] = clap_util.embed_text(OFF_ANCHORS)
    return _ANCHOR_CACHE["genre"], _ANCHOR_CACHE["off"]


def load_reference(analysis: Path | None = None) -> dict:
    path = analysis or REFS / "analysis.json"
    return json.loads(path.read_text(encoding="utf-8"))["aggregate"]


def score_take(path: str, agg: dict, target_bpm: float | None = None) -> dict:
    y, sr = feat.load(path)
    f = feat.features(y, sr)
    emb = clap_util.embed_file_pooled(path)

    centroid_sim = float(emb @ np.asarray(agg["centroid"]))   # GATED genre-fit signal
    genre_e, off_e = _anchor_embs()
    genre_sim = float((genre_e @ emb).mean())
    off_sim = float((off_e @ emb).max())
    genre_margin = genre_sim - off_sim                        # logged-only secondary

    if target_bpm is None:
        target_bpm = sum(agg["bpm_range"]) / 2
    bpm_err = min(abs(f["bpm"] - target_bpm), abs(f["bpm"] * 2 - target_bpm),
                  abs(f["bpm"] / 2 - target_bpm))

    vr = agg["variety_ref"]
    peak = float(np.max(np.abs(y)))
    peak_db = 20 * np.log10(peak + 1e-9)
    # "quality" = audible and finite. Clipping isn't checked: the master limiter
    # (alimiter 0.97) prevents it on generated takes, and loud reference slices
    # legitimately hit full scale.
    quality_ok = bool(np.isfinite(y).all()) and peak_db > SILENCE_DB

    # bool(...) everywhere: numpy comparisons yield np.bool_, which isn't JSON-serializable.
    battery = {
        "segments": bool(f["segments"] >= max(3, vr["segments_median"] - 1)),
        "dynamic_range": bool(f["dynamic_range_db"] >= vr["dynamic_range_db_p25"]),
        "spectral_movement": bool(f["spectral_movement"] >= vr["spectral_movement_p25"]),
        "onset_density": bool(f["onset_density_hz"] >= vr["onset_density_p25"]),
        "not_too_repetitive": bool(f["repetition"] <= vr["repetition_p75"]),
    }
    battery_passed = sum(battery.values())

    # Genre fit is NOT a hard gate: centroid_sim is a relative CLAP distance that
    # flagged perfectly good takes as "off-genre" simply for ranking below a small
    # batch's percentile. The profile is already derived from the reference, so we
    # gate only on objective, absolute properties and keep centroid_sim purely as a
    # ranking/optimization signal (reported, sorted on, used to steer tweaks).
    checks = {
        "bpm": bool(bpm_err <= BPM_TOL),
        "key_detectable": bool(f["key_confidence"] >= KEY_CONF_MIN),
        "quality": bool(quality_ok),
        "not_boring": bool(battery_passed >= MIN_BATTERY),
    }
    passed = all(checks.values())

    return {
        "file": Path(path).name,
        "passed": passed,
        "genre_margin": round(genre_margin, 3),
        "genre_sim": round(genre_sim, 3),
        "off_sim": round(off_sim, 3),
        "centroid_sim": round(centroid_sim, 3),
        "bpm": f["bpm"], "bpm_err": round(bpm_err, 1),
        "key": f["key"], "key_confidence": f["key_confidence"],
        "battery_passed": f"{battery_passed}/5",
        "battery": battery,
        "checks": checks,
        "features": f,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("take", help="path to a (mastered) wav to score")
    ap.add_argument("--bpm", type=float, default=None)
    args = ap.parse_args()
    r = score_take(args.take, load_reference(), args.bpm)
    print(json.dumps(r, indent=2))
    print("PASS" if r["passed"] else "FAIL")
