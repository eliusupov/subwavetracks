"""stem_master.py -- STEM-BASED studio mastering (the --stems path of the auto-master agent).

Splits a track into ITS PARTS with ACE-Step's native `extract` (clean, background-free cuts),
fixes each part in isolation -- where every move is surgical and side-effect-free (de-ess the
vocal without dulling cymbals, punch the drums without pumping bass, MONO the sub at the source,
tame the synth "sweep" alone) -- then reassembles and glues. The reassembled 2-buss is graded by
the UNCHANGED `master_grade.py`, so "studio-quality" means exactly what it always has; the win is
that stems let the loop PASS gates that trade off against each other on the 2-buss.

PIPELINE
  1. extract (cached): ace15_extract.py --tracks <all 12> --no-normalize  (true-level stems)
  2. level-fit + residual: ridge least-squares gains g_i; residual = source - Sum g_i*stem_i
     -> reassembly is LOSSLESS by construction (Sum g_i*stem_i + residual == source), any stem count
  3. per-stem fix via `ozone_tune.py --stem` (NO limiter/loudnorm -- stems stay at native level)
  4. reassemble: Sum g_i*proc_i + proc_residual, with the vocal-stem seat gain
  5. glue: one ozone_tune.py 2-buss pass (Maximizer + loudnorm -14 LUFS / -1 dBTP)
  6. grade vs the commercial envelope (master_grade.grade)
  (the stem-aware routing LOOP -- nudge the stem that owns each failing gate -- is step 6+, added on top)
  7. SWEEP (default, 2026-07-08 user decision): once the loop converges, sweep ONLY the cheap final
     glue stage over ascending loudness rungs (reuses master_try._sweep, Phase 2's drive-coupled
     sweep) -- the expensive per-stem renders above do NOT re-run per rung. `--no-sweep` restores
     the old fixed -14 landing.

Runs in .venv-matchering (pedalboard); shells to .venv-ace15 (extract) and reuses master_grade
(which shells to .venv / .venv-demucs). NOT the batch pre-video gate -- this is the per-song
studio path; extraction is slow (~9 min for the full set) but CACHED so iterations are cheap.

USAGE
  MPY=D:/ai-music/.venv-matchering/Scripts/python.exe
  $MPY stem_master.py SOURCE.wav --out MASTER.wav [--stems-dir DIR] [--target-lufs -14] [--no-extract]
  $MPY stem_master.py SOURCE.wav --out MASTER.wav --no-sweep   # old fixed -14 landing, no sweep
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
import master_grade as mg

# sweep default (2026-07-08): reuses master_try._sweep, the Phase 2 drive-coupled loudness sweep,
# on the final buss stage -- not reimplemented
import master_try

TUNE = os.path.join(HERE, "ozone_tune.py")
ACE_EXTRACT = os.path.normpath(os.path.join(HERE, "..", "ace15_extract.py"))
VENV_ACE = r"D:/ai-music/.venv-ace15/Scripts/python.exe"
SELF_PY = sys.executable     # .venv-matchering (runs ozone_tune.py)

ALL_TRACKS = ["woodwinds", "brass", "fx", "synth", "strings", "percussion",
              "keyboard", "guitar", "bass", "drums", "backing_vocals", "vocals"]
# ACE separation on electronic material leaves the beat/synth body in the residual anyway
# (reassembly is lossless for ANY subset) -- so most of the 12 extractions buy nothing on
# DnB/techno. Reduced default for those genres; other/unknown genres keep the full set.
REDUCED_TRACKS = ["vocals", "backing_vocals", "drums", "bass", "synth"]
DROP_DB = -40.0              # a stem contributing < this (rel. source RMS) is silent/irrelevant -> drop
VOCAL_STEMS = ("vocals", "backing_vocals")

# ozone_tune flag-dict -> CLI mapping (shared by stem + buss renders)
CLI = [("hpf", "--hpf"), ("bass", "--bass"), ("bassfreq", "--bassfreq"),
       ("mud", "--mud"), ("mudfreq", "--mudfreq"), ("mudq", "--mudq"),
       ("mid", "--mid"), ("midfreq", "--midfreq"), ("midq", "--midq"),
       ("umid", "--umid"), ("umidfreq", "--umidfreq"), ("umidq", "--umidq"),
       ("pres", "--pres"), ("presfreq", "--presfreq"), ("presq", "--presq"),
       ("sib", "--sib"), ("sibfreq", "--sibfreq"), ("sibq", "--sibq"),
       ("air", "--air"), ("brilliance", "--brilliance"), ("lowpass", "--lowpass"),
       ("stab", "--stab"), ("tame", "--tame"), ("shaper", "--shaper"),
       ("shaper_mode", "--shaper-mode"), ("dyneq_hi", "--dyneq-hi"), ("dyneq_pres", "--dyneq-pres"),
       ("impact", "--impact"), ("exciter", "--exciter"), ("lowendfocus", "--lowendfocus"),
       ("mono_below", "--mono-below"), ("narrow_high", "--narrow-high")]
BUSS_EXTRA = [("maxdrive", "--maxdrive"), ("ceiling", "--ceiling"), ("transient", "--transient")]
CLAMP = {"bass": (-6, 3), "mud": (-9, 0), "mid": (-6, 6), "umid": (-6, 2), "pres": (-6, 4),
         "sib": (-9, 0), "air": (-3, 10), "maxdrive": (0.5, 3), "ceiling": (-2.0, -0.9),  # air/exciter 6->10: see auto_master_loop.py
         "dyneq_pres": (0, 6), "dyneq_hi": (0, 4), "tame": (0, 1), "impact": (0, 6),
         "exciter": (0, 10), "lowendfocus": (0, 12), "mono_below": (0, 200), "brilliance": (-2, 10)}
SWEEP_RUNGS = [-14, -12, -11, -10, -9]     # same rungs as auto_master_loop.py's --optimize ladder


def _bflags_to_str(fl):
    """buss flags dict -> ozone_tune CLI string (same key set render_args() emits for a buss render,
    minus --lufs -- master_try._sweep appends lufs/maxdrive itself per rung)."""
    parts = []
    for k, flag in CLI + BUSS_EXTRA:
        if k in fl:
            parts += [flag, str(fl[k])]
    return " ".join(parts)


def clamp(fl):
    for k, (lo, hi) in CLAMP.items():
        if k in fl:
            fl[k] = max(lo, min(hi, fl[k]))


def transparent():
    """A near-identity ozone_tune flag set (stab/shaper 0 = flat). Start minimal; the loop adds moves."""
    return {"hpf": 0, "bass": 0, "bassfreq": 90, "mud": 0, "mudfreq": 250, "mudq": 1.0,
            "mid": 0, "midfreq": 900, "midq": 0.8, "umid": 0, "umidfreq": 2000, "umidq": 1.0,
            "pres": 0, "presfreq": 3500, "presq": 0.9, "sib": 0, "sibfreq": 6500, "sibq": 2.0,
            "air": 0, "brilliance": 0, "lowpass": 0, "stab": 0, "tame": 0, "shaper": 0, "shaper_mode": "Medium",
            "dyneq_hi": 0, "dyneq_pres": 0, "impact": 0, "exciter": 0, "lowendfocus": 0, "mono_below": 0}


def role_flags(name):
    """Per-stem STRUCTURAL defaults (always-correct moves the 2-buss can't make). Corrective EQ
    stays 0 -- the loop adds it, routed to the owning stem, measure-first."""
    f = transparent()
    if name in VOCAL_STEMS:
        f["hpf"] = 80                 # a vocal carries no sub -> clear rumble that only muddies the sum
    elif name == "bass":
        f["mono_below"] = 120         # the #1 club fix: mono the sub, trivially, at the source
    return f


def buss_flags():
    """2-buss GLUE: just the limiter + loudnorm (stems are already clean, so no heavy shaper here).
    The loop may add --air/--exciter to the buss for a dull top."""
    f = transparent()
    # steep low-pass on the glue: real masters roll off hard >16k; AI runs it flat/hot (measured).
    # Spares the audible 14-16k air below the corner. See the tilt work in master_measure.py.
    # narrow_high: AI masters run the top too wide/diffuse vs commercial (measured highs side/mid
    # -0.7 vs -5.2); focus it toward the commercial center. Applied on the buss (post-chain in ozone_tune).
    f.update({"maxdrive": 1.5, "ceiling": -1.0, "transient": 0, "lowpass": 14500, "narrow_high": 6})
    return f


def render_args(flags, src, out, *, stem, lufs=None):
    """Build the ozone_tune.py CLI for one render (shared by serial + parallel paths)."""
    args = [SELF_PY, TUNE, src, out]
    for k, fl in CLI:
        if k in flags:
            args += [fl, flags[k]]
    if stem:
        args.append("--stem")
    else:
        for k, fl in BUSS_EXTRA:
            if k in flags:
                args += [fl, flags[k]]
        args += ["--lufs", lufs]
    return [str(a) for a in args]


def render(flags, src, out, *, stem, lufs=None):
    """One ozone_tune.py render. stem=True -> no Maximizer/loudnorm (native level for summing)."""
    subprocess.run(render_args(flags, src, out, stem=stem, lufs=lufs), check=True, capture_output=True)


def _stem_pool_size(njobs):
    """Parallel-render pool size: STEM_JOBS env overrides; else max(2, cpu_count//2), capped to njobs."""
    default = max(2, (os.cpu_count() or 2) // 2)
    n = int(os.environ.get("STEM_JOBS", default))
    return max(1, min(njobs, n))


def ensure_stems(src, stems_dir, tracks, allow_extract=True):
    """Return {track: path} for every present stem; extract any missing (one base-model load)."""
    os.makedirs(stems_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(src))[0]
    def find(t):                              # extractor writes .flac; older paths may be .wav
        for ext in (".flac", ".wav"):
            p = os.path.join(stems_dir, f"{stem}__{t}{ext}")
            if os.path.exists(p): return p
        return None
    paths = {t: find(t) for t in tracks}
    missing = [t for t, p in paths.items() if p is None]
    if missing:
        if not allow_extract:
            print(f"missing stems {missing} and --no-extract set"); sys.exit(1)
        print(f"extracting {len(missing)} stem(s) via ACE base (cached): {missing}")
        subprocess.run([VENV_ACE, ACE_EXTRACT, src, "--tracks", *missing, "--out-dir", stems_dir],
                       check=True)
        paths = {t: find(t) for t in tracks}  # re-scan after extraction
    return {t: p for t, p in paths.items() if p}


def _read(path, n=None):
    x, sr = sf.read(path, always_2d=True, dtype="float32")
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    return (x[:n] if n else x), sr


def fit_stems(src, stem_paths):
    """Load source + stems, ridge-LS gains, drop silent stems, return (kept{name:(audio,g)}, residual,
    sr, report). reassembly is lossless: residual + Sum g_i*audio_i == source (by definition)."""
    source, sr = _read(src)
    names, mats = [], []
    for t, p in stem_paths.items():
        a, _ = _read(p)
        names.append(t); mats.append(a)
    n = min([len(source)] + [len(m) for m in mats])
    source = source[:n]; mats = [m[:n] for m in mats]

    def gram_solve(mats):
        k = len(mats); flat = [m.reshape(-1) for m in mats]; sflat = source.reshape(-1)
        G = np.empty((k, k)); c = np.empty(k)
        for i in range(k):
            c[i] = float(flat[i] @ sflat)
            for j in range(i, k):
                G[i, j] = G[j, i] = float(flat[i] @ flat[j])
        lam = 1e-3 * (np.trace(G) / k + 1e-12)
        return np.linalg.solve(G + lam * np.eye(k), c)

    g = gram_solve(mats)
    rms_src = float(np.sqrt(np.mean(source ** 2)) + 1e-12)
    keep = []
    for name, m, gi in zip(names, mats, g, strict=True):
        contrib = 20 * np.log10(float(np.sqrt(np.mean((gi * m) ** 2)) + 1e-12) / rms_src)
        if contrib >= DROP_DB:
            keep.append((name, m))
        print(f"  stem {name:<15} g={gi:+.3f}  contribution {contrib:+6.1f} dB"
              f"{'' if contrib >= DROP_DB else '   -> drop (silent)'}")
    kept_names = [k[0] for k in keep]; kept_mats = [k[1] for k in keep]
    g2 = gram_solve(kept_mats) if kept_mats else np.array([])
    recon = source.copy()
    kept = {}
    for name, m, gi in zip(kept_names, kept_mats, g2, strict=True):
        kept[name] = (m, float(gi)); recon -= gi * m
    residual = recon                                   # source - Sum g_i*stem_i
    # null test: stems + residual must reconstruct source exactly (float epsilon)
    rebuilt = residual.copy()
    for _nm, (m, gi) in kept.items():
        rebuilt += gi * m
    null_db = 20 * np.log10(float(np.sqrt(np.mean((source - rebuilt) ** 2)) + 1e-12) / rms_src)
    resid_db = 20 * np.log10(float(np.sqrt(np.mean(residual ** 2)) + 1e-12) / rms_src)
    report = {"kept": list(kept), "null_db": round(null_db, 1), "residual_db": round(resid_db, 1)}
    print(f"  null test (reconstruction error): {null_db:+.1f} dB   |   residual energy: {resid_db:+.1f} dB rel source")
    return kept, residual, sr, report


def build_master(raw_paths, gains, flags, bflags, seat_db, out, lufs, work, cache):
    """Render each stem+residual (CACHED on its flags) at native level, reassemble with the vocal
    seat, glue the 2-buss -> out. `cache` maps name -> last-rendered flags, so an unchanged stem is
    not re-processed -> loop iterations only re-render the one stem that changed.

    Changed stems render CONCURRENTLY (subprocess.Popen pool, size via _stem_pool_size /
    STEM_JOBS env) -- they're independent ozone_tune.py processes with no shared state. A
    nonzero returncode fails LOUD (a silently missing stem would corrupt the reassembly sum);
    the cache is only updated for stems that rendered successfully."""
    os.makedirs(work, exist_ok=True)
    seat = 10 ** (seat_db / 20.0)
    procps = {}
    jobs = []  # (name, key, args, procp)
    for name, rawp in raw_paths.items():
        fl = flags[name]; key = tuple(sorted(fl.items()))
        procp = os.path.join(work, f"{name}_proc.wav")
        procps[name] = procp
        if cache.get(name) != key or not os.path.exists(procp):
            jobs.append((name, key, render_args(fl, rawp, procp, stem=True), procp))
    if jobs:
        pool = _stem_pool_size(len(jobs))
        for i in range(0, len(jobs), pool):
            batch = jobs[i:i + pool]
            running = [(name, key, subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE))
                       for name, key, args, _procp in batch]
            for name, key, proc in running:
                _out, err = proc.communicate()
                if proc.returncode != 0:
                    raise RuntimeError(
                        f"stem render FAILED for '{name}' (rc={proc.returncode}): "
                        f"{err.decode(errors='replace')[-2000:]}")
                cache[name] = key  # only after a successful render
    arrs = {name: _read(procps[name])[0] for name in raw_paths}
    n = min(len(a) for a in arrs.values())
    master = np.zeros((n, 2), dtype=np.float32)
    for name, arr in arrs.items():
        gain = gains[name] * (seat if name in VOCAL_STEMS else 1.0)
        master += gain * arr[:n]
    presum = os.path.join(work, "presum.wav"); sf.write(presum, master, 48000, subtype="PCM_24")
    render(bflags, presum, out, stem=False, lufs=lufs)


def band_energy(m, sr, lo, hi):
    """Total power of a stem in [lo,hi) Hz (mono, ~60 s middle excerpt) — for frequency ownership."""
    y = m.mean(1) if m.ndim > 1 else m
    nn = min(len(y), 60 * sr); s = (len(y) - nn) // 2; y = y[s:s + nn]
    F = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2
    fr = np.fft.rfftfreq(len(y), 1 / sr); b = (fr >= lo) & (fr < hi)
    return float(F[b].sum())


def owner(parts, sr, lo, hi, exclude=()):
    """The part (stem or residual) that carries the MOST energy in [lo,hi) — gets the surgical cut."""
    best, beste = None, -1.0
    for name, (m, gi) in parts.items():
        if name in exclude:
            continue
        e = band_energy(m, sr, lo, hi) * (gi * gi)        # contribution to the sum scales with g^2
        if e > beste:
            beste, best = e, name
    return best


def stem_adjust(res, stats, parts, sr, flags, bflags, seat_db, tried):
    """Route each FAILING gate to the part that OWNS its frequency and nudge that part's one knob.
    Broadband/limiter gates go to the 2-buss glue. Returns (changes, new_seat_db)."""
    rg = stats["regions"]; changed = []
    for g in res["failed"]:
        if g == "LEVEL/lufs":
            changed.append("lufs set by loudnorm (skip)")
        elif g == "LEVEL/truepeak":
            bflags["ceiling"] -= 0.4; bflags["maxdrive"] -= 0.3; changed.append("buss:ceiling/drive down")
        elif g == "DYNAMICS/crest":
            bflags["maxdrive"] -= 0.4; changed.append("buss:maxdrive down")
        elif g == "DYNAMICS/lra":
            changed.append("lra generation-level (skip)")
        elif g == "BALANCE/bass":
            v = res["regions"]["bass"]; hi = rg["bass"]["max"] + mg.BAL_MARGIN
            nm = "bass" if "bass" in parts else owner(parts, sr, 40, 120)
            flags[nm]["bass"] += -1.5 if v > hi else 1.5; changed.append(f"{nm}:bass{'-' if v > hi else '+'}")
        elif g == "BALANCE/lowmid":
            v = res["regions"]["lowmid"]; hi = rg["lowmid"]["max"] + mg.BAL_MARGIN
            nm = owner(parts, sr, 180, 320); flags[nm]["mud"] += -1.5 if v > hi else 1.5; changed.append(f"{nm}:mud")
        elif g == "BALANCE/body":
            v = res["regions"]["body"]; hi = rg["body"]["max"] + mg.BAL_MARGIN
            nm = owner(parts, sr, 700, 1300); flags[nm]["mid"] += -1.5 if v > hi else 1.5; changed.append(f"{nm}:mid")
        elif g == "BALANCE/umid":
            v = res["regions"]["umid"]; hi = rg["umid"]["max"] + mg.BAL_MARGIN
            nm = owner(parts, sr, 1600, 3000); flags[nm]["umid"] += -1.5 if v > hi else 1.5; changed.append(f"{nm}:umid")
        elif g == "BALANCE/pres":
            v = res["regions"]["pres"]; hi = rg["pres"]["max"] + mg.BAL_MARGIN
            nm = "vocals" if "vocals" in parts else owner(parts, sr, 3000, 5000)
            flags[nm]["pres"] += -1.5 if v > hi else 1.5; changed.append(f"{nm}:pres")
        elif g == "BALANCE/air":
            # SURGICAL openness: brighten the stem that OWNS the 6-12k air (cymbals/hats/synth), not the
            # whole buss — no vocal sibilance or hiss dragged up. A bell (brilliance), not a broad shelf,
            # so the >15k fizz isn't raised (the buss low-pass handles the ultrasonic).
            s = stats["regions"]["air"]; v = res["regions"]["air"]
            nm = owner(parts, sr, 6000, 12000, exclude=VOCAL_STEMS)
            if v > s["max"] + mg.BAL_MARGIN:
                flags[nm]["brilliance"] -= 1.5; changed.append(f"{nm}:brilliance-")
            else:
                flags[nm]["brilliance"] += 2.0; changed.append(f"{nm}:brilliance+ (openness)")
        elif g == "BALANCE/vocal":
            vr = res["metrics"]["vocal"]; s = stats["vocal_ratio"]
            if vr is not None:
                seat_db = round(seat_db + (s["mean"] - vr) * 0.6, 2); changed.append("vocal:seat nudged")
        elif g == "CLEAN/woody":
            hz = res["harsh"]["woody"]["hz"]; nm = owner(parts, sr, 800, 2000, exclude=VOCAL_STEMS)
            k = f"woody_tame_{nm}"
            if not tried.get(k):
                flags[nm]["tame"] = 1; tried[k] = 1; changed.append(f"{nm}:tame1")
            else:
                flags[nm]["mid"] -= 2; flags[nm]["midfreq"] = hz; flags[nm]["midq"] = 4.0; changed.append(f"{nm}:mid notch@{hz}")
        elif g == "CLEAN/bite":
            hz = res["harsh"]["bite"]["hz"]; nm = owner(parts, sr, 2000, 4000)
            flags[nm]["umid"] -= 1.5; flags[nm]["umidfreq"] = hz; changed.append(f"{nm}:umid notch@{hz}")
        elif g in ("CLEAN/presence", "CLEAN/sizzle"):
            key = g.split("/")[1]; band = {"presence": (4000, 6000), "sizzle": (6000, 9000)}[key]
            hz = res["harsh"][key]["hz"]; nm = owner(parts, sr, *band); f = flags[nm]
            if f["dyneq_pres"] < CLAMP["dyneq_pres"][1]:
                f["dyneq_pres"] += 2; changed.append(f"{nm}:dyneq-pres+")
            else:
                f["sib"] -= 1.5; f["sibfreq"] = hz; changed.append(f"{nm}:sib@{hz}")
        elif g == "CLEAN/airharsh":
            bflags["dyneq_hi"] += 1; changed.append("buss:dyneq-hi+")
        elif g == "PUNCH/transient":
            v = res["metrics"]["punch"]; lo = stats["punch"]["min"] - mg.PUNCH_MARGIN
            nm = "drums" if "drums" in parts else owner(parts, sr, 40, 200)
            if v < lo:
                flags[nm]["impact"] += 2; changed.append(f"{nm}:impact+")
            else:
                bflags["maxdrive"] -= 0.3; changed.append("buss:maxdrive ease")
        elif g == "MONO/bass":
            if "bass" in parts:
                flags["bass"]["mono_below"] += 30; changed.append("bass:mono-below+")
            else:
                changed.append("mono issue (no bass stem)")
        elif g == "STEREO/width":
            changed.append("width OUT (Imager unwired -> flag)")
        elif g.startswith("PERCEPT"):
            changed.append(f"{g} generation floor")
    for nm in flags:
        clamp(flags[nm])
    clamp(bflags)
    return changed, seat_db


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source"); ap.add_argument("--out", required=True)
    ap.add_argument("--stems-dir", default=None)
    ap.add_argument("--tracks", nargs="+", default=None,
                     help="explicit stem set (always wins); default resolves from --stats slug")
    ap.add_argument("--target-lufs", type=float, default=-14.0)
    ap.add_argument("--max-iter", type=int, default=10)
    ap.add_argument("--no-extract", action="store_true")
    ap.add_argument("--stats", default="dnb_ref_stats.json")
    ap.add_argument("--perceptual", action="store_true")
    ap.add_argument("--no-sweep", action="store_true",
                     help="skip the final-buss loudness sweep; land at the fixed --target-lufs "
                          "(pre-2026-07-08 behavior)")
    a = ap.parse_args()

    # genre-aware default stem set: explicit --tracks always wins; else resolve from the
    # --stats slug (dnb*/techno* -> reduced electronic set; citypop*/unknown -> ALL_TRACKS).
    if a.tracks is not None:
        print(f"stems: explicit --tracks ({len(a.tracks)}): {a.tracks}")
    else:
        slug = os.path.splitext(os.path.basename(a.stats))[0].lower()
        if slug.startswith("dnb") or slug.startswith("techno"):
            a.tracks = REDUCED_TRACKS
            print(f"stems: reduced electronic set ({len(a.tracks)}) -- stats slug '{slug}' is "
                  f"electronic, beat/synth body survives in residual: {a.tracks}")
        else:
            a.tracks = ALL_TRACKS
            print(f"stems: full set ({len(a.tracks)}) -- stats slug '{slug}' not recognized "
                  f"electronic: {a.tracks}")

    # envelope (fill cross-genre keys) -- mirrors auto_master_loop
    stats_name = a.stats
    stats = mg.load_stats(stats_name)
    if not stats:
        print("ERROR: no envelope stats (run build_reference.py)"); sys.exit(1)
    gen = None
    for k in ("vocal_ratio", "punch", "width", "width_hi", "noise"):
        if k not in stats:
            gen = gen if gen is not None else (mg.load_stats("dnb_ref_stats.json") or {})
            if gen.get(k):
                stats[k] = gen[k]
    print(f"envelope: {stats_name}")

    stems_dir = a.stems_dir or os.path.join(os.path.dirname(a.source), "stems")
    stem_paths = ensure_stems(a.source, stems_dir, a.tracks, allow_extract=not a.no_extract)
    kept, residual, sr, _ = fit_stems(a.source, stem_paths)

    # vocal seat (measure once on the source; stem gain seats it exactly to the corpus mean)
    vr, vr_instr = mg.vocal_ratio(a.source)
    seat_db, vr_seated = 0.0, vr
    if vr is not None and stats.get("vocal_ratio") and not vr_instr and vr > mg.VOCAL_FLOOR \
            and any(n in kept for n in VOCAL_STEMS):
        s = stats["vocal_ratio"]; lo, hi = s["min"] - mg.VOCAL_MARGIN, s["max"] + mg.VOCAL_MARGIN
        if not (lo <= vr <= hi):
            seat_db = round(s["mean"] - vr, 2); vr_seated = s["mean"]
            print(f"vocal seat: {vr:+.1f} dB outside [{lo:.1f}..{hi:.1f}] -> +{seat_db} dB on the vocal stem")

    # raw parts on disk: kept stems render from their extracted files; residual is written once.
    work = a.out + ".work"; os.makedirs(work, exist_ok=True)
    residual_path = os.path.join(work, "residual_raw.wav"); sf.write(residual_path, residual, sr, subtype="PCM_24")
    raw_paths = {name: stem_paths[name] for name in kept}; raw_paths["residual"] = residual_path
    gains = {name: g for name, (m, g) in kept.items()}; gains["residual"] = 1.0
    parts = dict(kept); parts["residual"] = (residual, 1.0)
    flags = {name: role_flags(name) for name in kept}; flags["residual"] = transparent()
    bflags = buss_flags()

    # LOOP: build -> grade (DSP, fast) -> route each failing gate to the owning stem -> repeat.
    cache, tried = {}, {}
    for it in range(1, a.max_iter + 1):
        build_master(raw_paths, gains, flags, bflags, seat_db, a.out, a.target_lufs, work, cache)
        res = mg.grade(a.out, stats, a.target_lufs, vr=vr_seated, vr_instr=vr_instr)
        print(f"iter {it}: {'PASS' if res['pass'] else 'FAIL ' + ','.join(res['failed'])}  "
              f"bass {res['regions']['bass']:+.1f} air {res['regions']['air']:+.1f} "
              f"woody {res['harsh']['woody']['v']:+.1f}@{res['harsh']['woody']['hz']} "
              f"sizzle {res['harsh']['sizzle']['v']:+.1f} tp {res['metrics']['tp']:+.1f}")
        if res["pass"]:
            break
        changed, seat_db = stem_adjust(res, stats, parts, sr, flags, bflags, seat_db, tried)
        print("        -> " + "; ".join(changed))
        if changed and all(("skip" in c or "generation floor" in c or "unwired" in c) for c in changed):
            print("        only unfixable gates remain; stopping."); break

    # SWEEP (default, user decision 2026-07-08): tone is fixed at the stem level above -- now sweep
    # ONLY the cheap final glue stage over ascending loudness rungs. `presum.wav` (this iteration's
    # reassembled pre-glue mix, still on disk from the last build_master call) is the sweep SOURCE;
    # the expensive stem renders do NOT re-run per rung. Grade the winner at its OWN knee LUFS
    # (Phase 4's convention -- grading a hotter winner vs the -14 floor fails LEVELS by construction).
    knee, sweep_block = a.target_lufs, None
    if not a.no_sweep:
        presum = os.path.join(work, "presum.wav")
        base_str = _bflags_to_str(bflags) + f" --lufs {a.target_lufs}"
        results = master_try._sweep(presum, os.path.join(work, "sweep"), base_str, SWEEP_RUNGS,
                                     stats, a.target_lufs, mg.LOUD_AIM,
                                     a.out + ".sweep_search.log", early_stop=True)
        for r in results:
            print(json.dumps(r))
        best = max(results, key=lambda c: c["score"])
        knee = best["lufs_rung"]
        print(json.dumps({"best": {"lufs_rung": knee, "score": best["score"]}, "knee": knee, "n": len(results)}))
        shutil.copyfile(best["out"], a.out)
        for r in results:                      # sweep candidates are D: work-dir scratch, not deliverables
            try: os.remove(r["out"])
            except OSError: pass
        sweep_block = {"rungs": [{"lufs_rung": r["lufs_rung"], "score": r["score"],
                                   "clamped": r.get("clamped", False)} for r in results],
                        "knee": knee, "best_score": best["score"]}

    # finalize: confirm perceptual on the winner
    pq = ce = sharp = None
    if a.perceptual:
        pq, ce, sharp = mg.perceptual(a.out)
    final = mg.grade(a.out, stats, knee, pq, ce, sharp, vr=vr_seated, vr_instr=vr_instr)
    print(f"\n=== STEM MASTER: {os.path.basename(a.out)} ===")
    for n, ok, detail in final["gates"]:
        print(f"  [{'PASS' if ok else 'FAIL'}] {n:<16} {detail}")
    verdict = "*** STUDIO-QUALITY PASS ***" if final["pass"] else "BEST EFFORT -> " + ",".join(final["failed"])
    print(f"  VERDICT: {verdict}   PQ {pq} CE {ce} sharp {sharp}")
    nonbase = {n: {k: v for k, v in fl.items() if transparent().get(k) != v} for n, fl in flags.items()}
    json.dump({"pass": final["pass"], "failed": final["failed"], "metrics": final["metrics"],
               "stems": list(kept), "seat_db": seat_db,
               "stem_flags": {n: d for n, d in nonbase.items() if d},
               "buss_flags": {k: v for k, v in bflags.items() if buss_flags().get(k) != v},
               "sweep": sweep_block},
              open(a.out + ".grade.json", "w"), indent=2)


if __name__ == "__main__":
    main()
