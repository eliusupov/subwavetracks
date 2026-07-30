---
name: generate-tracks
description: Generate a batch of candidate tracks for a volume in ANY genre (DnB, techno, city pop) — N takes per profile via ACE-Step 1.5 (last 2 sing), each profile at its own LoRA scale. Also the autonomous PQ good/bad gate loop (--target N). Use to "generate tracks for Vol N", "make N tracks per profile", or build a candidate pool to pick a mix from. NOT the one-URL remix flow (full-flow / remix-songs).
disable-model-invocation: false
---

# Generate candidate tracks for a volume

`run_full_generation.py --takes N` (driven by `run_full_flow.py --mode prepare`) generates a
candidate pool: **N takes per profile** across the run's genre profiles — the LAST `VOCAL_TAKES`
(=2) of each profile SING, the rest are instrumental. The user then auditions the pool and picks
the keepers into a `tracklist/`.

```bash
PY=D:/ai-music/.venv/Scripts/python.exe   # orchestrator runs in .venv; it shells ace15 into .venv-ace15
# usual entry — prepare half of the full flow (24 candidates + cover, no score):
$PY src/music_channel/run_full_flow.py --mode prepare --volume 5
# direct, if you only want the pool:
$PY src/music_channel/run_full_generation.py --engine ace15 --takes 4 --no-score --out-dir output/vol5
```

Each take is a fully independent song (own caption/bpm/key/length + fresh lyrics). `qc_report.md`
tags every row `kind` (instr/vocal) so the vocal candidates are findable.

## Autonomous quality-gate mode (`--target N`) — keep only the GOOD takes, no human

Instead of the pick-by-ear pool, `--target N` runs an **autonomous good/bad loop** (user 2026-07-01):
generate RAW takes → gate each with `quality_gate.py` (per-genre Audiobox **PQ floor** — read the
floors from `src/music_channel/quality_gate.py`, which is authoritative; don't trust a number quoted
in prose) → regenerate until **N passers per profile** or `--max-rounds`.
**PROFILE-SERIAL** (finish one profile, then the next); **`--batch B`** = B distinct songs per cycle on
ONE ACE load (seedless → real different songs, not copies).

```bash
$PY src/music_channel/run_full_generation.py --engine ace15 \
  --profile progressive_techno --profile progressive_techno_melodic \
  --target 2 --batch 2 --max-rounds 6 --no-name --out-dir output/techno_gate_test
```

- **PQ is the ONLY metric that matched the user's ear** (PMI/CE/CLAP/PAM/FAD all failed). Gates the RAW
  take **pre-master**; passes `--score-min 0` to ace15 (ACE's own PMI gate is off/dead for techno).
- **Calibrate the floor DOWN only for a take the user calls GOOD that was rejected — NEVER to admit
  "decent."** Floors live in `quality_gate.GENRE_GATES`; genre-general (unknown genres → default 7.5).
- **Rejects are DELETED by default** (score logged to `qc_report.md` first); pass `--keep-rejects` to preserve them for re-calibrating a floor by ear. Passers kept unmastered for the later master step.

## LoRA scale — each profile uses its own (2026-07-01)

There is no per-kind scale override anymore. **Each profile carries its own `lora.scale`** in
`config/genres/*.yaml` (`liquid_dnb` 0.7, `male_pendulum` 1.0; default 1.0 when unset), and ace15
reads it from the yaml. `run_full_generation.run_engine_takes` no longer forces 0.403/0.30 — it
passes `--lora-scale` only when you explicitly override.

- **To retune a profile, edit its yaml `lora.scale`** — every `ace15.py` / `--takes` run picks it up.
- **`--lora-scale X`** on `run_full_generation.py` forces a single scale on ALL takes (override).
- Vocals require the **`ALLOW_VOCALS=1` escape hatch** (channel is `INSTRUMENTAL_ONLY=True` by
  policy; `run_engine_takes` sets it on the vocal takes). Without it every profile renders instrumental.

## Profiles (`config/genres/*.yaml`) — genre-general, not DnB-only

This skill drives ANY genre. The live profiles:

- **DnB** — `liquid_dnb` (modern Liquicity/Maduk festival liquid), `liquid_dnb_atmospheric`
  (LTJ-Bukem atmospheric, fork). `liquid_dnb_male_pendulum` (Pendulum/Rob-Swire male vocal, fork) is
  **BENCHED** (`disabled: true` — LoRA renders bad music): out of the default flow, still runnable via
  explicit `--profile liquid_dnb_male_pendulum`.
- **Techno** — `progressive_techno`, `progressive_techno_melodic`.
- **City Pop** — `citypop`, `citypop_mallsoft`.

Default profile set = every `config/genres/*.yaml` **except those flagged `disabled: true`**
(`profiles.default_profiles()` — benched profiles like pendulum are skipped in the default flow but
still run via an explicit `--profile`). Narrow with `--profile <name>` (repeatable). To generate one
genre, pass only its profiles (e.g. `--profile liquid_dnb --profile liquid_dnb_atmospheric`).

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
