---
name: character-scenarios
description: Render a trained character girl across a few scenarios (4 candidates each) via her LoRA, to pick a video cover. Use for cover candidates of a recurring character. NOT training a new character (create-character); NOT a random girl (create-cover-art).
disable-model-invocation: false
---

# Generate a character across scenarios (cover candidate pool)

Renders a recurring character (her identity locked by her LoRA) across **a few character-true
scenarios, 4 candidates each**, so the **user picks** which becomes a cover. The image analogue of
generating a song pool to pick from. The user reviews and chooses (see hard rule); this skill produces
the pool and stops for their pick.

## Hard rules (user)

- **4 candidates per scenario** (user 2026-06-29, reduced from ~10-scenarios-×-1): render `--count 4`
  per scenario, pick the best of the 4; re-roll a fresh 4 only if none fit. Cheaper/faster than a big
  pool; applies to BOTH cover-hero and Shorts-hero scenarios. See `docs/cover/docs/COVER_STILL_FLOW.md`.
- **The user picks the cover image** from the pool (same as picking songs in the flow) — surface the
  candidates and **stop for their choice**. Don't auto-pick.
- **Non-blocking**: if they haven't picked yet, continue other pipeline work and ask for the pick.
- **Personality must come through — use her EXACT documented tags, don't paraphrase.** READ
  `docs/characters/<name>.md` first; pull mood/expression, setting/lighting, and pose tags **verbatim** from
  her `### How her personality comes through in photos` menu + her `### Flirtiness` block. Don't invent
  generic synonyms (e.g. Nadia's flirty beat = her documented `alluring gaze, slight smile, looking at
  viewer`, NOT an invented `confident alluring gaze`). Her **default expression** is her sheet's default
  (Nadia = soft/gentle); her cool/confident edge is **opt-in only**. The tags are tuned to her LoRA —
  they're what makes it read as *her*.
- **Flirtiness scaled to her** — work in her documented `### Flirtiness` level (every girl is a
  little flirty; the degree is hers). For a subtle girl, a scenario can carry one low-key flirty cue
  (`inviting gaze`, `looking at viewer`, soft smile) — restrained, never overt; a bolder girl can lean
  more playful/teasing. Don't make the whole pool flirty, and don't strip it out.

## Recipe (per character — read `docs/characters/<name>.md`)

Use her locked render recipe. For **Mira** (`docs/characters/mira.md`):
- Base **WAI-NSFW-Illustrious** (`art.py --engine wai`), LoRA `D:\ai-music\lora\bwtgirl\bwtgirl.safetensors`
  **loaded UNet-only**, **scale 1.5 (her sheet's `lora_scale`, set 2026-06-29; band 1.0–1.5 — green
  pull is stronger at 1.5, so always green-ban via `--negative`), CFG 7**, 50 steps DPM++ 2M Karras.
  Her trigger `bwtgirl, 1girl, solo` + `detailed face` come from her `image_tags` (auto-prepended).
- **Brightness control:** negatives `overexposed, blown out highlights, high key, washed out, bright`
  + positive `soft natural lighting`. **Bust (locked 2026-06-22):** `medium breasts, large breasts` blend in the POSITIVE — put NO breast tag in the negative (it shrinks her below the shipped cover).
  **No hard abs:** `slim stomach, slight tone` + negatives `six pack, defined abs, muscular`.
- ✅ **Render her with `gen_image.py --character <name> --engine wai`** (the detached
  unload/generate/reload dispatch — CLAUDE.md; it runs `art.py --character` underneath) — that path
  reads her sheet's recipe and loads HER LoRA **UNet-only at her `lora_scale`** (Mira: `bwtgirl` @
  1.5, CFG 7, 50 steps), not
  just her text tags. **`--character` PREPENDS her `image_tags` identity scaffold** (Mira:
  `bwtgirl, 1girl, solo, black hair, green eyes, medium breasts, large breasts, detailed face`;
  Nadia: `nvgirl, auburn hair, russian braid, teal green eyes, …`) plus her LoRA/CFG/steps — so your
  `--prompt` is **SCENE ONLY**: don't re-type her trigger/hair/eyes/bust/`detailed face`, duplicates
  just burn the 77-token CLIP budget. Her negatives still go on `--negative`. (Bare `--engine wai`
  *without* `--character` is off-recipe: CFG 8, no LoRA, no scaffold — that path types identity by hand.)

## The scenarios

**Optionally, hand scenario ideation to the `scenario-scout` agent first** — it reads her sheet,
researches real-world scenario ideas online, and returns 1 cover + 3 Shorts briefs (setting, wardrobe
occasion, personality tie-in, the one focal motion for animation) already bounded by YouTube-safety and
Wan's animation-capacity limits. Use it especially when picking scenarios by hand keeps landing on the
same few tropes, or when a scenario keeps fighting the model (wardrobe/pose drift) and needs replacing
with something fresh rather than another reroll of the same concept. Its output is a brief, not a
prompt — you still write the actual render prompt below.

Pick a **few** scenarios that read as HER and suit a music cover — vary scene × outfit × time-of-day ×
pose, each with her personality expression tags — and render **4 candidates each** (`--count 4`). Draw
scenarios from her habitats + hobbies/**work** (per her sheet) — but don't limit it to named hobbies:
an ordinary moment in one of her habitats (making coffee, curled up reading, walking the block) is
just as valid a scenario as a hobby/job one, as long as it reads as her, not the video's genre. For Mira
(calm/warm lo-fi comfort girl), e.g.: golden-hour beach · cozy bedroom with plants · rainy city window
at dusk · café with coffee · rooftop at sunset. Express her: `gentle smile / soft / calm / relaxed /
dreamy`, `soft natural lighting / golden hour / warm`, settled `relaxed / leaning / looking at viewer`
poses.

**Dress each scenario per `docs/WARDROBE_GUIDELINES.md`** — the outfit must fit the occasion, stay
≤3 coherent colors, pair fitted with loose, and name every garment + color + footwear. Her sheet's
per-occasion `### Wardrobe` is the default starting point, not a hard floor — to keep outfits varied
across volumes, WebSearch for real-world outfit ideas for the occasion (e.g. "cozy at-home outfit
ideas", "rooftop night outfit ideas") and pull in a garment that isn't literally on her table as long
as it still **somewhat fits her** (same rough silhouette/formality/vibe + her palette, nothing her
sheet explicitly rules out). Her sheet sets the palette/vibe; `WARDROBE_GUIDELINES.md` sets the
combination rules (color count, proportion, fit).

**If the pose is back-facing or three-quarter-from-behind (or a reflection will show her back),
check her sheet for a back-view-only body tag and add it for THAT scenario only** — e.g. Nadia's
`perky ass` / `bubble butt` is explicitly back-view-only (not in her default scaffold, since as an
always-on tag it forces the butt into every frame including front shots — see her sheet's Identity
section). Forgetting it on a genuinely back-facing scenario under-renders a feature her sheet says
should read there; adding it to a front-facing scenario over-renders it. Check the pose, not just the
scenario name.

**Mirrors/glass/reflective surfaces are a coherence risk — QC before picking, or skip them.**
Diffusion models generate a mirror's reflection independently of the actual subject, so it can show a
different pose/angle than her real body (missed 2026-07-02 on a Nadia ballet-studio pick — shipped a
candidate whose mirror reflection didn't match her pose). See the mirror-reflection gate in
`docs/cover/IMAGE_SELECTION_RUBRIC.md`.

## Process

1. Compose the scenario prompts (her locked identity prefix + per-scenario scene/outfit/pose/expression
   tags). Use `craft-image-prompt` if a scenario idea is thin.
2. Render each scenario at **`--count 4`**. WAI runs through `art.py` — **but `art.py` directly evicts
   the LM model and kills this session**, so dispatch via the detached path **`gen_image.py --engine
   wai --character <name>`** (it now plumbs `--character` and `--render-res` straight through to art.py,
   so the girl renders on her LoRA recipe through the LM-swap) OR run when the GPU is free as an
   in-session bg command and relay progress. Render **square** (the default, 1024²) for square covers,
   or a vertical pool with `--render-res 832x1216` (Shorts), or 16:9 for a wide cover; **`--no-upscale`
   for the pool** (upscale only the picked one). Batch all scenarios in ONE model-load via repeated
   `--prompt`/`--out` pairs. **`--out` MUST end in an extension** (`.png`) or PIL fails at save.
3. **QC each candidate against her locked features** (hair/eyes/braid/build) — a hard identity gate
   BEFORE scoring the scene (`.claude/agents/image-validator.md`). Surface the pool and **stop for the
   user's pick**.
4. On their pick: upscale it (`art.py --input`), then it feeds `create-cover-art` (frame) and
   `create-cover-animation` (the alive cover).

## Clean up intermediates (user rule)
After the user picks, **delete the unused pool renders** + any upscale frame dirs — keep only the
chosen image (and its upscaled version). Don't leave the pool lying around once a pick is made.

## Notes
- Same seed + same dims + same prompt = same image; vary the prompt per scenario for variety.
- Related: `create-character` (training), `create-cover-art` (framing the pick), `create-cover-animation`
  (animating it), and `docs/characters/CHARACTER_PLAYBOOK.md`.
