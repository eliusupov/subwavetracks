---
name: lmstudio-gpu-management
description: gen_image.py automates unload-LLM -> art.py (flux or sdxl, --engine) -> reload-LLM via a detached Windows scheduled task; auto-detects whichever model is loaded (lms ps --json), not hardcoded; batches several images per cycle via repeated --prompt/--out OR --count N (one prompt -> _0/_1/... files)
metadata: 
  node_type: memory
  type: reference
  originSessionId: fc861172-51e2-49c3-a20a-905d6c0db8e7
---

**GPU contention:** a local LM Studio LLM, *when loaded* (~15.9 GB, e.g. QWOPUS), and `art.py`'s
image model can't both fit the RTX 4080 SUPER's 16 GB. **But do NOT assume an LLM is loaded** — this
Claude Code session often runs in the CLOUD, leaving the GPU FREE; **check `nvidia-smi` first** and if
free just run `art.py` foreground (see [[gpu-job-serialization]]). The detached unload/generate/reload
path below matters only when a *local* model IS serving the session (unloading it mid-conversation
would kill that session); `gen_image` auto-detects + unloads whatever's loaded and is a no-op if
nothing is. (Corrected 2026-06-29 — the old "the model serving Claude Code itself" framing was wrong.)

**Two image engines, chosen via `--engine` (2026-06-18 addition, default `flux`)** —
see [[image-gen-model-upgrade]] for the model/VRAM details:
- `flux` — FLUX.1-dev, highest quality, slower, gated HF repo.
- `sdxl` — DreamShaper XL base + SDXL refiner ensemble, faster, ungated.
Both get the same Real-ESRGAN x4 upscale pass inside `art.py` regardless of engine.

**Use `src/music_channel/gen_image.py`** (2026-06-17 rewrite, validated end-to-end):
```bash
D:/ai-music/.venv/Scripts/python.exe src/music_channel/gen_image.py \
    --prompt "neon liquid cityscape at night, cinematic" --out output/<ts>/cover.png \
    [--seed N] [--engine flux|sdxl]
```
This call returns almost instantly (just registers + fires a Windows Task Scheduler
one-shot task) and prints the log path. **The current Claude Code session loses its
model ~1s later** — the script's actual work (unload -> art.py -> reload) runs inside
the detached scheduled task, survives the session death, and finishes on its own in
~30-45s for sdxl, ~90-100s for flux (NF4-quantized, GPU-resident -- see
[[image-gen-model-upgrade]]). Check progress/completion via the printed log file
(e.g. on resume, or via a Cron wake check) — `output/gen_image_logs/<task_name>.log`.
The task self-deletes from Task Scheduler when it finishes.

**Per-job timeout bug found+fixed (2026-06-18):** `work()`'s `run()` helper used one
flat `subprocess.run(..., timeout=300)` for everything -- both the quick `lms`
unload/load calls AND the `art.py` generation call. 300s was fine for sdxl but far too
short for flux's first real run (timed out twice, including once at a bumped 1800s,
before the actual fix landed): `run()` now takes a `timeout` param, generation calls
pass `timeout=1800`, `lms` calls keep the 300s default. If FLUX get noticeably slower
again in the future (different model, more steps), bump that 1800 first before assuming
something's broken.

**Batch multiple images through ONE unload/reload cycle (2026-06-18):** two ways —
repeat `--prompt`/`--out` in 1:1 pairs (optionally `--seed` once per pair), OR pass ONE
`--prompt`/`--out` plus `--count N` to render N variations of the same prompt (each its
own random seed) — `_0`/`_1`/.../`_{N-1}` is appended to the `--out` stem automatically
(`take.png` → `take_0.png`, `take_1.png`, ...). `--seed` can't combine with `--count > 1`.
`--engine` is never repeatable — one engine for the whole batch:
```bash
# explicit pairs
D:/ai-music/.venv/Scripts/python.exe src/music_channel/gen_image.py \
    --prompt "neon liquid cityscape" --out output/<ts>/a.png \
    --prompt "sunlit forest clearing" --out output/<ts>/b.png --seed 11 --seed 42 --engine flux
# N variations of one prompt
D:/ai-music/.venv/Scripts/python.exe src/music_channel/gen_image.py \
    --prompt "neon liquid cityscape" --out output/<ts>/city.png --count 3 --engine sdxl
```
`gen_image.py`'s `main()` expands `--count` into numbered out paths up front (so its
dispatch printout + per-job DONE logging show the real files), then `dispatch(prompts,
outs, seeds, engine)` writes a `{"jobs": [...], "engine": ...}` params JSON. `work()`
unloads the LLM once, then issues **ONE** `art.py` call carrying every `--prompt`/`--out`
pair (NOT one call per job anymore), and reloads once at the end. **`art.py` itself loads
its diffusion model only ONCE for the whole batch and generates the images one-by-one
with it resident** — see [[image-gen-model-upgrade]] for the two-phase
(generate-all-then-upscale-all) design that makes this fit in 16GB. Same log file, one
`=== DONE ===` line per job. ⚠️ The earlier naive version (keep the generator resident AND
upscale each image inline) silently **froze indefinitely** — the generator + Real-ESRGAN
co-residing peaked ~15.7GB and thrashed with no crash/log; if a multi-image run hangs with
the GPU pegged near-full, that co-residence is the first thing to suspect.

**Why earlier attempts (`start /min cmd /c`, Git Bash `&`) failed silently:** Claude
Code's Bash/PowerShell tool sandboxes subprocesses in a Windows Job Object; both of
those stayed attached to that job and got killed when it closed, instead of surviving
independently. A *second*, separate bug compounded it: the old script used a relative
path to `art.py`, which resolves against whatever cwd the detached process happens to
start in (not necessarily the repo root) — silently failing to find the file. The fix
hands off via `schtasks /create` + `/run` (a real escape hatch: the task is launched by
the Task Scheduler service, a wholly separate process tree immune to both the job object
and the conversation's death) and uses only absolute paths internally.

**Real bug found+fixed during validation:** the reload step crashed (uncaught
`UnicodeDecodeError`-class failure) because `lms load`'s spinner output uses UTF-8
glyphs that Python's `subprocess.run(..., text=True)` decodes with the Windows console's
legacy codepage by default, not UTF-8 — silently leaving the LLM unloaded after a crash,
with no traceback (nothing was logging stderr to a file pre-fix). Fixed by passing
`encoding="utf-8", errors="replace"` explicitly, and wrapping the unload/generate/reload
sequence in try/except/finally so the reload always runs and any exception's traceback
lands in the log instead of vanishing. Also saw the unload step itself report "Model Not
Found" once even though `lms ps` showed the model loaded seconds earlier — likely LM
Studio's own idle-auto-eviction beat the script to it (harmless either way: the script
treats "already unloaded" as success and proceeds to generate).

**Model name is auto-detected, NOT hardcoded (fixed 2026-06-18):** `gen_image.py` used
to hardcode `MODEL = "qwen3.6-35b-a3b-mtp"`, which silently went stale — the model
actually serving Claude Code's session had since changed to
`qwen3.6-35b-a3b-uncensored-hauhaucs-aggressive` (confirmed via `lms ps --json`), so the
script was unloading nothing (wrong identifier = no-op) and reloading the wrong model
after generation. Fixed by adding `loaded_models()` (queries `lms ps --json`, returns
the `identifier` field of whatever's currently loaded) and calling it fresh at the top
of `work()` right before unload, looping over however many models come back (usually
one) for both the unload and the final reload. If nothing is loaded when the task runs,
it skips unload/reload entirely instead of erroring. LM Studio CLI:
`C:\Users\elius\.lmstudio\bin\lms.exe`.

**Manual fallback** (if you want to watch it happen, accepting the session will die and
you'll resume after manually reloading) — substitute whatever `lms ps` currently shows
loaded, don't assume it's still `qwen3.6-35b-a3b-mtp`:
```bash
lms ps
lms unload <identifier>
D:/ai-music/.venv/Scripts/python.exe src/music_channel/art.py --prompt "..." --out path.png --engine flux
lms load <identifier> --gpu max -y
```
