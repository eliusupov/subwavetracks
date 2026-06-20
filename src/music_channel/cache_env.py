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
