---
name: generate-tracks
description: Generate a batch of liquid-DnB candidate tracks for a volume — N instrumental + N vocal takes per profile via ACE-Step 1.5, with the project's per-kind LoRA split (instrumental 0.353 / vocal 0.403). Use when the user wants to "generate tracks for Vol N", "make N tracks per profile", or build a candidate pool to pick a mix from. NOT for the one-URL remix flow (that's full-flow / remix-songs).
---

# Generate candidate tracks for a volume

`gen_mira_vol1.py` (run under `.venv-ace15`) generates a candidate pool: **N instrumental +
N vocal takes per profile** across all liquid-DnB profiles, applying the project's chosen
per-kind LoRA strengths. The user then auditions the pool and picks the keepers into a
tracklist.

```bash
PY=D:/ai-music/.venv-ace15/Scripts/python.exe
$PY gen_mira_vol1.py                                    # default: 2 instr + 2 vocal per profile
$PY gen_mira_vol1.py --instr 2 --vocal 2                # explicit counts
$PY gen_mira_vol1.py --instr 3 --vocal 0 --out-dir output/vol2   # instrumental-only Vol 2
```

Output splits by kind so the pool is easy to audition:
`output/<vol>/instrumental/*.wav` and `output/<vol>/vocal/*.wav`.

## The per-kind LoRA split (load-bearing — don't merge into one scalar)

One scalar can't serve both kinds well. The project's sweet spots:

| Kind | LoRA scale | How the script sets it |
|------|-----------|------------------------|
| **Instrumental** | **0.353** | `ace15.py <profile> --instrumental` → forces instrumental, picks up the scale from the profile's `config/genres/liquid_dnb.yaml` `lora.scale` block |
| **Vocal** | **0.403** | `ALLOW_VOCALS=1` env (lets the profile sing) + `--lora-scale 0.403` |

- **Instrumental scale lives in the yaml** (`liquid_dnb.yaml` `lora:` block; forks inherit it).
  To retune instrumentals, edit that one number — every direct `ace15.py --instrumental` call
  picks it up. The orchestrator (`run_full_generation.py`) instead passes its own
  `--lora-scale`, so the yaml only governs direct calls like this script.
- **Vocal scale is `VOCAL_LORA_SCALE` in the script** (0.403). The channel is
  `INSTRUMENTAL_ONLY=True` by policy, so vocals require the **`ALLOW_VOCALS=1` escape hatch**
  (see `profiles.is_instrumental`) — without it every profile renders instrumental.

## Profiles (all 8 liquid-DnB, `config/genres/liquid_dnb*.yaml`)

`liquid_dnb`, `more_melody`, `less_melody`, `breakdown`, `psychedelic` (instrumental-leaning),
`vocal`, `male_pendulum` (Pendulum tenor), `male_chester` (gritty male tenor). The male
profiles shine on vocal takes; all profiles also produce valid instrumental takes. The
`PROFILES` list at the top of the script is the single place to add/remove profiles.

## Mechanics / gotchas

- **Run under `.venv-ace15`** (`D:\ai-music\.venv-ace15\Scripts\python.exe`) — the ACE-Step
  1.5 venv (torch cu128). Never the SA3 `.venv`.
- **`PYTHONUTF8=1` is mandatory** — ace15.py prints ✅/emoji + the 5Hz LM logs Japanese; the
  default cp1252 console raises `UnicodeEncodeError` and kills the run. The script sets it
  both in-process and in the child env.
- **Run as an in-session background command** (see the `run-generation-in-session-background`
  memory), not detached Task Scheduler. ~75-90s per track; 32 tracks ≈ 45-60 min. Relay
  progress as it streams (read the bg output file; report `[N/total]` + ETA).
- **GPU**: ACE loads its own models per invocation (the script shells out once per take). If a
  run hangs (GPU util ~0 + no new file for minutes), kill the biggest `python.exe` by working
  set (`tasklist /FI "IMAGENAME eq python.exe"` → `taskkill /PID <pid> /F`) and check
  `nvidia-smi` drops back to idle (~1 GB).
- **No scoring here** — this is a pick-by-ear pool (`--no-score` philosophy). The user
  auditions `instrumental/` + `vocal/` and copies keepers into a `tracklist/` for assembly.

## After generation

Hand off to the assemble half of the flow: user picks keepers into `output/<vol>/tracklist/`
(prefix `NN ` for running order), then `run_full_flow.py --mode assemble`. See the
`full-flow-orchestrator` memory and the `full-flow` skill. Naming/metadata title comes from
`liquid_dnb.yaml`'s `title_template` (`Mira Mix | Liquid Drum & Bass | Vol N`).
