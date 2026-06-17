---
name: score-takes
description: Score and rank generated music takes (SA3/ACE-Step .wav files) against a reference fingerprint from the profile baker. Use when the user asks to score, grade, rank, judge, or evaluate generated tracks / bake-round outputs / candidates, or to pick the best take from a folder.
---

# Score & rank generated takes

Scoring and ranking are one workflow. `profile_baker/score.py` grades a single take on
an **objective gate** and also returns `centroid_sim` (CLAP audio↔audio fit to the
reference). **Ranking is just sorting scored takes by `centroid_sim`, best first.**
`profile_baker/rank_takes.py` does both over a whole folder.

## When to use

The user points at a folder of mastered `.wav` takes — a bake round dir
(`profile_baker/candidates/baked_<name>_<engine>/round_NN/`) or an
`output/<session>/<engine>/` dir — and wants them scored, ranked, or the best one picked.

## How it scores (the contract — don't re-invent it)

A take **PASSES** only if it clears ALL objective checks (`score.py:score_take`):

1. **bpm** — within ±3 of the reference target (half/double-time tolerated).
2. **key_detectable** — `key_confidence ≥ 0.30` (not atonal/muddy).
3. **quality** — finite samples, peak above −45 dB (not silent). Clipping is NOT
   checked: the master limiter prevents it.
4. **not_boring** — passes ≥3 of 5 anti-boring battery checks vs the reference
   percentiles: `segments`, `dynamic_range`, `spectral_movement`, `onset_density`,
   `not_too_repetitive`.

**`centroid_sim` (genre fit) is NOT a gate** — it is a *relative* CLAP distance that
flagged perfectly listenable takes as "off-genre" just for ranking below a small batch's
percentile. It is kept only to **rank** survivors and **steer profile tweaks**. Genre fit
is enforced upstream by deriving the profile from the reference. Do not re-add it as a
pass/fail threshold unless the user explicitly asks.

## Run it

```bash
PY=D:/ai-music/.venv-baker/Scripts/python.exe

# Rank a folder (prints a markdown table: rank, pass/fail, csim, bpm, key, battery, failed checks)
$PY profile_baker/rank_takes.py profile_baker/candidates/baked_kairos_ace15/round_01

# Single-slice reference + explicit target bpm + save the table
$PY profile_baker/rank_takes.py <folder> --analysis profile_baker/refs/analysis_kairos.json --bpm 174 --out ranking.md

# Score ONE file (raw JSON + PASS/FAIL)
$PY profile_baker/score.py <take.wav> [--bpm 174]
```

- Always run with the **baker venv** (`D:/ai-music/.venv-baker`); CLAP + librosa live there.
- `--analysis` defaults to `refs/analysis.json` (whole-mix). For a single-track-derived
  profile, pass that track's analysis (e.g. `refs/analysis_kairos.json`) so bpm/battery
  percentiles match the right reference.
- Engines print noisy `Xet` / `hf_xet` / `it/s` / CLAP-load lines — ignore them; the
  table is the result.

## Reporting back to the user

- Lead with the **ranked table** (best `centroid_sim` first) and the **N/total passed**.
- Name the **top passing take** as the pick; if nothing passed, name the highest-csim
  take and say which checks it failed (the `failed` column).
- `centroid_sim` is for ranking, not a verdict — don't call a high-csim take "good" if it
  failed the objective gate, and don't call a low-csim take "bad" if it passed.
- This is the auto-judgment; the user still listens to confirm. Surface the pick, don't
  overclaim.
