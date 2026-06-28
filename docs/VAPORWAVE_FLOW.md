# Vaporwave Volume Flow (locked)

The reproducible start→finish recipe for a **Mira vaporwave volume**. Lock-in date 2026-06-28.
This is the lean spec; engine/param depth lives in `docs/ENGINE_NOTES.md`, lyric craft in
`lyrics/genres/vaporwave.md`, cover detail in `cover/docs/WIN98_PLAYER_COVER.md`.

## Locked defaults (all 3 profiles)

ACE-only genre (SA3 gets nothing useful from these profiles — `ace_style_pool` is the live
anti-sameness lever). Set in `config/genres/vaporwave*.yaml`:

| Profile | LoRA scale | lm_temperature | length (bound-length ON) | voice |
|---------|-----------|----------------|--------------------------|-------|
| `vaporwave` (base) | **0.7** | **0.2** | 2:15–4:20 `[135,260]` | dreamy buried female, slowed/chopped |
| `vaporwave_citypop` | 0.7 (inherit) | 0.2 (inherit) | 2:15–3:10 `[135,190]` | brighter, songful, buried |
| `vaporwave_mallsoft` | 0.7 (inherit) | 0.2 (inherit) | 2:15–3:35 `[135,215]` | **diegetic mall-PA** announcement, cavernous |

- **LoRA 0.7** is the profile default (the adapter trained so ~0.5≈nominal; 0.7 is the chosen anchor).
- **temp 0.2** — tighter LM execution for a consistent classic-vaporwave sound (set on base; forks inherit).
- **`--bound-length` is default-ON** in `ace15.py`; profiles without `length_range_sec` fall back to
  model-inferred. `--no-bound-length` forces model-inferred everywhere.
- **All runs seedless** — never pass `--seed` (standing rule).
- Base AND mallsoft only SING with `ALLOW_VOCALS=1`; instrumental otherwise.

## Stage 1 — generation (per profile: 20 vocal + 20 instrumental = 120 tracks)

Per profile, per kind:
```bash
PY=D:/ai-music/.venv-ace15/Scripts/python.exe
# instrumental (no ALLOW_VOCALS)
PYTHONUTF8=1 $PY src/music_channel/ace15.py <profile> --instrumental --count 1 \
    --out-dir output/<session>/candidates/<profile>     # ×20
# vocal — one distinct agent-written lyric file per take (NOT QWOPUS)
ALLOW_VOCALS=1 PYTHONUTF8=1 $PY src/music_channel/ace15.py <profile> \
    --lyrics-file output/<session>/<lyric_set>.txt --count 1 \
    --out-dir output/<session>/candidates/<profile>     # ×20
```
- LoRA/temp/length come from the profile defaults above — no flags needed (pass `--lora-scale` only to A/B).
- **Vocal lyrics: 20 DISTINCT agent-written sets per profile** (the AGENT writes them when driving a
  terminal session — QWOPUS never loads). Choppy/looped/half-buried per `lyrics/genres/vaporwave.md`:
  - base: dreamy found-phrases (sung_*) + wordless vowel loops (wordless_*).
  - citypop: neon-city romance hooks (city lights / stay tonight / midnight drive …).
  - mallsoft: dead-mall PA announcements (attention shoppers / now closing / thank you for shopping …).
- Each call is single (`--count 1`) so every track samples its own `ace_style_pool` flavor (anti-sameness).
- **TODO to fully automate:** `run_full_generation.py`/`ace15.py` need a `--lyrics-dir` that cycles
  distinct lyric files across vocal takes; today the prepare flow can only feed ONE `--lyrics-file` to
  all vocal takes (or fall back to the LLM). Until then, drive Stage 1 as a per-lyric bg loop.

## Stage 2 — pick → tracklist
Copy keepers into `output/<session>/tracklist/`. **Only `*.wav` are assembled** (FLAC is ignored).
Prefix `NN ` (`01 city lights.wav`) to set a custom DJ order; the prefix is stripped for display.

## Stage 3 — master (mandatory)
`master_tracklist.py` in place (genre-agnostic: de-resonance + tone + −12 LUFS, preserves air).
Wired into `run_full_flow --mode assemble`. **Don't** use the DnB auto-master objective grader on vaporwave.

## Stage 4 — cover (Mira, win98/vaporwave dark)
1. Render Mira ON-RECIPE: `gen_image.py --engine wai --character mira` (her `bwtgirl` LoRA UNet-only
   @1.5, CFG 7, 50 steps). Vaporwave scene (e.g. desk + CRT, neon pink/cyan, retro outfit), sexy
   *her way* (silhouette + a little skin + inviting gaze; subtle dial — no overt tags).
   **Cover = 1920×1080 landscape, Shorts = 1080×1920 vertical; above 720 native pass `--hidiffusion`**
   (render direct at final size + `--no-upscale`) — see `docs/ENGINE_NOTES.md` → Delivery resolutions.
2. Frame it: `cover_art.py --style win98` (vaporwave default look = **dark bios+thumb**, PS1-like —
   force it, don't auto-pick) or `--style vaporwave`, tagline **"MIRA SOUND SERIES"**.
3. **NEVER overlay text/badge/scrim on Mira's image** — she IS the brand. Eye-catch from chrome/glow.
4. **Now-playing highlight:** the win98/vaporwave playlist highlights the CURRENTLY-PLAYING track and
   advances per song (diegetic). For 12+ tracks it scrolls (smooth row-scroll, `_scroll_window`). For a
   30-track video → render one cheap composite frame per track (girl rendered ONCE), held for that
   song's duration. See `cover/docs/WIN98_PLAYER_COVER.md` + `cover_art.py --now-playing N`.

## Stage 5 — video
`build_idle_video.py` (animated idle cover; 4K H.265 + AAC 320k). **Static full mix** — no zoom/EQ/overlays.
Every video folder gets a `BUILD_LOG.md`. (Per-track now-playing frames = not yet wired into the idle
video; static cover for v1, per-track frames are the next build.)
- **Animation downscale:** Wan is 720p-native — **downscale the still to the 720 bucket before
  `animate_cover.py`** (video cover 1920×1080 → 1280×720; Short hero 1080×1920 → 720×1280), then upscale
  the animated clip back to 4K. See `docs/ENGINE_NOTES.md` → Delivery resolutions.

## Stage 6 — metadata + upload
- `metadata.py --character mira` → prepends her hashtags (**swap her DnB `#latenightdnb` for vaporwave
  tags**) ahead of genre tags; description inferred from the mix's song titles.
- `youtube_upload.py --privacy private` (default). Framed cover set as custom thumbnail.

## One-shot (once `--lyrics-dir` lands)
The intent is `run_full_flow.py --mode prepare --character mira --genre vaporwave --cover-style win98`
drives Stage 1 (locked 20/20 per profile, distinct lyrics) + Mira cover, then `--mode assemble` finishes.
Today: generation is a bg per-lyric loop; assemble works as-is.
