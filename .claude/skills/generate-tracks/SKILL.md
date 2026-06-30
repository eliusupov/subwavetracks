---
name: generate-tracks
description: Generate a batch of liquid-DnB candidates for a volume — N takes per profile via ACE-Step 1.5 (last 2 sing), each profile at its own LoRA scale. Use to "generate tracks for Vol N", "make N tracks per profile", or build a candidate pool to pick a mix from. NOT the one-URL remix flow (full-flow / remix-songs).
---

# Generate candidate tracks for a volume

`run_full_generation.py --takes N` (driven by `run_full_flow.py --mode prepare`) generates a
candidate pool: **N takes per profile** across all liquid-DnB profiles — the LAST `VOCAL_TAKES`
(=2) of each profile SING, the rest are instrumental. The user then auditions the pool and picks
the keepers into a `tracklist/`.

```bash
PY=D:/ai-music/.venv/Scripts/python.exe   # orchestrator runs in .venv; it shells ace15 into .venv-ace15
# usual entry — prepare half of the full flow (28 candidates + cover, no score):
$PY src/music_channel/run_full_flow.py --mode prepare --volume 5
# direct, if you only want the pool:
$PY src/music_channel/run_full_generation.py --engine ace15 --takes 4 --no-score --out-dir output/vol5
```

Each take is a fully independent song (own caption/bpm/key/length + fresh lyrics). `qc_report.md`
tags every row `kind` (instr/vocal) so the vocal candidates are findable.

## LoRA scale — each profile uses its own (2026-07-01)

There is no per-kind scale override anymore. **Each profile carries its own `lora.scale`** in
`config/genres/*.yaml` (`liquid_dnb` 0.7, `male_pendulum` 1.0; default 1.0 when unset), and ace15
reads it from the yaml. `run_full_generation.run_engine_takes` no longer forces 0.403/0.30 — it
passes `--lora-scale` only when you explicitly override.

- **To retune a profile, edit its yaml `lora.scale`** — every `ace15.py` / `--takes` run picks it up.
- **`--lora-scale X`** on `run_full_generation.py` forces a single scale on ALL takes (override).
- Vocals require the **`ALLOW_VOCALS=1` escape hatch** (channel is `INSTRUMENTAL_ONLY=True` by
  policy; `run_engine_takes` sets it on the vocal takes). Without it every profile renders instrumental.

## Profiles (all 8 liquid-DnB, `config/genres/liquid_dnb*.yaml`)

`liquid_dnb`, `more_melody`, `less_melody`, `breakdown`, `psychedelic` (instrumental-leaning),
`vocal`, `male_pendulum` (Pendulum tenor), `male_chester` (gritty male tenor). The male
profiles shine on vocal takes; all profiles also produce valid instrumental takes. Default
profile set = every `config/genres/*.yaml`; narrow with `--profile <name>` (repeatable).

## Mechanics / gotchas

- **Entry runs under `.venv`** (`D:\ai-music\.venv\Scripts\python.exe`) — the orchestrator scores
  in-process there and shells `ace15.py` into `.venv-ace15` (torch cu128) itself. Don't run the
  orchestrator under `.venv-ace15`.
- **`PYTHONUTF8=1` is mandatory** — ace15.py prints ✅/emoji + the 5Hz LM logs Japanese; the
  default cp1252 console raises `UnicodeEncodeError` and kills the run. The flow sets it
  both in-process and in the child env.
- **Run as an in-session background command** (see the `run-generation-in-session-background`
  memory), not detached Task Scheduler. ~75-90s per track; 32 tracks ≈ 45-60 min. Relay
  progress as it streams (read the bg output file; report `[N/total]` + ETA).
- **GPU**: ACE loads its own models per invocation (one `ace15.py` subprocess per take). If a
  run hangs (GPU util ~0 + no new file for minutes), kill the biggest `python.exe` by working
  set (`tasklist /FI "IMAGENAME eq python.exe"` → `taskkill /PID <pid> /F`) and check
  `nvidia-smi` drops back to idle (~1 GB).
- **No scoring** with `--no-score` — pick-by-ear pool. Candidates land flat in `<session>/ace15/`;
  `qc_report.md` tags each row `kind` (instr/vocal) for finding the vocal takes.

## After generation

Hand off to the assemble half of the flow: user picks keepers into `output/<vol>/tracklist/`
(prefix `NN ` for running order), then `run_full_flow.py --mode assemble`. See the
`full-flow-orchestrator` memory and the `full-flow` skill. Naming/metadata title comes from
`liquid_dnb.yaml`'s `title_template` (`Mira Mix | Liquid Drum & Bass | Vol N`).
