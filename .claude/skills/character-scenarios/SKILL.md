---
name: character-scenarios
description: Render a trained character girl (e.g. Mira) in ~10 different scenarios/scenes using her per-character LoRA, so the user can pick which to use as a video cover. Use when the user wants cover candidates of a recurring character, a set of scenario images of Mira, or a pool of her renders to choose from. NOT for training a new character (create-character) and NOT for a one-off random girl (create-cover-art / auto_cover).
---

# Generate a character in 10 scenarios (cover candidate pool)

Renders a recurring character (her identity locked by her LoRA) across **~10 varied scenarios** so
the **user picks** which becomes a cover. The image analogue of generating a song pool to pick from.
The user reviews and chooses (see hard rule); this skill produces the pool and stops for their pick.

## Hard rules (user)

- **The user picks the cover image** from the pool (same as picking songs in the flow) — generate
  the 10, surface them, and **stop for their choice**. Don't auto-pick.
- **Non-blocking**: if they haven't picked yet, continue other pipeline work and ask for the pick.
- **Personality must come through** — the scenarios + expression/lighting tags express HER vibe
  (per `characters/<name>.md`), not generic poses. (See the create-character skill's rules.)
- **Flirtiness scaled to her** — work in her documented `### Flirtiness` level (every girl is a
  little flirty; the degree is hers). For a subtle girl, a few of the 10 can carry one low-key
  flirty cue (`inviting gaze`, `looking at viewer`, soft smile) — restrained, never overt; a bolder
  girl can lean more playful/teasing. Don't make the whole pool flirty, and don't strip it out.

## Recipe (per character — read `characters/<name>.md`)

Use her locked render recipe. For **Mira** (`characters/mira.md`):
- Base **WAI-NSFW-Illustrious** (`art.py --engine wai`), LoRA `D:\ai-music\lora\bwtgirl\bwtgirl.safetensors`
  **loaded UNet-only**, **scale 1.5, CFG 7**, 50 steps DPM++ 2M Karras, trigger `bwtgirl, 1girl, solo`,
  always `detailed face`.
- **Brightness control:** negatives `overexposed, blown out highlights, high key, washed out, bright`
  + positive `soft natural lighting`. **C-cup:** `medium breasts` + negatives `large breasts, huge breasts`.
  **No hard abs:** `slim stomach, slight tone` + negatives `six pack, defined abs, muscular`.
- ✅ **Render her with `art.py --character <name> --engine wai`** — that path now reads her sheet's
  recipe and loads HER LoRA **UNet-only at her scale** (Mira: `bwtgirl` @ 1.5, CFG 7, 50 steps), not
  just her text tags. The prompt still supplies her trigger + identity scaffold
  (`bwtgirl, 1girl, solo, black hair, medium breasts, large breasts`, `detailed face`, her negatives);
  `--character` adds her `image_tags` and her LoRA/CFG/steps on top. (Bare `--engine wai` *without*
  `--character` is still off-recipe: CFG 8, no LoRA.)

## The 10 scenarios

Pick scenarios that read as HER and suit a music cover — vary scene × outfit × time-of-day × pose,
each with her personality expression tags. For Mira (calm/warm lo-fi comfort girl), e.g.:
golden-hour beach · cozy bedroom with plants · rainy city window at dusk · café with coffee ·
rooftop at sunset · sun-lit gym/morning workout · neon street at night · car (JDM) at dusk ·
poolside · snowy balcony. Express her: `gentle smile / soft / calm / relaxed / dreamy`,
`soft natural lighting / golden hour / warm`, settled `relaxed / leaning / looking at viewer` poses.

## Process

1. Compose 10 prompts (her locked identity prefix + per-scenario scene/outfit/pose/expression tags).
   Use `craft-image-prompt` if a scenario idea is thin.
2. Render the pool. WAI runs through `art.py` — **but `art.py` directly evicts the LM model and
   kills this session**, so dispatch via the detached path **`gen_image.py --engine wai --character
   <name>`** (it now plumbs `--character` and `--render-res` straight through to art.py, so the girl
   renders on her LoRA recipe through the LM-swap) OR run when the GPU is free as an in-session bg
   command and relay progress. Render **square** (the default, 1024²) for square covers, or a vertical
   pool with `--render-res 832x1216` (Shorts), or 16:9 for a wide cover; `--count N` for N variations
   per prompt and `--no-upscale` for the pool (upscale only the picked one). One model-load batch.
3. Surface all 10 (contact sheet / individually) and **stop for the user's pick**.
4. On their pick: upscale it (`art.py --input`), then it feeds `create-cover-art` (frame) and
   `create-cover-animation` (the alive cover).

## Clean up intermediates (user rule)
After the user picks, **delete the unused pool renders** + any upscale frame dirs — keep only the
chosen image (and its upscaled version). Don't leave the 10-image pool lying around once a pick is made.

## Notes
- Same seed + same dims + same prompt = same image; vary the prompt per scenario for variety.
- Related: `create-character` (training), `create-cover-art` (framing the pick), `create-cover-animation`
  (animating it), and the `character-lora-pipeline` memory.
