# City Pop Volume Flow (locked)

The reproducible start→finish recipe for a **Mira City Pop volume**. Rebranded from "vaporwave"
2026-06-29: the base vaporwave profile drifted to oscillating noise and was **dropped**. The genre
is **City Pop**, made of two profiles — `citypop` + `citypop_mallsoft` — both of which sound great.
(The LoRA artifact is still the vaporwave-trained adapter; branding ≠ retraining.) Engine/param depth
lives in `docs/ENGINE_NOTES.md`, lyric craft in `lyrics/genres/citypop.md`.
**Cover = the full girl image, no frame, no win98.**

## Locked defaults (both profiles)

ACE-only genre (SA3 gets nothing useful — `ace_style_pool` is the live anti-sameness lever).
Set in `config/genres/citypop.yaml` (self-contained base) + `citypop_mallsoft.yaml` (`base: citypop`):

| Profile | LoRA scale | lm_temperature | length (bound-length ON) | voice |
|---------|-----------|----------------|--------------------------|-------|
| `citypop` (base) | **0.3** | **0.4** | 2:15–3:10 `[135,190]` | bright songful city-pop, slowed/buried |
| `citypop_mallsoft` | 0.3 (inherit) | 0.4 (inherit) | 2:15–3:35 `[135,215]` | **diegetic mall-PA** announcement, cavernous |

- **LoRA 0.3** is the default (user 2026-06-29; was 0.7). `--lora-scale` overrides per run for A/B.
- **temp 0.4** — default (user 2026-06-29; was 0.2). Set on `citypop`, mallsoft inherits.
- **`--lm-cfg`** overrides the 5Hz-LM CFG (default const 3.0; recent runs used `--lm-cfg 2.5`).
- **`--bound-length`** default-ON in `ace15.py`; `--no-bound-length` forces model-inferred length.
- **All runs seedless** — never pass `--seed`.
- Both SING only with `ALLOW_VOCALS=1`; instrumental otherwise.

## Stage 1 — generation
```bash
PY=D:/ai-music/.venv-ace15/Scripts/python.exe
# instrumental — both profiles, N each, models load ONCE (no remount between tracks)
PYTHONUTF8=1 $PY src/music_channel/ace15.py citypop citypop_mallsoft \
    --instrumental --count 10 --out-dir output/<session>/candidates
# vocal — add ALLOW_VOCALS=1 + a distinct agent-written --lyrics-file per take
```
- `--count N` generates one track at a time in-process — each samples its OWN caption/bpm/key/length
  (anti-sameness), no pair-batching, model loads once. LoRA/temp/length come from the profile defaults.
- **Vocal lyrics: DISTINCT agent-written sets** (the AGENT writes them when driving — QWOPUS never loads).
  World in `lyrics/genres/citypop.md`. citypop = neon-city romance hooks; mallsoft = dead-mall PA
  announcements (attention shoppers / now closing …).
- **TODO:** a `--lyrics-dir` that cycles distinct lyric files per vocal take (today only ONE `--lyrics-file`).

## Stage 2 — pick → tracklist
Copy keepers into `output/<session>/tracklist/`. **Only `*.wav` are assembled** (FLAC ignored).
Prefix `NN ` (`01 city lights.wav`) to set a custom DJ order; the prefix is stripped for display.

## Stage 3 — master (mandatory)
`master_tracklist.py` in place (genre-agnostic: de-resonance + tone + −12 LUFS, preserves air).
Wired into `run_full_flow --mode assemble`. **Don't** use the DnB auto-master objective grader here.

## Stage 4 — cover (Mira, full girl image — NO frame)
1. Render Mira ON-RECIPE: `gen_image.py --engine wai --character mira` (her `bwtgirl` LoRA UNet-only
   @1.5, CFG 7, 50 steps). City-pop scene (neon city, retro outfit), sexy *her way* (subtle dial).
   **Cover = 1920×1080 landscape, Shorts = 1080×1920 vertical; above 720 native pass `--hidiffusion`**
   (render direct at final size + `--no-upscale`) — see `docs/ENGINE_NOTES.md` → Delivery resolutions.
2. **The cover IS the full image — no frame, no win98.** `cover_art.py --style plain` (full image at 4K;
   `--crt` optional for scanlines over the whole picture). The girl fronts the cover edge-to-edge.
3. **NEVER overlay text/badge/scrim on Mira's image** — she IS the brand.

## Stage 5 — video
`build_idle_video.py` (animated idle cover; 4K H.265 + AAC 320k). **Static full mix** — no zoom/EQ/overlays.
Every video folder gets a `BUILD_LOG.md`.
- **Animation downscale:** Wan is 720p-native — downscale the still to the 720 bucket before
  `animate_cover.py` (1920×1080 → 1280×720; 1080×1920 → 720×1280), then upscale the clip back to 4K.

## Stage 6 — metadata + upload
- `metadata.py --genre citypop --character mira --title-theme "<mix name>" --blurb-file <file>` →
  City Pop title (`{{theme}} | City Pop Mix | Vol N`), her genre-neutral hashtags ahead of the City Pop
  genre tags, City-Pop Tags-box keywords (no DnB leakage). When driving in-session, **write the blurb
  yourself and pass `--blurb-file` + `--llm none`** (no QWOPUS load).
- **`--genre citypop` is REQUIRED here** — the curated/renamed tracklist filenames carry old
  `[vaporwave_*]` (or bare UUID) tags that don't resolve to a profile, so per-track genre detection
  fails/falls back to DnB. `--genre` pins it. (`build_tags` is genre-aware now: DnB SEO phrases only
  when the genre display reads as DnB.)
- `youtube_upload.py --privacy private` (default). Cover (full girl image) set as custom thumbnail.
