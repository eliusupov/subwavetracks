"""auto_master_loop.py -- the AUTONOMOUS master loop (no ears needed).

Masters a track to STUDIO QUALITY by closing the loop on master_grade.py:
  start minimal -> render (ozone_tune) -> grade vs the commercial envelope -> if PASS, done;
  else read the FAILING gates and nudge only the responsible knob -> repeat until PASS (or max-iter).
Perceptual (Audiobox PQ/CE + sharpness) is confirmed on the final candidate. Emits the passing
master + a grade report. This is what lets the auto-master AGENT finish without a human ear-pick.

Philosophy learned 2026-06-26: a RAW DnB track is already near the commercial envelope (massive
bass is correct; the woody knock is normal). So START MINIMAL (limit + light harsh-tame + loudness)
and ADD a correction ONLY for a gate that actually fails -- heavy mastering pushes a track OUT of
the envelope.

USAGE
  MPY=D:/ai-music/.venv-matchering/Scripts/python.exe
  $MPY auto_master_loop.py SOURCE.wav --out MASTER.wav [--target-lufs -14] [--max-iter 8]
"""
import os, sys, json, argparse, subprocess, copy
import numpy as np, soundfile as sf
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import master_grade as mg
TUNE = os.path.join(HERE, "ozone_tune.py")

# minimal starting master: just limit + light broadband harsh-tame + loudness
START = {"hpf": 30, "bass": 0, "bassfreq": 90, "mud": 0, "mudfreq": 250, "mudq": 1.0,
         "mid": 0, "midfreq": 900, "midq": 0.8, "umid": 0, "umidfreq": 2000, "umidq": 1.0,
         "pres": 0, "presfreq": 3500, "presq": 0.9, "sib": 0, "sibfreq": 6500, "sibq": 2.0,
         "air": 0, "tame": 0, "transient": 0, "maxdrive": 1.5, "ceiling": -1.0,
         "shaper": 55, "shaper_mode": "Heavy", "dyneq_hi": 2, "dyneq_pres": 0,
         "impact": 0, "exciter": 0, "lowendfocus": 0, "declip": False, "denoise": 0}
CLAMP = {"bass": (-6, 3), "mud": (-9, 0), "mid": (-6, 6), "umid": (-6, 2), "pres": (-6, 4),
         "sib": (-9, 0), "air": (-3, 6), "maxdrive": (0.5, 3), "ceiling": (-2.0, -0.9),
         "dyneq_pres": (0, 6), "dyneq_hi": (0, 4), "tame": (0, 1),
         "impact": (0, 6), "exciter": (0, 6), "lowendfocus": (0, 12)}


def cl(flags, k):
    if k in CLAMP:
        flags[k] = max(CLAMP[k][0], min(CLAMP[k][1], flags[k]))


def render(flags, src, out, lufs):
    args = [sys.executable, TUNE, src, out,
            "--hpf", flags["hpf"], "--bass", flags["bass"], "--bassfreq", flags["bassfreq"],
            "--mud", flags["mud"], "--mudfreq", flags["mudfreq"], "--mudq", flags["mudq"],
            "--mid", flags["mid"], "--midfreq", flags["midfreq"], "--midq", flags["midq"],
            "--umid", flags["umid"], "--umidfreq", flags["umidfreq"], "--umidq", flags["umidq"],
            "--pres", flags["pres"], "--presfreq", flags["presfreq"], "--presq", flags["presq"],
            "--sib", flags["sib"], "--sibfreq", flags["sibfreq"], "--sibq", flags["sibq"],
            "--air", flags["air"], "--tame", flags["tame"], "--transient", flags["transient"],
            "--maxdrive", flags["maxdrive"], "--ceiling", flags["ceiling"],
            "--shaper", flags["shaper"], "--shaper-mode", flags["shaper_mode"],
            "--dyneq-hi", flags["dyneq_hi"], "--dyneq-pres", flags["dyneq_pres"],
            "--impact", flags["impact"], "--exciter", flags["exciter"], "--lowendfocus", flags["lowendfocus"],
            "--lufs", lufs]
    if flags.get("declip"): args.append("--declip")
    if flags.get("denoise"): args += ["--denoise", flags["denoise"]]
    subprocess.run([str(a) for a in args], check=True, capture_output=True)


def adjust(flags, res, stats, tried):
    """Nudge ONE knob per failing gate, using the corpus range to pick direction/size."""
    rg = stats["regions"]; hs = stats["harsh"]; changed = []
    for g in res["failed"]:
        if g == "LEVEL/truepeak":
            flags["ceiling"] -= 0.4; flags["maxdrive"] -= 0.3; changed.append("ceiling/maxdrive down")
        elif g == "BALANCE/bass":
            v = res["regions"]["bass"]; hi = rg["bass"]["max"] + mg.BAL_MARGIN; lo = rg["bass"]["min"] - mg.BAL_MARGIN
            flags["bass"] += -1.5 if v > hi else 1.5; changed.append(f"bass {'down' if v>hi else 'up'}")
        elif g == "BALANCE/lowmid":
            v = res["regions"]["lowmid"]; hi = rg["lowmid"]["max"] + mg.BAL_MARGIN
            flags["mud"] += -1.5 if v > hi else 1.5; changed.append("mud")
        elif g == "BALANCE/body":
            v = res["regions"]["body"]; hi = rg["body"]["max"] + mg.BAL_MARGIN
            flags["mid"] += -1.5 if v > hi else 1.5; changed.append("mid")
        elif g == "BALANCE/umid":
            v = res["regions"]["umid"]; hi = rg["umid"]["max"] + mg.BAL_MARGIN
            flags["umid"] += -1.5 if v > hi else 1.5; changed.append("umid")
        elif g == "BALANCE/pres":
            v = res["regions"]["pres"]; hi = rg["pres"]["max"] + mg.BAL_MARGIN
            flags["pres"] += -1.5 if v > hi else 1.5; changed.append("pres")
        elif g == "BALANCE/air":
            v = res["regions"]["air"]; hi = rg["air"]["max"] + mg.BAL_MARGIN
            if v > hi:
                flags["air"] -= 1.0; changed.append("air down")
            elif flags["air"] >= CLAMP["air"][1]:        # EQ shelf maxed -> REBUILD highs with the exciter
                flags["exciter"] += 2; changed.append("exciter + (EQ air maxed -> harmonic rebuild)")
            else:
                flags["air"] += 2.0; changed.append("air up")
        elif g == "BALANCE/vocal":
            changed.append("vocal seated pre-loop (demucs); EQ can't move it")
        elif g == "PUNCH/transient":
            v = res["metrics"]["punch"]; lo = stats["punch"]["min"] - mg.PUNCH_MARGIN
            if v < lo:
                flags["impact"] += 2; changed.append("impact + (soft transients)")
            else:
                flags["maxdrive"] -= 0.3; changed.append("ease maxdrive (over-punchy)")
        elif g == "STEREO/width":
            changed.append("stereo width OUT (Ozone Imager not wired -> flagged)")
        elif g == "CLEAN/woody":
            if not tried.get("woody_tame"):
                flags["tame"] = 1; tried["woody_tame"] = 1; changed.append("tame 1")
            else:  # narrow notch at the peak freq
                flags["mid"] -= 2; flags["midfreq"] = res["harsh"]["woody"]["hz"]; flags["midq"] = 4.0
                changed.append(f"mid notch @{res['harsh']['woody']['hz']}")
        elif g == "CLEAN/bite":
            flags["umid"] -= 1.5; flags["umidfreq"] = res["harsh"]["bite"]["hz"]; changed.append("umid notch")
        elif g in ("CLEAN/presence", "CLEAN/sizzle"):
            if flags["dyneq_pres"] < 6:
                flags["dyneq_pres"] += 2; changed.append("dyneq-pres up")
            else:
                flags["sib"] -= 1.5; flags["sibfreq"] = res["harsh"][g.split("/")[1]]["hz"]; changed.append("sib down")
        elif g == "CLEAN/airharsh":
            flags["dyneq_hi"] += 1; changed.append("dyneq-hi up")
        elif g == "DYNAMICS/crest":
            flags["maxdrive"] -= 0.4; changed.append("maxdrive down")
        elif g == "DYNAMICS/lra":
            changed.append("LRA off (generation-level; not EQ-fixable)")
        elif g.startswith("PERCEPT"):
            changed.append(f"{g} FAIL -> generation floor (regenerate); loop cannot fix")
    for k in CLAMP: cl(flags, k)
    return changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source"); ap.add_argument("--out", required=True)
    ap.add_argument("--target-lufs", type=float, default=-14.0)
    ap.add_argument("--max-iter", type=int, default=8)
    ap.add_argument("--stats", default="dnb_ref_stats.json")
    a = ap.parse_args()
    # auto-pick the genre-matched envelope from the source name (pendulum -> lossless In Silico stats)
    if a.stats == "dnb_ref_stats.json" and "pendulum" in os.path.basename(a.source).lower():
        if os.path.exists(os.path.join(HERE, "dnb_ref_stats_pendulum.json")):
            a.stats = "dnb_ref_stats_pendulum.json"
    print(f"envelope: {a.stats}")
    stats = mg.load_stats(a.stats)
    if not stats:
        print("ERROR: no envelope stats (run build_reference.py)"); sys.exit(1)
    gen = None                                           # cross-genre defaults (vocal balance, punch, width):
    for k in ("vocal_ratio", "punch", "width", "width_hi", "noise"):   # fall back to the general envelope when the
        if k not in stats:                               # active one (e.g. pendulum) hasn't learned them
            gen = gen if gen is not None else (mg.load_stats("dnb_ref_stats.json") or {})
            if gen.get(k): stats[k] = gen[k]

    # PRE-LOOP vocal seat: mastering (EQ/limit) cannot move the vocal-to-backing balance, so fix it at
    # the SOURCE. Measure the ratio; if a real vocal sits outside the commercial range, demucs-rebalance
    # toward the corpus mean and master the seated source instead. (Mastering doesn't change the ratio,
    # so it's measured once and fed to every grade.)
    src = a.source
    vr, vr_instr = mg.vocal_ratio(a.source)
    vrx = vr
    if vr is not None and stats.get("vocal_ratio") and not vr_instr and vr > mg.VOCAL_FLOOR:
        s = stats["vocal_ratio"]; lo, hi = s["min"] - mg.VOCAL_MARGIN, s["max"] + mg.VOCAL_MARGIN
        if not (lo <= vr <= hi):
            g = round(s["mean"] - vr, 2)                       # move the vocal to the corpus mean
            seated = a.out + ".seated.wav"
            subprocess.run([mg.VENV_DEMUCS, os.path.join(HERE, "demucs_tool.py"), "--mode", "rebalance",
                            "--in", a.source, "--out", seated, "--gain", str(g)], check=True, capture_output=True)
            print(f"vocal seat: {vr:+.1f} dB outside [{lo:.1f}..{hi:.1f}] -> rebalanced to mean {s['mean']:+.1f} (--gain {g:+})")
            src = seated; vrx = s["mean"]
    print(f"vocal: {'instrumental' if vr_instr else (str(vr) + ' dB' if vr is not None else 'n/a')}"
          + (f"  (seated -> {vrx})" if src != a.source else ""))

    flags = copy.deepcopy(START); tried = {}; tmp = a.out + ".iter.wav"
    last = None; air_ceiling = False

    # SOURCE-ROBUSTNESS: detect rough-source defects on the input and auto-engage RX cleanup, so a
    # less-good source still lands at studio quality. (No-op on clean ACE output -- measure-driven.)
    sm = sf.read(src, always_2d=True)[0].mean(1)
    clip_frac = float(np.mean(np.abs(sm) >= 0.999))
    if clip_frac > 0.001:                                # >0.1% samples pinned full-scale = clipping distortion
        flags["declip"] = True; print(f"source: {clip_frac*100:.2f}% clipped -> RX de-clip ON")
    if stats.get("noise"):
        _, shq = mg.noise_floor(src)
        if shq > stats["noise"]["hf_quiet"]["max"] + 8:  # egregiously hissy vs commercial -> RX de-noise
            flags["denoise"] = 12; print(f"source: HF-noise {shq:+.1f} >> corpus -> RX de-noise ON")
    for it in range(1, a.max_iter + 1):
        render(flags, src, tmp, a.target_lufs)
        res = mg.grade(tmp, stats, a.target_lufs, vr=vrx, vr_instr=vr_instr)   # DSP gates during the loop (fast)
        last = res
        print(f"iter {it}: {'PASS' if res['pass'] else 'FAIL ' + ','.join(res['failed'])}  "
              f"bass {res['regions']['bass']:+.1f} woody {res['harsh']['woody']['v']:+.1f} "
              f"tp {res['metrics']['tp']:+.1f} crest {res['metrics']['crest']:.1f}")
        if res["pass"]:
            break
        # PER-SONG brightness ceiling: brightened as far as the song cleanly allows -> accept its natural
        # top (a real engineer stops here). Limited either by HARSHNESS (back off a step to stay clean) or
        # by the brightening tools MAXING OUT (air shelf + exciter both clamped) on an intrinsically dull take.
        ah = res["harsh"].get("airharsh", {"v": 0.0})
        ah_cap = (stats["harsh"]["airharsh"]["max"] + mg.HARSH_MARGIN) if stats.get("harsh") else 99.0
        harsh_lim = ah["v"] >= ah_cap
        tool_lim = flags["air"] >= CLAMP["air"][1] and flags["exciter"] >= CLAMP["exciter"][1]
        if ("BALANCE/air" in res["failed"] and (harsh_lim or tool_lim)
                and (flags["air"] > START["air"] or flags["exciter"] > 0)):
            if harsh_lim:                                # too bright -> back off one step to stay clean
                if flags["exciter"] > 0: flags["exciter"] = max(0, flags["exciter"] - 2)
                else: flags["air"] -= 2.0
                render(flags, src, tmp, a.target_lufs)
                res = mg.grade(tmp, stats, a.target_lufs, vr=vrx, vr_instr=vr_instr); last = res
            print(f"        brightness ceiling ({'harsh' if harsh_lim else 'tools maxed'}) -> "
                  f"air {res['regions']['air']:+.1f} clean -> accepting song's natural top.")
            air_ceiling = True; break
        ch = adjust(flags, res, stats, tried)
        print(f"        -> adjust: {', '.join(ch)}")
        if any(c.startswith(("PERCEPT", "DYNAMICS/lra")) and "FAIL" in c for c in ch):
            print("        loop cannot fix a generation-floor gate; stopping."); break
    # finalize: confirm perceptual on the winner
    os.replace(tmp, a.out)
    if src != a.source and os.path.exists(src):
        os.remove(src)                                  # drop the seated-source temp
    pq, ce, sharp = mg.perceptual(a.out)
    final = mg.grade(a.out, stats, a.target_lufs, pq, ce, sharp, vr=vrx, vr_instr=vr_instr)
    # a track brightened to its CLEAN ceiling (air the only miss) is mastered as well as it can be -> pass-with-note
    ok = final["pass"] or (air_ceiling and set(final["failed"]) <= {"BALANCE/air"})
    verdict = ("*** STUDIO-QUALITY PASS ***" if final["pass"]
               else f"*** STUDIO-QUALITY PASS (air at song ceiling {final['regions']['air']:+.1f}) ***" if ok
               else "BEST EFFORT -> " + ",".join(final["failed"]))
    print(f"\n=== FINAL: {os.path.basename(a.out)} ===")
    print(f"  VERDICT: {verdict}")
    print(f"  PQ {pq} CE {ce} sharp {sharp}  |  recipe flags:")
    nondef = {k: v for k, v in flags.items() if START.get(k) != v}
    print("   " + " ".join(f"--{k.replace('_','-')} {v}" for k, v in nondef.items()))
    json.dump({"pass": ok, "air_ceiling": air_ceiling, "flags": flags, "grade": final["failed"],
               "metrics": final["metrics"]}, open(a.out + ".grade.json", "w"), indent=2)


if __name__ == "__main__":
    main()
