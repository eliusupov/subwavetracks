"""The bake loop — per engine, fully automated.

The reference fingerprint (refs/analysis.json) is shared/model-agnostic. Baking is
per engine: for each requested engine we optimize ITS OWN profile
(baked_<name>_<engine>, see engine_specs.py) by generating K seeds -> master -> score
-> tweaking the field that engine consumes -> repeat, until --target-pass takes pass
or the round/time budget runs out. Tweaks target the right knob per engine: SA3's
music_prompt, ACE 1.5's display_name style (+ effects/vocal). Reports are written per
engine under reports/<engine>/.

GPU discipline: the LLM (big) is loaded only for the tweak step and unloaded before
generation; CLAP (small) stays resident here for scoring. Generation + mastering are
shelled out to the engine venvs.

    PY=D:/ai-music/.venv-baker/Scripts/python.exe
    $PY profile_baker/bake.py --name liquid_baked --engine sa3,ace15 \
        --seeds 4 --target-pass 3 --max-rounds 6
"""
import argparse
import json
import random
import re
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
import yaml

import llm
import score as scoring
from engine_specs import SPECS, PY_SA3, profile_name

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BAKED_DIR = HERE / "baked_profiles"
CAND = HERE / "candidates"
REPORTS = HERE / "reports"
_WROTE = re.compile(r"Wrote (.+\.wav)\s*$")

TWEAK_HINTS = {
    "genre_fit": "sounds off-genre — push it harder toward classic melodic/liquid drum "
                 "& bass: rolling amen breakbeats, warm sub bass, lush jazzy chords.",
    "not_boring": "too static/repetitive — add arrangement movement: a breakdown, a build, "
                  "evolving leads, a key change, fills.",
    "bpm": "tempo drifted — reinforce a steady 172-174 bpm dnb groove.",
    "key_detectable": "harmony was muddy — make the tonality and chord progression clearer.",
}


def _run(py: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([py, *args], cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def _wrote(stdout: str) -> list[Path]:
    return [Path(m.group(1).strip()) for m in (_WROTE.search(l) for l in stdout.splitlines()) if m]


def generate(engine: str, profile: str, seed: int, out_dir: Path) -> list[Path]:
    spec = SPECS[engine]
    if spec["seed_flag"]:
        proc = _run(spec["py"], spec["script"], profile, spec["seed_flag"], str(seed),
                    "--out-dir", str(out_dir))
    else:  # SA3 takes the seed positionally
        proc = _run(spec["py"], spec["script"], profile, str(seed), "--out-dir", str(out_dir))
    raws = _wrote(proc.stdout)
    if not raws:
        print(f"    [{engine} seed {seed}] FAILED: {proc.stderr[-200:].strip()}")
    return raws


def name_takes(rnd_dir: Path) -> None:
    """Title this round's baked takes with the local LLM — baker mode, so files get a
    `baker_` prefix and the log goes to baker_track_names.md (the orchestrator's naming
    pass skips baked_* profiles, so baked names only ever come from here). Reuses
    name_tracks.py under .venv, just like mastering."""
    proc = _run(PY_SA3, "src/music_channel/name_tracks.py", str(rnd_dir), "--baked")
    if "Wrote" not in proc.stdout:
        print(f"    [name] naming skipped for {rnd_dir.name}: {proc.stderr[-160:].strip()}")


def master(raw: Path) -> Path | None:
    """Mastering REMOVED (2026-06-19): keep the raw take untouched, just rename to the
    `_master.wav` name downstream naming/scoring expect (YouTube re-normalizes, and our
    master pass was over-processing the sound). The suffix is now a label, not a step."""
    out = raw.with_name(raw.stem + "_master.wav")
    raw.replace(out)
    return out


def tweak_profile(path: Path, engine: str, worst: str, model: str | None) -> None:
    """Revise the field THIS engine consumes (engine_specs tweak_field), keyed to the
    most common failure. SA3 -> music_prompt; ACE15 -> display_name style."""
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    field = SPECS[engine]["tweak_field"]
    hint = TWEAK_HINTS.get(worst, "make it more clearly melodic liquid drum & bass.")

    if model:
        if field == "display_name":
            sys_p = ("You refine a short ACE-Step style tag (one line, under 12 words, "
                     "comma-separated). Output ONLY the revised tag — no commentary, no quotes.")
        else:
            sys_p = ("You refine a one-line Stable-Audio music prompt. Output ONLY the revised "
                     "single-line comma-separated prompt — no commentary, no quotes.")
        user = (f"Current:\n{cfg[field]}\n\nMost takes failed because: {hint} "
                f"Revise it to fix that while keeping it melodic liquid drum and bass.")
        out = llm.chat(sys_p, user, model=model, temperature=0.6, max_tokens=160)
        if out:
            cfg[field] = re.sub(r"\s+", " ", out.splitlines()[0]).strip().strip('"')
    else:
        cfg[field] = f"{cfg[field]}, {hint}"

    # not-boring also wants more arrangement variety in the fields each engine reads
    if worst == "not_boring":
        if engine == "sa3":
            cfg.setdefault("prompt_variations", [])
            extra = "a stripped breakdown then a big drop with rolling fills"
            if extra not in cfg["prompt_variations"]:
                cfg["prompt_variations"].append(extra)
        else:
            cfg.setdefault("effects_pool", [])
            extra = "reverse reverb swells"
            if extra not in cfg["effects_pool"]:
                cfg["effects_pool"].append(extra)

    with open(path, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, sort_keys=False, allow_unicode=True, width=100)
    print(f"  [tweak:{engine}] revised {field} of {path.name} (worst: {worst})")


def _np_default(o):
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    raise TypeError(f"not serializable: {type(o)}")


def write_report(engine: str, rnd: int, profile: str, results: list[dict]) -> None:
    rdir = REPORTS / engine
    rdir.mkdir(parents=True, exist_ok=True)
    ranked = sorted(results, key=lambda r: -r["centroid_sim"])   # best fit first
    mean_csim = round(float(np.mean([r["centroid_sim"] for r in results])), 3) if results else 0.0
    data = {"engine": engine, "round": rnd, "profile": profile,
            "mean_csim": mean_csim, "takes": ranked}
    (rdir / f"round_{rnd:02d}.json").write_text(
        json.dumps(data, indent=2, default=_np_default), encoding="utf-8")
    lines = [f"# Bake {engine} round {rnd} — {profile}", "",
             f"gate = objective checks only (bpm/key/quality/not-boring). "
             f"csim = CLAP fit to the reference, ranking-only. mean csim **{mean_csim}**.", "",
             "| take | pass | csim↓ | bpm | key | battery | failed |",
             "|------|------|------|-----|-----|---------|--------|"]
    for r in ranked:
        failed = ", ".join(k for k, v in r["checks"].items() if not v) or "—"
        lines.append(f"| {r['file'][:30]} | {'PASS' if r['passed'] else 'fail'} | {r['centroid_sim']} "
                     f"| {r['bpm']} | {r['key']} | {r['battery_passed']} | {failed} |")
    (rdir / f"round_{rnd:02d}.md").write_text("\n".join(lines), encoding="utf-8")


def bake_engine(name: str, engine: str, agg: dict, seeds: int, target: int, max_rounds: int,
                model: str | None, deadline: float) -> dict:
    profile = profile_name(name, engine)
    profile_path = BAKED_DIR / f"{profile}.yaml"
    if not profile_path.exists():
        print(f"[bake:{engine}] {profile_path.name} missing — run profile_synth.py first; skipping")
        return {"engine": engine, "best_round": None, "best_csim": None, "passers": 0}

    target_bpm = sum(agg["bpm_range"]) / 2
    best_round = None
    best_csim = -1.0
    for rnd in range(1, max_rounds + 1):
        print(f"\n=== {engine} ROUND {rnd}/{max_rounds} — {profile} ===")
        rnd_dir = CAND / profile / f"round_{rnd:02d}"
        rnd_dir.mkdir(parents=True, exist_ok=True)

        mastered: list[Path] = []
        for _ in range(seeds):
            seed = random.randint(1, 2**31 - 1)
            for raw in generate(engine, profile, seed, rnd_dir):
                m = master(raw)
                if m:
                    mastered.append(m)
        if not mastered:
            print(f"  [bake:{engine}] nothing generated; aborting this engine.")
            break

        results = [scoring.score_take(str(m), agg, target_bpm) for m in mastered]
        passers = [r for r in results if r["passed"]]
        round_best = max((r["centroid_sim"] for r in passers), default=-1.0)
        best_csim = max(best_csim, round_best)
        write_report(engine, rnd, profile, results)
        name_takes(rnd_dir)
        print(f"  [bake:{engine}] {len(passers)}/{len(results)} passed objective gate "
              f"(mean csim {np.mean([r['centroid_sim'] for r in results]):.3f}, "
              f"best passing csim {round_best:.3f})")

        if len(passers) >= target:
            best_round = rnd
            break
        if time.time() > deadline:
            print(f"  [bake:{engine}] time budget exhausted.")
            break
        if rnd < max_rounds:
            # Steer the tweak: fix the most common objective failure; if takes pass
            # the gate but fit is weak, push the profile toward the reference sound.
            fails = Counter(k for r in results if not r["passed"]
                            for k, v in r["checks"].items() if not v)
            worst = fails.most_common(1)[0][0] if fails else "genre_fit"
            if model:
                llm.load(model)
            try:
                tweak_profile(profile_path, engine, worst, model)
            finally:
                if model:
                    llm.unload(model)

    return {"engine": engine, "best_round": best_round, "best_csim": round(best_csim, 3),
            "passers": sum(1 for rj in (REPORTS / engine).glob("round_*.json")
                           for t in json.loads(rj.read_text(encoding="utf-8"))["takes"] if t["passed"])}


def write_summary(name: str, engine_results: list[dict]) -> None:
    lines = [f"# Bake summary — {name}", ""]
    for er in engine_results:
        eng = er["engine"]
        rounds = sorted((REPORTS / eng).glob("round_*.json"))
        outcome = f"SUCCESS in round {er['best_round']}" if er["best_round"] else "budget exhausted"
        lines += [f"## {eng}  ({profile_name(name, eng)})",
                  f"- outcome: **{outcome}**, best passing csim {er['best_csim']}",
                  "", "| round | passed/total | best take (csim) |",
                  "|-------|--------------|------------------|"]
        winners = []
        for rj in rounds:
            d = json.loads(rj.read_text(encoding="utf-8"))
            takes = d["takes"]
            npass = sum(t["passed"] for t in takes)
            best = max(takes, key=lambda t: t["centroid_sim"]) if takes else None
            lines.append(f"| {d['round']} | {npass}/{len(takes)} | "
                         f"{best['file'][:32]} ({best['centroid_sim']}) |" if best else "| — | — | — |")
            winners += [t for t in takes if t["passed"]]
        if winners:
            lines += ["", "### Passing takes"]
            for w in sorted(winners, key=lambda t: -t["centroid_sim"]):
                lines.append(f"- **{w['file']}** — csim {w['centroid_sim']}, bpm {w['bpm']}, "
                             f"{w['key']}, battery {w['battery_passed']}")
        lines.append("")
    (REPORTS / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"\n[bake] wrote {REPORTS/'summary.md'}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True, help="base name (bakes baked_<name>_<engine> per engine)")
    ap.add_argument("--engine", default="sa3,ace15")
    ap.add_argument("--seeds", type=int, default=4, help="seeds per round (per engine)")
    ap.add_argument("--target-pass", type=int, default=3, help="stop an engine when this many pass")
    ap.add_argument("--max-rounds", type=int, default=6)
    ap.add_argument("--llm", choices=["gptoss", "qwopus", "qwopus_fallback", "gemma", "none"], default="gptoss")
    ap.add_argument("--time-budget-min", type=float, default=120.0, help="budget PER engine")
    ap.add_argument("--analysis", default=None, help="reference analysis json (default refs/analysis.json)")
    args = ap.parse_args()

    engines = [e.strip() for e in args.engine.split(",") if e.strip() in SPECS]
    if not engines:
        sys.exit(f"no valid engines in '{args.engine}' (choose from {list(SPECS)})")

    agg = scoring.load_reference(Path(args.analysis) if args.analysis else None)
    model = None if args.llm == "none" else {
        "gptoss": llm.GPT_OSS, "qwopus": llm.QWOPUS,
        "qwopus_fallback": llm.QWOPUS_FALLBACK, "gemma": llm.GEMMA,
    }[args.llm]
    results = []
    for engine in engines:
        deadline = time.time() + args.time_budget_min * 60
        results.append(bake_engine(args.name, engine, agg, args.seeds, args.target_pass,
                                    args.max_rounds, model, deadline))
    write_summary(args.name, results)


if __name__ == "__main__":
    main()
