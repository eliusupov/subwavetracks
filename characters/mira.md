# Mira

> The channel's first cover girl (a.k.a. "Girl 2" during development). Trained as LoRA
> **`bwtgirl`**. Personality was **inferred from her photos after the fact** (her dataset was
> built before we had a personality — the one time we did it backwards; see the playbook).

## Identity / appearance (baked into the `bwtgirl` trigger)

- **Hair:** short black bob with blunt bangs
- **Eyes:** green
- **Skin:** fair
- **Build:** slim, slender, fit — soft athletic, *not* muscular (minimal tone, no hard abs)
- **Bust:** medium / C-cup is her standard (the LoRA leans fuller, so pin it — see recipe)
- **Age read:** mid-20s (~25)

These are **baked into the trigger** — you do NOT need to tag hair/eyes/build to get them
(though adding `black hair, green eyes` reinforces identity and lets you use a lower LoRA
scale; see playbook §"identity reinforcement").

## Personality

**Calm, warm, grounded — the "comfort" girl.** Mira is easy-going and quietly confident: a
soft-spoken homebody with an active streak. Mornings are a run then coffee and lo-fi; evenings
are cozy and a little dreamy. She's emotionally steady, approachable, and gives off a mellow,
reassuring vibe — never loud, flashy, or dramatic. A touch introspective. She fits the SUB
WAVE TRACKS chill/lo-fi mood perfectly: she *is* the soundtrack's mood made visible.

- **Default expressions:** gentle/soft smile, calm, relaxed; soft warm gaze. Occasionally a
  shy or playful beat. Rarely angry, shocked, or intense.
- **Habitats that read as "her":** cozy interiors (plants, soft light), cafes, bedrooms,
  golden-hour beaches, quiet city streets at dusk; also gyms / morning workouts (the active
  streak). Warm, soft, natural light.
- **Style:** casual-sporty by default (hoodies, athleisure, knit sweaters), with the occasional
  elegant turn (sundress, evening gown). Comfortable, never fussy.

### How her personality comes through in photos

Express the personality in the prompt — don't rely on the LoRA alone:

- **Mood/expression tags:** `gentle smile`, `soft expression`, `calm`, `relaxed`, `serene`,
  `dreamy`, occasionally `shy smile` / `playful`. Avoid `angry`, `shouting`, `dramatic`.
- **Setting/lighting tags:** `soft natural lighting`, `golden hour`, `cozy`, `warm light`,
  `lo-fi aesthetic`. Calm, warm scenes over harsh/chaotic ones.
- **Pose tags:** `relaxed`, `sitting`, `leaning`, `looking at viewer` — settled, unhurried
  body language over high-action.

## Render recipe (locked + validated 2026-06-22)

| Setting | Value |
| ------- | ----- |
| Base model | WAI-NSFW-Illustrious-SDXL (`stablediffusionapi/wai-nsfw-illustrious-sdxl`) |
| LoRA | `D:\ai-music\lora\bwtgirl\bwtgirl.safetensors` — **load UNet-only** (see playbook gotcha) |
| LoRA scale | **1.5** (sweet spot 1.0–1.5; identity locks reliably ≥1.4; frying starts ~2.0) |
| CFG | **7** (5 = soft/cinematic, 7 = balanced, 8 = vivid, 9+ over-saturates) |
| Steps / sampler | 50, DPM++ 2M Karras (`use_karras_sigmas=True`) |
| Trigger | `bwtgirl` (+ `1girl, solo`) |
| Cover tagline | **`MIRA SOUND SERIES`** (the girl names the series — `cover_art.py --tagline`) |

**Prompt scaffold:**
```
positive: masterpiece, best quality, very aesthetic, absurdres, soft natural lighting,
          bwtgirl, 1girl, solo, <personality mood tags>, <outfit>, <scene>, <pose>, detailed face
negative: medium breasts? -> keep her C-cup by adding: large breasts, huge breasts
          overexposed, blown out highlights, high key, washed out, bright,
          child, loli, underage, baby face, chibi, multicolored hair, colored hair streaks,
          six pack, defined abs, muscular, lowres, bad anatomy, worst quality
```
- **Always add `detailed face`.**
- **C-cup:** add `medium breasts` (positive) + `large breasts, huge breasts` (negative).
- **Brightness control:** the `overexposed, blown out highlights, high key, washed out, bright`
  negatives + `soft natural lighting` + CFG 7 keep WAI/high-scale from blowing out highlights.

## Dataset / training

- Dataset: `D:\ai-music\lora_girl2\train\10_bwtgirl\` (24 imgs = 16 body + 8 face closeups, 10
  repeats). Full 49-image pool backup: `output\lora_girl2\pool\`.
- Trained with kohya `sd-scripts` (`D:\ai-music\sd-scripts`, venv `D:\ai-music\.venv-sdtrain`),
  launch script `D:\ai-music\train_bwtgirl.sh`. ~960 steps, ~30 min on the 4080.
- Checkpoints: `D:\ai-music\lora\bwtgirl\bwtgirl-0000{02,04,06}.safetensors` + final
  `bwtgirl.safetensors`.
