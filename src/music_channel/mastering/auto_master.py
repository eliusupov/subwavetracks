"""auto_master.py -- autonomous MINIMAL-TOUCH mastering search with perceptual judging.

The engine behind the `auto-master` agent. It iterates candidate masters, judges them with the
full "ears" stack (it can't literally hear), self-escalates into specialist plugins / a demucs
stem-rebalance when the base knobs can't fix a diagnosed issue, and emits a DIVERSE shortlist +
spectrogram PNGs + a report. A HUMAN makes the final ear-pick among the shortlist.

Philosophy: minimal-touch (fix harsh + loudness + tail + a buried vocal; change tone as little
as possible). Lower DSP `score` = better; perceptual layers (Audiobox PQ/CE, mosqito sharpness,
CLAP smoothness, demucs vocal-ratio) blend into a transparent composite for the recommendation.

CROSS-VENV (each scorer in its own venv, run sequentially -> GPU stays under 16 GB):
  .venv-matchering (this) : ozone_tune.py renders + master_score.py DSP cost (in-process)
  .venv                   : perceptual.py (Audiobox+mosqito+librosa) + spectrogram.py
  .venv-baker             : clap_score.py
  .venv-demucs            : demucs_tool.py (vocal ratio + rebalance)

USAGE
  MPY=D:/ai-music/.venv-matchering/Scripts/python.exe
  $MPY auto_master.py --raw RAW.wav --out-dir OUTDIR [--keep 2] [--lufs -14]
                      [--profile NAME] [--no-tail] [--refs r1.wav r2.wav]
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from master_score import score as dsp_score  # noqa: E402  (in-process, .venv-matchering)

TUNE = os.path.join(HERE, "ozone_tune.py")
PY_MATCH = sys.executable
PY_VENV = r"D:/ai-music/.venv/Scripts/python.exe"
PY_BAKER = r"D:/ai-music/.venv-baker/Scripts/python.exe"
PY_DEMUCS = r"D:/ai-music/.venv-demucs/Scripts/python.exe"


# ---------- shell helpers ----------
def _run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        sys.stderr.write(p.stdout + "\n" + p.stderr + "\n")
        raise SystemExit(f"FAILED: {' '.join(map(str, cmd))}")
    return p.stdout


def _run_json(cmd):
    """Run a --json script; parse the LAST JSON line (ignore model/venv stderr noise)."""
    out = _run(cmd)
    for line in reversed(out.strip().splitlines()):
        line = line.strip()
        if line.startswith("{") or line.startswith("["):
            return json.loads(line)
    raise SystemExit(f"no JSON from: {' '.join(map(str, cmd))}\n{out[-400:]}")


# ---------- analysis ----------
def detect_tail(raw):
    x, sr = sf.read(raw, always_2d=True); y = x.mean(1)
    w = int(0.5 * sr)
    times, levels = [], []
    for i in range(0, len(y) - w, w):
        times.append(i / sr)
        levels.append(20 * np.log10(np.sqrt(np.mean(y[i:i+w] ** 2)) + 1e-12))
    if not levels:
        return None
    levels = np.array(levels); peak = levels.max()
    music_end = max((t + 0.5 for t, lv in zip(times, levels, strict=True) if lv > peak - 18), default=None)
    total = len(y) / sr
    if music_end is None or total - music_end < 1.2:
        return None
    floor = max((lv for t, lv in zip(times, levels, strict=True) if t >= music_end), default=-120)
    if peak - floor < 20:
        return None
    return {"music_end": round(music_end, 2), "total": round(total, 2)}


def make_trimmed(raw, info, out):
    fs = max(0, info["music_end"] - 0.3)
    _run(["ffmpeg", "-i", raw, "-af", f"afade=t=out:st={fs:.2f}:d=0.7",
          "-t", f"{info['music_end']+0.5:.2f}", "-c:a", "pcm_s24le", out, "-y", "-loglevel", "error"])


def bands(path):
    """boom (low-mid rel mid) + air (8-14k rel mid) + centroid proxy from the source."""
    x, sr = sf.read(path, always_2d=True); y = x.mean(1)
    N, hop = 8192, 4096; nfr = max(1, 1 + (len(y) - N)//hop); P = None
    for s in range(0, nfr, 3000):
        e = min(s+3000, nfr)
        idx = np.clip(np.arange(N)[None, :] + hop*np.arange(s, e)[:, None], 0, len(y)-1)
        p = np.abs(np.fft.rfft(y[idx]*np.hanning(N), axis=1))**2
        P = p if P is None else np.vstack([P, p])
    fr = np.fft.rfftfreq(N, 1/sr)
    def b(lo, hi): return 10*np.log10(P[:, (fr >= lo) & (fr < hi)].mean()+1e-12)
    mid = b(800, 2500)
    return {"boom": b(180, 320) - mid, "air": b(8000, 14000) - mid}


# ---------- rendering ----------
def render(src, out, mud=0, shaper=0, dyneq_hi=0, transient=0, exciter=0, lowendfocus=0, deess_rx=0, lufs=-14):
    cmd = [PY_MATCH, TUNE, src, out, "--hpf", "30", "--mud", str(mud), "--tame", "0",
           "--transient", str(transient), "--maxdrive", "1.5",
           "--shaper", str(shaper), "--shaper-mode", "Heavy", "--lufs", str(lufs)]
    if dyneq_hi: cmd += ["--dyneq-hi", str(dyneq_hi)]
    if exciter: cmd += ["--exciter", str(exciter)]
    if lowendfocus: cmd += ["--lowendfocus", str(lowendfocus)]
    if deess_rx: cmd += ["--deess-rx", str(deess_rx)]
    subprocess.run(cmd, capture_output=True, text=True, check=True)


def znorm(vals):
    a = np.array(vals, dtype=float); m = a.mean(); s = a.std()
    return (a - m) / s if s > 1e-9 else np.zeros_like(a)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--keep", type=int, default=2)
    ap.add_argument("--lufs", type=float, default=-14)
    ap.add_argument("--profile", default=None)
    ap.add_argument("--instrumental", action="store_true")   # declare instrumental: skip vocal detect/lift
    ap.add_argument("--no-tail", action="store_true")
    ap.add_argument("--refs", nargs="*", default=[])
    a = ap.parse_args()

    os.makedirs(a.out_dir, exist_ok=True)
    work = os.path.join(a.out_dir, "_work"); os.makedirs(work, exist_ok=True)
    flags_log = []   # honest notes for the report

    # 1. tail
    src = a.raw; tail = None
    if not a.no_tail:
        tail = detect_tail(a.raw)
        if tail:
            src = os.path.join(work, "_src_trimmed.wav"); make_trimmed(a.raw, tail, src)
            flags_log.append(f"noise tail trimmed @ {tail['music_end']}s (fade 0.7s)")

    # 2. source diagnosis
    bd = bands(src)
    mud = -3 if bd["boom"] > 4 else (-2 if bd["boom"] > 2 else 0)

    # 3. buried-vocal: detect (demucs) -> fix (stem rebalance) if buried
    if a.instrumental:
        vr = {"instrumental": True, "buried": False, "vocal_ratio_db": None}
        flags_log.append("instrumental (declared) — vocal detection/lift skipped")
    else:
        vr = _run_json([PY_DEMUCS, os.path.join(HERE, "demucs_tool.py"),
                        "--mode", "ratio", "--in", src, "--json"])
        if vr.get("instrumental"):
            flags_log.append(f"instrumental detected (ratio {vr.get('vocal_ratio_db')}, "
                             f"voiced-frac {vr.get('voiced_frac')}) — no vocal lift")
    base = src; lift_gain = 0
    src_nolift = None
    if vr.get("buried"):
        lift_gain = float(np.clip(-5 - vr["vocal_ratio_db"], 2, 10))   # aim ratio ~ -5 dB
        lifted = os.path.join(work, "_src_lifted.wav")
        _run([PY_DEMUCS, os.path.join(HERE, "demucs_tool.py"), "--mode", "rebalance",
              "--in", src, "--out", lifted, "--gain", str(lift_gain)])
        base = lifted; src_nolift = src
        flags_log.append(f"buried vocal (ratio {vr['vocal_ratio_db']:+.1f} dB) -> stem-rebalanced +{lift_gain:.0f} dB")

    # 4. greedy base-knob search (minimal-touch) on the base source
    evals = []   # list of dicts: name, settings, path, dsp(score...)
    def ev(name, **kw):
        out = os.path.join(work, f"c_{name}.wav")
        render(base, out, mud=mud, lufs=a.lufs, **kw)
        d = dsp_score(base, out)
        rec = {"name": name, "path": out, "settings": dict(mud=mud, **kw), "dsp": d}
        evals.append(rec); return d["score"]

    best_sh, best = 0, 1e9
    for shv in [0, 25, 35, 45, 55]:
        if ev(f"sh{shv}", shaper=shv) < best: best, best_sh = evals[-1]["dsp"]["score"], shv
    best_dq = 0
    for dq in [2, 3]:
        if ev(f"sh{best_sh}_dq{dq}", shaper=best_sh, dyneq_hi=dq) < best:
            best, best_dq = evals[-1]["dsp"]["score"], dq
    for tr in [2, 3.5]:
        ev(f"sh{best_sh}_dq{best_dq}_tr{tr}", shaper=best_sh, dyneq_hi=best_dq, transient=tr)
    # guaranteed diversity anchors
    ev("firm", shaper=55, dyneq_hi=3, transient=3.5)
    ev("medium", shaper=35, transient=3)

    # 5. escalation candidates from source diagnosis (issues base knobs can't fix)
    if bd["boom"] > 4:
        ev("esc_lowendfocus", shaper=best_sh, lowendfocus=30); flags_log.append("boomy source -> Low End Focus candidate")
    if bd["air"] < -16:
        ev("esc_exciter", shaper=best_sh, exciter=6); flags_log.append("dull/dark source -> Exciter candidate")
    # comparison: the un-lifted vocal version (so the human can A/B the rebalance)
    if src_nolift:
        out = os.path.join(work, "c_nolift.wav")
        render(src_nolift, out, mud=mud, shaper=best_sh, dyneq_hi=best_dq, lufs=a.lufs)
        evals.append({"name": "nolift_compare", "path": out,
                      "settings": dict(mud=mud, shaper=best_sh, dyneq_hi=best_dq, note="NO vocal lift"),
                      "dsp": dsp_score(src_nolift, out)})

    # 6. perceptual scoring on ALL candidates (one Audiobox load; one CLAP load)
    paths = [e["path"] for e in evals]
    perc = {r["file"]: r for r in _run_json([PY_VENV, os.path.join(HERE, "perceptual.py"),
                                              "--cands", *paths, "--json"])}
    clap_cmd = [PY_BAKER, os.path.join(HERE, "clap_score.py"), "--cands", *paths]
    if a.refs: clap_cmd += ["--refs", *a.refs]
    clap_cmd += ["--json"]
    clap = {r["file"]: r for r in _run_json(clap_cmd)}
    for e in evals:
        fn = os.path.basename(e["path"])
        e["perc"] = perc.get(fn, {}); e["clap"] = clap.get(fn, {})

    # 7. transparent composite (lower = better): DSP cost + perceived harshness - quality - smoothness
    sc = znorm([e["dsp"]["score"] for e in evals])
    sh = znorm([e["perc"].get("sharp_p95", 0) for e in evals])
    ql = znorm([e["perc"].get("PQ", 0) + e["perc"].get("CE", 0) for e in evals])
    sm = znorm([e["clap"].get("clap_smoothness", 0) for e in evals])
    for i, e in enumerate(evals):
        e["composite"] = round(float(0.45*sc[i] + 0.30*sh[i] - 0.15*ql[i] - 0.10*sm[i]), 3)
    evals.sort(key=lambda e: e["composite"])

    # 8. shortlist = recommendation + the NO-LIFT A/B (or a taming alternative if not buried)
    def bucket(e):
        if e["name"] == "nolift_compare": return "nolift"
        s = e["settings"]; sh_ = s.get("shaper", 0); dq_ = s.get("dyneq_hi", 0)
        if sh_ <= 25 and not dq_: return "light"
        if sh_ >= 55 or dq_ >= 2: return "firm"
        return "medium"
    chosen, seen = [], set()
    def key(e): return json.dumps(e["settings"], sort_keys=True)
    def add(e):
        if e is not None and key(e) not in seen:
            chosen.append(e); seen.add(key(e))
    # Take 1 = the RECOMMENDATION (best composite, real candidate). Take 2 = the NO-LIFT A/B, so you
    # hear the vocal lift's effect directly. If the track wasn't buried (no nolift), take 2 = a
    # firmer/gentler alternative instead. Extra slots (keep>2) fill by taming spread.
    rec = next((e for e in evals if bucket(e) != "nolift"), evals[0])
    add(rec)
    add(next((e for e in evals if e["name"] == "nolift_compare"), None))   # no-op if not buried
    spread = {"firm": ["medium", "light"], "medium": ["light", "firm"],
              "light": ["medium", "firm"]}.get(bucket(rec), ["light", "medium", "firm"])
    for bk in spread:
        if len(chosen) >= a.keep: break
        for e in evals:
            if bucket(e) == bk: add(e); break
    for e in evals:                                           # backfill if few distinct candidates exist
        if len(chosen) >= a.keep: break
        if bucket(e) != "nolift": add(e)
    chosen = chosen[:a.keep]

    # 9. finalize shortlist: copy wavs, demucs-confirm vocal, render spectrograms
    spec_src = os.path.join(a.out_dir, "spec_source.png")
    _run([PY_VENV, os.path.join(HERE, "spectrogram.py"), base, spec_src, "--title", "SOURCE (mastered base)"])
    final = []
    for i, e in enumerate(chosen, 1):
        dst = os.path.join(a.out_dir, f"auto_cand_{i}.wav"); shutil.copy(e["path"], dst)
        spec = os.path.join(a.out_dir, f"auto_cand_{i}.png")
        _run([PY_VENV, os.path.join(HERE, "spectrogram.py"), dst, spec, "--title", f"auto_cand_{i} ({e['name']})"])
        vrr = _run_json([PY_DEMUCS, os.path.join(HERE, "demucs_tool.py"), "--mode", "ratio", "--in", dst, "--json"])
        e["final_idx"] = i; e["vocal_ratio"] = vrr["vocal_ratio_db"]; final.append(e)

    # 10. report
    write_report(a, base, tail, mud, vr, lift_gain, flags_log, final, evals)

    # 11. cleanup work
    shutil.rmtree(work, ignore_errors=True)
    print(f"\nshortlist -> {a.out_dir}  ({len(final)} candidates) | recommended = auto_cand_1")
    for e in final:
        p = e["perc"]; c = e["clap"]
        print(f"  auto_cand_{e['final_idx']:<2} {e['name']:<16} comp={e['composite']:+.2f} "
              f"dsp={e['dsp']['score']:.2f} PQ={p.get('PQ')} CE={p.get('CE')} "
              f"sharp95={p.get('sharp_p95')} smooth={c.get('clap_smoothness')} voc={e['vocal_ratio']:+.1f}")


def write_report(a, base, tail, mud, vr, lift_gain, flags_log, final, evals):
    rr = vr.get("vocal_ratio_db")
    vr_str = f"{rr:+.1f} dB" if isinstance(rr, (int, float)) else "n/a (instrumental)"
    L = ["# Auto-master shortlist (minimal-touch + perceptual judging)\n",
         f"source: `{os.path.basename(a.raw)}`  profile: {a.profile or 'auto'}",
         f"tail: {('trimmed @ '+str(tail['music_end'])+'s') if tail else 'none'}   "
         f"auto mud cut: {mud} dB   source vocal-ratio: {vr_str}"
         f"{(' -> lifted +'+str(int(lift_gain))+' dB') if lift_gain else ''}",
         "",
         "**The scores can't fully HEAR** (buried-vocal/glassy/lifeless). They rank; the human "
         "picks by EAR among the shortlist. `auto_cand_1` = composite recommendation. "
         "Look at the PNGs too.\n",
         "| cand | kind | shaper | dyneq | trans | esc | DSP | PQ | CE | sharp95 | smooth | voc dB | composite |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for e in final:
        s = e["settings"]; p = e["perc"]; c = e["clap"]
        esc = ",".join(k for k in ("exciter", "lowendfocus", "deess_rx") if s.get(k)) or "-"
        star = " ⭐" if e["final_idx"] == 1 else ""
        L.append(f"| auto_cand_{e['final_idx']}{star} | {e['name']} | {s.get('shaper',0)} | "
                 f"{s.get('dyneq_hi',0)} | {s.get('transient',0)} | {esc} | {e['dsp']['score']} | "
                 f"{p.get('PQ')} | {p.get('CE')} | {p.get('sharp_p95')} | {c.get('clap_smoothness')} | "
                 f"{e['vocal_ratio']:+.1f} | {e['composite']} |")
    L += ["", "## Recipes", ""]
    for e in final:
        s = e["settings"]
        rec = (f"--hpf 30 --mud {s.get('mud',0)} --tame 0 --transient {s.get('transient',0)} "
               f"--maxdrive 1.5 --shaper {s.get('shaper',0)} --shaper-mode Heavy"
               + (f" --dyneq-hi {s['dyneq_hi']}" if s.get('dyneq_hi') else "")
               + (f" --exciter {s['exciter']}" if s.get('exciter') else "")
               + (f" --lowendfocus {s['lowendfocus']}" if s.get('lowendfocus') else "")
               + (f" --deess-rx {s['deess_rx']}" if s.get('deess_rx') else "")
               + f" --lufs {a.lufs}")
        pre = ""
        if tail: pre += f"tail trim: afade st={max(0,tail['music_end']-0.3):.2f} d=0.7 -t {tail['music_end']+0.5:.2f}; "
        if lift_gain and e["name"] != "nolift_compare": pre += f"demucs vocal rebalance +{int(lift_gain)} dB; "
        L.append(f"- **auto_cand_{e['final_idx']}** ({e['name']}): {pre}`{rec}`")
    if flags_log:
        L += ["", "## Notes / flags", ""] + [f"- {n}" for n in flags_log]
    # honest generation-floor flag
    worst_sharp = max(e["perc"].get("sharp_p95", 0) for e in final)
    if worst_sharp > 2.2 and min(e["dsp"]["score"] for e in final) > 1.0:
        L.append("- ⚠️ harshness/brightness stays high across all candidates -> likely a GENERATION "
                 "floor (regenerate / craft-music-prompt), not a mastering fix.")
    open(os.path.join(a.out_dir, "auto_report.md"), "w", encoding="utf-8").write("\n".join(L))


if __name__ == "__main__":
    main()
