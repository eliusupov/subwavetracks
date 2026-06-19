---
name: generate-image
description: Generate one or more plain AI still images via art.py (FLUX.1-dev or SDXL, --engine) through the detached unload-LLM/generate/reload-LLM cycle (gen_image.py), required because LM Studio's qwen model (serving this very Claude Code session) and art.py's image model can't both fit in the 4080's 16 GB. Use whenever the user wants a quick background/still image generated directly, or several at once. NOT for the retro box-art cover frame — that's the create-cover-art skill, which calls cover_art.py/art.py in-process and does not go through this detached flow.
---

# Generate an image without killing your own session

LM Studio's `qwen3.6-35b-a3b-mtp` (15.86 GB) — the model serving this Claude Code
session — and `art.py`'s image model can't both fit in the RTX 4080 SUPER's 16 GB.
Unloading the LLM mid-conversation kills the calling session, so never call `art.py`
directly while this session is live. Use `src/music_channel/gen_image.py` instead: it
registers a one-shot Windows Task Scheduler task that does unload → `art.py` → reload
fully **detached**, survives this session losing its model, and self-deletes when done.
See the `lmstudio-gpu-management` memory for the full why/how-it-was-built history.

## Craft the prompt first

If the user gave a short/rough idea rather than a fully detailed prompt, run the
`craft-image-prompt` skill first and use its output as `--prompt` here. Skip straight
to generating only if the user already supplied a dense, specific prompt and wants it
used as-is.

## Choosing an engine

`art.py` has two engines, picked per call with `--engine` (default `flux`):
- `flux` — FLUX.1-dev, highest quality, ~90-100s/image (NF4-quantized, GPU-resident).
- `sdxl` — DreamShaper XL + SDXL refiner ensemble, faster (~30-45s/image), ungated.
Both go through the same Real-ESRGAN x4 upscale pass. Ask the user which they want if
it's not obvious from context (e.g. "quick draft" leans sdxl, "final/best quality"
leans flux); default to `flux` if they don't care.

Add **`--no-upscale`** to skip the Real-ESRGAN pass entirely — saves the raw render at
its generation resolution, for fast iteration/test runs. Applies to single, batch and
`--count` runs.

## Improve/refine an existing image (img2img)

To make an existing image *better* (or produce a close variation of it) rather than
generate from scratch, pass **`--init-image <path>`** plus **`--strength`** (flux-only).
`strength` is how far it drifts from the input: `0` = identical, `1` = ignore it (pure
text2img); **default `0.35`** keeps the composition/subject and just cleans up linework +
detail, then runs the same upscale. Empirically: **0.25-0.3 barely touches it** (re-renders
what's there — won't fix a bad hand/region, just cleans), **0.35 is the sweet spot** for
real cleanup that still holds the pose, **0.5+ reworks/drifts** the composition, **0.8-1.0 ≈
a new image**. Give a `--prompt` that *describes the existing image* plus quality boosters so
flux refines coherently instead of changing the content.

```bash
D:/ai-music/.venv/Scripts/python.exe src/music_channel/gen_image.py \
    --init-image output/<ts>/cover.png --strength 0.35 --engine flux \
    --prompt "<describe the image>, highly detailed, sharp, clean linework, masterpiece" \
    --out output/<ts>/cover_enhanced.png
```

**Several variations of one image in a single model-load** — add `--count N` (the model
loads once and renders N img2img variations, each its own random seed, `_0`/`_1`/... appended
to the `--out` stem). Great for "give me 5 cleaned-up takes of this and I'll pick one."

```bash
D:/ai-music/.venv/Scripts/python.exe src/music_channel/gen_image.py \
    --init-image output/<ts>/cover.png --count 5 --strength 0.35 --engine flux \
    --prompt "<describe the image>, highly detailed, sharp, clean linework, masterpiece" \
    --out output/<ts>/cover_v.png
```

## Single image

```bash
D:/ai-music/.venv/Scripts/python.exe src/music_channel/gen_image.py \
    --prompt "neon liquid cityscape at night, cinematic" --out output/<ts>/cover.png \
    [--seed N] [--engine flux|sdxl]
```

## Multiple images in one session (batch)

The diffusion model loads **once** for the whole batch and stays resident on the GPU
across every image (images are generated one-by-one, no reload between them); `gen_image.py`
forwards the batch as a single `art.py` call, and pays the LM Studio unload/reload cost
once. So N images cost one model load + N×(steps + upscale), not N model loads. `--engine`
is not repeatable — it applies to the whole batch. Two ways to ask for several images:

**Same prompt, N variations — just pass `--count N`** (the easy one — no need to repeat
`--out`). `_0`/`_1`/.../`_{N-1}` is appended to the `--out` stem automatically, each with
its own random seed (`--count > 1` can't combine with `--seed`):

```bash
D:/ai-music/.venv/Scripts/python.exe src/music_channel/gen_image.py \
    --prompt "neon liquid cityscape at night, cinematic" --out output/<ts>/city.png \
    --count 4 --engine flux
# -> city_0.png, city_1.png, city_2.png, city_3.png
```

**Different prompts — repeat `--prompt`/`--out`** in 1:1 pairs (and `--seed` either
omitted entirely, or also repeated once per pair):

```bash
D:/ai-music/.venv/Scripts/python.exe src/music_channel/gen_image.py \
    --prompt "neon liquid cityscape at night, cinematic" --out output/<ts>/a.png \
    --prompt "sunlit forest clearing, painterly"         --out output/<ts>/b.png \
    --seed 11 --seed 42 --engine flux
```

## What happens after you run it

The call returns almost instantly, prints the log path, and **this session loses its
model ~1s later** — that's expected, not a failure. The actual unload → generate(s) →
reload work runs inside the detached task in the background (~30-45s/image for sdxl,
~90-100s/image for flux, longer for added images in a batch). Check progress/completion
via the printed log file on resume (or via a `Cron`/wakeup check):
`output/gen_image_logs/<task_name>.log`. Each job logs its own
`=== DONE: OK/FAILED -> <path> ===` line; the LLM reloads once at the end regardless of
how many jobs ran or whether any failed.

## Notes

- `gen_image.py` only wraps `art.py` (the plain still, no frame/tracklist). It does
  **not** wrap `cover_art.py` (the retro box-art frame compositor) — that script calls
  `art.generate()` in-process and has no unload/reload step of its own yet. If you need
  a *framed* cover while this session is the active LM Studio session, that's a known
  gap, not currently handled by either skill — ask before improvising a workaround.
- `--seed` is optional per image; omit it entirely for an all-random batch, or supply
  exactly one seed per `--prompt`/`--out` pair — partial seed lists are rejected.
