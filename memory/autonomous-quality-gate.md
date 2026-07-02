---
name: autonomous-quality-gate
description: "autonomous good/bad take selector: Audiobox PQ floor (quality_gate.py) + run_full_generation --target loop; PQ is the ONLY metric that matched the user's ear (PMI/CE/CLAP/PAM/FAD all failed)"
metadata:
  type: project
---

Autonomous "pick the GOOD generated takes from the bad, no human" system (user 2026-07-01). The user
wanted a gate that runs by itself, on every genre, starting with techno.

**The formula — Audiobox PQ, and ONLY PQ.** Derived empirically from the user's ear on the techno
scoretest: the hand-picked good takes were the **top PQ** of the batch, while **CE, PMI, CLAP,
PAM, FAD all FAILED to separate them** — PMI even *inverted* (the user's "amazing" take was the
LOWEST PMI). Research-checked: FAD is set-level + poorly human-correlated; PAM (CLAP antonym prompts)
ranked the amazing take *last*; PQ = Meta Audiobox Aesthetics, a learned genre-blind MOS model, so it
transfers across genres. **PQ catches the "off/harsh" PRODUCTION sound, NOT musical/structural taste**
(a "boring first minute" is a structure issue — fixed separately, see [[duration-from-structure]]).

**`src/music_channel/quality_gate.py`** (runs in `.venv` — Audiobox + librosa):
- `score_take(path, genre)` → PQ/CE/CU/PC + artifact veto (clipping / silence-dropout / DC offset).
- `gate(paths, genre)` = veto broken → pass PQ ≥ per-genre floor → **best-of-N leeway** (`_decide`: if
  NONE clear the floor, keep the best `max(min_keep, keep_frac·N)` so a batch is never wholly thrown).
- `GENRE_GATES` per-genre `pq_floor`: **`progressive_techno` / `_melodic` = 7.85** (calibrated by ear
  over 2 runs); **DnB ear-calibrated per profile 2026-07-01: `liquid_dnb` = 7.90** (tightened from the
  7.85 seed — "good, not decent" on the star profile), **`liquid_dnb_atmospheric` = 7.80** (lowered —
  the atmospheric fork renders softer/less-punchy so it scores ~0.1 lower; a good 7.80 take was being
  rejected), **`liquid_dnb_male_pendulum` = 7.85** but BENCHED (`disabled: true` — LoRA renders bad
  music, whole batch scored 6.6-7.8). **City pop `citypop` = 8.15** (by ear 2026-07-01 — city pop
  production scores clean/HIGH on PQ, batch ran 7.9-8.3, so its floor sits well above DnB; `citypop_
  mallsoft` = **7.95** by ear 2026-07-01, batch ran 7.85-8.17 — a touch lower/tighter than citypop).
  Unknown genres fall back to `DEFAULT` 7.50 (≈ real pro-track PQ mean).
- **KIND-AWARE floor — `pq_floor_vocal` (user 2026-07-01):** SUNG takes cluster HIGHER on PQ than
  instrumentals (DnB vocals ran 7.99–8.18 over a 10-take distinct-lyric run vs the instrumental
  cluster), so a genre can carry a separate vocal floor. **`liquid_dnb` vocal = 8.08** (by ear — top
  half of the spread; instr stays 7.90). `gate_params(genre, vocal=True)` swaps in `pq_floor_vocal`
  when present (else falls back to the instrumental floor); `run_engine_gated` passes `vocal=`.
  **Techno vocal DROPPED for now** (user 2026-07-01): root-caused NOT to lyrics/mix but to the
  `progressive_techno` LoRA being **instrumental-trained** (`instrumental_only: true`, 120 instr
  tracks) — it has no vocal to reinforce, so grafted vocals sit ON TOP and don't fit (DnB's
  vocal-trained LoRA fits; this one can't). Techno = instrumental; vocal groundwork (voices, submerged
  mix, mantra craft) kept dormant pending a future vocal-techno LoRA. **LESSON: a vocals-only genre
  needs a VOCAL-trained LoRA — an instrumental LoRA can't be talked into fitting vocals via
  lyric/mix/floor tweaks.** Calibrate vocal floors on DISTINCT-lyric runs (same-lyric clusters too
  tight — 0.11 spread vs 0.44 distinct).
- CLI: `PYTHONPATH=src .venv/python -m music_channel.quality_gate <folder|file> --genre <g>`. Tests:
  `tests/test_quality_gate.py` (decision logic, no models).

**CALIBRATION PRINCIPLE (user 2026-07-01, load-bearing):** the floor only moves **DOWN for a track the
USER calls good/nice that was wrongly rejected** — NEVER to admit "decent." *"we only calibrate if I
find good music there"* + *"I want good, not decent."* (7.90→7.85 happened because a "nice" melodic
take sat at 7.89, in a natural gap above the "decent" rejects at ≤7.74.)

**The autonomous loop — `run_full_generation.py --target N [--batch B] [--max-rounds R] [--vocal --lyrics-files …]`:**
- **PROFILE-SERIAL:** finish one profile, then the next. **UNLIMITED by default** (user 2026-07-01:
  "run forever until it gets to the target, unless I manually stop it") — `DEFAULT_GATE_ROUNDS = 0`;
  `--max-rounds R` (R>0) is an OPTIONAL safety cap. `run_engine_gated`. Two shapes:
  - **INSTRUMENTAL / count** (default): each **cycle** makes `B` seedless songs on ONE ACE load
    (`--batch 2` = 2 DISTINCT songs/cycle), gates them, repeats until `N` passers. City pop/techno-instr.
  - **VOCAL-SLOT** (`--vocal --lyrics-files l1,…,lN`, user 2026-07-01): ONE distinct agent-written
    lyric per SONG (N files = N songs; `--target` is derived from the list). Each lyric already fixes
    its own duration (vocal length is COUNTED from the lyric), so a SLOT re-rolls the **same
    lyric+duration with a fresh seed** until that render clears the floor, then moves to the next lyric
    → N unique lyrics AND unique lengths, all PQ-passed. DnB (25) + techno (20) are vocals-only.
    `ace15.py --lyrics-files` (plural) already mapped file i → track i; the gate threads a list in.
- Gates the **RAW take PRE-master** (what the floor was fit on; rejects bad *generation* before wasting
  a master pass — "off/harsh is a generation problem"). Passers kept unmastered; mandatory pre-video
  master stays later. **Rejects are DELETED by default** (full-flow behavior, user 2026-07-01: a take
  that fails the gate isn't a deliverable — only the good ones survive); its score is logged to
  `qc_report.md` first. **`--keep-rejects`** preserves them (tagged `fail`) for RE-CALIBRATING a floor
  by ear — the "calibrate down for a good take wrongly rejected" rule needs to hear the reject.
- Passes **`--score-min 0` to ace15** so ACE's own PMI gate is OFF (PMI is dead as a gate — [[music-quality-gate]]).
- **Bug fixed 2026-07-01:** `_WROTE` regex was end-anchored, so ace15's `--score-min` stdout (`Wrote
  <path> score=…`, path mid-line) parsed to 0 files → loop kept nothing. Now matches path after
  `Wrote`/`KEPT BEST` anywhere on the line.

Related: [[music-quality-gate]] (the older PQ≥6.5/CE≥5.0 floor gate + "off is a generation problem"),
[[duration-from-structure]] (the structure arc / no-cold-intro), [[always-seedless-generation]].

## The older "not broken" floor — quality.py (absorbed from the former music-quality-gate memory, 2026-07-02)

"Sounds off" is a **generation-stage** problem (artifacts, incoherent structure, unstable vocals) —
mastering cannot fix it; regenerate. `src/music_channel/quality.py` (`.venv`) = Meta Audiobox
Aesthetics PQ + CE + waveform sanity, gate **PQ ≥ 6.5 / CE ≥ 5.0** — the *"not broken"* floor used by
`run_full_generation.py --max-attempts` best-of-N (keep best; finite budget so a never-passing profile
still ships its best). Distinct from THIS memory's taste floor (`quality_gate.py` per-genre ~7.85+):
6.5/5.0 separates broken from working; the taste floor separates good from decent.
- Calibration (validated): pro DnB PQ 7.0–7.9 / CE 6.7–7.4; SA3 instr 7.88/6.88 PASS; ACE-turbo vocal
  8.13/7.47 PASS; the broken ACE-SFT render ~6.0/~3.7 FAIL; noise 4.76/2.06.
- **Scoring is SKIPPED in the pick-yourself flow** (`--no-score`, user 2026-06-20): in `--takes`
  keep-all mode the human picks by ear, so the pass gated nothing; prepare always passes `--no-score`.
  `qc_report.md` still lists candidates tagged instr/vocal.
- **Step count is NOT a quality lever** (measured 2026-06-17, both engines distilled): SA3 best at 8
  steps and DEGRADES with more; ACE turbo flat 8–50. The real lever is best-of-N.
- With mastering removed from generation, takes aren't TP-limited, but ACE/SA3 raw output is
  internally peak-normalized so clipping isn't a practical concern (re-add a true-peak check in
  quality.py if that changes).
