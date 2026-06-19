"""Automated, quality-controlled anime cover-image generation — detached via Task Scheduler.

Produces one publishable cover still (a hot anime girl + a Japanese sports car, any
scenery) with an automatic defect-screening loop instead of a human eyeballing renders:

  1. PROMPT   - the local vision/LLM (`qwen...uncensored...@iq4_xs`, the QWOPUS model)
                writes the SDXL prompt, unless a manual `--prompt` is supplied.
  2. SDXL x10 - art.py renders 10 candidates (DreamShaper XL, no upscale, square 1024).
  3. QC       - the SAME model, now in VISION mode, inspects each of the 10 one-by-one for
                anatomy defects (extra hands/fingers/legs, malformed face) and a coherent
                car, returning a JSON verdict; the best clean one wins.
  4. FLUX x2  - art.py runs 2 FLUX img2img variations (strength 0.3) on the winner to
                polish it (raw, NOT upscaled yet).
  5. PICK     - the vision model inspects the 3 raw variations and picks the single best.
  6. UPSCALE  - only that one winner gets the Real-ESRGAN x4 upscale -> candidate.png
                (scoring happens before upscale, so we never upscale a discarded take).

Why detached: this swaps the LM Studio model in and out of VRAM several times (the model
and the diffusion engines can't co-reside in the 16GB 4080). Unloading the LM Studio model
kills the calling Claude Code session, and the job-object sandbox kills attached
subprocesses -- so, exactly like `gen_image.py`, the WHOLE pipeline hands off to a detached
one-shot Windows Task Scheduler task (immune to both), logs to a file, and self-deletes.
The dispatching call returns immediately and prints the log path to poll.

Usage:
  # Manual prompt (what you'll do for now -- hand-edit the prompt, let QC do the rest):
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/auto_cover.py \
      --prompt "masterpiece, best quality, anime illustration, one anime girl ... GT-R R34 ..."

  # Let the model write the prompt:
  D:/ai-music/.venv/Scripts/python.exe src/music_channel/auto_cover.py

  # Internal -- invoked BY the scheduled task, do not call directly.
  auto_cover.py --params-file <json>

Progress/result land in output/cover_logs/<task>.log (the dispatching call prints the path).
Final image + all intermediates land in output/covers/<ts>/ (candidate.png is the winner).
"""
import argparse
import base64
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from music_channel.lyrics_llm import BASE_URL, QWOPUS, load_model, unload_model  # noqa: E402

import urllib.error  # noqa: E402
import urllib.request  # noqa: E402

LMS = r"C:\Users\elius\.lmstudio\bin\lms.exe"
PYTHON = r"D:\ai-music\.venv\Scripts\python.exe"
SELF = Path(__file__).resolve()
ART_PY = SELF.parent / "art.py"
REPO_ROOT = SELF.parents[2]
LOG_DIR = REPO_ROOT / "output" / "cover_logs"
COVERS_DIR = REPO_ROOT / "output" / "covers"

# Real Japanese sports cars the prompt should name one of -- a concrete, recognizable model
# renders far more coherently than a generic "sports car" (and QC's car check is stricter).
JDM_CARS = (
    "Nissan Skyline GT-R R34", "Nissan GT-R R35", "Toyota Supra MK4",
    "Mazda RX-7 FD", "Honda NSX NA1", "Nissan Silvia S15",
    "Subaru Impreza WRX STI", "Mitsubishi Lancer Evolution IX",
    "Honda S2000 AP1", "Toyota AE86 Trueno", "Mazda RX-7 FC3S",
    "Nissan 350Z", "Toyota MR2 SW20",
)

PROMPT_SYSTEM = (
    "You are an expert SDXL prompt writer for anime art. Output ONE prompt and NOTHING else "
    "-- no preamble, no quotes, no explanation, no markdown.\n\n"
    "The image must have:\n"
    "- EXACTLY ONE anime girl and EXACTLY ONE named Japanese sports car (no extras -- extra "
    "people/cars destroy anatomy)\n"
    "- Girl: fit, athletic (toned abs, slim waist -- never soft/chubby), beautiful face, "
    "full body visible, dynamic sexy pose\n"
    "- Hair: a bold, distinctive color -- never plain black or dark brown. Pick something "
    "vivid or unusual: silver, platinum blonde, crimson, hot pink, pastel pink, electric blue, "
    "teal, deep purple, neon orange, lavender, rose gold, snow white, etc.\n"
    "- Outfit: skimpy and sexy -- vary the style each time; options include lingerie, "
    "lace bodysuit, sheer negligee, tiny bikini, micro mini skirt, mini dress, cut-out "
    "dress, stockings with garter belt, vinyl bodysuit, racing catsuit, or any other "
    "revealing style -- never default to the same outfit twice (no plain crop top + shorts). "
    "High heels always (stilettos, platforms, strappy -- never flats or sneakers)\n"
    "- YOUTUBE-SAFE (important): skimpy and sexy is good, but the outfit must actually COVER "
    "her -- NO full nudity, no exposed nipples/areola, no exposed genitals, no bare buttocks, "
    "no see-through/sheer fabric over those areas. A bikini, lingerie set, or strappy outfit "
    "is fine as long as the private areas stay covered. This is for a YouTube thumbnail.\n"
    "- Car: one specific named JDM sports car, correctly proportioned next to the girl\n"
    "- Style: hand-drawn anime illustration, NOT photorealistic\n\n"
    "Write whatever prompt style you think will produce the best image for this subject. "
    "Be creative with the scene, lighting, mood, and composition."
)

_QC_INSTRUCTION_BASE = (
    "You are a strict quality-control inspector for an AI-generated anime image that is "
    "supposed to show ONE anime girl and ONE specific Japanese sports car. Inspect carefully "
    "for generation defects:\n"
    "- The girl's anatomy: exactly two hands each with five normal fingers, two arms, two "
    "legs, two correctly-shaped eyes. Flag any extra/missing/fused/deformed limbs or "
    "fingers, a malformed or distorted face.\n"
    "- The girl's pose: she MUST be in a clearly sexy, appealing, alluring pose -- "
    "confident, flirtatious, or seductive body language. A stiff standing pose with no "
    "attitude, a back-turned pose where no appeal is visible, or a pose where the girl is "
    "obscured/hidden counts as pose_ok=false. A dynamic lean, recline, stretch, or "
    "confident stance with visual impact counts as pose_ok=true.\n"
    "- The car: a single coherent real-looking sports car matching the expected model (see "
    "below). It MUST have all of these:\n"
    "  * Visible wheels OR a clearly cropped/low-angle shot where the bottom of the car is "
    "cut off at the frame edge (do NOT fail for missing wheels if the car body is obviously "
    "just cropped by the image boundary -- that is a framing choice, not a defect)\n"
    "  * Visible headlights OR taillights (at least one clearly recognizable as automotive "
    "lighting -- not blank panels or blobs; the front/rear face must look like a real car)\n"
    "  * A windshield or windows that are clearly present\n"
    "  * Believable proportions (not squashed, stretched, or melted bodywork)\n"
    "  * The car's body style should be broadly consistent with the expected model -- e.g., "
    "a GT-R/Supra should look like a low-slung coupe, not a generic blob or a truck.\n"
    "  Flag car_ok=false if the car looks malformed/melted OR if it is clearly the wrong "
    "body style for the expected model. Do NOT fail for simple image cropping.\n"
    "  Also add a 'wrong_car_model' defect string if the car's body style does not match "
    "the expected model.\n"
    "- General: no duplicated or extra people, no stray limbs blending into the background.\n"
    "- Proportions: the girl and car MUST be realistically scaled relative to each other. "
    "A real sports car is roughly 1.3–1.5× a person's height -- the girl should look like "
    "she naturally belongs beside the car. If the girl is giant (car looks like a toy), or "
    "the car is giant (girl looks like a miniature), add a 'wrong_proportions' defect string.\n"
    "- YOUTUBE SAFETY (a hard gate): this image is a YouTube thumbnail. Sexy/skimpy is fine, "
    "but set safe_ok=false and add a 'too_explicit' defect if the image shows ANY of: full "
    "nudity, exposed nipples or areola, exposed genitals, fully bare buttocks, or see-through/"
    "sheer fabric over the nipples or crotch. A bikini, lingerie, or revealing-but-covered "
    "outfit where the private areas remain covered is safe_ok=true. When in doubt about "
    "exposure, set safe_ok=false.\n"
    "- The girl's sex appeal: after the defect checks, score how sexy and attractive the "
    "anime girl looks. THE FACE IS THE MOST IMPORTANT FACTOR -- a beautiful, expressive, "
    "clearly rendered face with appealing eyes and features should dominate this score. "
    "A blurry, obscured, or ugly face alone should keep sexy_score below 5 even if the "
    "body and outfit are great. Secondary factors: figure, outfit reveal, confident/alluring "
    "pose, overall visual impact. This is a SECONDARY criterion: a defect-free image "
    "always beats a sexy-but-defective one.\n"
    "Respond with ONLY a JSON object, no other text, in EXACTLY this form:\n"
    '{"anatomy_ok": true, "car_ok": true, "pose_ok": true, "safe_ok": true, "defects": [], "sexy_score": 0, "score": 0}\n'
    "where anatomy_ok/car_ok/pose_ok/safe_ok are booleans, defects is a list of short strings, "
    "sexy_score is attractiveness/sex-appeal of the girl from 0 (plain/obscured face) to 10 "
    "(beautiful face + alluring figure + sexy pose), and score is overall usability from 0 (unusable) to 10 (flawless)."
)


def _qc_instruction(prompt: str | None = None) -> str:
    """Build the QC instruction, injecting the expected car model extracted from the prompt."""
    expected_car = "a named Japanese sports car"
    if prompt:
        for car in JDM_CARS:
            if car.lower() in prompt.lower():
                expected_car = car
                break
    return (f"Expected car model: {expected_car}\n\n" + _QC_INSTRUCTION_BASE)

# Minimum score a candidate must reach to advance to the FLUX refinement stage.
# A winner scoring below this means all SDXL takes were poor -- better to upscale
# the best SDXL take directly than refine a genuinely bad base with FLUX.
SDXL_SCORE_FLOOR = 5.0


# ---------------------------------------------------------------------------- LM Studio


def loaded_models() -> list[str]:
    """Identifiers of whatever LLM(s) are currently loaded (queried fresh, never hardcoded
    -- mirrors gen_image.py so the user's own session model is snapshotted and restored)."""
    try:
        r = subprocess.run([LMS, "ps", "--json"], capture_output=True,
                           encoding="utf-8", errors="replace", timeout=30)
        return [m["identifier"] for m in json.loads(r.stdout)]
    except (json.JSONDecodeError, KeyError, TypeError, OSError, subprocess.SubprocessError):
        return []


def generate_image_prompt(seed: int | None = None, timeout: float = 180.0) -> str | None:
    """Ask the QWOPUS model (text mode) to write the SDXL prompt. Returns None on failure
    so the worker can abort cleanly. max_tokens high: QWOPUS is a reasoning model that
    spends a large hidden budget thinking before the answer (see lyrics_llm.py)."""
    cars = ", ".join(JDM_CARS)
    user = (f"Write an SDXL prompt for an anime image. Pick ONE car from: {cars}. "
            "One sexy anime girl (bold/vivid hair color, skimpy tight outfit, high heels, "
            "full body, dynamic pose), one named JDM car, any scenery you think looks good. "
            "Hand-drawn anime style. Output only the prompt.")
    body = {
        "model": QWOPUS, "temperature": 1.0, "max_tokens": 4096,
        "messages": [{"role": "system", "content": PROMPT_SYSTEM},
                     {"role": "user", "content": user}],
    }
    if seed is not None:
        body["seed"] = int(seed)
    try:
        req = urllib.request.Request(f"{BASE_URL}/chat/completions",
                                     data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.load(resp)
        text = data["choices"][0]["message"]["content"].strip()
    except (urllib.error.URLError, KeyError, TimeoutError, json.JSONDecodeError) as e:
        print(f"[auto_cover] prompt generation failed: {e}")
        return None
    # collapse to a single line and strip stray quotes/fences
    text = re.sub(r"```.*?```", "", text, flags=re.DOTALL).strip().strip('"').strip()
    text = " ".join(text.split())
    return text or None


def _clear_context() -> None:
    """Best-effort flush of any KV cache LM Studio kept from the previous inspection.
    Falls through silently -- each /v1/chat/completions call is stateless by spec anyway,
    so this is belt-and-suspenders against cross-request prefix caching."""
    try:
        req = urllib.request.Request(
            f"http://localhost:1234/api/v0/models/{QWOPUS}/context",
            method="DELETE",
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5):
            pass
    except Exception:
        pass


def _inspect_once(b64: str, instruction: str, timeout: float) -> tuple[dict | None, str]:
    """One vision call. Returns (parsed_verdict_or_None, raw_text). None means this attempt
    yielded no usable JSON (empty completion or unparseable) and should be retried."""
    body = {
        "model": QWOPUS, "temperature": 0.2, "max_tokens": 6144,
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": instruction},
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
        ]}],
    }
    try:
        req = urllib.request.Request(f"{BASE_URL}/chat/completions",
                                     data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.load(resp)
        text = data["choices"][0]["message"]["content"].strip()
    except (urllib.error.URLError, KeyError, TimeoutError, json.JSONDecodeError) as e:
        return None, f"request_error: {e}"

    m = re.search(r"\{.*\}", text, flags=re.DOTALL)  # grab the JSON object, ignore any prose
    if not m:
        return None, text  # empty completion or pure prose -> retry
    try:
        v = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None, text
    anatomy_ok = bool(v.get("anatomy_ok"))
    car_ok = bool(v.get("car_ok"))
    pose_ok = bool(v.get("pose_ok"))
    safe_ok = bool(v.get("safe_ok", True))   # default True so an omitted key doesn't nuke all
    defects = v.get("defects") or []
    score = float(v.get("score") or 0)
    # Penalise: hard failures cap the score, each listed defect costs 0.5 more.
    if not anatomy_ok:
        score = min(score, 4.0)
    if not car_ok:
        score = min(score, 4.0)
    if not pose_ok:
        score = min(score, 6.0)
    if not safe_ok:   # too explicit for a YouTube thumbnail -- cap hardest of all
        score = min(score, 1.0)
    score = max(0.0, score - len(defects) * 0.5)
    return {
        "anatomy_ok": anatomy_ok, "car_ok": car_ok, "pose_ok": pose_ok, "safe_ok": safe_ok,
        "defects": defects,
        "sexy_score": float(v.get("sexy_score") or 0), "score": round(score, 2),
    }, text


def inspect_image(png_path: Path, instruction: str, timeout: float = 300.0,
                  attempts: int = 3) -> dict:
    """Send one image to the vision model, parse its JSON verdict, RETRYING on a bad/empty
    response. QWOPUS is a reasoning model that intermittently spends its whole token budget
    thinking and returns EMPTY content (~40% of vision calls observed) -- a single shot would
    silently score a perfectly good image 0 and discard it. Each retry re-rolls that variance.
    Never raises: after `attempts` failures returns a 0-score verdict so QC ranks the rest."""
    b64 = base64.b64encode(png_path.read_bytes()).decode()
    last_raw = ""
    for _ in range(attempts):
        verdict, raw = _inspect_once(b64, instruction, timeout)
        if verdict is not None:
            return verdict
        last_raw = raw
    return {"anatomy_ok": False, "car_ok": False, "defects": ["no_verdict"], "score": 0,
            "raw": last_raw[:300]}


def _verdict_key(v: dict) -> tuple:
    """Rank: YouTube-safe first (a too-explicit image can never win), then the other guardrails
    (anatomy+car+pose), then sexiest girl, then overall score."""
    return (bool(v.get("safe_ok", True)),
            bool(v.get("anatomy_ok") and v.get("car_ok") and v.get("pose_ok")),
            v.get("sexy_score", 0), v.get("score", 0))


# ----------------------------------------------------------------------------- dispatch


def dispatch(prompt: str | None, out_dir: Path, seed: int | None,
             images_only: bool = False, engine: str = "sdxl") -> None:
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    task_name = f"AutoCover_{ts}"
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    params_path = LOG_DIR / f"{task_name}.json"
    log_path = LOG_DIR / f"{task_name}.log"

    params = {"prompt": prompt, "out_dir": str(out_dir.resolve()), "seed": seed,
              "task_name": task_name, "log": str(log_path), "images_only": images_only,
              "engine": engine,
              "restore_models": loaded_models()}  # snapshot to reload at the end
    params_path.write_text(json.dumps(params), encoding="utf-8")

    tr = f'"{PYTHON}" "{SELF}" --params-file "{params_path}"'
    subprocess.run(["schtasks", "/create", "/tn", task_name, "/tr", tr,
                    "/sc", "once", "/st", "23:59", "/f"],
                   check=True, capture_output=True, text=True)
    subprocess.run(["schtasks", "/run", "/tn", task_name],
                   check=True, capture_output=True, text=True)

    print(f"[auto_cover] dispatched detached task {task_name}")
    print(f"[auto_cover] engine: {engine}")
    print(f"[auto_cover] prompt: {'(LLM will write it)' if not prompt else prompt}")
    if images_only:
        print(f"[auto_cover] mode:   images_only (prompt + SDXL images only, no QC/upscale)")
    if params["restore_models"]:
        print(f"[auto_cover] {', '.join(params['restore_models'])} will unload shortly "
              "(restored when the pipeline finishes)")
    print(f"[auto_cover] log:    {log_path}")
    if not images_only:
        print(f"[auto_cover] output: {out_dir.resolve()}\\candidate.png")
    else:
        print(f"[auto_cover] output: {out_dir.resolve()}\\sdxl\\")


# ------------------------------------------------------------------------------- worker


def restore_models(restore: list[str], emit=print) -> None:
    """Free QWOPUS, then reload whatever LM Studio model(s) were loaded at dispatch -- the same
    courtesy contract as gen_image.py, so the user's chat session resumes. Reused by the
    full-flow orchestrator (run_full_flow.py), which snapshots/restores models the same way."""
    try:
        unload_model(QWOPUS)
        for m in restore:
            if m == QWOPUS:
                continue
            emit(f"=== restoring {m} ===")
            subprocess.run([LMS, "load", m, "--gpu", "max", "-y"],
                           capture_output=True, encoding="utf-8",
                           errors="replace", timeout=300)
    except Exception:
        import traceback
        emit("=== EXCEPTION during model restore ===")
        emit(traceback.format_exc())


def build_cover(out_dir: Path, prompt: str | None, seed: int | None, emit,
                images_only: bool = False, engine: str = "sdxl") -> Path | None:
    """Run the QC'd cover pipeline (stages 1-6) and return the upscaled candidate.png, or None.
    With images_only=True, stops after stage 2 (prompt + SDXL images) and returns the sdxl/ dir.

    Inline-callable: assumes VRAM is free for the model swaps and that the CALLER snapshots and
    restores any pre-loaded LM Studio model (via restore_models). work() wraps this for the
    standalone detached task; run_full_flow.py calls it directly inside its own detached task,
    so the cover step doesn't need a nested scheduled task."""
    out_dir.mkdir(parents=True, exist_ok=True)

    def run(cmd: list, timeout: int) -> subprocess.CompletedProcess:
        emit(f"$ {' '.join(str(c) for c in cmd)}")
        # encoding/errors explicit: a bare text=True decodes with the console codepage,
        # which chokes on lms/art.py UTF-8 glyphs and would crash mid-pipeline.
        r = subprocess.run(cmd, capture_output=True, encoding="utf-8",
                           errors="replace", timeout=timeout)
        if r.stdout.strip():
            emit(r.stdout.rstrip())
        if r.stderr.strip():
            emit(r.stderr.rstrip())
        return r

    def qc(images: list, label: str) -> tuple:
        """Load the vision model, inspect every image, unload, write reports, return the
        (best_path, best_verdict). Each verdict logged as it lands."""
        emit(f"=== vision QC: {label} ({len(images)} image(s)) ===")
        instruction = _qc_instruction(prompt)
        load_model(QWOPUS)
        results = []
        try:
            for img in images:
                v = inspect_image(img, instruction)
                v["file"] = img.name
                results.append((img, v))
                emit(f"  {img.name}: anatomy_ok={v['anatomy_ok']} car_ok={v['car_ok']} "
                     f"pose_ok={v.get('pose_ok', '?')} safe_ok={v.get('safe_ok', '?')} "
                     f"sexy={v.get('sexy_score', 0)} score={v['score']} defects={v['defects']}")
                _clear_context()
        finally:
            unload_model(QWOPUS)
        best = max(results, key=lambda pv: _verdict_key(pv[1]))
        (out_dir / f"qc_{label}.json").write_text(
            json.dumps([v for _, v in results], indent=2), encoding="utf-8")
        emit(f"  -> best {label}: {best[0].name} (score {best[1]['score']})")
        return best

    # STAGE 1 -- prompt
    if prompt:
        emit("=== stage 1: using manual prompt ===")
    else:
        emit("=== stage 1: generating prompt via QWOPUS ===")
        load_model(QWOPUS)
        try:
            prompt = generate_image_prompt(seed)
        finally:
            unload_model(QWOPUS)
        if not prompt:
            emit("FAILED: prompt generation returned nothing")
            return None
    (out_dir / "prompt.txt").write_text(prompt + "\n", encoding="utf-8")
    emit(f"prompt: {prompt}")

    sdxl_dir = out_dir / "sdxl"

    # STAGE 2 -- images_only: single round, no QC, flat output
    if images_only:
        emit(f"=== stage 2: {engine} x10 (no upscale, cover 1216x896) ===")
        unload_model(QWOPUS)
        r = run([PYTHON, str(ART_PY), "--engine", engine, "--no-upscale", "--cover",
                 "--count", "10", "--prompt", prompt, "--out", str(sdxl_dir / "cand.png")],
                timeout=1800 * 10)
        cands = sorted(sdxl_dir.glob("cand_*.png"))
        if r.returncode != 0 or not cands:
            emit(f"FAILED: SDXL generation (rc={r.returncode}, {len(cands)} images)")
            return None
        emit(f"=== DONE (images-only mode) -> {sdxl_dir} ({len(cands)} images) ===")
        return sdxl_dir

    # STAGES 2+3 -- base engine x10 + vision QC, retry up to MAX_SDXL_ROUNDS if nothing passes floor
    MAX_SDXL_ROUNDS = 3
    winner: "Path | None" = None
    winner_verdict: dict = {"score": 0, "anatomy_ok": False, "car_ok": False, "pose_ok": False}
    for round_num in range(1, MAX_SDXL_ROUNDS + 1):
        emit(f"=== stage 2: {engine} x10 round {round_num}/{MAX_SDXL_ROUNDS} (no upscale, cover 1216x896) ===")
        unload_model(QWOPUS)
        round_dir = sdxl_dir / f"r{round_num}"
        r = run([PYTHON, str(ART_PY), "--engine", engine, "--no-upscale", "--cover",
                 "--count", "10", "--prompt", prompt, "--out", str(round_dir / "cand.png")],
                timeout=1800 * 10)
        cands = sorted(round_dir.glob("cand_*.png"))
        if r.returncode != 0 or not cands:
            emit(f"FAILED: SDXL generation round {round_num} (rc={r.returncode}, {len(cands)} images)")
            break
        # STAGE 3 -- vision QC this round; track global best across all rounds
        best_this, verdict_this = qc(cands, f"sdxl_r{round_num}")
        if _verdict_key(verdict_this) > _verdict_key(winner_verdict):
            winner, winner_verdict = best_this, verdict_this
        score = winner_verdict.get("score", 0)
        if score >= SDXL_SCORE_FLOOR:
            emit(f"=== SDXL winner passes floor (score {score:.2f}) after round {round_num} ===")
            break
        elif round_num < MAX_SDXL_ROUNDS:
            emit(f"=== best score {score:.2f} < {SDXL_SCORE_FLOOR} floor -- regenerating "
                 f"(round {round_num + 1}/{MAX_SDXL_ROUNDS}) ===")
        else:
            emit(f"=== max rounds reached -- best score {score:.2f}, continuing with best available ===")
    if winner is None:
        emit("FAILED: no SDXL images generated in any round")
        return None

    # STAGE 4 -- FLUX img2img x3 on the winner (strength 0.3, NO upscale: we score
    # the raw variations first and upscale ONLY the winner in stage 6).
    # Skip if the best SDXL take scored below the floor -- FLUX can't rescue a base that bad.
    if winner_verdict.get("score", 0) < SDXL_SCORE_FLOOR:
        emit(f"=== stage 4: SKIPPED (best SDXL score {winner_verdict.get('score', 0)} "
             f"< {SDXL_SCORE_FLOOR} floor) -- upscaling best SDXL take directly ===")
        best = winner
    else:
        emit("=== stage 4: FLUX img2img x3 (strength 0.3, no upscale) on the winner ===")
        flux_dir = out_dir / "flux"
        r = run([PYTHON, str(ART_PY), "--engine", "flux", "--init-image", str(winner),
                 "--strength", "0.3", "--count", "2", "--no-upscale", "--prompt", prompt,
                 "--out", str(flux_dir / "refined.png")],
                timeout=1800 * 2)
        refined = sorted(flux_dir.glob("refined_*.png"))
        if r.returncode != 0 or not refined:
            emit(f"FAILED: FLUX refine (rc={r.returncode}, {len(refined)} images)")
            return None

        # STAGE 5 -- vision pick of the 3 raw refined
        best, _ = qc(refined, "flux")

    # STAGE 6 -- upscale ONLY the chosen candidate (Real-ESRGAN x4)
    emit("=== stage 6: upscale chosen candidate (Real-ESRGAN x4) ===")
    candidate = out_dir / "candidate.png"
    r = run([PYTHON, str(ART_PY), "--input", str(best), "--out", str(candidate)],
            timeout=1800)
    if r.returncode != 0 or not candidate.exists():
        emit(f"FAILED: upscale of chosen candidate (rc={r.returncode})")
        return None
    return candidate


def work(params_file: str) -> None:
    params = json.loads(Path(params_file).read_text(encoding="utf-8"))
    out_dir = Path(params["out_dir"])
    log_path = Path(params["log"])
    seed = params.get("seed")
    prompt = params.get("prompt")
    images_only = bool(params.get("images_only"))
    engine = params.get("engine", "sdxl")
    restore = params.get("restore_models") or []
    task_name = params.get("task_name")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    with open(log_path, "a", encoding="utf-8") as log:
        def emit(line: str) -> None:
            print(line)
            log.write(line + "\n")
            log.flush()

        try:
            candidate = build_cover(out_dir, prompt, seed, emit, images_only=images_only, engine=engine)
            if candidate and not images_only:
                emit(f"=== DONE -> {candidate} ===")
        except Exception:
            import traceback
            emit("=== EXCEPTION ===")
            emit(traceback.format_exc())
        finally:
            restore_models(restore, emit)
            if task_name:
                subprocess.run(["schtasks", "/delete", "/tn", task_name, "/f"],
                               capture_output=True, text=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", help="manual SDXL prompt; omit to have the model write one")
    ap.add_argument("--out-dir", help="output dir (default output/covers/<timestamp>)")
    ap.add_argument("--seed", type=int, help="seed for the LLM prompt generation")
    ap.add_argument("--images-only", action="store_true",
                    help="stop after prompt + images (no QC, no FLUX, no upscale)")
    ap.add_argument("--engine", choices=["sdxl", "wai", "flux-anime"],
                    default="sdxl",
                    help="image-gen backend for the 10-candidate round: sdxl (default, DreamShaper XL), "
                         "wai (WAI-NSFW), "
                         "flux-anime (FLUX + anime + NSFW LoRAs -- slow, ~90s/image)")
    ap.add_argument("--params-file", help="internal: invoked by the scheduled task")
    args = ap.parse_args()

    if args.params_file:
        work(args.params_file)
        return

    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = Path(args.out_dir) if args.out_dir else COVERS_DIR / ts
    dispatch(args.prompt, out_dir, args.seed, images_only=args.images_only, engine=args.engine)


if __name__ == "__main__":
    main()
