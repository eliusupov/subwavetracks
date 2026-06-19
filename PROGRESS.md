# PROGRESS — resume-here context

_Last updated: 2026-06-18. Read this + `CLAUDE.md` + `PLAN.md` to continue._

## NEWEST — One-command full-flow orchestrator + adaptive cover-frame palette (2026-06-18)

User wanted to run the WHOLE pipeline from a single input song through to a (private) YouTube
upload, driven by the local stack, as one prompt/command. Built it + a related cover tweak.

- **`src/music_channel/run_full_flow.py` (NEW)** — detached end-to-end orchestrator. Chains:
  (1) `profile_baker/remix.py` inspiration mode (analyze the input song's style → generate
  original DnB tracks + master + Audiobox-score), keep the best `--tracks`; (2) stage them as
  `liquid_dnb_<seed>_master.wav` + `name_tracks.py` → `<Title> [liquid_dnb_<seed>].wav` (tagged
  `liquid_dnb` ONLY as a metadata source — it carries the title template / moods / themes /
  hashtags the baked remix profile lacks; the audio is the original inspired output); (3)
  `auto_cover.build_cover` (inline) for the QC'd anime-girl + JDM-car still; (4) `cover_art.py
  --art` → retro frame (adaptive palette, below); (5) `video.py`; (6) `metadata.py`; (7)
  `youtube_upload.py --privacy private`. **Detached via Task Scheduler** for the same reason as
  `auto_cover.py`/`gen_image.py` (generation unloads the LM model that local Claude Code runs
  on). Logs to `output/full_flow_logs/<task>.log`, self-deletes. **Start it:**
  `D:/ai-music/.venv/Scripts/python.exe src/music_channel/run_full_flow.py --url "<youtube>"
  --tracks 2 --volume 0 --privacy private`.
- **GPU unmount/remount (the load-bearing fix the user flagged):** `unload_model(QWOPUS)` only
  frees QWOPUS — NOT the local Claude Code model (`qwen3.6-35b-a3b-mtp`, a different id), so the
  worker now **explicitly unloads the dispatch-time snapshot model(s) up front** (before stage 1)
  via `lyrics_llm.unload_model`, giving the first GPU stage the full 16 GB; each later stage
  loads+unloads its own model and runs sequentially, and `auto_cover.restore_models` remounts the
  snapshot in the `finally`. One unmount up front, one remount at the end — only one model
  resident at a time.
- **Adaptive cover-frame palette (`cover_art.py`):** the frame's blue/red/yellow ACCENTS are now
  **derived from the chosen candidate image's own pixels** at render time (`palette_from_image`:
  quantize → vivid, hue-separated colors → contrast-clamped so white panel text + the hazard
  stripe stay legible). Card stays light, tracklist text stays dark — accents-only, so it's
  always readable. This is the DEFAULT now; `--static-frame` forces the old fixed colors. Per the
  user: deterministic pixel extraction (NOT a vision-model call), and not hardcoded.
- **`auto_cover.py` refactor:** extracted `build_cover(out_dir, prompt, seed, emit) -> Path|None`
  (stages 1-6) and `restore_models(restore, emit)` out of `work()` so the cover pipeline is
  callable inline by the orchestrator (no nested scheduled task). `work()` still wraps them for
  the standalone CLI — behavior unchanged.
- **Status: VERIFIED end-to-end (2026-06-18).** First full live run passed all 7 stages, exit 0,
  session `output/20260618_231309/`, on the *Maduk – Colours* single. Run **foreground** (two
  debug flags added during validation: `--foreground` runs the worker inline with no schtasks so
  it's observable; `--reuse-report <path.md>` skips stage-1 regeneration), reusing the real remix
  take. Confirmed live: cover QC (SDXL ×5, winner 10.0 → FLUX img2img ×3 → upscale → `candidate.png`),
  **adaptive frame ran with no `--static-frame` fallback**, 2560×1440 MP4 (2:22 "kerosene"),
  `.youtube.md` ("Dreamy Liquid Drum & Bass | Vol 0"), and a **real private upload, video id
  `RaJzxfreNXY`**. GPU per-stage load/unload behaved (QWOPUS in/out per stage, one model resident
  at a time). **STILL PENDING: one clean DETACHED dispatch run** (schtasks path — same worker code,
  but earlier detached attempts failed on contaminated overlapping mid-edit runs; validate it
  before relying on the local-Claude-Code path), then add a `full-flow` skill. See the
  `full-flow-orchestrator` memory.

## NEWEST — LLM model swap to uncensored qwen + track names always 1-2 words (2026-06-18)

Two small user-directed changes to the shared LLM layer (`src/music_channel/lyrics_llm.py`
+ `profile_baker/llm.py`, which already shared identical `QWOPUS`/`GEMMA` constants and a
load/unload pattern):

- **Default/primary model swapped**: `QWOPUS` now points at
  `qwen3.6-35b-a3b-uncensored-hauhaucs-aggressive@iq4_xs` (confirmed present via `lms ls`,
  19.63 GB) instead of the original `qwopus3.6-35b-a3b-v1-mtp` — per the user, "is the model
  we should use for everything." Kept the `QWOPUS` constant name since it's already wired
  into every `--llm qwopus` CLI default across the project; only the underlying model id
  changed. Smoke-tested directly (`lyrics_llm.load_model()` → `generate_name(...)` →
  `unload_model()`): loaded, returned a clean 2-word name ("midnight jazz"), unloaded
  cleanly — no reasoning-loop runaway.
- **Old qwopus demoted to an explicit fallback**, per the user: "qwopus3.6-35b-a3b-v1-mtp
  can be fallback alongside gemma." Added a new `QWOPUS_FALLBACK` constant (both modules)
  and a third `--llm qwopus_fallback` CLI choice everywhere `--llm` already existed
  (`metadata.py`, `profile_baker/bake.py`, `profile_synth.py`, `listen.py`) — the old
  two-way ternary (`QWOPUS if choice=="qwopus" else GEMMA`) became a 3-entry dict lookup in
  each.
- **Track naming is now always 1-2 words**, not a 60/40 split. `name_tracks.py`'s
  `SHORT_FRACTION` random per-seed bucket (~40% short, rest 2-4 words) was removed entirely;
  every title now requests `length_hint="exactly 1 or 2 words"` unconditionally. Applies to
  both the orchestrator's naming pass and the baker's (`bake.py` shells out to
  `name_tracks.py --baked`, so no separate baker-side change was needed).

See the `lmstudio-models-and-baker-llm` memory for the full model list + chain detail.

## NEWEST — Volume 1 finished end-to-end: cover locked, video recompiled, uploaded private (2026-06-18)

Closed out the in-progress "Volume 1" thread from the section below. User picked
`cover_v3.png` (white/silver RX-7 art, not the previously-discussed red) as the final cover
scene; composited it into the frame via a new `cover_art.py --art <path>` flag that skips
generation and composites an existing still directly (added `compose_frame()` center-crop
for non-square input art so it doesn't stretch). Recompiled `Liquid_DnB_Mix_Vol1_Full.mp4`
with that cover (42:01.75, matches the cover's own tracklist/runtime) and ran `metadata.py`
(title "Dreamy Liquid Drum & Bass | Neon Reflections").

Then built **Module C, the last missing piece: `src/music_channel/youtube_upload.py`**
(PLAN.md Phase 7) — OAuth2 Data API v3 upload (`google-api-python-client` +
`google-auth-oauthlib` added to `.venv`, no conflicts), parses title/description/tags
straight from `metadata.py`'s `.youtube.md` sidecar so they can't drift, resumable upload,
`--privacy` defaults to `private`. Walked the user through the one-time Google Cloud setup
(project, enable YouTube Data API v3, OAuth consent screen as External + Test user, OAuth
client as Desktop app) — hit and fixed one real gotcha ("Access blocked: ... has not
completed verification" → the signing-in account wasn't yet on the Test users list). First
upload attempt (`m0RuEl1J2Cs`) was rejected post-upload: the API call succeeded but the
channel wasn't phone-verified, and unverified channels cap videos at 15 minutes (Volume 1 is
42:01). User verified their channel; re-running the same upload command produced a fresh,
working video id: **`iJSY4hHJEvs`**, private, awaiting the user's review. See the
`youtube-upload-pipeline` memory for full detail.

**Resume here:** no "publish" helper exists for flipping a reviewed video public yet — ask
the user if they want one, or they can just use YouTube Studio directly once Volume 1's
approved. Otherwise the pipeline is now feature-complete end-to-end (generate → master →
QC gate → name → art/frame → compile → metadata → upload) for the first time.

## art.py dual-engine (FLUX.1-dev NF4 + SDXL) + Real-ESRGAN upscale (2026-06-18)

User wanted higher image quality ("clearer, text and logo great quality") — found
text/logo were already pure-Pillow (never diffusion), so the actual work was a
post-gen upscale pass + the best locally-runnable model, **and** keeping the existing
SDXL path freely choosable rather than replaced. End state: `art.py` is dual-engine,
selectable per call via `--engine` (CLI) / `engine=` (`generate()`), threaded through
`cover_art.py` and `gen_image.py` (which got its own `--engine` flag, distinct from its
pre-existing `--model`/auto-detected-LLM flag).

- **`flux`** (default) — FLUX.1-dev, 4-bit NF4 quantized via `bitsandbytes` (both the
  transformer and the T5 text encoder), fully GPU-resident, `FLUX_STEPS=28`,
  `true_cfg_scale=4.0`. ~90-100s/image.
- **`sdxl`** — unchanged DreamShaper+refiner ensemble from 2026-06-17, kept (not
  replaced) so the user can pick it for speed. ~30-45s/image.
- Both go through a new **Real-ESRGAN x4 upscale** (`spandrel` + ungated
  `Comfy-Org/Real-ESRGAN_repackaged` weights) before saving.

**Two real bugs found+fixed while testing end-to-end** (see `image-gen-model-upgrade`
and `lmstudio-gpu-management` memories for full detail):
1. The first FLUX implementation used fp8-cast transformer + `enable_model_cpu_offload`
   — technically correct but a single image ran past 30 minutes without finishing
   (offload's CPU<->GPU shuttling was the bottleneck, not step count or CFG). Switched
   to NF4-quantizing both heavy components and going fully GPU-resident instead — same
   work now takes under 2 minutes.
2. `gen_image.py`'s `run()` helper shared one flat `timeout=300` between the quick `lms`
   unload/load calls and the `art.py` generation call; flux's first real run legitimately
   needed longer. Fixed by giving `run()` a per-call `timeout` (generation now gets 1800s).

Also empirically confirmed `true_cfg_scale=1.0` (single-pass, faster) isn't a safe
default: a neon-cityscape test prompt rendered garbled pseudo-text on every sign with
no negative-prompt enforcement. Kept `true_cfg_scale=4.0` since the GPU-resident NF4
setup makes the 2x cost cheap now anyway (~90-100s total, not the ~30min the old
fp8+offload version implied 2x would cost).

`bitsandbytes` (0.49.2, native win_amd64 wheels) installed into `D:\ai-music\.venv` —
checked via `pip install --dry-run` first, no torch/torchvision conflict (unlike the
earlier `spandrel`→`torchvision` incident, see the memory).

Verified end-to-end via direct foreground runs (no LLM was loaded in this session, so
no need to go through `gen_image.py`'s detached unload/reload for these particular
tests) — both a CFG-off and CFG-on FLUX image, visually compared. SDXL path not
re-tested this session (unchanged code, already validated 2026-06-17).

## NEWEST — Cover-art frame redesign, art model upgrade, first video in progress (2026-06-17)

**Goal in progress: compile all 14 tracks from `output/20260617_172943` (7 sa3 + 7 ace15,
randomly shuffled play order) into one full-length video — the channel's real "Volume 1" —
with a `cover_art.py` cover, then upload to YouTube as **Private** for review.** Not finished
yet; resume here:

- **`cover_art.py` redesigned** — the user didn't like the cream/cyan look reading too close
  to the PS1-box-art reference it was inspired by, and wanted the art lighter (no purple),
  with a "retro rusty, slightly scuffed" feel and a 90s-anime influence, plus a Gundam-UI
  influence on the frame layout. Changes: new `FRAME_CARD/FRAME_INK/FRAME_BLUE/FRAME_RED/
FRAME_YELLOW` palette (white plating + cobalt blue + red + sparing yellow) — kept separate
  from the original `CARD/INK/RED/CYAN` constants, which `branding.py` still imports unchanged
  for the avatar/banner (don't merge these, they're intentionally distinct now). Card is a
  chamfered octagon, not rounded; added HUD-style corner brackets on the art window, colored
  data-plate panel labels (`_panel_label`) for the brand wordmark and "VOL. NN", a diagonal
  yellow/black hazard stripe (`_hazard_strip`), and rivet dots at the chamfer vertices
  (`_rivets`). Tracklist numbering switched from roman numerals to plain numbers (`_roman()`
  helper removed, now unused). `RETRO_STYLE`/`RETRO_NEGATIVE_ADD` reworded: dropped "dramatic
  cinematic lighting"/"muted vintage color grading" (these were producing dark/purple results)
  in favor of "bright airy lighting, light cream and white tones, warm rust-orange accents,
  faded weathered texture, slightly scuffed and worn"; negative prompt now explicitly excludes
  purple/violet/magenta/dark moody lighting. See the `retro-cover-art-frame` memory.
- **`art.py` upgraded to a two-stage SDXL ensemble** for real quality gains: base swapped from
  `stabilityai/stable-diffusion-xl-base-1.0` to `Lykon/dreamshaper-xl-1-0` (SDXL finetune,
  noticeably better detail/coherence), **plus** the official `stabilityai/
stable-diffusion-xl-refiner-1.0` refiner pass (`HIGH_NOISE_FRAC=0.8`, sharing `text_encoder_2`
  /`vae` from the base per the documented ensemble-of-expert-denoisers pattern). `generate()`'s
  public signature (called from `cover_art.py`) is unchanged. First run downloads ~21GB
  (DreamShaper) + ~6GB (refiner) to the D: HF cache. See the `image-gen-model-upgrade` memory.
- **Cover-art scene iterated several times** (motorcycle rider → anime girl on a scooter →
  anime girl standing next to a classic RX-7-style car) chasing the user's visual direction;
  last fully-rendered version (seed 42, `output/20260617_172943/videos/
Liquid_DnB_Mix_Vol1_Full_cover.png`) shows her standing next to a (not-yet-red) RX-7-style
  car. **Still pending:** re-render with the car explicitly red, lock in final art, then
  rebuild `video.py` (the actual MP4 — `Liquid_DnB_Mix_Vol1_Full.mp4` currently still has the
  _old_ cream/cyan-frame cover baked in from before the redesign, needs a recompile once art is
  final) and `metadata.py` for this video, then write a YouTube Data API v3 upload script
  (OAuth client credentials not yet set up — user needs to create a Google Cloud project +
  OAuth client; walk them through it) and upload with **Private** visibility for review per
  the user's explicit instruction.
- Random shuffle helper note: track order for this video was produced by an ad hoc
  `random.shuffle()` one-liner (not a reusable script) — if reshuffling again, regenerate
  rather than hunting for a saved order; the exact order that's currently baked into the
  rendered cover/tracklist is recorded in the `retro-cover-art-frame` memory for reference.

## Channel brand identity, dropped AI disclaimer, Ko-fi support page (2026-06-17)

- **Brand finalized:** "SUB WAVE TRACKS" (handle `@subwavetracks`, `subwavetracks@gmail.com`)
  — baked into `cover_art.py`'s `BRAND_NAME` and `branding.py`'s `--brand` default.
- **`src/music_channel/branding.py` (NEW)** — one-time avatar (1024×1024) + banner (2560×1440,
  text kept inside YouTube's 1546×423 cross-device-safe zone) generator, reusing
  `cover_art.py`'s palette/fonts. Two styles each (`house` cream/ink/red/cyan badge, `sunset`
  synthwave gradient+horizon+chrome text). User picked **house avatar + sunset banner**
  (legibility at tiny avatar sizes vs. visual richness on the larger banner canvas) — copied
  to canonical `assets/branding/avatar.png` / `banner.png` (all 4 variants kept alongside).
- **Channel "About" description** drafted to `assets/branding/channel_description.txt`.
- **Dropped the AI-content disclaimer everywhere.** The user pointed out other AI-music
  channels don't disclose; checked YouTube's actual "Altered or synthetic content" policy —
  it targets realistic/deceptive synthetic media (deepfakes, fabricated real people/events),
  not stylized AI music or illustrated art, so it doesn't apply here. Removed `metadata.py`'s
  `DISCLAIMER` constant, the `[AI Generated]` title suffix (`DEFAULT_TITLE_TEMPLATE` +
  `liquid_dnb.yaml`'s `title_template`), and the `aigeneratedmusic`/`ai generated music`
  hashtag+tag; regenerated the already-shipped `Vol1`/`Vol2` `.youtube.md` files to match;
  updated `PLAN.md`, `CLAUDE.md`, and the `youtube-metadata`/`create-cover-art` skills. The
  separate YouTube Studio "Altered or synthetic content" upload toggle is unrelated platform
  UI, unaffected, still manual if ever wanted. See the `channel-brand-identity` memory.
- **Ko-fi support page** set up alongside the channel: `https://ko-fi.com/subwavetracks`
  (switched from an initial Buy Me a Coffee plan to Ko-fi) — description
  (`assets/branding/kofi_description.txt`, "best and most pleasant AI music out there" framing)
  - profile pic (`assets/branding/kofi_avatar.png`, same as the YouTube avatar). The URL is
    also linked at the bottom of `assets/branding/channel_description.txt`.
- New skill **`.claude/skills/create-cover-art/SKILL.md`** and memory **`channel-brand-identity`**
  updated/created to track all of the above for future sessions.

## YouTube title/description/tags metadata + qwopus LLM upgrade (2026-06-17)

Module D's last piece (text metadata) is built, closing out the "Pending: Jinja2
metadata" item from every earlier section below.

- **`src/music_channel/metadata.py` (NEW)** — writes `<out>.youtube.md` (title,
  description with tracklist+timestamps, hashtags, Tags-box keywords, mandatory
  AI-content disclaimer) for a compiled mix. Title is Jinja2-templated from the
  profile's `title_template` + a sampled `moods`/`themes` entry (deterministic, no
  LLM). Tracklist timestamps are computed by **importing `video.py`'s own private
  helpers** (`_duration`/`_fmt`/`_title`/`CROSSFADE_SEC`) so they can never drift from
  the actual rendered video. Per-track profile is recovered from the `[profile_seed]`
  filename suffix already embedded by `name_tracks.py`. Hashtags (curated `hashtags:`
  yaml field, new on `liquid_dnb.yaml`, inherited by all forks) are distinct from the
  separate, broader `build_tags()` list meant for manual paste into YouTube Studio's
  Tags box — confirmed via the reference video's own metadata that these are two
  different mechanisms. Only the evocative intro blurb calls the local LLM; everything
  else is deterministic. New skill **`.claude/skills/youtube-metadata/SKILL.md`**
  documents the workflow + gotchas for future reuse.
- **Switched lyrics/naming/blurb generation to qwopus** (`lyrics_llm.py`'s
  `DEFAULT_MODEL`, was gemma) per request — "the better model" for lyrics, naming, and
  the new blurb. Track names (`generate_name`/`name_tracks.py`) are now **lowercase**
  (was Title Case), enforced both in the LLM prompt and as a `sanitize()` regex
  safety net.
- **Found + fixed a real qwopus reliability bug while validating this end-to-end:**
  qwopus is a reasoning model that ALWAYS spends part of its budget on hidden
  `reasoning_content` before any visible answer — measured 900-1200+ `reasoning_tokens`
  even for a single-word track title. The pre-existing `max_tokens` budgets (300-1000)
  were far too small: every name/lyrics call was silently hitting
  `finish_reason: "length"` with **zero** content and falling back 100% of the time,
  not just occasionally. Neither `/no_think` nor `chat_template_kwargs:
{"enable_thinking": false}` suppressed the reasoning on this model. Fix: raised every
  generator's `max_tokens` to **4096** (generation itself runs ~75 tok/s, so this only
  costs a few extra seconds) and confirmed real, non-empty completions for
  name/lyrics/blurb. **Residual risk, by design not a bug:** a small fraction of
  `(seed, prompt)` draws hit a genuinely non-terminating-length reasoning chain (one
  reproduced case burned all 4096+ tokens and never reached `finish_reason: "stop"` —
  deterministic for that seed); the existing empty-completion guard + deterministic
  fallback already handles this gracefully, and a different `--seed` reliably escapes
  it. Documented in `lyrics_llm.py`'s docstring and the new skill.
- **Added an already-loaded check before every `lms load`** (`lyrics_llm.load_model`,
  `profile_baker/llm.py`'s `load`) — queries `GET /v1/models` first and skips the
  reload if the model's already resident, saving ~15-20s of dead time when chaining
  multiple LLM-using steps back to back.
- Regenerated real `Liquid_DnB_Mix_Vol1.youtube.md` / `Vol2.youtube.md` for the two
  existing mixes in `output/20260617_172943/videos/` with the fixed pipeline.

## NEWEST — Retro box-art cover frame (2026-06-17)

For videos _after_ Vol1/Vol2 (which keep their plain stills, not retrofitted), covers
now use a fixed 90s/80s retro box-art **frame** instead of a bare looping still — inspired
by a PS1-era game-box reference the user provided (not a copy: no real console/brand logos).

- **`src/music_channel/cover_art.py` (NEW)**, under `.venv` (Pillow 12.2 already there —
  no new venv). Two parts: `generate_art()` calls `art.generate()` (now takes optional
  `width`/`height`/`negative`) for a **square** 1024×1024 SDXL still with a `RETRO_STYLE`
  suffix auto-appended (painted 90s anime/sci-fi box-art illustration, muted grading, ink
  linework — not photographic/3D); `compose_frame()` (Pillow) wraps it in a cream rounded
  card with a thin-bordered art window, a roman-numeral tracklist + total runtime (titles
  and crossfade-adjusted duration pulled from the same WAVs/order `video.py` will use, via
  its `_title`/`_duration`/`CROSSFADE_SEC` helpers — cover and video always agree), a
  top-right brand wordmark, a vertical tagline strip, and a big rotated title — all in
  Google-Fonts retro faces (`assets/fonts/`: Audiowide, Orbitron, Share Tech Mono;
  OFL-licensed, fetched via the public `fonts.googleapis.com/css2` API).
- **Template vs. data split (the whole point):** `BRAND_NAME`/`TAGLINE`/colors/layout are
  constants at the top of the file — edit once, every future video inherits it. Only
  `--art-prompt`, `--volume`, `--seed` and the track list change per call.
  **Brand finalized:** `BRAND_NAME="SUB WAVE TRACKS"` (handle `@subwavetracks`,
  `subwavetracks@gmail.com`).
  Decided explicitly: the mandatory AI-content disclaimer stays OUT of this frame (kept for
  the later metadata/description stage), not baked in here.
- **`src/music_channel/branding.py` (NEW)** — one-time channel-identity generator, reuses
  `cover_art.py`'s palette/fonts. `--kind avatar` (1024×1024, monogram text e.g. `SWT`) or
  `--kind banner` (2560×1440, text centered inside YouTube's 1546×423 cross-device-safe
  zone), each with `--style house` (cream/ink/red/cyan badge, matches the cover frame) or
  `--style sunset` (purple-to-orange synthwave gradient, horizon grid, chrome gradient
  text). Generated all four (`assets/branding/{avatar,banner}_{house,sunset}.png`); style
  pick still pending user review. Channel "About" description text drafted to
  `assets/branding/channel_description.txt` (distinct from `metadata.py`'s per-video
  description).
- New skill **`.claude/skills/create-cover-art/SKILL.md`** documents when to use this vs.
  plain `art.py`, and the template/data split, for future video work.
- Smoke-tested end-to-end on the real Vol1 tracklist (7 tracks) — layout, fonts, rotated
  text, tracklist, and runtime all rendered correctly; test artifacts removed after review.

## Video stage: AI art + mix compile (2026-06-17)

First videos built from session `output/20260617_172943/` (14 takes: 7 SA3 + 7 ACE 1.5).
Two new scripts, both run under **`.venv`** (diffusers 0.38 + torch 2.7.1+cu126 were already
installed there — **no new venv needed for SDXL**):

- **`src/music_channel/art.py` (NEW)** — one 16:9 still via **SDXL base 1.0** (fetched to the
  D: HF cache on first run; ~6.9 GB). Renders 1344×768 (native SDXL bucket), 35 steps, CFG 7.
  CLI: `art.py --prompt "…" --out path.png [--seed N]`. NOTE: torchvision isn't installed in
  `.venv` → harmless `CLIP/SiglipImageProcessorPil` fallback warning. ~15 s/image on the 4080.
- **`src/music_channel/video.py` (NEW)** — compiles ordered WAVs + one looping still → a
  1920×1080 **H.264/AAC** MP4 (YouTube's recommended upload codec; static image so x264
  `-tune stillimage` keeps it tiny — H.265 buys ~nothing here). Tracks are joined with a short
  **equal-power crossfade** (`acrossfade`, `c1=c2=qsin`, default **0.25 s** to smooth the seam,
  `--crossfade` tunable, 0 = hard cut). Also writes `<out>.tracklist.md` with per-track start
  timestamps (crossfade-adjusted) for the description. CLI: `video.py --image bg.png --out x.mp4
[--crossfade S] "Track A.wav" "Track B.wav" …`.
- **Built 2 mixes** (7 unique songs each, no overlap, engines interleaved, each of the 7 profiles
  once per video, two engine-versions split across the two): `videos/Liquid_DnB_Mix_Vol1.mp4`
  (21:24, neon rainy-city bg) and `Vol2.mp4` (20:37, cosmic-nebula bg) under the session's
  `videos/`. Both verified valid (1080p h264 + aac stereo).
- **Metadata (Jinja2 title/description/tags + mandatory AI-content disclaimer) is now
  built** — see the newest section at the top of this file. Still pending: YouTube
  upload (manual for now).

## Quality control + better vocals & mastering (2026-06-17)

Tackled "AI music sounds off / ACE vocals are too high, autotuned, robotic." Research
finding that shaped everything: **"off" is a generation-stage problem (artifacts, incoherence,
unstable vocals) — mastering can't fix it.** So the fix is generate → score → regenerate. All
verified end-to-end with real takes (SA3, ACE-turbo, ACE v1 all PASS; see the ACE saga below).

- **`src/music_channel/quality.py` (NEW)** — the automated "listen and score" gate, runs under
  `.venv`. Uses **Meta Audiobox Aesthetics** (`pip install audiobox_aesthetics`, no-reference,
  MOS-correlated; PQ=production quality, CE=enjoyment) + waveform sanity. Gate `PQ_MIN=6.5`,
  `CE_MIN=5.0`. **Calibrated:** real pro DnB PQ ~7.0–7.9 / CE ~6.7–7.4; white noise PQ 4.76 /
  CE 2.06 — bar sits between (a pro-level gate would reject every AI take → endless regen).
  Verified: pro track PASSes, noise FAILs. **Re-tune once real AI takes exist** (qc_report logs
  them). Reference-free, so it gates any profile — distinct from `profile_baker/score.py` (CLAP
  - reference battery).
- **`run_full_generation.py`** — per profile now: generate → master → score → **regenerate
  failures up to `--max-attempts` (default 3)**, keep the best-scoring mastered take, then name
  survivors. Writes `output/<ts>/qc_report.md` (every take's PQ/CE + which won). New flags
  `--max-attempts`, `--min-pq`, `--min-ce`. Best-of-N is also SA3's real quality lever. Scoring
  is in-process (`.venv`); generation is a subprocess that exits first → no VRAM contention.
- **ACE vocal fix (`ace15.py` + `profiles.py`) — the saga, resolved:** I first switched ACE to
  the SFT DiT (50 steps + CFG 5.0) thinking it was "higher quality"; it made output
  **incomprehensible as music** (PQ~6.0/CE~3.7). The user recalled ACE worked before and asked
  what changed — **it was the render switch**. Reverted to **turbo** (`acestep-v15-turbo`, 8
  steps, GUIDANCE 1.0) and a turbo take scores **PQ 8.13 / CE 7.47** (above pro!). The
  "too high/autotuned" complaint is addressed in the LM INPUT instead: **pinned `keyscale`**
  (profile `vocal.keyscale`, default `"F Minor"`, was `""`) + **warm/low `DEFAULT_VOICE`**
  (`liquid_dnb.yaml`'s `vocal.voice` was breathy/airy "half-whispered hazy" → warm low alto;
  one-line revert if the breathy vibe was wanted). RED HERRING corrected: the `audio_code_35847`
  trailing repeat (~40×) is in good turbo takes too → harmless padding, not the bug. SFT weights
  (4.5 GB) downloaded but unused. (Also probed repetition-penalty/top_k/dense-lyrics — none
  mattered; render method was the whole story.)
- **GATE VALIDATED with real takes (2026-06-17):** SA3 instrumental **PQ 7.88/CE 6.88 → PASS**;
  ACE-turbo vocal **PQ 8.13/CE 7.47 → PASS**; ACE v1 acapella stem **PQ 7.12/CE 6.43 → PASS**;
  ACE-SFT (broken) **PQ~6.0/CE~3.7 → FAIL**; noise PQ 4.76. The PQ6.5/CE5.0 bar cleanly separates
  good takes from the broken SFT ones — validated, not arbitrary. **RESUME: listen** to
  `output/_turbotest/liquid_dnb_12345_master.wav` (ACE turbo+keyscale) and `output/vocal_base_12345_master.wav`
  (ACE v1) — confirm vocals are lower/less autotuned by ear (Audiobox can't judge register).
- **SA3 (`music.py`)** — exposed `--steps`; default stays 8. MEASURED (8/16/24/40): SA3 is
  **best at 8** (PQ 7.88/CE 6.88) and DEGRADES with more (CE → 6.69/6.62/6.50). "medium" is
  adversarial-distilled for 8 steps. ACE turbo is flat (~PQ 8.1/CE 7.3 across 8–50, noise). So
  **more steps is NOT a quality lever on either** — 8 is optimal for both. Real quality lever =
  best-of-N (more `--max-attempts`), already in the orchestrator. (User asked repeatedly; settled.)
- **Male vocals re-added then pruned (2026-06-17):** now that ACE 1.5 (which sings male) is the
  vocal engine, ported the old `config/vocals/vocal_male_*` personas into ACE-1.5 genre forks of
  `liquid_dnb`. After a review pass the set was trimmed for redundancy to a **single** male fork:
  `liquid_dnb_male_pendulum` (Rob Swire DnB tenor). The siblings `liquid_dnb_male` (baritone),
  `_male_soaring`, `_male_gritty` were deleted (3 of 4 were all "Pendulum/Rob Swire"; and on SA3
  all male forks collapse to the same inherited instrumental). The fork overrides only the
  `vocal:` block (voice + keyscale F Minor). SA3 ignores the block. **Profile-name fix:** forks
  must declare their own `name:` — without it `load_genre`'s `{**parent, **cfg}` merge inherited
  the parent's name (`liquid_dnb`), so male takes were misfiled as `liquid_dnb_*` and collided in
  the orchestrator's `_profile_of` bucketing. `liquid_dnb_male_pendulum.yaml` now sets `name:`.
- **Decisions (2026-06-17):** **ACE v1 dropped** — use ONLY ACE 1.5 for vocals (v1 `vocals.py`
  stays as parked machinery, not pursued). **ACE 1.5 left as-is** on vocal pitch (it sings off-key;
  user accepted it). A pitch-correction route was explored — `autotune.py` (pyworld, scale-snapping,
  formant-preserving) worked end-to-end (corrected an isolated vocal ~0.6 semitones to F minor) —
  but was REMOVED per "leave 1.5 as is"; rebuildable if pitch is revisited (pyworld stays installed
  in `.venv-baker`). The real fix would need Demucs-separate → autotune → remix on the ACE 1.5 mix.
- **Enhanced mastering (`master.py`)** — added a gentle `PRE_CHAIN` (firm-low `bass`, tame
  harsh-upper-mid `equalizer`, soften-watery-high `treble`, light `acompressor` glue) BEFORE
  loudnorm, applied in BOTH the measurement and render passes. Verified: output stays
  44.1k/16-bit, −14.01 LUFS, TP −4.85 (no clipping). It's polish, NOT a fix for "off".

## NEWEST — Profile Baker built (2026-06-17)

New self-contained subsystem **`profile_baker/`** that derives
`profile_baker/baked_profiles/*.yaml` profiles from a reference mix instead of
hand-guessing. **Core is model-agnostic, output is per-engine:** fingerprint the source
ONCE, then emit + optimize a **separate `baked_<name>_<engine>.yaml` per engine** (the
engines read different fields; `engine_specs.py` is that boundary). Baked profiles live
in `profile_baker/baked_profiles/`, NOT `config/genres/`, so the orchestrator's default
run never touches them until a human promotes a winner by copying it into
`config/genres/` (`profiles.load_genre` falls back to `baked_profiles/` so they still
resolve by name in the meantime). Pipeline (all built + validated this session):
`download.py` (yt-dlp) → `segment.py` (chapters/tracklist) → `analyze.py` (librosa +
LAION-CLAP) → `profile_synth.py --engine sa3,ace15` (LLM writes SA3's `music_prompt` and
ACE's `display_name` style) → `bake.py --name <n> --engine sa3,ace15` (per engine:
generate → `master.py` → `score.py` → tweak THAT engine's field → loop until enough takes
pass an **automated battery**: CLAP genre-fit + BPM/key/quality + anti-boring variety).

- Ran on the user's reference mix (`youtube.com/watch?v=7j4WQ5qOBZY`, 148.7 min, 89
  chapters → 84 slices). Analysis: BPM 172, key F minor, mostly instrumental. Wrote
  per-engine `profile_baker/baked_profiles/baked_liquid_baked_sa3.yaml` (rich music_prompt
  - pools) and `baked_liquid_baked_ace15.yaml` (display_name style + vocal + effects).
    Both load/build.
- New isolated venv **`D:\ai-music\.venv-baker`** (yt-dlp, librosa, soundfile, numpy
  1.26.4, scipy, **laion_clap 1.1.7**, torch 2.6.0+cu124 + torchvision 0.21.0). CLAP music
  checkpoint at `D:\ai-music\clap-models\music_audioset_epoch_15_esc_90.14.pt`.
- Baker LLM = **`qwopus3.6-35b-a3b-v1-mtp`** (LM Studio; load→synth→unload), `--llm gemma`
  fallback.
- Validated: scorer PASSes real ref tracks / FAILs noise+tone; a baked-profile SA3 take
  scored **0.761** CLAP genre-fit and PASSED. **Genre-fit threshold is calibrated PER ENGINE
  from generated audio (≈60th pct of round 1), NOT the reference distribution** (real tracks
  cluster ~0.87, an AI take can't hit that — real-vs-AI domain gap).
- **RESUME for the baker:** run a full bake — `D:/ai-music/.venv-baker/Scripts/python.exe
profile_baker/bake.py --name liquid_baked --engine sa3,ace15 --seeds 4 --target-pass 3
--max-rounds 6 --llm qwopus` — then read `profile_baker/reports/summary.md`. The ACE 1.5
  per-engine path is wired but not yet run end-to-end. Watch the CLAP "dark/aggressive"
  mood skew; recalibrate the vocabulary if it pulls output away from warm liquid. Full
  process doc: `profile_baker/CLAUDE.md`.

## TL;DR of where we are

Building a local liquid-DnB music-video pipeline. **Update (2026-06-17): VOCALS
UN-PARKED.** We now run **three** generation engines behind one orchestrator, and
mastering+naming always run on every track regardless of engine:

- **SA3** (`.venv`) — instrumental (Stable Audio 3), the original engine.
- **ACE-Step 1.5** (`.venv-ace15`) — full songs WITH sung vocals (incl. male). ✅ working.
- **YuE / exllamav2** (`.venv-yue`) — full songs WITH vocals, exl2. ✅ working (verified).

**YuE gotchas (hard-won — don't re-discover):**

- **Must fit in 16 GB VRAM.** stage1 6.0bpw + Q8 cache @16k spilled to system RAM →
  GPU "100% util" but only ~75 W / 42 °C and VRAM pinned at 16 GB = thrashing, ~24 min
  and counting for ONE song. Healthy compute is ~270–310 W, VRAM ≤ ~10.5 GB. Fix:
  `--stage1_cache_mode Q4 --stage1_cache_size 8192 --stage2_cache_mode Q4
--stage2_cache_size 8192 --run_n_segments 2` (all set in `yue.py`).
- **YuE needs DENSE lyrics.** Sparse ACE-style lyrics (2-line sections, empty `[inst]`)
  make stage1 emit silence OR out-of-range tokens (`max(x)=10233, codebook_size=1024`
  assert in stage2). Use `lyrics_llm.generate_song_lyrics` (4-line [verse]/[chorus],
  no [inst]); `yue.py` also strips empty segments defensively.
- **torchaudio must be pinned `2.6.0+cu124`** to match torch 2.6 (unpinned → 2.11 →
  `WinError 127`). exllamav2 0.2.8 + flash-attn 2.7.4 wheels (cp311, cu124, torch2.6) work.
- Pass infer.py **absolute** paths (it runs with cwd=YuE repo). `m-a-p/YuE-upsampler`
  is NOT needed — the Vocos vocoder in `xcodec_mini_infer` already outputs 44.1 kHz.

The old "vocals parked" blocker was **ACE v1.5 needing nano-vllm (no Windows build)**.
That's bypassed: ACE-Step 1.5 has a **pure-PyTorch LM backend (`backend="pt"`)**, so
vllm/nano-vllm aren't needed at all. torchcodec is also optional (pipeline falls back
to soundfile). ACE generates a 90s vocal track in ~34s after model load on the 4080S.

### Multi-engine runner (NEW)

- `src/music_channel/profiles.py` — shared, dependency-light profile loading + prompt
  building (so it imports under every engine venv). `music.py`, `ace15.py`, `yue.py`
  all build prompts from here → one `config/genres/*.yaml` profile drives all engines.
- `src/music_channel/ace15.py` — ACE-Step 1.5 engine (pt backend, lyrics via lyrics_llm,
  models load once for N profiles). `src/music_channel/yue.py` — YuE wrapper around
  `infer.py` (exl2 stage1 6.0bpw + stage2 8.0bpw under `D:\ai-music\yue-models`).
- `src/music_channel/run_full_generation.py` — now `--engine sa3,ace15,yue|all` and
  `--profile X` (repeatable). Output split per engine: `output/<ts>/<engine>/...` so we
  can A/B and later drop the worse engines. ALWAYS masters then names each track.
- Profiles gained an optional additive `vocal:` block (`voice`, `language`, optional
  fixed `lyrics`); absent → sensible defaults. SA3 ignores it.
- Engine venvs need `pyyaml` (added to `.venv-ace15`; in `.venv-yue` already).
- FFmpeg **shared** DLLs (7.1) live at `D:\ai-music\ffmpeg-shared\ex71\...\bin` (only
  needed if a torchaudio/torchcodec fallback fires; not on the critical path).

### Old "instrumental-only" decision

The 2026-06-16 call to ship instrumental-only is superseded; the SA3 vocal-LIKE profile
(`liquid_dnb_vocal`) still exists as an instrumental option.

## Environments (all on D:\ai-music, three separate venvs — they have conflicting deps)

| venv                      | torch       | Purpose                                                                   | Status                                              |
| ------------------------- | ----------- | ------------------------------------------------------------------------- | --------------------------------------------------- |
| `D:\ai-music\.venv`       | 2.7.1+cu126 | **Stable Audio 3** instrumental (`music.py`)                              | ✅ works                                            |
| `D:\ai-music\.venv-ace`   | 2.12+cu126  | **ACE-Step v1** vocals + **Demucs** (`vocals.py`, `stems.py`, `align.py`) | ⏸ parked (female-only works)                        |
| `D:\ai-music\.venv-ace15` | 2.7.1+cu128 | **ACE-Step v1.5** (was for male vocals)                                   | ⏸ parked (installed; nano-vllm/LM has no Win build) |

LLM lyrics use your local **LM Studio** (`google/gemma-4-e4b`) via its server on
:1234 — `lyrics_llm.py` calls it over HTTP and auto-unloads the model after.

- Models/caches all on D: `hf-cache` (SA3, HF_HOME), `ace-checkpoints` (ACE v1),
  `torch-hub` (Demucs), `ACE-Step-1.5` (cloned v1.5 repo).
- FFmpeg 8.1.1 (winget). `.env` has HF_TOKEN + HF_HOME. Python 3.11.9.
- Run any script with the matching venv's `Scripts/python.exe` (see CLAUDE.md commands).

## What works now

- **Instrumental (SA3):** `music.py <genre> [seed]`. 7 genres in `config/genres/` (trimmed
  2026-06-17 from 12 — dropped `drum_and_bass`, `spacier`, `metallic`, and 3 of 4 male forks):
  `liquid_dnb` (north-star = the loved `2000427540` feel, now reframed atmospheric/
  soulful/melodic) + 5 forks: more_melody, less_melody,
  **vocal** (wordless female-vocal-LIKE leads — SA3 can't sing,
  so airy "ooh/aah" + chopped vocal-style textures), **breakdown** (half-time → double-
  time drops), **psychedelic** (Infected-Mushroom + psytrance influence, tempo
  switch-ups, hypnotic psytrance basslines/arpeggios, 165–180 BPM); plus 1 ACE-1.5 male
  fork **male_pendulum** (SA3 renders it as the inherited instrumental).
  **Variation pools (2026-06-16):** `build_prompt` samples one entry from each `*_pool`
  in the profile — liquid base has `key_pool` (minor/Dorian/Lydian/maj7 + minor→major
  lifts), `lead_pool` (Rhodes/piano/sax/guitar/bells/plucks/strings/vocal-like) and
  `mood_pool` (calm→driving) — so key, lead instrument and atmosphere vary every run
  (fixes "they all sound the same"). **Length now 2:00–3:30** (`length_range_sec
[120,210]`). Full multi-minute tracks in one pass.
- **Mastering:** `master.py <track.wav>` → highpass + EBU R128 loudnorm (−14 LUFS,
  two-pass) + limiter → clean `_master.wav`. Works on any wav (instrumental or mix).
- **Naming:** `name_tracks.py` → LLM (Gemma/LM Studio) titles each mastered track
  from its profile vibe, renames to `"<Name> [<profile>_<seed>].wav"` (keeps
  provenance), logs `output/track_names.md`, unloads the model. ~40% of titles are
  1–2 words, rest 2–4 (per-seed deterministic). Re-runnable on already-named files.
  **`baked_*` profiles are skipped here** (the orchestrator leaves them unnamed); the
  **profile baker** titles its own takes via `name_tracks.py --baked` → `baker_`
  filename prefix + `baker_track_names.md`. Orchestrator generation & per-engine output
  folders (`output/<ts>/sa3`, `/ace15`) are unchanged. **(2026-06-17) Baked profiles also
  moved out of `config/genres/` into `profile_baker/baked_profiles/`**, so the
  orchestrator's default run is generation-clean of them too, not just naming-clean —
  see Profile Baker section above.

## Vocals — parked (2026-06-16)

We could not get vocals that are both **clearly sung** and **in-key with the SA3
melody**, so we shipped instrumental-only. The machinery is intact for a later revisit:

- `vocals.py` — ACE-Step v1 female vocals. Supports `--ref <inst>` (audio2audio,
  condition on an instrumental), `--steps` (quality), `--no-llm`. Random lyrics each
  run via `lyrics_llm.py` (Gemma/LM Studio), shaped by the ref's measured key+BPM.
- `stems.py` (Demucs isolate), `align.py` (chroma-optimized pitch key-align),
  `mix.py` (overlay), `master.py` (polish).
- **Why parked — the core trade-off:** ACE is female-only (male needs the v1.5 LM,
  no Windows build). audio2audio _aligns_ the vocal but _suppresses singing_
  (voiced frames 0.52 → 0.35 as strength rises); independent-gen + `align.py` keeps
  singing but the best shift was −4 semitones, which formant-artifacts the voice
  (librosa shift isn't formant-preserving). To revive: try rubberband (formant-safe)
  shifting, or seed-search for takes needing a small shift, or ACE-Step v1.5 turbo
  (`.venv-ace15`, model `acestep-v15-xl-turbo` → `D:\ai-music\ace15-checkpoints`).

## RESUME HERE — what's left

Full chain now works end-to-end: engines → `master.py` → `quality.py` gate →
`name_tracks.py` → `cover_art.py`/`art.py` → `video.py` → `metadata.py`. What's left:

1. **YouTube upload** — still manual. No upload automation built yet (the Data API
   path + OAuth would be the next step if/when automation is wanted); remember the
   "Altered or synthetic content" Studio toggle is a manual checkbox `metadata.py`
   can't reach.
2. **Swap `BRAND_NAME="LIQUID DNB"` placeholder** in `cover_art.py` for the real
   channel/series name once the user gives one (noted in the cover-frame section
   above, still unresolved).
3. **Run a full profile-baker bake** (`profile_baker/CLAUDE.md`'s RESUME section) —
   built and validated end-to-end, but the first full multi-round bake hasn't been run.

## Gotchas / things future-me will trip on

- **torchaudio 2.x routes save/load through `torchcodec`**, not installed on Windows.
  `vocals.py` monkeypatches `torchaudio.save`→soundfile; `stems.py` does Demucs I/O via
  soundfile. v1.5 lists `torchcodec` as a dep — if it imports but can't load (needs FFmpeg
  shared DLLs), apply the same soundfile workaround.
- Background jobs: a piped command's exit code is the pipe's, not the python process —
  don't trust exit 0 from `... | tail`. Verify output files with `ffprobe`.
- ACE-Step prints noisy `Xet`/`hf_xet` and `it/s` progress; grep them out.
- `pyin` octave-doubles — male f0 ~110 Hz can read as ~220 Hz. Use ear + `frac<165Hz`.
- Output files: `<profile>_<seed>.wav`; stems `<...>_vocals.wav`, in `output/` (gitignored).
