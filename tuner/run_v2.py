"""Self-sequencing liquid-DnB LoRA **v2** retrain — full standalone songs (fixes the
vocal register/key defect of v1, which trained on thin DJ-mix slices).

Runs unattended end-to-end:
  1. build_dataset.py --redownload   (.venv-baker)  GPU-FREE — starts immediately, runs
     alongside the Shorts render. (--redownload REQUIRED: plain skips the existing slices.)
  2. GATE: wait until the GPU is free (Shorts pipeline done) — SHORTS.md marker, or a
     sustained free-VRAM window as a crash fallback.
  3. annotate.py                     (.venv-baker)  whisper -> dataset.json
  4. preprocess.py                   (.venv-ace15)  fresh tensors_xl (auto max-duration)
  5. train.py --output-dir ...liquid_dnb_v2  (.venv-ace15)  ~1 hr, 400 epochs

v2 trains to D:\ai-music\lora\liquid_dnb_v2 so v1 (the live default) stays intact as a
fallback until v2 is validated by ear + chroma-check.

Launch (any venv; each step shells its own):
  D:/ai-music/.venv/Scripts/python.exe tuner/run_v2.py
"""
import os
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TUNER = REPO / "tuner"
PY_BAKER = r"D:\ai-music\.venv-baker\Scripts\python.exe"
PY_ACE15 = r"D:\ai-music\.venv-ace15\Scripts\python.exe"
V2_OUT = r"D:\ai-music\lora\liquid_dnb_v2"
SHORTS_MARKER = REPO / "output" / "mira_shorts_pool" / "shorts" / "shorts_out" / "SHORTS.md"

GPU_FREE_MB = 2500       # below this = no big model resident
GPU_FREE_SUSTAIN = 150   # seconds of continuous free VRAM = render batch truly done


def run(tag, py, script, *args):
    if _run(tag, py, script, *args) != 0:
        sys.exit(f"[run_v2] {tag} FAILED — stopping")


def _run(tag, py, script, *args):
    cmd = [py, str(TUNER / script), *args]
    print(f"\n=== {tag}: {' '.join(cmd)} ===", flush=True)
    t0 = time.time()
    r = subprocess.run(cmd, cwd=str(REPO))
    dt = time.time() - t0
    print(f"=== {tag} exited code {r.returncode} ({dt:.0f}s) ===", flush=True)
    return r.returncode


def dataset_ready():
    """True if dataset already holds the full-song set (>=18 wavs, all > 180s)."""
    try:
        import soundfile as sf
        wavs = sorted((Path(r"D:\ai-music\tuner-workspace\dataset")).glob("*.wav"))
        return len(wavs) >= 18 and all(sf.info(str(w)).duration > 180 for w in wavs)
    except Exception:
        return False


def gpu_used_mb():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used",
                              "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=20)
        return int(out.stdout.strip().splitlines()[0])
    except Exception:
        return 99999  # unknown -> treat as busy


def wait_for_gpu():
    print("\n=== GATE: waiting for the Shorts render to free the GPU ===", flush=True)
    free_since = None
    while True:
        if SHORTS_MARKER.exists():
            print("[run_v2] SHORTS.md present — Shorts pipeline complete, proceeding", flush=True)
            return
        used = gpu_used_mb()
        now = time.time()
        if used < GPU_FREE_MB:
            free_since = free_since or now
            if now - free_since >= GPU_FREE_SUSTAIN:
                print(f"[run_v2] GPU free ({used} MB) for {GPU_FREE_SUSTAIN}s — "
                      "assuming render done, proceeding", flush=True)
                return
        else:
            free_since = None
        time.sleep(30)


def preprocess_and_train(max_duration=None):
    """preprocess -> train, returning False if either step fails (so caller can retry capped)."""
    pre_args = ["preprocess.py"]
    if max_duration is not None:
        pre_args += ["--max-duration", str(max_duration)]
    if _run("preprocess", PY_ACE15, *pre_args) != 0:
        return False
    if _run("train v2", PY_ACE15, "train.py", "--output-dir", V2_OUT) != 0:
        return False
    return True


def main():
    os.makedirs(V2_OUT, exist_ok=True)

    # 1) GPU-FREE download — skip if the full-song dataset is already in place
    if dataset_ready():
        print("[run_v2] dataset already full-song-ready — skipping download", flush=True)
    else:
        run("download (full songs)", PY_BAKER, "build_dataset.py", "--redownload")

    # 2) wait for the GPU
    wait_for_gpu()

    # 3) annotate (whisper -> dataset.json)
    run("annotate", PY_BAKER, "annotate.py")

    # 4-5) preprocess + train, with an OOM fallback (full songs make long latents on 16 GB):
    #      first try full length; if it fails, cap --max-duration to 240s and retry.
    if not preprocess_and_train(max_duration=None):
        print("[run_v2] full-length preprocess/train failed (likely OOM) — "
              "retrying with --max-duration 240", flush=True)
        if not preprocess_and_train(max_duration=240):
            sys.exit("[run_v2] preprocess/train FAILED even at 240s cap — stopping")

    print(f"\n[run_v2] DONE — v2 adapter in {V2_OUT}", flush=True)
    print("[run_v2] NEXT: validate (scale sweep + quality gate + chroma + vocal pitch/key) "
          "before switching ace15.py default off v1.", flush=True)


if __name__ == "__main__":
    main()
