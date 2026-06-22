# Mira

> The channel's first cover girl (a.k.a. "Girl 2" during development). Trained as LoRA
> **`bwtgirl`**. Personality was **inferred from her photos after the fact** (her dataset was
> built before we had a personality — the one time we did it backwards; see the playbook).

## Character profile — SINGLE SOURCE OF TRUTH (code reads this)

Code pulls these values directly via `src/music_channel/characters.py`, so personality is
managed **here, in one place** — edit a value and every render / description updates:

- `image_tags` → appended to **every** prompt by `art.py --character mira` (her personality on
  every image). Keep it **short (~5–6 tags) & scene-agnostic** — the `wai` engine is SDXL with a
  **77-token CLIP limit**, and these ride on top of identity + scene, so a long or scene-specific
  set gets truncated or fights the scene. Draw from the fuller menu in *"How her personality
  comes through in photos"* below per-render when a scene calls for it.
- `dj_voice` + `name` → the YouTube **description** voice (`lyrics_llm._blurb_system`).
- `hashtags` → her **personal** YouTube hashtags, prepended (ahead of the genre tags) on every
  video she fronts via `metadata.py --character mira`. **The girl is the brand**, so her tags lead
  — `#mira` brands her, `#mirasmix` brands her series. Comma-separated, slug form (lowercase,
  letters/digits only; no `#`, no spaces, no apostrophes — YouTube truncates a hashtag at the
  first non-alphanumeric, so "Mira's Mix" → `mirasmix`). **Every girl gets `<slug>, <slug>smix`.**

**Images + description text only — this never touches music generation.**

```yaml
name: Mira
image_tags: gentle smile, soft expression, calm, serene, dreamy, soft natural lighting
dj_voice: calm, warm and grounded — soft-spoken, quietly confident, mellow and a little introspective; she sounds like a close friend sharing something she loves, never dramatic, flashy or mysterious
hashtags: mira, mirasmix, cozyvibes, latenightdnb, lofivibes, dreamy
```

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

### Why she likes DnB (her genre)

She makes **liquid DnB** mixes. The reason isn't a hidden wild side — it's that **liquid is
just lo-fi with a heartbeat.** Mira loves the warm, dreamy, introspective stuff; she just won't
admit she sometimes wants to *feel* it move instead of float in it. Her steady, soft-spoken
surface holds down more emotion than she shows, and liquid DnB is the one place that emotion
gets to run. *Same warmth she always has — finally allowed to move.* (This is consistent with,
not contrary to, "never loud, flashy, or dramatic": the DnB is private and warm, not a
personality swap.)

**Making mixes is how Mira expresses herself.** The mix is her outlet — the calm, soft-spoken
day-to-day Mira holds more feeling than she lets show, and a liquid DnB mix is where that comes
out. The music isn't a different side of her; it's the same emotion she always carries, turned
up loud enough to hear. A Mira mix is her saying the thing she won't say out loud.

- **Default expressions:** gentle/soft smile, calm, relaxed; soft warm gaze. Occasionally a
  shy or playful beat. Rarely angry, shocked, or intense.
- **Habitats that read as "her":** cozy interiors (plants, soft light), cafes, bedrooms,
  golden-hour beaches, quiet city streets at dusk; also gyms / morning workouts (the active
  streak). Warm, soft, natural light.
- **Style:** casual-sporty by default (hoodies, athleisure, knit sweaters), with the occasional
  elegant turn (sundress, evening gown). Comfortable, never fussy.

### How her personality comes through in photos

> **This is the menu; the always-on subset lives in the `image_tags` profile field above.**
> `art.py --character mira` appends `image_tags` (a short, scene-agnostic distillation of the
> lists below) to every prompt. When a specific scene calls for more (a cozy café, golden hour),
> add those tags to *that* render's prompt — don't put scene-specific tags in `image_tags`, since
> it rides on every render (and the `wai` 77-token CLIP budget keeps it tight). Edit personality
> in **one place** (the profile block above), not here and not in code.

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
