"""Render Mira's vertical Shorts candidate pool (the user picks one to animate).

WAI-NSFW-Illustrious + the bwtgirl LoRA loaded **UNet-only @ 1.5**, CFG 7, 50 steps,
DPM++ 2M Karras -- Mira's locked recipe (characters/mira.md). 10 scenarios drawn from her
personality (calm/warm comfort girl: her habitats, her default expressions, settled poses),
rendered VERTICAL 832x1216 for Shorts, no upscale (only the picked winner gets upscaled later;
exact 9:16 crop happens at Short-assembly).

art.py's `wai` engine does NOT load her LoRA (--character only appends text tags) and uses CFG 8,
so this renders directly with her recipe instead. Runs DETACHED via Task Scheduler exactly like
gen_image.py: the WAI model can't share the 4080's 16GB with this session's LM model, and
unloading that model in-session kills the session, so a detached task does unload -> render ->
reload. Results + log land in the output dir; this session can't report back until the model
reloads (poll the log).

  D:/ai-music/.venv/Scripts/python.exe src/music_channel/render_mira_pool.py        # dispatch
  ... --work <params.json>   # internal, invoked by the scheduled task
"""
import argparse
import datetime
import json
import random
import subprocess
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
load_dotenv(Path(__file__).resolve().parents[2] / ".env")
from music_channel import cache_env  # noqa: E402,F401  pin HF cache to NVMe before model libs

LMS = r"C:\Users\elius\.lmstudio\bin\lms.exe"
PYTHON = r"D:\ai-music\.venv\Scripts\python.exe"
SELF = Path(__file__).resolve()
REPO_ROOT = SELF.parents[2]
LORA = r"D:\ai-music\lora\bwtgirl\bwtgirl.safetensors"
SCALE, CFG, STEPS, W, H = 1.5, 7.0, 50, 832, 1216

# Mira's identity + always-on personality baseline (what --character mira would append, baked in
# here since this bypasses art.py). QP = WAI quality boosters; ID = bob+bangs identity + her mood
# baseline; PINS = C-cup + soft-athletic pins (the LoRA leans fuller, so pin it).
QP = "masterpiece, best quality, very aesthetic, absurdres, "
# LEAN scaffold matching the Vol 1 cover prompt: identity (trigger) + black hair + her locked
# canonical bust (the `medium breasts, large breasts` blend, = the published cover size) + scene +
# simple action + smile. NO outfit tag -- WAI picks scene-appropriate clothing itself. Clean
# negative, NO breast negative (it would shrink her below the cover). Bra sizes don't work here.
PRE = "bwtgirl, 1girl, solo, black hair, medium breasts, large breasts, "
POST = ", looking at viewer, smile, detailed face"
NEG = ("large breasts, huge breasts, overexposed, blown out highlights, high key, washed out, "
       "bright, child, loli, underage, baby face, chibi, multicolored hair, colored hair streaks, "
       "six pack, defined abs, muscular, lowres, bad anatomy, worst quality")

# Her documented habitats + default expressions + settled/wholesome poses, framed for vertical +
# subtle idle animation (upper body / cowboy shot so the face + hair have room to move).
# Scenarios ONLY (setting + a simple action) -- no outfit, no gaze/pose (POST handles that), so
# WAI dresses her for each scene. Her documented habitats (cozy/warm/golden-hour/dusk), vertical.
SCENES = [
    ("01_bedroom",    "cozy bedroom with plants, warm lamp light, sitting on bed, golden afternoon light"),
    ("02_cafe",       "cozy cafe by a window, holding a coffee cup, golden afternoon light"),
    ("03_beach",      "tropical beach, ocean background, holding a drink, golden hour"),
    ("04_rainwindow", "by a rainy window at dusk, soft reflections, warm indoor light"),
    ("05_morning",    "sunlit room in the morning, holding a coffee mug"),
    ("06_rooftop",    "rooftop at sunset, city skyline behind, leaning on a railing"),
    ("07_street",     "quiet city street at dusk, soft neon bokeh"),
    ("08_headphones", "wearing headphones, lo-fi room with plants, sitting on the floor relaxed"),
    ("09_reading",    "reading a book on a couch at home, cozy warm light"),
    ("10_balcony",    "snowy balcony at dusk, cold winter air, warm breath"),
]


def loaded_models() -> list[str]:
    r = subprocess.run([LMS, "ps", "--json"], capture_output=True, encoding="utf-8",
                       errors="replace", timeout=30)
    try:
        return [m["identifier"] for m in json.loads(r.stdout)]
    except (json.JSONDecodeError, KeyError, TypeError):
        return []


def dispatch(count: int = 5) -> None:
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = REPO_ROOT / "output" / "mira_shorts_pool" / ts
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "render.log"
    # Short params path on D: keeps the schtasks /tr command well under the 261-char limit.
    params_path = Path(r"D:\ai-music") / f"mirapool_{ts}.json"
    task_name = f"MiraPool_{ts}"
    # count variations per scenario, each its own random seed: <scene>_1 .. <scene>_N.
    jobs = [{"name": f"{name}_{k + 1}", "scene": scene,
             "seed": random.randint(1, 2**31 - 1)}
            for name, scene in SCENES for k in range(count)]
    params = {"out_dir": str(out_dir), "log": str(log_path), "task_name": task_name,
              "params_path": str(params_path), "jobs": jobs}
    params_path.write_text(json.dumps(params), encoding="utf-8")

    tr = f'"{PYTHON}" "{SELF}" --work "{params_path}"'
    subprocess.run(["schtasks", "/create", "/tn", task_name, "/tr", tr,
                    "/sc", "once", "/st", "23:59", "/f"], check=True,
                   capture_output=True, text=True)
    subprocess.run(["schtasks", "/run", "/tn", task_name], check=True,
                   capture_output=True, text=True)

    models = loaded_models()
    print(f"[mira_pool] dispatched detached task {task_name} "
          f"({len(SCENES)} scenarios x {count} = {len(jobs)} images, vertical {W}x{H})")
    if models:
        print(f"[mira_pool] {', '.join(models)} will unload now -- this session loses its model")
    print(f"[mira_pool] out: {out_dir}")
    print(f"[mira_pool] log: {log_path}")


def work(params_file: str) -> None:
    params = json.loads(Path(params_file).read_text(encoding="utf-8"))
    out_dir = Path(params["out_dir"])
    log_path = Path(params["log"])
    jobs = params["jobs"]

    with open(log_path, "a", encoding="utf-8") as log:
        def emit(line: str) -> None:
            print(line)
            log.write(line + "\n")
            log.flush()

        def run(cmd: list[str], timeout: int = 120):
            r = subprocess.run(cmd, capture_output=True, encoding="utf-8",
                               errors="replace", timeout=timeout)
            if r.stdout.strip():
                emit(r.stdout.rstrip())
            if r.stderr.strip():
                emit(r.stderr.rstrip())
            return r

        models = loaded_models()
        try:
            if models:
                emit(f"=== unloading {', '.join(models)} ===")
                for m in models:
                    run([LMS, "unload", m])
                time.sleep(2)
            else:
                emit("=== no LLM loaded, skipping unload ===")

            import torch
            from safetensors.torch import load_file
            from music_channel import art

            emit("=== loading WAI + bwtgirl LoRA (UNet-only @ 1.5) ===")
            pipe = art._load_anime(art.MODEL_WAI)
            sd = load_file(LORA)
            unet_sd = {k: v for k, v in sd.items() if k.startswith("lora_unet")}
            emit(f"lora keys total {len(sd)}, unet-only {len(unet_sd)}")
            pipe.load_lora_weights(unet_sd, adapter_name="bwt")
            pipe.set_adapters(["bwt"], adapter_weights=[SCALE])

            for i, job in enumerate(jobs, 1):
                name, scene, seed = job["name"], job["scene"], job["seed"]
                prompt = QP + PRE + scene + POST
                emit(f"=== [{i}/{len(jobs)}] {name} seed={seed} ===")
                gen = torch.Generator(device="cuda").manual_seed(seed)
                img = pipe(prompt=prompt, negative_prompt=NEG, width=W, height=H,
                           num_inference_steps=STEPS, guidance_scale=CFG, generator=gen).images[0]
                fp = out_dir / f"{name}.png"
                img.save(fp)
                emit(f"WROTE {fp}")
            emit("=== ALL DONE ===")
        except Exception:
            import traceback
            emit("=== EXCEPTION during render ===")
            emit(traceback.format_exc())
        finally:
            # Always reload the LM model, even on crash -- this is the one step the user must get
            # back no matter what, so the session can keep going.
            try:
                for m in models:
                    emit(f"=== reloading {m} ===")
                    run([LMS, "load", m, "--gpu", "max", "-y"], timeout=300)
            except Exception:
                import traceback
                emit("=== EXCEPTION during reload ===")
                emit(traceback.format_exc())

        task_name = params.get("task_name")
        if task_name:
            subprocess.run(["schtasks", "/delete", "/tn", task_name, "/f"],
                           capture_output=True, text=True)
        pp = params.get("params_path")
        if pp:
            Path(pp).unlink(missing_ok=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work")
    ap.add_argument("--count", type=int, default=5, help="variations per scenario (default 5)")
    args = ap.parse_args()
    if args.work:
        work(args.work)
    else:
        dispatch(count=args.count)


if __name__ == "__main__":
    main()
