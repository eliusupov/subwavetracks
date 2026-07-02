# SUB WAVE TRACKS — music channel pipeline

Fully-local pipeline behind the [@subwavetracks](https://youtube.com/@subwavetracks) YouTube
channel: generate music (SA3 instrumentals + ACE-Step 1.5 vocals) → AI cover art fronted by a
recurring character girl → animated 4K H.265 mix video + Shorts → YouTube upload. Runs on one
RTX 4080 SUPER 16 GB, no paid APIs.

**Start here: [`CLAUDE.md`](CLAUDE.md)** — the lean pipeline map (stages, scripts, venvs, hard
rules). Depth lives in the docs it points to.

## Layout

| Path | What it is |
|------|------------|
| `src/music_channel/` | The pipeline package — generation (`run_full_generation.py`), full flow (`run_full_flow.py`), engines (`music.py`, `ace15.py`), quality gates, image/cover/animation/video/upload tools |
| `config/genres/` | Genre profiles (YAML) driving both engines; `config/vocals/` voice pools |
| `docs/` | Deep references: `FULL_PROCESS.md` (end-to-end runbook), `ENGINE_NOTES.md`, `ANIMATION.md`, `MASTERING_PLAYBOOK.md`, Shorts playbooks, `improver/` strategy notes, `genres/` per-genre addons |
| `characters/` | The cover girls — per-girl sheets (personality, tags, locked render recipe) + LoRA playbook |
| `lyrics/` | Lyric craft knowledge base + per-genre overrides |
| `cover/` | Cover-art docs, selection rubric, reference renders |
| `Mastering/` | Objective mastering rig: grader, autonomous loop, per-genre reference envelopes, Ozone/RX drivers |
| `genre-initiator/` | Add a new genre end-to-end (research → profile → LoRA); `tuner/` (root) is the original DnB LoRA trainer |
| `tests/` | Pytest suite (CPU, no model loads) |
| `.claude/` | Agent skills + subagents that operate this repo |
| `output/` → `D:\ai-music\yt-workspace` | All generated artifacts (junction — never real dirs on C:) |

## Environment

Engines live in dedicated venvs on `D:\ai-music` (`.venv` SA3/images, `.venv-ace15` vocals,
`.venv-baker` CLAP/librosa, `.venv-matchering`, `.venv-demucs`) — see CLAUDE.md "Environment"
for the interpreter table and the cache/C:-drive rules. Secrets (`.env`, `client_secret.json`,
`token.json`) are gitignored; copy `.env.example` to start.

## Tests

```bash
D:/ai-music/.venv/Scripts/python.exe -m pytest -q
```
