---
name: gpu-job-serialization
description: Before ANY GPU job, CHECK the GPU (nvidia-smi) — don't assume it's occupied; if free run foreground, if busy recheck after ~5 min. Never overlap two GPU model-loads — cache_env.ensure_gpu_free holds a cross-process mutex; batch a pool as ONE call; use psutil not wmic to find/kill procs. Read before launching any GPU render.
metadata: 
  node_type: memory
  type: feedback
  originSessionId: b0d3b848-297a-4815-b5e8-fc427716fce7
---

**The flow must run spotlessly autonomously — two GPU model-loads must NEVER overlap on the 16 GB**
(user, 2026-06-29, after 3 concurrent `art.py` renders OOM'd). Three load-bearing facts:

**1. `cache_env.ensure_gpu_free()` now holds a CROSS-PROCESS GPU MUTEX** (an OS file lock at
`tempfile.gettempdir()/ai_music_gpu.lock`, env `AI_MUSIC_GPU_LOCK`). It acquires the lock FIRST, then
waits for VRAM. Every GPU entrypoint calls it (`gen_image.py`, `animate_cover.py`,
`run_full_generation.py`), so a 2nd GPU job BLOCKS until the 1st process exits — even if both are
dispatched together and both momentarily see free VRAM (the exact race that OOM'd). The lock is an OS
lock → a crashed/killed process releases it automatically (no stale lock). See [[render-time-budget]].

**2. `gen_image.py` DISPATCHES A DETACHED TASK and RETURNS INSTANTLY** (the outer call doesn't block;
the real render runs in a separate process that waits for the GPU then runs `art.py`). So **never fire
N `gen_image` calls in a row expecting them to sequence** — they all dispatch at once. To render a POOL,
make **ONE** `gen_image` call with **multiple `--prompt`/`--out` pairs + `--count N`** → one detached
task, ONE model load, all images sequential in a single `art.py`. (12-image Shorts pool = one call,
3 pairs × `--count 4`.) The mutex is the backstop; the single-call is the clean design.

**3. `wmic` is UNRELIABLE here — it returns EMPTY intermittently** (so `wmic ... | grep` matched 0 and
silent-failed my kills). **Use `psutil`** to list/kill: iterate `process_iter(['pid','name','cmdline'])`,
match `gen_image`/`art.py` in the cmdline, `p.kill()`. `tasklist` shows PIDs+memory but no cmdline;
`psutil` gives cmdline reliably. To confirm the GPU lock is free: `cache_env._acquire_gpu_lock(2,1)` in a
throwaway python — prints "another GPU job holds the lock" if held.

**How to apply (user, 2026-06-29 — "remove 'Claude model holds the GPU'; check before running, recheck
after 5 min"):** **ALWAYS CHECK the GPU first** — `nvidia-smi --query-gpu=memory.used,memory.total,utilization.gpu
--format=csv,noheader`. **Do NOT assume it's occupied.** This Claude session frequently runs in the
CLOUD (not a local model), so the 16 GB is often FREE:
- **GPU free → run the GPU job FOREGROUND directly** (simplest, fastest; foreground supports `--count`,
  `--chain`, `--negative`, `--cfg` that the detached/Task-Scheduler path may not). No need to dispatch.
- **GPU busy (a local LM Studio LLM ~15.9 GB or another render is loaded) → don't fight it: wait and
  RE-CHECK after ~5 min.** Or let `gen_image`/`animate_cover` detach — the mutex below serializes you.

⚠️ The old assumption that "the Claude model itself takes ~15.9 GB while a turn is active" is **wrong here**
and removed — don't treat a dispatched task as "correctly waiting for the turn to end"; if a detached task
isn't progressing (empty log, no output) while the GPU is FREE, it's stuck/no-op — kill it and run foreground.

Batch pools into one `gen_image` call. The mutex still prevents two concurrent model-loads (the OOM):
