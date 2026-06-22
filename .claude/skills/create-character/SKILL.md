---
name: create-character
description: Create a NEW recurring cover girl for the channel end-to-end — define her name + distinct personality, generate a dataset, and train her own per-character LoRA on WAI/Illustrious so she renders consistently as herself in any scene. Use when the user wants to add/design a new character girl, train a LoRA for a specific girl, or give the channel a recurring mascot/cover model. NOT for one-off cover stills of a random girl (that's create-cover-art / auto_cover) and NOT for music genre LoRAs (that's new-genre).
---

# Create a character (personality + trained LoRA)

Adds a **recurring character girl**: a named anime girl with a **distinct, documented
personality**, backed by a **trained per-character LoRA** so she renders *as herself* in any
pose/scene/outfit. All local on the RTX 4080 (16 GB). This is the image analogue of the
`new-genre` skill.

**Full process + every gotcha lives in [`characters/CHARACTER_PLAYBOOK.md`](../../../characters/CHARACTER_PLAYBOOK.md). Read it before starting.**
Per-girl character sheets live in `characters/<name>.md` (template: `characters/mira.md`).

## Hard rules (user)

1. **Personality FIRST, then photos.** Define name + personality + appearance + "how it shows
   in photos" BEFORE generating the dataset — the personality shapes the dataset so the LoRA
   learns her *vibe*, not just a face. (Mira was built backwards — dataset first, personality
   inferred after — don't repeat that.)
2. **Every girl gets a name and a distinct personality**, documented in `characters/<name>.md`.
   The girl also **names the cover series**: the retro frame's left-edge vertical tagline is
   `<GIRL> SOUND SERIES` (e.g. `MIRA SOUND SERIES`), passed via `cover_art.py --tagline`
   (default stays the generic constant; set it per cover to the active girl).
3. **The personality must come through in the photos** — encode it in the prompt's expression /
   pose / setting / lighting tags, every render (not just at training).
4. **The personality must come through in written copy too.** When a character becomes the
   channel's DJ voice (as Mira is), update `lyrics_llm._blurb_system()` to write descriptions
   in her first-person voice. The voice description must be derived from her documented
   personality — specific adjectives, NOT generic ("slightly mysterious" ≠ Mira; her actual
   voice is "calm, warm, grounded, soft-spoken, quietly confident, mellow, a little
   introspective — sounds like a close friend sharing something she loves, never dramatic,
   flashy or mysterious"). Do NOT reuse Mira's voice for a different character; each girl
   gets her own.

## The stages (see playbook for detail)

0. **Concept** — name, personality, appearance booru-tag lock, and the expression/setting/pose
   tags that express her. Write `characters/<name>.md`.
1. **Dataset** — ~50 varied WAI renders, identity locked + personality expressed (faces +
   bodies, varied outfit/scene/pose/angle/expression).
2. **Curate** — cull to ~20–25 best (consistent face, clean, varied; ~16 body + 8 face).
3. **Caption** — trigger + variable tags, **omit identity tags** (they bake into the trigger).
4. **Train** — kohya `sd-scripts`, SDXL LoRA, **`PYTHONUTF8=1`** (else cp1252 crash).
5. **Validate** — unseen-scene test + LoRA-scale sweep (keeper band 1.0–1.5) + CFG sweep
   (5 soft / 7 balanced / 8 vivid) + brightness control; lock the recipe.
6. **Document** — fill in `characters/<name>.md` + add a row to `characters/README.md`.

## Top gotchas (full list in the playbook)

- **Train with `PYTHONUTF8=1`** — kohya's Japanese log labels crash Windows cp1252 stdout.
- **Load the LoRA UNet-only** in diffusers (filter `lora_unet*` keys) — the trained text
  encoder triggers `IndexError` in diffusers; UNet-only renders great anyway.
- **Caption disentangles** — omit hair/eyes/build so they bind to the trigger word.
- **Same seed + same dims + same prompt = same photo.** Changing aspect ratio re-rolls the
  composition — crop/outpaint an existing shot to 16:9, don't re-render.
- **Scale ~1.0–1.5** (fries ≥2.0); **brightness** = CFG↓ + `overexposed, blown out highlights,
  high key, washed out, bright` negatives + `soft natural lighting`.

## Reusable assets

- Playbook: `characters/CHARACTER_PLAYBOOK.md`
- Per-girl sheet template: `characters/mira.md`
- Test/sweep/validator scripts: `characters/_test/`
- Training launch template: `D:\ai-music\train_bwtgirl.sh`
- Train venv: `D:\ai-music\.venv-sdtrain`; kohya: `D:\ai-music\sd-scripts`
