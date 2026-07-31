# SUB WAVE TRACKS

[![CI](https://github.com/eliusupov/subwavetracks/actions/workflows/ci.yml/badge.svg)](https://github.com/eliusupov/subwavetracks/actions/workflows/ci.yml)

**A YouTube music channel that runs itself, entirely on one desktop GPU.** Give it a genre; it
generates the music, renders and animates a cover character, masters the audio to a measured
target, compiles a 4K video, and uploads it. No paid APIs, no cloud inference — every model runs
locally on an **RTX 4080 SUPER (16 GB)**: [ACE-Step 1.5](https://github.com/ace-step/ACE-Step) for
music, SDXL for images, [Wan 2.2](https://github.com/Wan-Video/Wan2.2) for image-to-video, each
steered by **LoRAs** — small adapters trained here, on top of those base models.

### ▶ Hear what it makes: **[youtube.com/@subwavetracks](https://youtube.com/@subwavetracks)**

Every video on that channel — the music, the cover, the animation, the tracklist, the description —
came out of this repo. That's the only honest demo; the rest of this README is how it works.

<img src="docs/images/cover-hero.jpg" alt="Generated cover art — a recurring character rendered from her own LoRA" width="640">

A **volume** is one published mix — roughly 30–40 minutes of tracks in a single genre, released as
one video. Today that means liquid drum & bass, city pop and progressive techno
([`config/genres/`](config/genres)); adding another is a config file plus a trained adapter, not
pipeline code.

Each volume is fronted by a **recurring, named character** with her own LoRA and a locked render
recipe. Same face, every volume, out of a stochastic image model — that constraint drives a lot of
the design. The cover frame, tracklist and runtime are generated too:

<img src="docs/images/cover-frame-tracklist.jpg" alt="Generated box-art frame with embedded tracklist and runtime" width="300">

## How it works

```mermaid
flowchart TD
    G["generate — ACE-Step 1.5<br/>instrumentals + vocals, per-genre LoRA"]
    Q["quality gate — no human ear<br/>per-genre perceptual-score floor + artifact veto"]
    G --> Q
    Q -->|below floor: delete, re-roll| G
    Q --> S["sort into a DJ arc"]
    S --> M["master each track<br/>graded against a commercial-master envelope"]

    Q -.-> A1
    subgraph V["visual lane — parallel; needs the character, not the tracklist"]
        A1["scenario + prompt"] --> A2["render her — her own LoRA"]
        A2 --> A3["validate identity + request fidelity"]
        A3 --> A4["animate — Wan 2.2 I2V"]
        A4 --> A5["QC clip · salvage · 60 fps"]
    end

    M --> C["compile — 4K H.265 + AAC 320k"]
    A5 --> C
    M --> SH["Shorts — 9:16, 60 fps<br/>music-first hook selection"]
    A5 -.-> SH
    C --> MD["metadata"]
    SH --> MD
    MD --> H{{"human review — the only mandatory stop"}}
    H --> U["upload — private, AI-disclosed"]
```

## Decisions worth reading

- **An objective quality gate for a subjective thing.** "Is this track good?" had to be answered
  without a human. Six candidate metrics were scored against hand-labelled takes — and five failed
  to separate good from bad, one of them (PMI, a language-model likelihood score) ranking the
  *rejects* highest. Only **PQ** — Meta Audiobox's perceptual "production quality" score — ordered
  takes the way the ear did, so the gate is a per-genre PQ floor plus a hard artifact veto. The
  five rejects are documented in the module header rather than quietly deleted →
  [`quality_gate.py`](src/music_channel/quality_gate.py)
- **Mastering with a stop condition instead of an ear.** "Studio quality" is defined as
  *statistically inside the envelope of real commercial masters* — loudness, tonal balance,
  dynamics and stereo width measured from a corpus of professionally mastered tracks per genre,
  not hand-guessed thresholds. The loop masters → grades → nudges the failing knob → repeats, and
  knows when to give up: unfixable takes return "regenerate, don't master" →
  [`mastering/master_grade.py`](src/music_channel/mastering/master_grade.py)
- **Working inside 16 GB of VRAM.** The image model can't co-exist with a resident LLM, and naively
  unloading it kills the calling session mid-turn. Image gen dispatches through Windows Task
  Scheduler — a process tree immune to the caller's job object and its death — to unload, generate
  and reload in one detached cycle → [`gen_image.py`](src/music_channel/gen_image.py)
- **Five venvs and a drive that must not be touched.** The engines need mutually incompatible CUDA
  builds, and all model/scratch I/O must stay off the C: drive. That isn't documentation —
  [`cache_env.py`](src/music_channel/cache_env.py) hard-defaults every cache path at import time,
  before the libraries can choose their own.
- **Trained adapters, not prompt engineering.** Every genre and every character gets its own LoRA.
  A genre is a profile + an instrumental arc + a voice pool + a LoRA + a measured length range
  ([`config/genres/*.yaml`](config/genres)) — adding one changes no pipeline code.

Everything published is AI-generated and labelled as such: uploads default to **private**,
YouTube's synthetic-media disclosure defaults **on**, and a human reviews every video before it
goes out — the one mandatory stop in an otherwise automated pipeline.

## The agent layer

The pipeline is **operated by agents, not by hand**: 30 project-authored skills, 8 subagents and 2
enforcement hooks under `.claude/`. The recurring shape is **scout → generate → validate → fix**,
where the step that produces output is never the step that judges it, and the judge is never the
fixer. → **[`.claude/README.md`](.claude/README.md)**

## Layout

| Path | What it is |
|------|------------|
| `src/music_channel/` | The pipeline package — orchestration, engine, quality gates, image/animation/video/upload |
| `src/music_channel/mastering/` | Mastering rig: grader, autonomous loop, reference envelopes, Ozone/RX drivers |
| `src/music_channel/training/` | LoRA training: dataset build, annotation, trainer, genre specs |
| `config/genres/` | Genre profiles (YAML) — the only source for tempo, key, length and LoRA |
| `docs/` | Runbooks and references, incl. `characters/`, `cover/`, `lyrics/`, `mastering/` |
| `tests/` | Pytest suite — CPU-only, loads no models, runs in CI |
| `.claude/` | The skills and subagents that operate this repo |
| `output/` | All generated artifacts (junction to a D: workspace, gitignored) |

## Running it

**This will not run out of the box, by design.** It's built against one machine: five venvs on
`D:\ai-music` with mutually incompatible CUDA builds, ~20 GB of model weights that download on
first use, and per-genre and per-character LoRAs that are trained, not shipped. The repo is the
pipeline, not a distribution. [`CLAUDE.md`](CLAUDE.md) has the interpreter table and the cache
rules; secrets (`.env`, `client_secret.json`, `token.json`) are gitignored — copy `.env.example`
to start.

The test suite is the one thing that runs anywhere: CPU-only, loads no models.

```bash
# generate a candidate pool + cover, then stop for the human to pick the tracklist
python src/music_channel/run_full_flow.py --mode prepare --volume 5

# after picking tracks into output/<session>/tracklist/
python src/music_channel/run_full_flow.py --mode assemble --session output/<session> --volume 5

# tests (CPU, no model loads)
python -m pytest -q
```

**Where to read next:** [`CLAUDE.md`](CLAUDE.md) for the environment and hard rules →
[`docs/FULL_PROCESS.md`](docs/FULL_PROCESS.md) for an end-to-end run →
[`.claude/README.md`](.claude/README.md) for how the agents route work.

## License

Code is [MIT](LICENSE) — fork it, run it, build your own channel and your own characters with it.

What's reserved is this channel's identity, not your use of the pipeline: the SUB WAVE TRACKS name
and branding, the specific characters and their sheets, the trained LoRAs, and the music and
artwork this pipeline has produced. See [`LICENSE`](LICENSE) for exact scope and the third-party
font/asset licenses.
