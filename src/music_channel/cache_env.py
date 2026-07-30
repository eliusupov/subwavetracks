"""Pin all model/compute caches to the fast NVMe drives — import me FIRST.

This project must never hammer the C: (Windows) drive: C: pegs at 100% I/O while
the D:/E: NVMe SSDs sit idle. The engine venvs don't load `.env`, and user-level
env vars only reach newly-launched shells, so libraries (huggingface_hub,
transformers, torch, triton) would otherwise default their caches to
`C:\\Users\\...\\.cache`. Importing this module before those libraries hard-defaults
the cache locations to D:/E:.

`setdefault` = respect an explicit override (e.g. a different HF_HOME) if one is
already set; otherwise force the NVMe location.
"""
import os

os.environ.setdefault("HF_HOME", r"D:\ai-music\hf-cache")
os.environ.setdefault("HF_HUB_CACHE", r"D:\ai-music\hf-cache\hub")
os.environ.setdefault("TORCH_HOME", r"D:\ai-music\torch-cache")
os.environ.setdefault("TORCHINDUCTOR_CACHE_DIR", r"E:\ai-cache\torchinductor")
os.environ.setdefault("TRITON_CACHE_DIR", r"E:\ai-cache\triton")
# NVIDIA CUDA JIT/kernel cache -- defaults to %APPDATA%\NVIDIA\ComputeCache on C: otherwise.
os.environ.setdefault("CUDA_CACHE_PATH", r"E:\ai-cache\cuda")
os.environ.setdefault("ACESTEP_PROJECT_ROOT", r"D:\ai-music\yt-workspace\acestep-cache")

# Windows ALWAYS sets TEMP/TMP to C:\Users\...\AppData\Local\Temp, so `setdefault` would
# never move them off C: -- but big temp writes (model-shard extraction, ffmpeg video export)
# there peg the Windows disk and freeze the machine. Force them onto NVMe unless the user has
# already pointed them somewhere that ISN'T C:.
_TMP = r"D:\ai-music\tmp"
os.makedirs(_TMP, exist_ok=True)
for _v in ("TMP", "TEMP", "TMPDIR"):
    if os.environ.get(_v, "C:").upper().startswith("C:"):
        os.environ[_v] = _TMP
import tempfile  # noqa: E402  re-resolve tempfile's cached default to the NVMe dir

tempfile.tempdir = _TMP


_GPU_LOCK_FH = None  # held for the whole process lifetime once acquired; OS frees it on exit


def _acquire_gpu_lock(timeout_sec: int, poll_sec: int) -> None:
    """Acquire a CROSS-PROCESS exclusive GPU mutex (a single OS file lock) and hold it for the rest
    of this process's life. Serializes every GPU job: a second render BLOCKS here until the first
    process exits, so two model loads can NEVER race onto the 16 GB -- even if both are dispatched at
    once and both see the GPU momentarily free (the bug that OOM'd 3 concurrent renders, 2026-06-29).
    The lock is an OS file lock, so a crashed/killed process releases it automatically (no stale lock
    to clear). Best-effort: if locking is unavailable, or it can't be had within the deadline, proceed
    rather than deadlock the overnight run.
    """
    global _GPU_LOCK_FH
    if _GPU_LOCK_FH is not None:
        return  # this process already owns it (idempotent across stage boundaries)
    import atexit
    import tempfile
    import time
    path = os.environ.get("AI_MUSIC_GPU_LOCK") or os.path.join(tempfile.gettempdir(), "ai_music_gpu.lock")
    try:
        fh = open(path, "a+")
    except OSError:
        return
    try:
        import msvcrt  # Windows
        def _try():
            fh.seek(0); msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
    except ImportError:
        import fcntl  # POSIX
        def _try():
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    deadline = time.time() + timeout_sec
    while True:
        try:
            _try()
            _GPU_LOCK_FH = fh
            atexit.register(fh.close)  # releases the lock; the OS also frees it on exit
            return
        except OSError:
            if time.time() > deadline:
                print("[gpu] lock busy past timeout -- proceeding without it", flush=True)
                return
            print(f"[gpu] another GPU job holds the lock -- waiting {poll_sec}s...", flush=True)
            time.sleep(poll_sec)


def ensure_gpu_free(min_free_gb: float = 12.0, poll_sec: int = 15, timeout_sec: int = 7200) -> None:
    """Acquire the cross-process GPU mutex, then block until the GPU has >= `min_free_gb` VRAM free.

    Used at the full-flow GPU-stage boundaries (generation / image / animation) so a stage never
    starts while another GPU job (the LLM, the Claude model, a parallel render) still holds the 16 GB.
    The mutex (`_acquire_gpu_lock`) serializes concurrent jobs even when they're dispatched together
    and all momentarily see free VRAM; the free-VRAM poll then waits for a non-GPU-locked holder (the
    Claude model / LM Studio) to vacate. WAITS rather than aborting (user: "if not, wait until it is");
    on a timeout it proceeds anyway rather than deadlocking the overnight run. No-op if nvidia-smi is
    missing or unreadable (can't measure -> don't block the pipeline).
    """
    import shutil
    import subprocess
    import time
    _acquire_gpu_lock(timeout_sec, poll_sec)  # serialize FIRST, before measuring free VRAM
    if not shutil.which("nvidia-smi"):
        return
    deadline = time.time() + timeout_sec
    while True:
        try:
            out = subprocess.run(
                ["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=30).stdout
            free_gb = max(int(x) for x in out.split()) / 1024.0  # MiB -> GiB, max over GPUs
        except Exception:
            return
        if free_gb >= min_free_gb:
            return
        if time.time() > deadline:
            print(f"[gpu] timed out after {timeout_sec}s waiting for {min_free_gb} GiB "
                  f"(only {free_gb:.1f} free) -- proceeding anyway", flush=True)
            return
        print(f"[gpu] {free_gb:.1f} GiB free < {min_free_gb} needed -- waiting {poll_sec}s "
              f"for the GPU to clear...", flush=True)
        time.sleep(poll_sec)


if __name__ == "__main__":  # quick check: print current free VRAM + that the guard returns when free
    import subprocess
    print(subprocess.run(["nvidia-smi", "--query-gpu=memory.free",
                          "--format=csv,noheader,nounits"], capture_output=True, text=True).stdout.strip())
    ensure_gpu_free(min_free_gb=0)  # 0 GiB always satisfied -> returns immediately
    print("ensure_gpu_free(min_free_gb=0) returned OK")
