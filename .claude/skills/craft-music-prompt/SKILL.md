---
name: craft-music-prompt
description: Write or improve a genre profile's generation prompt for the local music engine (ACE-Step 1.5). Use to author a new config/genres profile, make one richer/more varied, fix a same-y/off-genre profile, or translate a reference track.
disable-model-invocation: false
---

# Craft a music-generation prompt (profile) for our local engines

A "prompt" here is **not** a single block of text you hand to a model. It is a
`config/genres/<name>.yaml` profile that `profiles.py` compiles — differently per
engine — into the actual prompt at run time. Editing the YAML the wrong way (e.g.
baking one long fixed arrangement into `music_prompt`) silently fights the system's
anti-sameness design. Read this before touching a profile.

## The one thing to internalize: rich ≠ fixed

The instinct from a Suno-style "style box" is to write ONE long, maximally-specific
prompt. Our system does the opposite on purpose (`music_prompt` is "deliberately NOT
prescriptive about energy" — see `liquid_dnb.yaml`). Each run, `build_caption` samples
the pools your profile sets: single-prompt profiles pull a whole caption from
`music_prompt_pool` (or a per-take voice from `vocal.voice_pool`, plus one
`prompt_add_pool` accent); legacy `ace_style` profiles pull one flavour from
`ace_style_pool`. Either way the assembled caption differs every run. That variety is
the documented fix for "everything sounds the same."

So "make the prompt more elaborate/better" almost always means **enrich the base +
widen/sharpen the pools**, NOT lengthen-and-fix `music_prompt`. A more prescriptive
fixed prompt usually makes a profile *worse* (every track rolls the same way).

## How a profile actually becomes a prompt (`profiles.py`)

ACE-Step 1.5 is the only engine, but `build_caption` has TWO wirings — they do NOT
read the same fields — chosen by whether the profile sets `ace_style`:

- **Single-prompt (the norm now — no `ace_style`):** `build_caption` uses
  `music_prompt` **VERBATIM** as the caption (+ `instrumental, no vocals` for an
  instrumental take). Editing `music_prompt` IS how you steer ACE. This is what
  `liquid_dnb`, the pendulum fork, and the other genres use. A self-contained
  `music_prompt` per profile — no shared base layer (the old `ace_style`/flavour-pool
  system was removed 2026-06-30).
- **Legacy (`ace_style` set):** the deliberately SHORT caption =
  `display_name` + `ace_style` + (optional sampled `ace_style_pool` flavour) + the
  appended `vocal.voice`. Here `music_prompt` is IGNORED by ACE. Kept for any profile
  that still wants the curated-short caption, but it is no longer the default shape.

| field | single-prompt (no `ace_style`) | legacy (`ace_style` set) |
|---|---|---|
| `music_prompt` | **the caption, used verbatim** (or swapped whole via `music_prompt_pool`) | ignored — caption is built from `display_name` + `ace_style` instead |
| `bpm_range` / `bpm_pool` | sampled → passed as the `bpm` generation param (never baked into caption text) | same |
| `music_prompt_pool` | optional: samples a WHOLE alternate caption in place of `music_prompt` | — |
| `ace_style_pool` | — | one flavour sampled per run, paired to key/voice/bpm via `ace_keyscale_pools`/`ace_voice_pools`/`ace_bpm_pools` |
| `vocal.voice_pool` | optional: one singer sampled per vocal take, appended | — (per-flavour voice comes from `ace_voice_pools` instead) |
| `prompt_add_pool` | one short flavour add-on sampled per run, appended | — |
| `effects_pool` | 0–3 picked (opt-in via `EFFECTS=1`) | same |
| `display_name` | not read for the caption | genre anchor for the caption |
| `vocal.voice` | fallback singer when no `voice_pool`/override | fallback singer when no per-flavour voice |
| `vocal.keyscale_pool` | sampled per run → the pinned key (a generation param, not caption text) | same, or per-flavour via `ace_keyscale_pools` |
| `negative_prompt` | ignored per-yaml — every genre gets the shared `NEGATIVE_PROMPT` constant, passed to ACE as `lm_negative_prompt` (not baked into the caption) | same |


Consequences you must respect:
- **To improve the ACE sound (single-prompt profiles — the default now):** edit
  `music_prompt` directly — it IS the caption. Keep it curated and on-genre; this is
  where "elaborate, layered, specific" pays off. Per-track variety comes from the
  agent-written lyrics + sampled `vocal.keyscale_pool` + bpm + effects + an optional
  `prompt_add_pool` — a small set of short LoRA-achievable flavour add-ons, one sampled
  per take and appended to `music_prompt` (mirrors `ace_style_pool` on the legacy path;
  see `liquid_dnb.yaml`). Absent = no change to the caption. Word choice must avoid
  re-using `music_prompt`'s own vocabulary.
- **(Legacy `ace_style` profiles only):** editing `music_prompt` does nothing for ACE;
  the levers are `display_name`, `ace_style`(`_pool`), `vocal.voice`.
- A fork inherits everything; it states only its **delta**. `prompt_add` is appended to
  the parent `music_prompt`; any other key (e.g. `length_range_sec`, `bpm_range`)
  overrides. Keep forks tiny — that's what keeps them unique *and* recognizably the
  same family.

## The method (how the good prompt was built)

This is the Suno-quality approach mapped onto our system. Mirror it field-by-field
rather than writing prose:

1. **Anchor genre + tempo first.** Genre name, BPM, and the one or two non-negotiable
   structural descriptors (e.g. "rolling breakbeats", "half-time → double-time"). Goes
   in `music_prompt` (single-prompt path) or is implied by `display_name`+`bpm_range`
   (legacy path).
2. **Layer by role, one specific choice per role.** Harmony, lead instrument, bass,
   pads/atmosphere, FX, mood. In a fixed prompt you'd pick one of each; here you put
   the *menu* of each role into its own `*_pool` so the system picks per run. Specific
   beats generic ("warm Rhodes electric-piano melodies" > "nice melody").
3. **Push variety into pools, not adjectives.** If two tracks sound identical, the fix
   is a wider/more contrasting pool, not a longer sentence. Each pool entry should be a
   genuinely distinct flavor (`music_prompt_pool` spans several whole, internally-coherent
   captions rather than one fixed DNA).
4. **Arrangement comes from the genre's `structure:` block**, not `prompt_variations` —
   that field was consumed only by the retired SA3 `build_prompt` and is no longer read
   by `build_caption`. See the **`structure-creator-for-genre`** skill for authoring the arc.
5. **Negatives mirror the failure modes** (`negative_prompt`): translate "what went
   wrong last time" into exclusions (`harsh, muddy, thin weak bass, clipping`).
6. **Vocals: match the genre's role for voice, and keep it sparse for DnB.** Liquid DnB
   uses voice as *texture/hook*, not narrative — so `vocal.voice` describes timbre and
   register, and lyrics (agent-written via `--lyrics-file`, or pinned via `vocal.lyrics`)
   stay minimal: one repeated hook + wordless ad-libs, not dense verses. **Register matters
   for ACE:** a warm, LOW descriptor; breathy/airy/high pushes ACE shrill and
   over-autotuned (see the ACE SFT vocal fix). Pin `vocal.keyscale` to a low minor.
   Set `vocal.instrumental: true` for a no-vocal profile (the caption then says
   "instrumental, no vocals" and skips the voice descriptor).

## Authoring checklist

- [ ] New genre family → full profile (copy `liquid_dnb.yaml`'s shape). Variant of an
      existing sound → **fork**: `base:` + `prompt_add` + only the keys that differ.
- [ ] Every role that should vary has its own `*_pool` with 6–8 *distinct* entries.
- [ ] `music_prompt` is rich but **not** prescriptive about energy/structure (let the
      pools and variations carry that).
- [ ] `vocal.voice` is warm/low if female; `vocal.keyscale` pinned; sparse-lyric intent.
- [ ] `negative_prompt` lists the genre's real failure modes.
- [ ] `bpm_range`, `length_range_sec`/`vocal_length_range_sec` (from MEASURED reference tracks, no flat
      cap — user 2026-07-01; judge coherence by ear, ACE's absolute `DURATION_MAX` is 600s but quality
      trained best ≤~240s), `display_name`, `moods`/`themes`, `visual_prompt`
      set (forks inherit these unless they need to differ).
- [ ] **No structure pools** (removed 2026-06-30) — instrumental takes render the bare `[Instrumental]`
      token and ACE self-arranges; duration = random-lean-long (instr) / lyric-count (vocal).
- [ ] It loads: `load_genre("<name>")` resolves; preview the compiled caption before
      a full run (cheap sanity check):
      ```bash
      D:/ai-music/.venv/Scripts/python.exe -c "import random, sys; sys.path.insert(0,'src'); \
      from music_channel import profiles as p; g=p.load_genre('<name>'); \
      print('ACE :', p.build_caption(g, random.Random(0)))"
      ```
      Run it a few times (vary the seed) and confirm the caption is *different,
      on-genre* each time and that variety actually shows across seeds.

## Verify it worked (don't trust the prompt — score the audio)

A good-looking prompt is a hypothesis. Generate a few takes and gate them: a profile's
prompt is only "good" once its takes pass the quality gate (`quality_gate.py`, PQ/CE). If takes
sound "off", that's a generation-stage problem the prompt can influence but mastering cannot
fix; iterate on pools/voice/keyscale, not on EQ.
