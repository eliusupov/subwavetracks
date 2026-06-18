"""Automated image generation with LM Studio model swap — detached via Task Scheduler.

Frees the 4080's VRAM for art.py's image model (FLUX.1-dev or SDXL, see `--engine`) by
unloading whatever LLM is currently loaded in LM Studio (auto-detected via `lms ps
--json` — NOT hardcoded, since the model serving Claude Code's own session changes
over time) before running art.py, then reloading that same model afterward. This MUST
run fully
detached from the calling shell: unloading the model kills the calling Claude Code
session mid-turn, and the Windows Job Object that sandboxes Claude Code's tool
subprocesses kills everything still attached to it when the job closes --
`start /min cmd /c` and Git Bash `&` both stayed attached to that job and died with it
(confirmed: the relative `art.py` path also silently failed under schtasks' default
System32 working dir, so two bugs compounded). The fix: hand off to the Task Scheduler
service, a separate process tree immune to both the job object and the session's
death, and use only absolute paths.

Usage:
  # Normal use -- dispatches a detached one-shot scheduled task and returns immediately.
  # --engine picks art.py's backend for this whole batch: flux (default, highest
  # quality, slower) or sdxl (faster, ungated). Both get the same Real-ESRGAN upscale.
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/gen_image.py \
      --prompt "neon liquid cityscape at night, cinematic" --out output/<ts>/cover.png \
      [--seed N] [--engine flux|sdxl]

  # Batch -- repeat --prompt/--out (1:1, optionally --seed) to render several images
  # through ONE unload/reload cycle instead of paying the swap cost per image.
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/gen_image.py \
      --prompt "..." --out output/<ts>/a.png --prompt "..." --out output/<ts>/b.png

  # Internal -- invoked BY the scheduled task, do not call directly.
  gen_image.py --params-file <path to JSON: {jobs: [{prompt, out, seed}, ...], task_name, log, engine}>

Progress/result land in output/gen_image_logs/<task_name>.log (the dispatching call
prints the exact path). Poll that file (e.g. via a Cron wake check) since this session
won't be able to report back once the model unloads.
"""
import argparse
import datetime
import json
import subprocess
import time
from pathlib import Path

LMS = r"C:\Users\elius\.lmstudio\bin\lms.exe"
PYTHON = r"D:\ai-music\.venv\Scripts\python.exe"
SELF = Path(__file__).resolve()
ART_PY = SELF.parent / "art.py"
REPO_ROOT = SELF.parents[2]
LOG_DIR = REPO_ROOT / "output" / "gen_image_logs"


def loaded_models() -> list[str]:
    """Identifiers of whatever LLM(s) are currently loaded in LM Studio.

    Queried fresh each time (never hardcoded) -- the model serving Claude Code's own
    session has changed before without this script being updated to match.
    """
    r = subprocess.run([LMS, "ps", "--json"], capture_output=True,
                        encoding="utf-8", errors="replace", timeout=30)
    try:
        return [m["identifier"] for m in json.loads(r.stdout)]
    except (json.JSONDecodeError, KeyError, TypeError):
        return []


def dispatch(prompts: list[str], outs: list[str], seeds: list[int | None],
             engine: str = "flux") -> None:
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    task_name = f"GenImage_{ts}"
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    params_path = LOG_DIR / f"{task_name}.json"
    log_path = LOG_DIR / f"{task_name}.log"

    jobs = [{"prompt": p, "out": str(Path(o).resolve()), "seed": s}
             for p, o, s in zip(prompts, outs, seeds)]
    params = {"jobs": jobs, "task_name": task_name, "log": str(log_path), "engine": engine}
    params_path.write_text(json.dumps(params), encoding="utf-8")

    tr = f'"{PYTHON}" "{SELF}" --params-file "{params_path}"'
    subprocess.run(["schtasks", "/create", "/tn", task_name, "/tr", tr,
                     "/sc", "once", "/st", "23:59", "/f"],
                    check=True, capture_output=True, text=True)
    subprocess.run(["schtasks", "/run", "/tn", task_name],
                    check=True, capture_output=True, text=True)

    models = loaded_models()
    print(f"[gen_image] dispatched detached task {task_name} ({len(jobs)} image(s), engine={engine})")
    if models:
        print(f"[gen_image] {', '.join(models)} will unload in ~1s -- this Claude session loses its model now")
    else:
        print(f"[gen_image] no LLM currently loaded -- nothing to unload")
    print(f"[gen_image] log: {log_path}")
    for job in jobs:
        print(f"[gen_image] output: {job['out']}")


def work(params_file: str) -> None:
    params = json.loads(Path(params_file).read_text(encoding="utf-8"))
    jobs = params["jobs"]
    engine = params.get("engine", "flux")
    log_path = Path(params["log"])
    log_path.parent.mkdir(parents=True, exist_ok=True)

    with open(log_path, "a", encoding="utf-8") as log:
        def emit(line: str) -> None:
            print(line)
            log.write(line + "\n")
            log.flush()

        def run(cmd: list[str], timeout: int = 300):
            emit(f"$ {' '.join(cmd)}")
            # encoding/errors explicit: a bare text=True decodes with the console's
            # legacy codepage, which chokes on lms's UTF-8 spinner glyphs and crashes
            # the whole script before the reload step runs -- silently leaving the LLM
            # unloaded. That's the one failure mode this script must never have.
            r = subprocess.run(cmd, capture_output=True, encoding="utf-8",
                                errors="replace", timeout=timeout)
            if r.stdout.strip():
                emit(r.stdout.rstrip())
            if r.stderr.strip():
                emit(r.stderr.rstrip())
            return r

        results = {}
        models = loaded_models()
        try:
            if models:
                emit(f"=== unloading {', '.join(models)} ===")
                for m in models:
                    run([LMS, "unload", m])
                time.sleep(2)
            else:
                emit("=== no LLM currently loaded, skipping unload ===")

            # Build ONE art.py call with all jobs - keeps model in GPU memory across images
            emit(f"=== running {engine} generation ({len(jobs)} image(s), MODEL KEPT IN MEMORY) ===")
            cmd = [PYTHON, str(ART_PY), "--engine", engine]
            for job in jobs:
                cmd.extend(["--prompt", job["prompt"], "--out", job["out"]])
            seeds = [job.get("seed") for job in jobs if job.get("seed") is not None]
            if seeds and len(seeds) == len(jobs):
                for seed in seeds:
                    cmd.extend(["--seed", str(seed)])

            r = run(cmd, timeout=1800 * len(jobs))
            for job in jobs:
                results[job["out"]] = r.returncode == 0 and Path(job["out"]).exists()
        except Exception:
            import traceback
            emit("=== EXCEPTION during generation ===")
            emit(traceback.format_exc())
        finally:
            # always reload, even if generation crashed -- this is the one step the
            # user must get back no matter what, so they can keep chatting.
            try:
                if models:
                    for m in models:
                        emit(f"=== reloading {m} ===")
                        run([LMS, "load", m, "--gpu", "max", "-y"])
                else:
                    emit("=== no LLM was loaded before, skipping reload ===")
            except Exception:
                import traceback
                emit("=== EXCEPTION during reload ===")
                emit(traceback.format_exc())

        for job in jobs:
            out = job["out"]
            emit(f"=== DONE: {'OK' if results.get(out) else 'FAILED'} -> {out} ===")

        task_name = params.get("task_name")
        if task_name:
            subprocess.run(["schtasks", "/delete", "/tn", task_name, "/f"],
                            capture_output=True, text=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", action="append")
    ap.add_argument("--out", action="append")
    ap.add_argument("--seed", action="append", type=int)
    ap.add_argument("--count", type=int, default=1,
                    help="images per --prompt/--out pair; with count > 1, _0/_1/... is "
                         "appended to each --out stem (each gets its own random seed)")
    ap.add_argument("--engine", choices=["flux", "sdxl"], default="flux",
                     help="image-gen backend for this batch: flux (default, highest quality, "
                          "slower) or sdxl (faster, ungated, lower ceiling)")
    ap.add_argument("--params-file")
    args = ap.parse_args()

    if args.params_file:
        work(args.params_file)
    elif args.prompt and args.out:
        if len(args.prompt) != len(args.out):
            ap.error("--prompt and --out must be repeated the same number of times (1:1 pairs)")
        if args.count < 1:
            ap.error("--count must be >= 1")
        if args.count > 1 and args.seed:
            ap.error("--seed cannot be combined with --count > 1 (each image needs its own seed)")
        if args.seed and len(args.seed) != len(args.prompt):
            ap.error("--seed must be omitted or repeated once per --prompt/--out pair")

        # Expand --count into numbered out paths here so the dispatch printout and the
        # per-job DONE logging reflect the real files; art.py then sees plain 1:1 pairs.
        base_seeds = args.seed if args.seed else [None] * len(args.prompt)
        prompts, outs, seeds = [], [], []
        for prompt, out, seed in zip(args.prompt, args.out, base_seeds):
            if args.count == 1:
                prompts.append(prompt); outs.append(out); seeds.append(seed)
            else:
                p = Path(out)
                for n in range(args.count):
                    prompts.append(prompt)
                    outs.append(str(p.with_name(f"{p.stem}_{n}{p.suffix}")))
                    seeds.append(None)
        dispatch(prompts, outs, seeds, engine=args.engine)
    else:
        ap.error("pass --prompt/--out (normal use, repeatable for a batch) or --params-file (internal, used by the scheduled task)")


if __name__ == "__main__":
    main()
