# Genre addon — DnB (liquid DnB, v2)

Overrides for `docs/FULL_PROCESS.md` when genre = `dnb`. Everything else = the base runbook.

- **LoRA/params:** dialed in `config/genres/liquid_dnb.yaml` — v2 (`liquid_dnb_v2\final`, 800ep) @ scale
  0.5, `lm_temperature 0.3`, `lm_cfg_scale 2.5` (modern DnB; classic parked).
- **Generation:** **68 candidates = 30 vocal + 30 instrumental on `liquid_dnb`, PLUS 8 vocal on
  `liquid_dnb_male_pendulum`** (the Pendulum tenor fork — ALWAYS additive on top of the `liquid_dnb`
  pool, never replacing it). Via the **`generate-tracks`** skill (per-kind LoRA split).
  - The 8 Pendulum vocals are sung takes on the fork profile: `ace15.py liquid_dnb_male_pendulum
    --count 1 --lyrics-file <pen_NN.txt> --out-dir <session>/candidates/pendulum_vocal` with
    `ALLOW_VOCALS=1`, one distinct agent-written lyric set per take (its own LoRA scale 0.5 + A-minor
    pin come from the profile yaml). So a DnB pool always carries a Rob-Swire-style male-vocal sub-pool
    to pick from alongside the female-fronted `liquid_dnb` takes.
- **Lyric world:** DnB craft — `LYRIC_CRAFT.md` + `lyrics/` (agent writes distinct sets per vocal take).
- **Mastering (Stage 3):** **`auto-master` agent** — the objective grader has a DnB reference.
- **Cover scene:** the girl, on-recipe, in a DnB-appropriate scene (subtle/animatable, named clothing color).
- **Metadata:** DnB SEO tags are allowed (`build_tags` is genre-aware).
