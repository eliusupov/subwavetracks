---
name: craft-music-prompt
description: Write or improve a genre profile's generation prompt for the local music engines (SA3 / ACE-Step 1.5). Use to author a new config/genres profile, make one richer/more varied, fix a same-y or off-genre profile, or translate a described sound/reference track into a profile.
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
prescriptive about energy" — see `liquid_dnb.yaml`). Each run, `build_prompt` samples
**one entry from every `*_pool`** plus **two** `prompt_variations`, so the elaborate,
specific prompt is *assembled fresh per run* and differs every time. That variety is
the documented fix for "everything sounds the same."

So "make the prompt more elaborate/better" almost always means **enrich the base +
widen/sharpen the pools**, NOT lengthen-and-fix `music_prompt`. A more prescriptive
fixed prompt usually makes a profile *worse* (every track rolls the same way).

## How a profile actually becomes a prompt (`profiles.py`)

Two engines, two assembly paths — they do NOT read the same fields. And ACE has TWO
wirings, chosen by whether the profile sets `ace_style`:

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

| field | SA3 `build_prompt` (instrumental) | ACE `build_caption` (vocal) |
|---|---|---|
| `music_prompt` | **core of the prompt** | **the caption** (single-prompt) / IGNORED (legacy) |
| `bpm_range` | sampled → "`N bpm`" | sampled → "`N bpm`" |
| every `*_pool` (except effects) | one sampled per run | **only `bass_pool`** is used |
| `prompt_variations` | 2 sampled per run | **IGNORED** |
| `effects_pool` | ~1 in 3 runs, 1–2 picked | same |
| `display_name` | — | genre anchor (legacy path only) |
| `vocal.voice` | ignored | appended (legacy path) / carried by `music_prompt` (single-prompt) |
| `vocal.keyscale_pool` | — | sampled per run → the pinned key (single-prompt variety) |
| `prompt_add_pool` | one sampled per run (generic `*_pool`) | one sampled per run, appended (single-prompt only, 2026-07-08) |
| `negative_prompt` | used by SA3 | not part of the caption |


Consequences you must respect:
- **To improve the SA3 sound:** edit `music_prompt`, the `*_pool` lists, and
  `prompt_variations`. This is where "elaborate, layered, specific" pays off.
- **To improve the ACE vocal sound (single-prompt profiles):** edit `music_prompt`
  directly — it IS the caption. Keep it curated and on-genre (do NOT pull in random
  SA3 `lead_pool` instruments like sax/grand piano/strings — those pull ACE off-genre).
  Per-track variety comes from the agent-written lyrics + sampled `vocal.keyscale_pool`
  + bpm + effects + (2026-07-08) an optional `prompt_add_pool` — a small set of short
  LoRA-achievable flavour add-ons, one sampled per take and appended to `music_prompt`
  (mirrors `ace_style_pool` on the legacy path; see `liquid_dnb.yaml`). Absent = no
  change to the caption. Word choice must avoid re-using `music_prompt`'s own vocabulary.
- **(Legacy `ace_style` profiles only):** editing `music_prompt` does nothing for ACE;
  the levers are `display_name`, `ace_style`(`_pool`), `vocal.voice`, `bass_pool`.
- A fork inherits everything; it states only its **delta**. `prompt_add` is appended to
  the parent `music_prompt`; any other key (e.g. its own `prompt_variations`,
  `length_range_sec`) overrides. Keep forks tiny — that's what keeps them unique
  *and* recognizably the same family.

## The method (how the good prompt was built)

This is the Suno-quality approach mapped onto our system. Mirror it field-by-field
rather than writing prose:

1. **Anchor genre + tempo first.** Genre name, BPM, and the one or two non-negotiable
   structural descriptors (e.g. "rolling breakbeats", "half-time → double-time"). Goes
   in `music_prompt` (SA3) and is implied by `display_name`+`bpm_range` (ACE).
2. **Layer by role, one specific choice per role.** Harmony, lead instrument, bass,
   pads/atmosphere, FX, mood. In a fixed prompt you'd pick one of each; here you put
   the *menu* of each role into its own `*_pool` so the system picks per run. Specific
   beats generic ("warm Rhodes electric-piano melodies" > "nice melody").
3. **Push variety into pools, not adjectives.** If two tracks sound identical, the fix
   is a wider/more contrasting pool, not a longer sentence. Each pool entry should be a
   genuinely distinct flavor (the `bass_pool` spans sub → reese → wobble → plucky).
4. **Structure via `prompt_variations`.** Arrangement moves ("stripped-back breakdown
   then the beat rolls back in", "a key change that lifts the final section") are
   sampled colour, not fixed — this is our equivalent of Suno's `[Breakdown]` tags.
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
- [ ] It loads: `load_genre("<name>")` resolves; preview both compiled prompts before
      a full run (cheap sanity check):
      ```bash
      D:/ai-music/.venv/Scripts/python.exe -c "import random, sys; sys.path.insert(0,'src'); \
      from music_channel import profiles as p; g=p.load_genre('<name>'); r=random.Random(0); \
      print('SA3 :', p.build_prompt(g, r)); print('ACE :', p.build_caption(g, random.Random(0)))"
      ```
      Run it a few times (vary the seed) and confirm the two engines get *different,
      on-genre* prompts and that variety actually shows across seeds.

## Verify it worked (don't trust the prompt — score the audio)

A good-looking prompt is a hypothesis. Generate a few takes and gate them: a profile's
prompt is only "good" once its takes pass the quality gate (`quality.py`, PQ/CE). If takes
sound "off", that's a generation-stage problem the prompt can influence but mastering cannot
fix; iterate on pools/voice/keyscale, not on EQ.
