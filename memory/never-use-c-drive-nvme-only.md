---
name: never-use-c-drive-nvme-only
description: "This project must never do I/O on C: — caches and workspace data live on the D:/E: NVMe SSDs"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 7bba2c37-5a3c-4e3a-9119-e90a5f707217
---

The project must NEVER use the C: drive for I/O. C: is the slow Windows disk and pegs
at 100% *activity* (not space — it has plenty free) while the D: and E: NVMe SSDs sit
idle, slowing the whole machine.

**Why:** the user noticed C: at 100% during a bake. Root causes were: (1) engine venvs
(`ace15.py`) and the baker's CLAP roberta text branch defaulted their HF cache
to `C:\Users\elius\.cache\huggingface` because those venvs don't load `.env`; (2) project
data (`refs/` 3.1 GB, `candidates/`, `reports/`, `output/`) lived on C: in the repo. NOT
pagefile (32 GB RAM, ample free).

**How to apply:** caches are pinned to NVMe via user env vars AND code defaults in
`src/music_channel/cache_env.py` + an inline block in `src/music_channel/clap_util.py`
(`HF_HOME`/`HF_HUB_CACHE`/`TORCH_HOME`→D:, `TORCHINDUCTOR_CACHE_DIR`/`TRITON_CACHE_DIR`→E:).
Workspace dirs are NTFS junctions into `D:\ai-music\yt-workspace\`. When adding any new
engine/tool, import the cache guard before torch/transformers/laion_clap, and never write
data under the repo as a real dir on C: — put it on D:/E:. See [[two-engine-music-pipeline]].

**Recurrence found and fixed (2026-06-19):** ACE-Step's `ProgressMixin._get_project_root()` writes
`.cache/acestep/progress_estimates.json` relative to `os.getcwd()` unless `ACESTEP_PROJECT_ROOT` is
set. Since `ace15.py` runs with cwd in the repo on C:, the file silently landed in
`<repo>/.cache/acestep/`. Fix: added `ACESTEP_PROJECT_ROOT=D:\ai-music\yt-workspace\acestep-cache`
to `cache_env.py` (covers all scripts via their `import cache_env`). Stale C: file was migrated
to D: and deleted. Also: `cache_env.py` is now the single source of truth for this pin —
don't add per-script copies.

**Recurrence found and fixed (2026-06-17):** the user again noticed C: being written to.
Investigated empirically (checked actual cache dir sizes + `reg query HKCU\Environment`,
don't just trust the docs) and found two real causes:
1. `PIP_CACHE_DIR=D:\ai-music\pip-cache` was documented in `CLAUDE.md` as the convention but
   was **never actually persisted** as a Windows user env var (only `HF_HOME`/`HF_HUB_CACHE`/
   `TORCH_HOME`/`TORCHINDUCTOR_CACHE_DIR`/`TRITON_CACHE_DIR` were) — every plain `pip install`
   silently filled `C:\Users\elius\AppData\Local\pip\Cache` (190MB found). Fixed with
   `setx PIP_CACHE_DIR "D:\ai-music\pip-cache"` — now persisted like the others.
2. `src/music_channel/quality.py` imported `torch`/`torchaudio` **before** `cache_env` —
   violates the documented ordering rule above. Fixed by moving the `cache_env` import
   first. Hadn't visibly bloated C: yet (audiobox's checkpoint apparently caches via a path
   `cache_env` already covers, or hadn't been re-triggered since), but was a correctness bug
   waiting to bite — any library that resolves `HF_HOME` once at its own import time, not
   per-call, would otherwise get the wrong path permanently for that process.
**How to apply (updated):** when the user reports C: growing, don't just re-explain the
existing guard — verify empirically: `du -sh` the usual suspect dirs (`~/.cache`,
`~/.cache/huggingface`, `AppData/Local/pip/Cache`, `AppData/Local/Temp`,
`AppData/Local/torch_extensions`, `AppData/Local/NVIDIA/ComputeCache`) and cross-check
`reg query "HKCU\Environment"` against what `cache_env.py`/`CLAUDE.md` claim is set, rather
than assuming the existing fix still holds. (The old ACE-v1 `vocals.py`/`stems.py`, which
imported torch without `cache_env`, were deleted 2026-06-20 — no longer a concern.)
