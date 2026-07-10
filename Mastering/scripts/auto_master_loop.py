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
import os, sys, json, shlex, argparse, subprocess, copy
import numpy as np, soundfile as sf
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import master_grade as mg
import ozone_tune as oz
import master_try   # Phase 4: reuses master_try._sweep for the --optimize density-ladder (no reimplementation)
from master_measure import derive_baseline, curve_name_for_stats, EXTREME_TOP_TARGET
TUNE = os.path.join(HERE, "ozone_tune.py")
_CACHE = {}   # persistent VST cache: plugins load from disk ONCE, stay warm across every candidate render

# minimal starting master: just limit + light broadband harsh-tame + loudness
START = {"hpf": 30, "bass": 0, "bassfreq": 90, "mud": 0, "mudfreq": 250, "mudq": 1.0,
         "mid": 0, "midfreq": 900, "midq": 0.8, "umid": 0, "umidfreq": 2000, "umidq": 1.0,
         "pres": 0, "presfreq": 3500, "presq": 0.9, "sib": 0, "sibfreq": 6500, "sibq": 2.0,
         "air": 0, "brilliance": 0, "toproll": 0, "lowpass": 0, "tame": 0, "transient": 0,
         "maxdrive": 1.5, "ceiling": -1.0,
         "shaper": 55, "shaper_mode": "Heavy", "dyneq_hi": 2, "dyneq_pres": 0,
         "impact": 0, "exciter": 0, "lowendfocus": 0, "declip": False, "denoise": 0,
         "widen": 0, "narrow_high": 0, "mono_below": 0}
# air/exciter caps raised 6->10 (2026-07-02): AI techno tops render ~2.5 dB dark vs commercial
# (air rel-mid -18.5 raw vs -16.1 corpus mean); the old 6 caps stalled the loop at a false ceiling
# while harshness had headroom. The real limiter is the airharsh/sharp gate, not these clamps.
# air CLAMP lowered 10->4 (2026-07-08, Phase 3.3): --brilliance (a bell, doesn't drag up >15k fizz)
# now carries openness FIRST; the broadband --air shelf is only the last resort once brilliance +
# exciter both max out, so it no longer needs the wide headroom it had when it was the only lever.
CLAMP = {"bass": (-6, 3), "mud": (-9, 0), "mid": (-6, 6), "umid": (-6, 2), "pres": (-6, 4),
         "sib": (-9, 0), "air": (-3, 4), "brilliance": (-2, 10), "maxdrive": (0.5, 3), "ceiling": (-2.0, -0.9),
         "dyneq_pres": (0, 6), "dyneq_hi": (0, 4), "tame": (0, 1),
         "impact": (0, 6), "exciter": (0, 10), "lowendfocus": (0, 12),
         "widen": (0, 40), "narrow_high": (0, 8), "mono_below": (0, 200)}


def cl(flags, k):
    if k in CLAMP:
        flags[k] = max(CLAMP[k][0], min(CLAMP[k][1], flags[k]))


def render(flags, src, out, lufs):
    # In-process render with a WARM VST cache (was: subprocess ozone_tune.py per candidate, which
    # cold-loaded every plugin from disk each time). Build a full ozone_tune param dict from its own
    # defaults, then overlay the flags this loop controls -- same DSP, same output, minus the reloads.
    p = vars(oz.build_parser().parse_args([src, out]))
    p.update({k: v for k, v in flags.items() if k in p})
    p["lufs"] = lufs
    oz.render_file(p, _CACHE)


def _nudge(flags, g, res, stats, tried):
    """ONE gate's knob-delta move (factored out of adjust(), Phase 4 4.1.1) -- pure w.r.t. the
    CALLER's flags dict: mutates whatever dict it's handed, so the gate loop passes its own live
    `flags` (today's behavior, unchanged) and refine_step() (optimize mode) passes a COPY of the
    best recipe, aimed at a soft-score `worst` lane instead of a hard-failed gate, without
    touching the gate loop's state."""
    rg = stats["regions"]; changed = []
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
        # brilliance FIRST (a bell at ~8.5k -- carries openness without dragging up the >15k
        # fizz a broadband --air shelf would); exciter next (harmonic rebuild); --air shelf is
        # the LAST resort once both max out (2026-07-08, Phase 3.3 -- was: air then exciter).
        v = res["regions"]["air"]; hi = rg["air"]["max"] + mg.BAL_MARGIN
        if v > hi:
            if flags["brilliance"] > 0:
                flags["brilliance"] -= 1.5; changed.append("brilliance down")
            else:
                flags["air"] -= 1.0; changed.append("air down")
        elif flags["brilliance"] < CLAMP["brilliance"][1]:
            flags["brilliance"] += 2; changed.append("brilliance up (openness)")
        elif flags["exciter"] < CLAMP["exciter"][1]:
            flags["exciter"] += 2; changed.append("exciter + (brilliance maxed -> harmonic rebuild)")
        else:
            flags["air"] += 2.0; changed.append("air up (last resort, brilliance+exciter maxed)")
    elif g == "BALANCE/vocal":
        changed.append("vocal seated pre-loop (demucs); EQ can't move it")
    elif g == "PUNCH/transient":
        v = res["metrics"]["punch"]; lo = stats["punch"]["min"] - mg.PUNCH_MARGIN
        if v < lo:
            flags["impact"] += 2; changed.append("impact + (soft transients)")
        else:
            flags["maxdrive"] -= 0.3; changed.append("ease maxdrive (over-punchy)")
    elif g == "STEREO/width":
        # Ozone Imager IS wired (widen/narrow_high, Phase 3.4) -- narrow band 2-4 width% for a
        # too-narrow mix, or trim the highs' width for an over-wide/phase-loose top.
        v = res["metrics"]["width"]
        if stats.get("width"):
            s = stats["width"]; lo, hi = s["min"] - mg.WIDTH_MARGIN, s["max"] + mg.WIDTH_MARGIN
            if v < lo:
                flags["widen"] = min(flags.get("widen", 0) + 10, 40); changed.append("widen +")
            else:
                flags["narrow_high"] = min(flags.get("narrow_high", 0) + 2, 8); changed.append("narrow_high +")
        else:
            changed.append("stereo width OUT (no width envelope for this genre -> flagged)")
    elif g == "MONO/bass":
        # mono the sub below N Hz (club-safe low end); widen the corner if still failing.
        flags["mono_below"] = min((flags.get("mono_below", 0) + 60) if flags.get("mono_below") else 90, 200)
        changed.append(f"mono_below {flags['mono_below']}")
    elif g == "SHAPE/tilt":
        # curve-aware tilt gate (1c, master_grade.py): dark 6-10k deficit -> brilliance (same
        # lever BALANCE/air uses); hot extreme top (16-20k) -> the bounded low-pass corner
        # master_measure.derive_baseline() uses for the same defect.
        met = res["metrics"]
        if met.get("shape_open") is not None and met["shape_open"] > 3.5:
            flags["brilliance"] += 2; changed.append("brilliance + (SHAPE/tilt open deficit)")
        if met.get("xtop") is not None and met["xtop"] > EXTREME_TOP_TARGET + 8:
            flags["lowpass"] = float(int(np.clip(16800 - (met["xtop"] - EXTREME_TOP_TARGET) * 80, 15800, 16800)))
            changed.append(f"lowpass {flags['lowpass']} (SHAPE/tilt xtop hot)")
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
        if flags["dyneq_hi"] < CLAMP["dyneq_hi"][1]:
            flags["dyneq_hi"] += 1; changed.append("dyneq-hi up")
        else:   # dynamic EQ maxed -> steep low-pass, mirrors stem_master's buss default (14500 floor)
            flags["lowpass"] = 16000 if flags["lowpass"] == 0 else max(14500, flags["lowpass"] - 300)
            changed.append(f"lowpass {flags['lowpass']} (dyneq-hi maxed)")
    elif g == "DYNAMICS/crest":
        flags["maxdrive"] -= 0.4; changed.append("maxdrive down")
    elif g == "DYNAMICS/lra":
        changed.append("LRA off (generation-level; not EQ-fixable)")
    elif g == "PERCEPT/sharp":
        # PROMOTED from "generation floor" (2026-07-08, clean-priority follow-up -- user decision:
        # "make it sound the best it can, and clean, regardless of generation"). Same harshness
        # toolchain as CLEAN/airharsh, one tier further once it maxes out: dyneq-hi -> lowpass ladder
        # (floor 14500) -> brilliance down -> air down. Never maxdrive/density here -- sharpness is
        # spectral (what's THERE), not level (how LOUD it is).
        if flags["dyneq_hi"] < CLAMP["dyneq_hi"][1]:
            flags["dyneq_hi"] += 1; changed.append("dyneq-hi up (PERCEPT/sharp)")
        elif flags["lowpass"] == 0 or flags["lowpass"] > 14500:
            flags["lowpass"] = 16000 if flags["lowpass"] == 0 else max(14500, flags["lowpass"] - 300)
            changed.append(f"lowpass {flags['lowpass']} (PERCEPT/sharp)")
        elif flags["brilliance"] > CLAMP["brilliance"][0]:
            flags["brilliance"] -= 1.5; changed.append("brilliance down (PERCEPT/sharp)")
        elif flags["air"] > CLAMP["air"][0]:
            flags["air"] -= 1.0; changed.append("air down (PERCEPT/sharp)")
        # else: toolchain exhausted -- changed stays [] for this call; the clean-pass loop's caller
        # reads an empty `ch` as "nothing left an EQ move can fix" and tries the quieter-rung fallback.
    elif g.startswith("PERCEPT"):
        changed.append(f"{g} FAIL -> generation floor (regenerate); loop cannot fix")
    return changed


def adjust(flags, res, stats, tried):
    """Nudge ONE knob per failing gate (gate-LOOP path, unchanged behavior): calls _nudge() for
    every failing gate against the loop's own live `flags`, then clamps once at the end -- exactly
    as before the Phase 4 refactor (same order, same single end-of-call clamp pass)."""
    changed = []
    for g in res["failed"]:
        changed += _nudge(flags, g, res, stats, tried)
    for k in CLAMP: cl(flags, k)
    return changed


DENSITY_LADDER = [{}, {"comp": 2, "tape": 2}, {"comp": 4, "tape": 3, "clip": 1.5}, {"comp": 5, "tape": 4, "clip": 2}]
SWEEP_RUNGS = [-14, -12, -11, -10, -9]

# soft_score() `worst`-lane name -> the master_grade gate name _nudge() knows how to fix.
# Omitted on purpose: "loudness" (the density ladder + sweep own it, not an EQ move) and
# "perc/sharp" (generation-floor, same as adjust()'s own PERCEPT branch -- a no-op there too).
SCORE_LANE_TO_GATE = {
    "tone/bass": "BALANCE/bass", "tone/lowmid": "BALANCE/lowmid", "tone/body": "BALANCE/body",
    "tone/umid": "BALANCE/umid", "tone/pres": "BALANCE/pres", "tone/air": "BALANCE/air",
    "harsh/woody": "CLEAN/woody", "harsh/bite": "CLEAN/bite", "harsh/presence": "CLEAN/presence",
    "harsh/sizzle": "CLEAN/sizzle", "harsh/airharsh": "CLEAN/airharsh",
    "dyn/crest": "DYNAMICS/crest", "dyn/punch": "PUNCH/transient",
    "width/full": "STEREO/width", "width/high": "STEREO/width",
    "shape/open": "SHAPE/tilt", "shape/top": "SHAPE/tilt", "shape/xtop": "SHAPE/tilt",
    "mono": "MONO/bass",
}


def refine_step(flags, res, worst, stats, tried):
    """Targeted refinement (4.1.3): the SAME _nudge() mapping the gate loop uses, aimed at the
    top SCORE lane (continuous `worst`, from soft_score) instead of a hard-failed gate -- lets it
    polish a lane that's inside the hard-gate margin but still costing score. Tries the next lane
    down when a lane has no mapped gate, or the mapped gate's branch has nothing to do (e.g.
    SHAPE/tilt below its hard threshold -- would render an identical file for free)."""
    for lane, _pts in worst:
        gate = SCORE_LANE_TO_GATE.get(lane)
        if not gate:
            continue
        ch = _nudge(flags, gate, res, stats, tried)
        if ch:
            for k in CLAMP: cl(flags, k)
            return gate, ch
    return None, []


def _dict_to_flags_str(d):
    """ozone_tune param dict -> its CLI flags string (inverse of build_parser().parse_args)."""
    parts = []
    for k, v in d.items():
        if k in ("inp", "out"):
            continue
        flag = "--" + k.replace("_", "-")
        if isinstance(v, bool):
            if v: parts.append(flag)
        elif v is not None:
            parts.append(f"{flag} {v}")
    return " ".join(parts)


def _parse_recipe(src, out, flags_str):
    return vars(oz.build_parser().parse_args([src, out, *shlex.split(flags_str)]))


def _grade_only(out, stats, target_lufs, score_lufs=mg.LOUD_AIM, vr=None, vr_instr=None):
    """Grade+score an ALREADY-RENDERED file -- no render (used by the clean-priority selection to
    re-grade a sweep/refine candidate whose .wav is already on disk: cheap, just analysis, no VST
    pass)."""
    pq, ce, sharp = mg.perceptual(out)
    res = mg.grade(out, stats, target_lufs, pq, ce, sharp, vr=vr, vr_instr=vr_instr)
    sc = mg.soft_score(res, stats, score_lufs)
    return res, sc


def _render_and_grade(p, out, stats, target_lufs, score_lufs, vr=None, vr_instr=None):
    """Render+grade+score on THIS module's own warm _CACHE (the refinement step's evaluator --
    same mg.grade/mg.perceptual/mg.soft_score master_try.run_one uses, called in-process so
    refinement stays on the gate loop's cache instead of warming a second one via master_try)."""
    oz.render_file(p, _CACHE)
    return _grade_only(out, stats, target_lufs, score_lufs, vr, vr_instr)


def _dirty_gates(res):
    """The gates the CLEAN PASS owns: perceived sharpness + any full-range resonance band."""
    return [g for g in res["failed"] if g == "PERCEPT/sharp" or g.startswith("CLEAN/")]


def _clean_ok(res):
    return not _dirty_gates(res)


def run_optimize(flags0, src, a, stats, vrx, vr_instr, log):
    """--optimize (Task 4.1): density ladder x drive-coupled sweep (imports master_try._sweep,
    step 2) -> targeted refinement (step 3) -> deadlock guard (step 4). Returns (winner_out,
    winner_flags, n_renders, best_score, knee_lufs, history); caller finalizes + writes grade.json."""
    a_budget = max(1, a.budget)
    out_dir = os.path.dirname(a.out) or "."
    # `renders` counts SCORED CANDIDATES (one per sweep rung / refinement step), not every internal
    # ffmpeg/VST call -- a rung's <=2 drive-bump corrections inside _sweep don't count separately
    # (bounded already, and the budget's job is to cap EXPLORATION width, not micro-account ffmpeg
    # calls). This is also what makes the progressive `rungs = SWEEP_RUNGS[:remaining]` slicing below
    # land exactly at a_budget candidates across the ladder (ponytail: simplest correct accounting).
    made, renders, scored = [], 0, []          # scored: (score, clean_ok, out, flags_dict)

    base_str = _dict_to_flags_str(flags0) + f" --lufs {a.target_lufs}"
    for i, density in enumerate(DENSITY_LADDER):
        if renders >= a_budget:
            break
        dstr = " ".join(f"--{k} {v}" for k, v in density.items())
        cand_str = f"{base_str} {dstr}".strip()
        rungs = SWEEP_RUNGS[:max(1, a_budget - renders)]
        out_base = os.path.join(out_dir, f"opt_d{i}")
        results = master_try._sweep(src, out_base, cand_str, rungs, stats, a.target_lufs,
                                     mg.LOUD_AIM, log, early_stop=True)
        renders += len(results)
        for r in results:
            made.append(r["out"])
            # clean-priority selection (2026-07-08): re-grade each already-rendered candidate (no
            # extra VST pass) so the ladder pick can prefer clean-passing over merely higher-scoring.
            res_c, _ = _grade_only(r["out"], stats, a.target_lufs, mg.LOUD_AIM, vrx, vr_instr)
            scored.append((r["score"], _clean_ok(res_c), r["out"], _parse_recipe(src, r["out"], r["recipe"])))

    if not scored:   # budget exhausted before any sweep rung -- fall back to R0 alone, no density
        out0 = os.path.join(out_dir, "opt_d0_fallback.wav")
        p0 = _parse_recipe(src, out0, base_str)
        res0, sc0 = _render_and_grade(p0, out0, stats, a.target_lufs, mg.LOUD_AIM, vrx, vr_instr)
        made.append(out0); renders += 1
        scored.append((sc0["score"], _clean_ok(res0), out0, p0))

    # clean-first, then score (cheap: just the comparison key -- the clean flag above is already computed).
    best_score, _best_clean, best_out, best_flags = max(scored, key=lambda c: (c[1], c[0]))

    # targeted refinement (4.1.3) + deadlock guard (4.1.3/4)
    tried, history, unchanged = {}, [], 0
    cur_p, cur_out = best_flags, best_out
    pq, ce, sharp = mg.perceptual(cur_out)
    cur_res = mg.grade(cur_out, stats, a.target_lufs, pq, ce, sharp, vr=vrx, vr_instr=vr_instr)
    cur_sc = mg.soft_score(cur_res, stats, mg.LOUD_AIM)
    for i in range(1, a.refine + 1):
        if renders >= a_budget:
            break
        cand_flags = copy.deepcopy(cur_p)
        gate, ch = refine_step(cand_flags, cur_res, cur_sc["worst"], stats, tried)
        if not gate:
            break                                     # nothing left an EQ move can fix
        out_r = os.path.join(out_dir, f"opt_refine_{i}.wav")
        cand_flags["out"] = out_r
        res_r, sc_r = _render_and_grade(cand_flags, out_r, stats, a.target_lufs, mg.LOUD_AIM, vrx, vr_instr)
        made.append(out_r); renders += 1

        # deadlock guard: did fixing `gate` break a gate the predecessor had passed? If a LATER
        # step fixes THAT gate and re-breaks this one -> ping-pong (the documented air<->sharp
        # grind) -- stop, prefer the not-harsh (sharp-passing) side. Catches the observed 2-cycle,
        # not arbitrary longer cycles (ponytail: matches the real failure mode, not a generalized
        # N-cycle detector).
        broken = set(res_r["failed"]) - set(cur_res["failed"])
        cleared = gate not in res_r["failed"] and gate in cur_res["failed"]
        deadlock = False
        if cleared and broken:
            pair = (gate, next(iter(broken)))
            if (pair[1], pair[0]) in history:
                deadlock = True
                a_sharp = "PERCEPT/sharp" in cur_res["failed"]; b_sharp = "PERCEPT/sharp" in res_r["failed"]
                keep_new = (not b_sharp and a_sharp) or (a_sharp == b_sharp and sc_r["score"] > cur_sc["score"])
                if keep_new and sc_r["score"] > best_score:
                    best_score, best_out, best_flags = sc_r["score"], out_r, cand_flags
                history.append(f"deadlock {pair} -> kept {'new' if keep_new else 'previous'} (sharp-passing preferred)")
            else:
                history.append(pair)
        if deadlock:
            break

        if sc_r["score"] > cur_sc["score"]:
            cur_p, cur_out, cur_res, cur_sc = cand_flags, out_r, res_r, sc_r
            unchanged = 0
            if sc_r["score"] > best_score:
                best_score, best_out, best_flags = sc_r["score"], out_r, cand_flags
        else:
            unchanged += 1
        if unchanged >= 2:
            break

    # best_res is the CLEAN PASS starting point. Re-derive from best_out (cheap: grade-only, no
    # render -- the file's already on disk) rather than trusting cur_res: best_out can diverge from
    # cur_out on a deadlock-guard round (best updates there without cur following), so this is the
    # one path that's always correct.
    best_res, best_sc = _grade_only(best_out, stats, a.target_lufs, mg.LOUD_AIM, vrx, vr_instr)

    # CLEAN PASS (2026-07-08, user decision: "make it sound the best it can, and clean, regardless
    # of generation" -- cleanliness now outranks score). While the current winner still fails
    # PERCEPT/sharp or any CLEAN/* gate, nudge the SPECIFIC dirty gate(s) on a COPY of the winner
    # recipe (reusing _nudge -- the same knobs the gate loop already drives) and re-render+grade,
    # accepting a cleaner render even at a LOWER score. Bounded by its own --clean-budget (on top of
    # --budget) so this can't run away; stops the moment it's clean, a round makes no progress
    # (tools clamped out), or the budget is spent.
    clean_tried, clean_history = {}, []
    clean_p, clean_out, clean_res, clean_sc = best_flags, best_out, best_res, best_sc
    clean_renders, tried_quieter = 0, False
    while not _clean_ok(clean_res) and clean_renders < a.clean_budget:
        dirty = _dirty_gates(clean_res)
        cand_flags = copy.deepcopy(clean_p)
        ch = []
        for g in dirty:
            ch += _nudge(cand_flags, g, clean_res, stats, clean_tried)
        for k in CLAMP: cl(cand_flags, k)
        if not ch:
            # EQ toolchain exhausted -- last clean-pass candidate (point 4): the winner's recipe one
            # sweep rung QUIETER (crest/limiter-driven sharpness an EQ move can't reach). Tried once.
            if tried_quieter:
                break
            cur_lufs = clean_p.get("lufs", a.target_lufs)
            if cur_lufs not in SWEEP_RUNGS or SWEEP_RUNGS.index(cur_lufs) == 0:
                break
            idx = SWEEP_RUNGS.index(cur_lufs); quieter = SWEEP_RUNGS[idx - 1]
            cand_flags = copy.deepcopy(clean_p)
            cand_flags["lufs"] = quieter
            cand_flags["maxdrive"] = max(0.5, cand_flags.get("maxdrive", 1.5) + (quieter - cur_lufs))
            for k in CLAMP: cl(cand_flags, k)
            ch = [f"lufs {quieter} (one rung quieter, EQ tools exhausted)"]
            tried_quieter = True
        out_c = os.path.join(out_dir, f"opt_clean_{clean_renders + 1}.wav")
        cand_flags["out"] = out_c
        res_c, sc_c = _render_and_grade(cand_flags, out_c, stats, a.target_lufs, mg.LOUD_AIM, vrx, vr_instr)
        made.append(out_c); renders += 1; clean_renders += 1
        clean_history.append({"gate": dirty, "change": ch, "clean": _clean_ok(res_c),
                               "sharp": res_c["metrics"]["sharp"]})

        d_before, d_after = len(_dirty_gates(clean_res)), len(_dirty_gates(res_c))
        s_before, s_after = clean_res["metrics"]["sharp"], res_c["metrics"]["sharp"]
        progressed = d_after < d_before or (d_after == d_before and None not in (s_before, s_after)
                                             and s_after < s_before - 0.005)
        if not progressed:
            break                                        # clamped/plateaued -- stop spending budget
        clean_p, clean_out, clean_res, clean_sc = cand_flags, out_c, res_c, sc_c

    best_out, best_flags, best_score = clean_out, clean_p, clean_sc["score"]
    achieved_clean = _clean_ok(clean_res)
    clean_note = None
    if not achieved_clean:
        # ship the LOWEST-sharp candidate found (monotonic improvement trail -- never regresses),
        # not necessarily the highest score, per the user decision; note what was tried.
        tried_desc = "; ".join(f"{','.join(h['gate'])}: {'; '.join(h['change'])}" for h in clean_history) \
                     or "no clean-pass candidate available"
        clean_note = (f"clean pass tried {clean_renders}/{a.clean_budget}, "
                      f"best sharp {clean_res['metrics']['sharp']} ({tried_desc})")
    clean_info = {"tried": clean_renders, "achieved_clean": achieved_clean,
                  "final_sharp": clean_res["metrics"]["sharp"], "note": clean_note}

    for p in made:                                     # cleanup every non-winner render
        if p != best_out and os.path.exists(p):
            os.remove(p)
    return best_out, best_flags, len(made), best_score, best_flags.get("lufs", a.target_lufs), history, clean_info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source"); ap.add_argument("--out", required=True)
    ap.add_argument("--target-lufs", type=float, default=-14.0)
    ap.add_argument("--max-iter", type=int, default=8)
    ap.add_argument("--stats", default="dnb_ref_stats.json")
    ap.add_argument("--instrumental", action="store_true",
                    help="genre is instrumental -> skip the demucs vocal-ratio probe (saves a model load; "
                         "mastering can't move the ratio anyway and the vocal gate is skipped)")
    ap.add_argument("--ref", default=None, help="reference tonal-balance curve .npy for the measured "
                    "baseline start (default: derived from --stats name, e.g. dnb_ref_stats.json -> "
                    "dnb_ref_curve.npy)")
    ap.add_argument("--no-baseline", action="store_true",
                    help="skip the measured baseline start (1d); use the old flat START (A/B bench only)")
    ap.add_argument("--optimize", action="store_true", help="Phase 4: after the gate loop reaches R0, run the "
                    "density ladder x drive-coupled loudness sweep + targeted refinement to find the BEST "
                    "recipe (not just the first PASS) -- ADDITIVE, the plain loop path above is unchanged "
                    "when this flag is absent.")
    ap.add_argument("--refine", type=int, default=6, help="--optimize only: max targeted-refinement candidates "
                    "after the density ladder (plateau-stops after 2 unchanged).")
    ap.add_argument("--budget", type=int, default=14, help="--optimize only: hard cap on total renders across "
                    "the density ladder + sweep rungs + refinement.")
    ap.add_argument("--clean-budget", type=int, default=6, help="--optimize only: extra bounded budget, ON TOP "
                    "of --budget, spent forcing the global-best winner CLEAN (PERCEPT/sharp + any CLEAN/* gate) "
                    "via targeted EQ nudges -- cleanliness outranks score (user decision 2026-07-08); stops on "
                    "clean, a non-improving round, or this budget.")
    a = ap.parse_args()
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
    vr, vr_instr = (None, True) if a.instrumental else mg.vocal_ratio(a.source)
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

    # 1d: seed START from a MEASUREMENT instead of flat -- the baseline lands ~80% of the tone in
    # one shot, so the loop spends fewer iterations rediscovering what master_measure already knows.
    if not a.no_baseline:
        ref_name = a.ref or curve_name_for_stats(a.stats)
        ref_path = next((p for p in (ref_name, os.path.join(HERE, ref_name),
                                      os.path.join(HERE, os.path.basename(ref_name))) if os.path.exists(p)), None)
        if ref_path:
            baseline = derive_baseline(src, ref_path)
            flags.update(baseline)
            for k in CLAMP: cl(flags, k)
            print(f"baseline (measured vs {os.path.basename(ref_path)}): "
                  + " ".join(f"{k}={v}" for k, v in baseline.items()))
        else:
            print(f"baseline: no ref curve found for '{ref_name}' -> flat start")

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
        tool_lim = (flags["brilliance"] >= CLAMP["brilliance"][1] and flags["exciter"] >= CLAMP["exciter"][1]
                    and flags["air"] >= CLAMP["air"][1])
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

    if a.optimize:
        # R0 = the gate loop's flags dict above (PASS or its best iter at max-iter). The ladder
        # re-renders R0 fresh through master_try._sweep (step 2), so the loop's own scratch `tmp`
        # is superseded -- drop it rather than folding it in, keeps run_optimize's bookkeeping simple.
        if os.path.exists(tmp):
            os.remove(tmp)
        log = a.out + ".optimize_search.log"
        winner_out, winner_flags, n, best_score, knee, history, clean_info = run_optimize(
            flags, src, a, stats, vrx, vr_instr, log)
        if src != a.source and os.path.exists(src):
            os.remove(src)                                  # drop the seated-source temp
        os.replace(winner_out, a.out)
        pq, ce, sharp = mg.perceptual(a.out)
        # final grade vs the WINNER's own loudness landing (the knee the sweep chose), not the
        # gate-loop's --target-lufs: the optimizer INTENTIONALLY lands hotter than -14 ("-14 is a
        # floor, not a ceiling"), so grading vs -14 would fail LEVEL/lufs on every good loud master
        # by construction; vs the knee, LEVEL/lufs verifies the render actually landed there.
        final = mg.grade(a.out, stats, knee, pq, ce, sharp, vr=vrx, vr_instr=vr_instr)
        verdict = "*** STUDIO-QUALITY PASS ***" if final["pass"] else "BEST EFFORT -> " + ",".join(final["failed"])
        if not final["pass"] and clean_info.get("note"):
            verdict += f"  [{clean_info['note']}]"
        print(f"\n=== FINAL (optimize): {os.path.basename(a.out)} ===")
        print(f"  VERDICT: {verdict}")
        print(f"  PQ {pq} CE {ce} sharp {sharp}  |  candidates {n}  best_score {best_score}  knee_lufs {knee}")
        print(f"  clean pass: tried {clean_info['tried']}  achieved_clean {clean_info['achieved_clean']} "
              f" final_sharp {clean_info['final_sharp']}")
        json.dump({"pass": final["pass"], "air_ceiling": False, "flags": winner_flags, "grade": final["failed"],
                   "metrics": final["metrics"],
                   "optimize": {"candidates": n, "best_score": best_score, "knee_lufs": knee, "history": history,
                                "clean_pass": {"tried": clean_info["tried"],
                                               "achieved_clean": clean_info["achieved_clean"],
                                               "final_sharp": clean_info["final_sharp"]}}},
                  open(a.out + ".grade.json", "w"), indent=2)
        return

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
