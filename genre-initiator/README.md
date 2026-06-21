# genre-initiator

Tooling to add a **new genre** to the channel — a genre profile **plus its own trained
LoRA** — reusing everything that made the liquid-DnB sound work.

## How to use it

Ask Claude to add a genre (e.g. *"add a vaporwave genre"*, *"train a LoRA for lofi"*). That
triggers the **`new-genre` skill** (`.claude/skills/new-genre/`), which runs the process in
`NEW_GENRE_PLAYBOOK.md`, optionally delegating to the **`genre-initiator` agent**
(`.claude/agents/genre-initiator.md`) for the long unattended LoRA build.

## Contents

```
genre-initiator/
  NEW_GENRE_PLAYBOOK.md          # the canonical 8-stage process (read this)
  README.md
  templates/
    genre_spec.template.yaml     # intake: one spec per genre -> specs/<genre>.yaml
    genre_profile.template.yaml  # skeleton for config/genres/<genre>.yaml
  tuner/                         # GENERIC, spec-driven LoRA dataset prep
    build_dataset.py             #   download + slice the reference mix
    annotate.py                  #   captions + bpm/key + lyrics -> dataset.json
  specs/                         # filled-in specs per genre (created as you go)
```

The training + progress scripts are reused from the top-level `tuner/` (already
genre-agnostic via `--output-dir`/`--dataset-dir`). The top-level `tuner/build_dataset.py`
and `annotate.py` stay hardcoded to liquid-DnB and untouched — the generic versions here
supersede them for any new genre.

## What gets created per genre

- `genre-initiator/specs/<genre>.yaml` — the intake spec
- `config/genres/<genre>.yaml` — the profile (with a `lora:` block)
- `D:\ai-music\<genre>-tuner-workspace\` — dataset + tensors (on D:)
- `D:\ai-music\lora\<genre>\final` — the trained adapter

See `NEW_GENRE_PLAYBOOK.md` for the lessons (xl_turbo base-match, D:-only, genre-specific
BPM, overfitting/chroma-check, one-LoRA-per-call, in-session-background training).
