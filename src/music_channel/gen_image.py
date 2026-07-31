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
  # Generation jobs default to square (art.py --square) -- these stills usually fill
  # cover_art.py's square art window, so they're generated at that aspect ratio directly
  # instead of a 16:9 render getting center/edge-cropped down to it afterward. Pass
  # --render-res WxH for a different aspect (e.g. vertical 832x1216 for a Shorts pool).
  # --character <name> renders a recurring girl on her locked recipe (with --engine wai
  # this loads her LoRA UNet-only at her CFG/steps -- the on-recipe way to render her).
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/gen_image.py \
      --prompt "neon liquid cityscape at night, cinematic" --out output/<ts>/cover.png \
      [--seed N] [--engine flux|sdxl|wai] [--character mira] [--render-res WxH]

  # Batch -- repeat --prompt/--out (1:1, optionally --seed) to render several images
  # through ONE unload/reload cycle instead of paying the swap cost per image.
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/gen_image.py \
      --prompt "..." --out output/<ts>/a.png --prompt "..." --out output/<ts>/b.png

  # Upscale-only -- Real-ESRGAN x4 an already-rendered still, no generation. Same
  # detached unload/reload (the upscaler is small but still needs the LLM's VRAM freed).
  # Repeat --upscale-input/--out (1:1) to batch several through one model load.
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/gen_image.py \
      --upscale-input output/<ts>/raw.png --out output/<ts>/raw_enhanced.png

  # Internal -- invoked BY the scheduled task, do not call directly.
  gen_image.py --params-file <path to JSON: {jobs: [{prompt, out, seed}, ...] OR
      [{input, out}, ...], task_name, log, engine}>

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

    Returns [] when LM Studio isn't installed/running at all (the normal case now that no
    local text LLM is used) -- run_full_flow.py calls this at dispatch and must not crash.
    """
    try:
        r = subprocess.run([LMS, "ps", "--json"], capture_output=True,
                            encoding="utf-8", errors="replace", timeout=30)
        return [m["identifier"] for m in json.loads(r.stdout)]
    except (json.JSONDecodeError, KeyError, TypeError, OSError, subprocess.SubprocessError):
        return []


def dispatch(prompts: list[str] | None, outs: list[str], seeds: list[int | None] | None = None,
             engine: str = "flux", allow_text: bool = False, no_upscale: bool = False,
             init_image: str | None = None, strength: float | None = None,
             upscale_inputs: list[str] | None = None, character: str | None = None,
             render_res: str | None = None, hidiffusion: bool = False,
             negative: str | None = None, persona: str | None = None,
             lora_scale: float | None = None, cfg: float | None = None) -> None:
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    task_name = f"GenImage_{ts}"
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    params_path = LOG_DIR / f"{task_name}.json"
    log_path = LOG_DIR / f"{task_name}.log"

    if upscale_inputs:
        jobs = [{"input": str(Path(i).resolve()), "out": str(Path(o).resolve())}
                 for i, o in zip(upscale_inputs, outs, strict=False)]
    else:
        jobs = [{"prompt": p, "out": str(Path(o).resolve()), "seed": s}
                 for p, o, s in zip(prompts, outs, seeds, strict=False)]
    params = {"jobs": jobs, "task_name": task_name, "log": str(log_path), "engine": engine,
              "allow_text": allow_text, "no_upscale": no_upscale,
              "init_image": str(Path(init_image).resolve()) if init_image else None,
              "strength": strength, "character": character, "render_res": render_res,
              "hidiffusion": hidiffusion, "negative": negative, "persona": persona,
              "lora_scale": lora_scale, "cfg": cfg}
    params_path.write_text(json.dumps(params), encoding="utf-8")

    # Task Scheduler does NOT capture the /tr process's own stdout/stderr -- if the process
    # crashes before work() opens its log (argparse error, module-level import failure, an
    # encoding crash under the task's console codepage, etc.), the failure is invisible:
    # `schtasks /query /v` shows `Last Result: 1` with no log file at all. Fix: write a tiny
    # .cmd wrapper with the redirect baked in, and point /tr at that ONE file. Do NOT inline
    # a `cmd /c "..."` command with embedded quotes into /tr directly -- Python's
    # subprocess.run(list) re-escapes embedded quotes (list2cmdline) differently than a raw
    # shell invocation does, corrupting cmd.exe's doubled-outer-quote parsing and making
    # `schtasks /create` itself fail (confirmed 2026-07-02, full writeup in
    # animate_cover.py's dispatch()). A single quoted path to a wrapper file needs no
    # nested-quote gymnastics and matches the plain-path pattern that has always worked.
    raw_log_path = LOG_DIR / f"{task_name}.raw.log"
    wrapper_path = LOG_DIR / f"{task_name}.cmd"
    # PYTHONUTF8=1: force the detached task's Python into UTF-8 mode so printing/logging a special
    # char from the prompt or character sheet can't crash under the task console's cp1252 codepage
    # (an UnicodeEncodeError post-save was marking finished images "FAILED", 2026-07-05).
    wrapper_path.write_text(
        f'@echo off\r\nset PYTHONUTF8=1\r\n"{PYTHON}" "{SELF}" --params-file "{params_path}" > "{raw_log_path}" 2>&1\r\n',
        encoding="utf-8")
    tr = f'"{wrapper_path}"'
    subprocess.run(["schtasks", "/create", "/tn", task_name, "/tr", tr,
                     "/sc", "once", "/st", "23:59", "/f"],
                    check=True, capture_output=True, text=True)
    subprocess.run(["schtasks", "/run", "/tn", task_name],
                    check=True, capture_output=True, text=True)

    models = loaded_models()
    mode_desc = "upscale-only" if upscale_inputs else f"engine={engine}"
    print(f"[gen_image] dispatched detached task {task_name} ({len(jobs)} image(s), {mode_desc})")
    if models:
        print(f"[gen_image] {', '.join(models)} will unload in ~1s -- this Claude session loses its model now")
    else:
        print("[gen_image] no LLM currently loaded -- nothing to unload")
    print(f"[gen_image] log: {log_path}")
    print(f"[gen_image] raw crash log (if the task fails to launch): {raw_log_path}")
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

            # Full-flow GPU stage: confirm the VRAM is actually free (unload settled, no parallel
            # job) before art.py loads its model -- wait if not. See cache_env.ensure_gpu_free.
            emit("=== waiting for GPU to be free ===")
            try:
                from music_channel import cache_env
            except ImportError:
                import cache_env  # script-dir on sys.path when run directly
            cache_env.ensure_gpu_free()

            # Build ONE art.py call with all jobs - keeps model in GPU memory across images
            if jobs and "input" in jobs[0]:
                emit(f"=== running Real-ESRGAN upscale-only ({len(jobs)} image(s), MODEL KEPT IN MEMORY) ===")
                cmd = [PYTHON, str(ART_PY)]
                for job in jobs:
                    cmd.extend(["--input", job["input"], "--out", job["out"]])
            else:
                emit(f"=== running {engine} generation ({len(jobs)} image(s), MODEL KEPT IN MEMORY) ===")
                cmd = [PYTHON, str(ART_PY), "--engine", engine]
                # --render-res renders at an explicit WxH (e.g. vertical 832x1216 for a Shorts
                # pool); otherwise default to --square, since the common case is cover stills
                # that feed cover_art.py's square art window (avoids cropping a 16:9 render to it).
                if params.get("render_res"):
                    cmd.extend(["--render-res", params["render_res"]])
                else:
                    cmd.append("--square")
                # --character renders a recurring girl on her locked recipe (with --engine wai,
                # this loads her LoRA UNet-only at her CFG/steps -- see art.py / characters.py).
                if params.get("character"):
                    cmd.extend(["--character", params["character"]])
                    if params.get("lora_scale") is not None:
                        cmd.extend(["--lora-scale", str(params["lora_scale"])])
                    if params.get("cfg") is not None:
                        cmd.extend(["--cfg", str(params["cfg"])])
                if params.get("persona"):
                    cmd.extend(["--persona", params["persona"]])
                if params.get("allow_text"):
                    cmd.append("--allow-text")
                if params.get("no_upscale"):
                    cmd.append("--no-upscale")
                if params.get("hidiffusion"):
                    cmd.append("--hidiffusion")
                if params.get("negative"):
                    cmd.extend(["--negative", params["negative"]])
                if params.get("init_image"):
                    cmd.extend(["--init-image", params["init_image"]])
                    if params.get("strength") is not None:
                        cmd.extend(["--strength", str(params["strength"])])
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
            Path(LOG_DIR / f"{task_name}.cmd").unlink(missing_ok=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", action="append")
    ap.add_argument("--out", action="append")
    ap.add_argument("--seed", action="append", type=int)
    ap.add_argument("--count", type=int, default=1,
                    help="images per --prompt/--out pair; with count > 1, _0/_1/... is "
                         "appended to each --out stem (each gets its own random seed)")
    ap.add_argument("--engine", choices=["flux", "flux-anime", "sdxl", "wai"],
                     default="flux",
                     help="image-gen backend: flux (default) | flux-anime (FLUX + anime + NSFW LoRAs) | "
                          "sdxl (DreamShaper XL) | wai (WAI-NSFW)")
    ap.add_argument("--allow-text", action="store_true",
                     help="drop 'text/watermark/logo/signature' from the negative prompt, "
                          "for renders that want legible text/branding to actually render")
    ap.add_argument("--no-upscale", action="store_true",
                     help="skip the Real-ESRGAN x4 upscale pass -- quick draft at generation resolution")
    ap.add_argument("--init-image",
                     help="img2img: refine this existing image instead of text2img (flux-only). "
                          "One init image; use --count N (or repeat --prompt/--out) for several "
                          "variations of it in one model-load")
    ap.add_argument("--strength", type=float, default=None,
                     help="drift from the init image: 0 = identical, 1 = ignore it. Default 0.35")
    ap.add_argument("--character",
                     help="render a recurring character girl on her locked recipe (passed to "
                          "art.py --character). With --engine wai this loads HER LoRA UNet-only "
                          "at her CFG/steps, so she renders as herself (e.g. --character mira)")
    ap.add_argument("--persona",
                     help="a --character's persona preset (passed to art.py --persona), e.g. "
                          "--character kira --persona nadia for her real/at-home self")
    ap.add_argument("--cfg", type=float, default=None,
                    help="override the character's recipe CFG for this render (passed to art.py "
                         "--cfg, e.g. 9 to push identity/prompt adherence harder)")
    ap.add_argument("--lora-scale", type=float, default=None,
                     help="override the --character's sheet LoRA scale for this render (passed to "
                          "art.py --lora-scale, e.g. 1.5 to strengthen identity in a busy scene); "
                          "her sheet stays canonical")
    ap.add_argument("--render-res", metavar="WxH",
                     help="render at an explicit WIDTHxHEIGHT instead of square (e.g. 1080x1920 "
                          "for a vertical Shorts hero); passed straight to art.py --render-res")
    ap.add_argument("--negative",
                    help="extra negative-prompt terms, prepended to art.py's default negative "
                         "(e.g. 'green shirt, green clothes' to fight the bwtgirl green leak)")
    ap.add_argument("--hidiffusion", action="store_true",
                     help="single-pass high-res via HiDiffusion RAU-Net (passed to art.py "
                          "--hidiffusion) -- the standard for 1080-vertical wai heroes/covers")
    ap.add_argument("--upscale-input", action="append",
                     help="upscale-only mode: Real-ESRGAN x4 an already-rendered still, no "
                          "generation. Pairs 1:1 with --out; mutually exclusive with --prompt")
    ap.add_argument("--params-file")
    args = ap.parse_args()

    if args.params_file:
        work(args.params_file)
    elif args.upscale_input:
        if args.prompt:
            ap.error("--upscale-input and --prompt are mutually exclusive")
        if not args.out or len(args.upscale_input) != len(args.out):
            ap.error("--upscale-input and --out must be repeated the same number of times (1:1 pairs)")
        dispatch(None, args.out, upscale_inputs=args.upscale_input)
    elif args.prompt and args.out:
        if len(args.prompt) != len(args.out):
            ap.error("--prompt and --out must be repeated the same number of times (1:1 pairs)")
        if args.count < 1:
            ap.error("--count must be >= 1")
        if args.count > 1 and args.seed:
            ap.error("--seed cannot be combined with --count > 1 (each image needs its own seed)")
        if args.seed and len(args.seed) != len(args.prompt):
            ap.error("--seed must be omitted or repeated once per --prompt/--out pair")
        if args.init_image and len(args.prompt) != 1:
            ap.error("--init-image takes a single --prompt/--out (one init image); "
                     "use --count N for N variations of it")

        # Expand --count into numbered out paths here so the dispatch printout and the
        # per-job DONE logging reflect the real files; art.py then sees plain 1:1 pairs.
        base_seeds = args.seed if args.seed else [None] * len(args.prompt)
        prompts, outs, seeds = [], [], []
        for prompt, out, seed in zip(args.prompt, args.out, base_seeds, strict=False):
            if args.count == 1:
                prompts.append(prompt); outs.append(out); seeds.append(seed)
            else:
                p = Path(out)
                for n in range(args.count):
                    prompts.append(prompt)
                    outs.append(str(p.with_name(f"{p.stem}_{n}{p.suffix}")))
                    seeds.append(None)
        dispatch(prompts, outs, seeds, engine=args.engine, allow_text=args.allow_text,
                 no_upscale=args.no_upscale, init_image=args.init_image,
                 strength=args.strength, character=args.character, render_res=args.render_res,
                 hidiffusion=args.hidiffusion, negative=args.negative, persona=args.persona,
                 lora_scale=args.lora_scale, cfg=args.cfg)
    else:
        ap.error("pass --prompt/--out (normal use, repeatable for a batch) or --params-file (internal, used by the scheduled task)")


if __name__ == "__main__":
    main()
