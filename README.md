# SUB WAVE TRACKS — music channel pipeline

[![CI](https://github.com/eliusupov/subwavetracks/actions/workflows/ci.yml/badge.svg)](https://github.com/eliusupov/subwavetracks/actions/workflows/ci.yml)

A fully-local pipeline that takes a genre name and produces a published YouTube music video:
generate the music, render the cover girl, animate her, master the audio, compile 4K, upload.
No paid APIs, no cloud inference — every model runs on one **RTX 4080 SUPER (16 GB)**.

Shipped output: **[@subwavetracks](https://youtube.com/@subwavetracks)**.

Each volume is fronted by a **recurring, named character girl** with her own LoRA and a locked
render recipe (`characters/mira.md`, `characters/nadia.md`). The music is the product; she is how
people find and return to it. That constraint — same face, every volume, from a stochastic image
model — drives a lot of the design below.

## Pipeline

```mermaid
flowchart TD
    G["generate — run_full_generation.py<br/>SA3 instrumentals · ACE-Step 1.5 vocals"]
    Q["quality gate — quality_gate.py<br/>per-genre Audiobox PQ floor + artifact veto"]
    G --> Q
    Q -->|below floor: delete, re-roll| G

    Q --> S["sort into a DJ arc — analyze_tracklist.py"]
    S --> M["master each track — auto_master_loop.py<br/>graded vs a commercial-master envelope"]

    Q -.-> A1
    subgraph V["visual lane — runs in parallel, needs the girl not the tracklist"]
        A1["scenario + prompt"] --> A2["render her — gen_image.py --character"]
        A2 --> A3["validate identity / request fidelity"]
        A3 --> A4["animate — animate_cover.py, Wan 2.2 I2V"]
        A4 --> A5["QC clip · salvage · 60 fps"]
    end

    M --> C["compile video<br/>4K H.265 + AAC 320k, brand intro"]
    A5 --> C
    M --> SH["Shorts — clip_to_short.py · 9:16 · 60 fps<br/>music-first pick from the mastered tracklist"]
    A5 -.-> SH
    C --> MD["metadata — mix: metadata.py · Short: hand-written caption"]
    SH --> MD
    MD --> H{{"human review — the only mandatory stop"}}
    H --> U["upload — youtube_upload.py · private · AI-disclosed"]
```

## Engineering highlights

**An objective quality gate for a subjective thing.**
"Is this track good?" had to be answered without a human. Six candidate metrics were evaluated
against hand-labelled takes: Audiobox CE, PMI, CLAP, PAM, FAD and raw DSP band ratios all failed to
separate good from bad — **PMI actively inverted** (its highest scores were the rejects). Only
Audiobox **PQ** ranked the labelled takes the way the ear did. The gate is therefore a per-genre PQ
floor plus a hard artifact veto, with a best-of-N leeway so a batch is never wholly discarded. The
rejected metrics and their failure modes are documented in the module header rather than quietly
deleted — `src/music_channel/quality_gate.py`. `pmi_score.py` survives as a log-only signal.

**Mastering with a stop condition instead of an ear.**
`Mastering/scripts/master_grade.py` defines "studio-quality" as *statistically inside the envelope
of real commercial masters* — reference stats learned by `build_reference.py` from a corpus of pro
tracks per genre, not hand-guessed thresholds. It emits per-gate PASS/FAIL (levels, tonal balance,
resonance, dynamics, mono compatibility, perceptual sharpness) plus the specific fix for each
failure, which lets `auto_master_loop.py` close the loop: master → grade → nudge the failing knob →
repeat until PASS. It also knows when to give up: a take that can't be fixed returns
"regenerate, don't master" rather than being polished forever.

**Working inside 16 GB of VRAM.**
The image model can't co-exist with whatever LLM is resident, and naively unloading it kills the
calling session mid-turn. `src/music_channel/gen_image.py` dispatches through Windows Task
Scheduler — a process tree immune to both the caller's job object and its death — to unload,
generate, and reload in one detached cycle, batching multiple prompts through a single swap. Every
GPU stage checks `nvidia-smi` before claiming the card; two model loads never overlap.

**Five venvs and a drive that must not be touched.**
The engines need mutually incompatible CUDA builds (`.venv` torch cu126, `.venv-ace15` cu128) plus
separate environments for CLAP/librosa, Ozone/RX mastering and Demucs. On top of that, all model and
scratch I/O must stay off the C: drive. That isn't documentation — `src/music_channel/cache_env.py`
hard-defaults every cache path (HF, torch, inductor, triton, CUDA JIT) at import time, before the
libraries can pick their own, and `.claude/settings.json` pins `TEMP`/`TMP`/`TMPDIR` to D:.

**Trained adapters, not prompt engineering.**
Each genre gets its own ACE-Step LoRA trained from reference tracks (`tuner/`,
`genre-initiator/`), and each character gets her own WAI/Illustrious LoRA so she renders
consistently across volumes. A genre is a profile + an instrumental arc + a voice pool + a LoRA + a
measured length range (`config/genres/*.yaml`) — adding one changes no pipeline code.

## The agent layer

The pipeline is **operated by agents, not by hand**: 30 project-authored skills, 8 subagents and 2
enforcement hooks under `.claude/`. This is a deliberate architecture, not a pile of prompts — the
recurring shape is **scout → generate → validate → fix**, where the step that generates output is
never the step that judges it, and the judge is never the fixer. Subagents exist only where a step
needs an isolated context and an autonomous retry loop (image selection, clip QC, mastering).

**→ [`.claude/README.md`](.claude/README.md)** documents the whole system: the routes work travels,
what each agent decides alone and where it stops, and why hooks exist at all.

## Layout

| Path | What it is |
|------|------------|
| `src/music_channel/` | The pipeline package — generation (`run_full_generation.py`), full flow (`run_full_flow.py`), engines (`music.py`, `ace15.py`), quality gates, image/cover/animation/video/upload tools |
| `config/genres/` | Genre profiles (YAML) driving both engines; `config/vocals/` voice pools |
| `docs/` | Deep references: `FULL_PROCESS.md` (end-to-end runbook), `SHORTS_PROCESS.md`, `ENGINE_NOTES.md`, `ANIMATION.md`, `MASTERING_PLAYBOOK.md`, `PROCESS_GAPS.md`, `improver/` strategy notes, `genres/` per-genre addons |
| `characters/` | The cover girls — per-girl sheets (personality, tags, locked render recipe) + LoRA playbook |
| `lyrics/` | Lyric craft knowledge base + per-genre overrides |
| `cover/` | Cover-art docs, selection rubric, reference renders |
| `Mastering/` | Objective mastering rig: grader, autonomous loop, per-genre reference envelopes, Ozone/RX drivers |
| `genre-initiator/` | Add a new genre end-to-end (research → profile → LoRA); `tuner/` (root) is the original DnB LoRA trainer |
| `tests/` | Pytest suite (CPU, no model loads) |
| `.claude/` | Agent skills + subagents that operate this repo |
| `output/` → `D:\ai-music\yt-workspace` | All generated artifacts (junction — never real dirs on C:) |

Entry points for reading: [`CLAUDE.md`](CLAUDE.md) for the environment and hard rules,
[`docs/FULL_PROCESS.md`](docs/FULL_PROCESS.md) for an end-to-end run.

## Environment

Engines live in dedicated venvs on `D:\ai-music` (`.venv` SA3/images, `.venv-ace15` vocals,
`.venv-baker` CLAP/librosa, `.venv-matchering` mastering, `.venv-demucs` stems) — see CLAUDE.md
"Environment" for the interpreter table and the cache/C:-drive rules. Secrets (`.env`,
`client_secret.json`, `token.json`) are gitignored; copy `.env.example` to start.

## Tests

The suite is CPU-only and loads no models, so it runs in CI on every push as well as locally:

```bash
D:/ai-music/.venv/Scripts/python.exe -m pytest -q
```
