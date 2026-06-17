# Project Plan — YouTube Music Video Generation

> Living planning doc. See `CLAUDE.md` for behavioral guidelines and high-level architecture.

## Locked decisions

| Decision | Choice |
|---|---|
| Generation | **Fully local** on NVIDIA RTX 4080 SUPER (16 GB VRAM). No cloud APIs for generation. |
| Music type | **Instrumental**, genre-flexible. **First genre: drum & bass (~174 BPM).** |
| Music engine | **Stable Audio Open 1.0** (best open model for fast/rhythmic electronic). |
| Backgrounds | **AI art still loop** — SDXL generates a unique image per video; FFmpeg loops it. |
| Upload | **Local-first.** Build full local pipeline, upload manually until output is trusted. Automate later. |
| Language | **Python 3.11.** |
| Heavy storage | **Disk D (fast NVMe):** venv, PyTorch, and Hugging Face model cache live on D. Source stays on C. |

## Detected environment

- GPU: NVIDIA GeForce RTX 4080 SUPER, 16 GB VRAM
- Python 3.11.9, pip 25.3, Node 24, Git 2.52 — all present
- **FFmpeg: NOT installed** (required — Phase 0)
- No conda (using `venv`)

## Tech stack

| Concern | Tool |
|---|---|
| Music generation | Stable Audio Open 1.0 (`stable-audio-tools`) |
| Audio assembly | `pydub` + FFmpeg (+ `librosa` for analysis) |
| Background art | SDXL via `diffusers` |
| Video compile | FFmpeg |
| Metadata text | Jinja2 (optional Claude API for variety) |
| YouTube (later) | `google-api-python-client`, `google-auth-oauthlib` |
| Orchestration | `typer` CLI, `pydantic-settings` config |
| ML runtime | PyTorch + CUDA (cu124) |

### YouTube quota note (Phase 7)
Upload ≈ 1600 units; default quota 10,000/day → ~6 uploads/day. Fine for one channel.

## Genre-flexible design

Genre is **data, not code** — one YAML profile per genre drives prompts, BPM, target length,
visual style, and title templates. Adding a genre = adding a YAML file, no code change.

```yaml
# config/genres/drum_and_bass.yaml
name: drum_and_bass
music_prompt: "energetic drum and bass, 174 bpm, deep rolling bassline, breakbeats, atmospheric pads"
bpm: 174
target_length_sec: 210
visual_prompt: "neon cyberpunk cityscape at night, rain, synthwave, dark moody"
title_template: "{{ mood }} Drum & Bass Mix | {{ theme }}"
```

## Project structure

```
youtube-music-channel/
├─ CLAUDE.md
├─ PLAN.md                    # this file
├─ .env                       # HF token, google creds path (gitignored)
├─ requirements.txt
├─ config/genres/drum_and_bass.yaml
├─ src/music_channel/
│  ├─ creative.py   # theme → prompts + metadata
│  ├─ music.py      # Module A: Stable Audio Open
│  ├─ arrange.py    # stitch/loop clips → full track
│  ├─ visuals.py    # Module D: SDXL background
│  ├─ compile.py    # Module B: FFmpeg img+audio → mp4
│  ├─ metadata.py   # Module D: Jinja2 desc
│  ├─ youtube.py    # Module C: upload (Phase 7)
│  ├─ pipeline.py   # orchestrator
│  └─ cli.py        # typer entrypoint
├─ templates/        # jinja2 description templates
└─ output/           # generated artifacts (gitignored)
```

## Pipeline roles ("AI agents")

1. **Creative/Prompt** (LLM) — theme → music prompt, image prompt, title, description.
2. **Music model** — Stable Audio Open → audio.
3. **Visual model** — SDXL → background.
4. **QA/validator** — checks length/format/integrity before compile/upload.

## Phased build plan (each phase has a verify gate)

| Phase | What | Verify |
|---|---|---|
| 0. Environment | Install FFmpeg; venv + PyTorch CUDA + deps on disk D | `torch.cuda.is_available() == True`; `ffmpeg -version` runs |
| 1. Music gen | Stable Audio Open → one DnB clip from YAML prompt | `.wav` plays, sounds like ~174 BPM DnB |
| 2. Arrange | Crossfade/loop clips to `target_length_sec` | Clean 3–4 min `.wav`, no audible seams |
| 3. Visuals | SDXL → unique 1920×1080 background per run | Two runs → two different images |
| 4. Compile | FFmpeg: still image + audio → MP4 | MP4 plays, duration matches track |
| 5. Metadata | Jinja2 title/description | Text files generated |
| 6. Orchestrate | `typer` CLI runs 1→5 end-to-end, local only | One command → finished MP4 + metadata in `output/` |
| 7. Upload (later) | YouTube Data API, manual trigger | Test upload as **unlisted** first |

## Known constraints / open questions

- **Track length (Phase 2):** Stable Audio Open generates ~47s segments. Full 3–4 min track via
  (a) generate sections + crossfade, or (b) one strong loop extended. Decide after hearing Phase 1 output.
- **AI content disclosure:** decided 2026-06-17 not to include one. YouTube's "Altered or
  synthetic content" disclosure rule targets realistic/deceptive synthetic media (deepfakes,
  fabricated real people/events) — not stylized AI music or illustrated art — so it doesn't
  apply here, and other AI-music channels don't disclose either. The separate YouTube Studio
  upload toggle of the same name is still a manual step if ever needed, just not used by default.
