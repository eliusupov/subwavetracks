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
os.environ.setdefault("ACESTEP_PROJECT_ROOT", r"D:\ai-music\yt-workspace\acestep-cache")
