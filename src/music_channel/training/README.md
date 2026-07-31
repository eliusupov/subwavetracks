# training

Tooling to add a **new genre** to the channel — a genre profile **plus its own trained
LoRA** — reusing everything that made the liquid-DnB sound work.

## How to use it

Ask Claude to add a genre (e.g. *"add a vaporwave genre"*, *"train a LoRA for lofi"*). That
triggers the **`new-genre` skill** (`.claude/skills/new-genre/`), which runs the process in
`docs/NEW_GENRE_PLAYBOOK.md`, optionally delegating to the **`genre-initiator` agent**
(`.claude/agents/genre-initiator.md`) for the long unattended LoRA build.

## Contents

```
src/music_channel/training/
  README.md
  build_dataset.py             # GENERIC, spec-driven: download + slice the reference mix
  annotate.py                  #   captions + bpm/key + lyrics -> dataset.json
  slice_playlist.py            # alt dataset builder: slice a folder of full studio tracks
  train.py                     # launch the LoRA training run (progress via TensorBoard)
  train_progress.py            # read training progress as a % bar
  specs/                       # filled-in intake specs per genre (created as you go)
  templates/
    genre_spec.template.yaml     # intake: one spec per genre -> specs/<genre>.yaml
    genre_profile.template.yaml  # skeleton for config/genres/<genre>.yaml
```

`train.py`/`train_progress.py` are already genre-agnostic (`--output-dir`/`--dataset-dir`),
so they drive every genre's LoRA build, not just DnB's.

## What gets created per genre

- `src/music_channel/training/specs/<genre>.yaml` — the intake spec
- `config/genres/<genre>.yaml` — the profile (with a `lora:` block)
- `D:\ai-music\<genre>-tuner-workspace\` — dataset + tensors (on D:)
- `D:\ai-music\lora\<genre>\final` — the trained adapter

See `docs/NEW_GENRE_PLAYBOOK.md` for the lessons (xl_turbo base-match, D:-only, genre-specific
BPM, overfitting/chroma-check, one-LoRA-per-call, in-session-background training).
