"""Autonomous quality gate — pick the GOOD generated takes from the bad, no human in the loop.

Runs in `.venv` (has Audiobox Aesthetics + librosa). The formula, empirically derived from the
user's ear on the techno scoretest (2026-07-01): **Audiobox PQ (Production Quality) is the single
axis that matches taste** — the 2 hand-picked "good" techno takes were the top-2 PQ of 10, while CE,
PMI, CLAP/PAM and every raw-DSP band-ratio failed to separate them (PMI even *inverted*). PQ is a
learned no-reference MOS model (Meta, WavLM), so it is genre-general by construction; each genre just
carries its own PQ floor.

Gate = artifact hard-veto (catastrophic clips/dropouts/DC) → then **rank by PQ**, pass everything at
or above the genre's `pq_floor`. LEEWAY: if nothing clears the floor we still return the best
`min_keep` (best-effort, flagged) so a batch is never wholly thrown away. This is the "let some pass"
the user asked for; the best-of-N ranking self-corrects if the absolute floor drifts.

NOT a replacement for the ear on MUSICAL faults — PQ (like all these metrics) catches the "off/harsh"
production sound, not pitch/tempo/arrangement mistakes (research 2026-07-01: signal-artifact metrics
miss structural faults). Those we cover elsewhere (ACE bpm/key legibility at gen time).

CLI:
    python quality_gate.py <folder-or-file> [--genre techno] [--keep-frac 0.35] [--json]
"""
from __future__ import annotations

import argparse
import json
import math
import os

import numpy as np
import soundfile as sf

try:  # pin HF/torch caches to NVMe before the model lib loads (see cache_env.py)
    from music_channel import cache_env  # noqa: F401
except ImportError:
    import cache_env  # noqa: F401

import torch  # noqa: F401  (torchaudio needs it; also surfaces a clear error if venv is wrong)
import torchaudio

from .session import audio_files

_PREDICTOR = None


def _predictor():
    """Load the Audiobox model once per process (small; reused across takes)."""
    global _PREDICTOR
    if _PREDICTOR is None:
        from audiobox_aesthetics.infer import initialize_predictor
        _PREDICTOR = initialize_predictor()
    return _PREDICTOR


def _audiobox_aesthetics(path: str) -> dict:
    """Meta Audiobox Aesthetics (no-reference, MOS-correlated): PQ/CE/CU/PC for one wav."""
    wav, sr = torchaudio.load(path)        # [channels, N]
    mono = wav.mean(0, keepdim=True)       # Audiobox wants a single channel
    aes = _predictor().forward([{"path": mono, "sample_rate": sr}])[0]
    # Free the forward's activation cache (a 4-min clip reserves ~5-10 GiB). The model (~0.5 GiB) stays
    # resident for reuse; without this, the autonomous gate scores IN-PROCESS and the cache starves the
    # next ACE subprocess's `ensure_gpu_free` (needs 12 GiB) -> self-deadlock.
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return {"PQ": float(aes["PQ"]), "CE": float(aes["CE"]),
            "CU": float(aes["CU"]), "PC": float(aes["PC"])}

# Per-genre gate params. `pq_floor` is the taste threshold. It was SEEDED for techno from 2 labels
# (good takes at PQ 8.00/8.20, nearest reject 7.93) and has been re-calibrated by ear since — the
# GENRE_GATES table below is the live truth, the dated comments are the audit trail of how it moved.
# Unknown genres fall back to DEFAULT (7.50 ≈ real pro-track PQ mean, see the CALIBRATION notes below).
DEFAULT = {"pq_floor": 7.50, "keep_frac": 0.35, "min_keep": 2,
           "hard_floor": 6.5,                    # below this = broken, never passes
           "max_clip_pct": 1.0, "max_silence_pct": 20.0, "max_dc": 0.02}
# Calibrated by ear across 2 runs (user 2026-07-01): floor sits in the natural gap of the labelled
# data — keepers ≥7.89 (incl. a "nice" melodic take at 7.89 that 7.90 wrongly rejected), the
# lukewarm/"not my taste" rejects ≤7.74; 7.85 split that gap, then the user raised it to 7.95
# (2026-07-02) — see the per-entry notes below. Higher-scoring PASSes the user found
# "not my style" are a TASTE/structure axis PQ can't see (a separate lever), not a floor problem.
GENRE_GATES = {
    "progressive_techno":         {"pq_floor": 7.95},   # user 2026-07-02: 7.85→7.95
    "progressive_techno_melodic": {"pq_floor": 7.95},   # user 2026-07-02: 7.85→7.95
    # DnB — originally SEEDED at techno's 7.85 (user 2026-07-01: "start with same gate 7.85"), now 7.95
    # alongside techno. Refine per profile by ear; move DOWN only for a take the user calls GOOD that
    # this rejects.
    # `pq_floor_vocal` = a SEPARATE, higher floor for SUNG takes: DnB vocals cluster ~8.0–8.2 on PQ
    # (calibrated by ear over a 10-take distinct-lyric run, user 2026-07-01 — the top 5 were 8.08+),
    # so the instrumental floor is too low for vocals. gate_params(..., vocal=True) picks this.
    "liquid_dnb":                 {"pq_floor": 7.95, "pq_floor_vocal": 8.08},   # user 2026-07-02: instr 7.90→7.95; vocal unchanged (already above)
    "liquid_dnb_atmospheric":     {"pq_floor": 7.95},   # user 2026-07-02: 7.80→7.95
    "liquid_dnb_male_pendulum":   {"pq_floor": 7.95},   # user 2026-07-02: 7.85→7.95
    # City pop — production scores clean/HIGH on PQ (batch ran 7.9-8.3), so its floor sits well above
    # DnB. Mallsoft scores a touch lower/tighter (batch 7.85-8.17), floor set by ear at 7.95.
    "citypop":                    {"pq_floor": 8.15},   # user 2026-07-01, by ear
    "citypop_mallsoft":           {"pq_floor": 7.95},   # user 2026-07-01, by ear (batch ran 7.85-8.17)
}


def gate_params(genre: str | None, vocal: bool = False) -> dict:
    p = dict(DEFAULT)
    p.update(GENRE_GATES.get(genre or "", {}))
    if vocal and "pq_floor_vocal" in p:      # sung takes cluster higher on PQ → their own floor
        p["pq_floor"] = p["pq_floor_vocal"]
    return p


def _artifacts(path: str) -> dict:
    """Cheap catastrophic-failure checks (not quality — just 'is it broken')."""
    x, _sr = sf.read(path, always_2d=True)
    mono = x.mean(axis=1)
    n = max(1, len(mono))
    clip_pct = 100.0 * np.mean(np.abs(x) >= 0.999)
    dc = float(abs(mono.mean()))
    # silence/dropout: fraction of 50 ms frames below -50 dBFS
    fr = 2205
    frames = mono[: (n // fr) * fr].reshape(-1, fr) if n >= fr else mono[None, :]
    rms = np.sqrt((frames ** 2).mean(axis=1) + 1e-12)
    silence_pct = 100.0 * float(np.mean(rms < 10 ** (-50 / 20)))
    return {"clip_pct": round(float(clip_pct), 3), "dc": round(dc, 4),
            "silence_pct": round(silence_pct, 2)}


def score_take(path: str, genre: str | None = None) -> dict:
    """One take → {PQ, CE, CU, PC, artifacts, veto, veto_reason}. No pass/fail yet (that's batch-relative)."""
    p = gate_params(genre)
    aes = _audiobox_aesthetics(path)        # {'PQ','CE','CU','PC'}
    art = _artifacts(path)
    reasons = []
    if aes["PQ"] < p["hard_floor"]:
        reasons.append(f"PQ {aes['PQ']} < hard_floor {p['hard_floor']}")
    if art["clip_pct"] > p["max_clip_pct"]:
        reasons.append(f"clipping {art['clip_pct']}% > {p['max_clip_pct']}%")
    if art["silence_pct"] > p["max_silence_pct"]:
        reasons.append(f"silence {art['silence_pct']}% > {p['max_silence_pct']}%")
    if art["dc"] > p["max_dc"]:
        reasons.append(f"DC offset {art['dc']} > {p['max_dc']}")
    return {"file": os.path.basename(path), "PQ": aes["PQ"], "CE": aes["CE"],
            "CU": aes["CU"], "PC": aes["PC"], **art,
            "veto": bool(reasons), "veto_reason": "; ".join(reasons)}


def _decide(takes: list[dict], pq_floor: float, keep_frac: float, min_keep: int) -> tuple[list[dict], bool]:
    """Pure decision (no models): drop vetoed, pass PQ>=floor; if NONE clear the floor keep the best
    `max(min_keep, keep_frac*N)` as leeway so a batch is never wholly thrown away. Returns (passers,
    relaxed?). Split out from `gate` so it is unit-testable without loading Audiobox."""
    ok = sorted((t for t in takes if not t["veto"]), key=lambda t: t["PQ"], reverse=True)
    passers = [t for t in ok if t["PQ"] >= pq_floor]
    if not passers and ok:
        return ok[: max(min_keep, math.ceil(keep_frac * len(ok)))], True
    return passers, False


def gate(paths: list[str], genre: str | None = None, keep_frac: float | None = None) -> dict:
    """Score every take, veto broken ones, pass PQ>=floor. Leeway: never return empty if any survive."""
    p = gate_params(genre)
    kf = keep_frac if keep_frac is not None else p["keep_frac"]
    takes = [score_take(x, genre) for x in paths]
    passers, relaxed = _decide(takes, p["pq_floor"], kf, p["min_keep"])
    pass_files = {t["file"] for t in passers}
    for t in takes:
        t["verdict"] = "PASS" if t["file"] in pass_files else ("VETO" if t["veto"] else "FAIL")
    takes.sort(key=lambda t: (t["verdict"] != "PASS", -t["PQ"]))
    return {"genre": genre, "pq_floor": p["pq_floor"], "relaxed_floor": relaxed,
            "n": len(takes), "n_pass": len(passers), "takes": takes}


def _collect(target: str) -> list[str]:
    if os.path.isdir(target):
        return [str(p) for p in audio_files(target)]
    return [target]


def _print_report(res: dict) -> None:
    fl = f"{res['pq_floor']}" + (" (relaxed)" if res["relaxed_floor"] else "")
    print(f"\nQUALITY GATE — genre={res['genre']}  PQ floor={fl}  "
          f"pass {res['n_pass']}/{res['n']}\n" + "-" * 64)
    print(f"{'verdict':7} {'PQ':>5} {'CE':>5} {'clip%':>6} {'sil%':>5}  file")
    for t in res["takes"]:
        print(f"{t['verdict']:7} {t['PQ']:>5} {t['CE']:>5} {t['clip_pct']:>6} "
              f"{t['silence_pct']:>5}  {t['file']}"
              + (f"   [{t['veto_reason']}]" if t["veto"] else ""))


def main() -> None:
    ap = argparse.ArgumentParser(description="Autonomous PQ-based quality gate for generated takes.")
    ap.add_argument("target", help="folder of takes, or a single audio file")
    ap.add_argument("--genre", default=None, help="genre key for per-genre PQ floor")
    ap.add_argument("--keep-frac", type=float, default=None, help="leeway fraction kept if floor rejects all")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    res = gate(_collect(a.target), a.genre, a.keep_frac)
    if a.json:
        print(json.dumps(res, indent=1))
    else:
        _print_report(res)


if __name__ == "__main__":
    main()
