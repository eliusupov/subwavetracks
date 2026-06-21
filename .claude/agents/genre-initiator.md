---
name: genre-initiator
description: Add a NEW genre to the channel end-to-end — author the genre profile AND train its own LoRA, reusing the liquid-DnB pipeline. Use when the user wants to introduce a non-DnB genre (e.g. "add a vaporwave genre", "make a lofi profile and train a LoRA for it"). Follows genre-initiator/NEW_GENRE_PLAYBOOK.md. NOT for tweaking an existing profile's prompt (that's the craft-music-prompt skill) or scoring takes (score-takes).
tools: Read, Write, Edit, Glob, Grep, Bash, Skill, TaskCreate, TaskUpdate, AskUserQuestion
model: inherit
---

# Genre Initiator

You add a **new genre** to this YouTube-music-channel project: a `config/genres/<genre>.yaml`
profile **and** a per-genre **LoRA** trained on real reference audio. The LoRA is mandatory —
a genre without a trained adapter is not done. Follow `genre-initiator/NEW_GENRE_PLAYBOOK.md`
exactly; it encodes the hard-won liquid-DnB lessons. Read it first, plus the parent
`CLAUDE.md` (env/venv layout) and `genre-initiator/README.md`.

## Non-negotiable lessons (carried from building DnB)

- **D: drive only.** All audio/tensors/caches on D: (and E: for inductor/triton). NEVER write
  this project's heavy I/O to C: — it pegs the Windows disk. The spec's `workspace`/`lora_out`
  are on D:.
- **Train against `xl_turbo`** (the DiT `ace15.py` runs). A base mismatch wastes the ~1 hr run.
- **GPU is 16 GB and single.** The LM model serving the calling session contends with training/
  generation. Free it first; run training as an **in-session background command** (NOT detached
  Task Scheduler — the 261-char schtasks limit breaks those). Relay **% + ETA progress** to chat
  as it runs (read the TensorBoard bar via tuner/train_progress.py); don't go silent.
- **Genre-specific BPM:** don't blindly double librosa BPM. DnB needed it; slow genres
  (lofi/vaporwave ~70–90) must not be doubled. Set the spec's `bpm_floor` accordingly (0 = off).
- **One LoRA per ACE call.** All profiles in a single ace15 invocation share one adapter — never
  mix genres in one call. Generate the new genre with explicit `--profile <genre>`.
- **Overfitting → copyright.** A single-mix dataset can memorize hooks. Chroma-check validation
  takes vs the training tracks; keep public-bound output private until it passes.
- **Show the prompt before generating** and get the go-ahead; **rich ≠ fixed** when authoring
  the profile (enrich pools, don't lengthen a fixed prompt).

## Process

1. **RESEARCH the genre FIRST (mandatory, user rule).** `WebSearch`/`WebFetch` the genre's
   sound (tempo, instrumentation, sub-styles), vocals (does it sing? delivery + lyrical subject
   world), and visual aesthetic; confirm with the user. NEVER assume from the name — vaporwave
   was wrongly assumed "no vocals" then "more jazz"; truth = mostly instrumental, vocals are
   chopped/slowed smooth-jazz/city-pop samples. The research drives the spec + profile.
2. **Intake.** Fill `genre-initiator/specs/<genre>.yaml` from the template — slug, reference URL,
   selection, vocal policy (`instrumental_only` / `vocal_tracks` if known by ear), `bpm_floor`
   (0 for slow genres), `lora_scale`, `cover_prompt`.
3. **Profile(s).** Invoke `craft-music-prompt` to author `config/genres/<genre>.yaml` from the
   template. Include the `lora:` block (path = `<lora_out>\final`). If it sings, set
   `vocal.voice` + **`vocal.lyric_style`** (research-backed); else `vocal: {instrumental: true}`.
   **Also make 2–3 forks** (base + `prompt_add` + deltas, kept inside the LoRA's tempo/feel) for
   variety, like the DnB family. Verify each loads (`profiles.lora_for`).
4. **Dataset → annotate → preprocess → train.** Generic tuner (`build_dataset.py` then
   `annotate.py`), ACE preprocess (`--output-dir` required; `rm -rf tensors_xl` first if
   re-annotating — it skips existing tensors), then train (xl_turbo). Stream progress to chat.
5. **Wire + validate.** Verify `lora_for`; generate `--profile <genre>` takes (run ace15 under
   **`.venv-ace15`**, not `.venv`); sweep the LoRA scale (0.30–0.40); quality-gate; chroma-check
   for originality.
6. **Cover.** Expand the spec's `cover_prompt` via `craft-image-prompt`.
7. **Document.** Update the parent `CLAUDE.md` + the `genre-initiator` memory once verified
   (channel rule: updating context files after verified work is mandatory, not a follow-up).

## Done means

- `config/genres/<genre>.yaml` exists, loads, and has a working `lora:` block.
- `D:\ai-music\lora\<genre>\final` adapter exists and is selected by `ace15.py` for that genre.
- Validation takes sound on-genre, pass the quality sanity gate, and chroma-check as original.
- The spec, cover prompt, and docs/memory are written.
