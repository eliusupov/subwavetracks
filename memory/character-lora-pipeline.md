---
name: character-lora-pipeline
description: "How to create a recurring cover-girl character with her own trained SDXL/WAI LoRA (create-character skill + characters/ playbook); personality-first rule; first girl Mira=bwtgirl @1.0/CFG7 (default lowered from 1.5 2026-06-28, more scene freedom); key gotchas (PYTHONUTF8 train, UNet-only load)"
metadata: 
  node_type: memory
  type: project
  originSessionId: 58c5c7c0-6373-4bad-b43f-a2e008a98cdb
---

The channel now has a **character system**: recurring named cover girls, each with a **distinct
documented personality** AND her own trained **per-character LoRA** (on WAI-NSFW-Illustrious-SDXL)
so she renders consistently as herself in any scene. Image analogue of the music
[[genre-initiator]] / new-genre flow.

- **Skill:** `create-character`. **Docs:** `characters/CHARACTER_PLAYBOOK.md` (full pipeline +
  gotchas), per-girl sheets `characters/<name>.md` (template `characters/mira.md`),
  `characters/README.md` (roster), reusable scripts `characters/_test/`.
- **HARD RULE (user, 2026-06-22):** personality FIRST, then photos — name + personality +
  appearance + "how it shows in photos" defined BEFORE the dataset, because the personality
  shapes the dataset. Every girl gets a name; personality must come through in the renders
  (expression/pose/setting/lighting tags every render). Mira was built backwards (dataset first,
  personality inferred from photos after) — the one exception, don't repeat.
- **HARD RULE (user, 2026-06-22): personality lives ONLY in `characters/<name>.md`; code pulls
  it.** Each sheet has a fenced ```yaml **character-profile block** (`name`, `image_tags`,
  `dj_voice`, `hashtags`) = single source of truth. Loader `src/music_channel/characters.py`
  (stdlib-only, no PyYAML, parses the flat block) feeds: `image_tags` → `art.py --character <name>`
  appends to every IMAGE prompt; `dj_voice`+`name` → YouTube description
  (`lyrics_llm._blurb_system`, active girl = `lyrics_llm.DJ_CHARACTER`); `hashtags` →
  `characters.hashtags()` → `metadata.py --character <name>` prepends them ahead of the genre tags
  (`run_full_flow.py --character <name>` plumbs it through). **No values duplicated in code** — edit
  the sheet, renders + descriptions update. Keep `image_tags` short (~5-6) & scene-agnostic
  (`wai`=SDXL 77-token CLIP limit; tags ride atop identity+scene). **Images + description TEXT only
  — never music generation** (genre profiles/ace15/music.py unaffected). Standard for ALL future girls.
- **BRAND STRATEGY (user, 2026-06-22): the girls ARE the brand — this is the channel's whole
  differentiator from every other AI-music channel.** Each volume is fronted by a recurring named
  girl; great music is the product, the girl is how people find/remember/return. Optimize every
  decision (covers, titles, thumbnails, metadata, animation) for BOTH good music AND the girl
  front-and-center as consistently herself. Captured in CLAUDE.md "Brand focus" section.
- **Per-girl hashtags (user, 2026-06-22):** every girl carries `hashtags: <slug>, <slug>smix` (brand
  pair: name + series, e.g. Mira → `mira, mirasmix` → `#mira #mirasmix`) PLUS a few **personality-fit
  tags** thought up per girl from her vibe/genre (Mira = `cozyvibes, latenightdnb, lofivibes, dreamy`
  — calm lo-fi comfort girl). metadata prepends them so the girl leads the tag list (survives the
  12-tag cap). slug = lowercase alphanumeric only — NO apostrophes/spaces (YouTube truncates a hashtag
  at the first non-alphanumeric char, so "Mira's Mix" must be `mirasmix`). create-character skill +
  CHARACTER_PLAYBOOK now require this for every new girl.
- **Genre reason (user, 2026-06-22):** every girl's sheet must document WHY she likes/makes mixes
  in her genre, framed as *how she expresses herself* (music = personality made audible). Any
  plausible reason that fits her temperament; reconcile off-fit genres. Mira: liquid DnB = "lo-fi
  with a heartbeat" (the emotion her calm surface holds down, finally allowed to move).
- **HARD RULE (user, 2026-06-22): every girl gets a documented wardrobe — three looks: home,
  going out, social occasions** — written under `### Wardrobe` in her sheet (after `### Pastimes`).
  Each look: derived from her personality + effortlessly sexy consistent with her character (never
  flashy/performed) + specific prompt tags for renders. See `characters/mira.md → Wardrobe` as
  template. Mira's three looks: (1) home = crop hoodie/biker shorts or open shirt off-shoulder;
  (2) going out = fitted jeans + ribbed tank/turtleneck + canvas sneakers; (3) social = ribbed
  knit mini dress or slip top + wide-leg trousers + heels.
- **HARD RULE (user, 2026-06-24): every girl is a little flirty — SCALED to her personality**
  (some more, some less; the girls are an attractive draw = the brand). Each sheet documents a
  `### Flirtiness` subsection: her **level** (subtle / moderate / overt) + how it shows in photos
  (expression/gaze/pose tags), motion (winks/glances), and copy/captions (tone). Derived from her
  temperament — a calm "comfort" girl is *subtly, warmly alluring* ("never trying"), NOT
  sultry/explicit; a bolder girl can be overtly playful. **Never push a girl past her character to
  force flirt; never strip it out either.** Flows into `craft-image-prompt`, `character-scenarios`,
  `craft-motion-prompt`, `caption-character-short` — each at HER level. Threaded through CLAUDE.md
  "Brand focus", CHARACTER_PLAYBOOK Stage 0, create-character Hard Rule 10. Mira = subtle/low–moderate
  (soft knowing smile, gaze held a beat, occasional flirty wink); see `characters/mira.md → ### Flirtiness`.
- **HARD RULE (user, 2026-06-22): a girl's tuned render recipe MUST be SAVED to her sheet, and
  READ before any render.** Once validation locks her LoRA **scale** + **CFG** (+
  steps/sampler/trigger/UNet-only), write them into `characters/<name>.md`'s locked recipe table
  AND the `characters/README.md` row (create-character **Hard Rule 7**) — per-character +
  load-bearing; an un-saved recipe gets re-tuned from scratch. **Before rendering/animating/writing
  copy for a girl, READ her sheet first** (now a standing rule in CLAUDE.md "Brand focus"). ⚠️
  `art.py --engine wai` is **OFF-recipe**: hardcodes CFG 8 + loads NO character LoRA (`--character`
  only appends her *text* `image_tags`). Render via the standalone **UNet-only LoRA** pattern —
  `src/music_channel/render_mira_pool.py` (Shorts/cover candidate-pool renderer: WAI + bwtgirl
  UNet-only @ 1.5 / CFG 7 / 50-step DPM++ Karras, vertical 832×1216, detached unload→render→reload
  like [[full-flow-orchestrator]]'s gen_image) or the `characters/_test/` scripts.

**First girl = Mira** (trigger `bwtgirl`): short black bob + blunt bangs, green eyes, slim fit,
**medium-large bust**. LoRA `D:\ai-music\lora\bwtgirl\bwtgirl.safetensors`. **Recipe: scale 1.0
(default, user 2026-06-28; band 1.0–1.5), CFG 7**, WAI base, 50 steps DPM++ 2M Karras, always `detailed face` + `black hair` (locks hair);
brightness negatives (`overexposed, blown out highlights, high key, washed out, bright`) +
`soft natural lighting`.
- **BUST locked 2026-06-22 = `medium breasts, large breasts` blend** in the POSITIVE (matches the
  published Vol 1 cover). The old "C-cup / `medium breasts`" spec was WRONG — rendered too small vs
  the shipped cover. **Put NO breast tag in the negative** (it shrinks her below the cover).
  ⚠️ **Bra-size tags (34C/34D/32C/30C…) are a NON-knob** — 30 samples were indistinguishable
  (Illustrious isn't trained on bra sizes); only danbooru `small/medium/large/huge` + their blend
  move bust. This whole episode is why a **v2 LoRA** (bake the size into the trigger) is the real
  fix — see below.

**Pipeline:** concept/personality → ~50 WAI dataset renders (identity locked + personality
expressed, faces+bodies) → cull to ~20-25 (~16 body + 8 face) → caption (trigger + variable
tags, OMIT identity tags so they bake into trigger) → train kohya `sd-scripts` (venv
`D:\ai-music\.venv-sdtrain`, repo `D:\ai-music\sd-scripts`, launch `D:\ai-music\train_bwtgirl.sh`,
~960 steps/~30min for 24 imgs) → validate (unseen scenes + scale sweep + CFG sweep) → lock recipe.

**GOTCHAS:**
- **Train with `PYTHONUTF8=1`** — kohya's Japanese log labels crash Windows cp1252 stdout
  (`UnicodeEncodeError: charmap`) right after latent caching.
- **Load the LoRA UNet-only** in diffusers — kohya SDXL LoRAs with a trained text encoder throw
  `IndexError` in `get_peft_kwargs`. Filter `lora_unet*` keys; identity is in the UNet, renders great.
- **Scale band 1.0-1.5** (≥2.0 fries); higher within band = more reliable identity, no quality
  cost. Adding explicit `black hair, green eyes` lets a lower scale hold identity.
- **Same photo = same seed + same dims + same prompt.** Aspect change (square↔16:9) re-rolls the
  whole composition; crop or outpaint an existing shot for a 16:9 cover, don't re-render.
- **ALWAYS specify EVERY color, incl. accessories (user, 2026-06-28).** The `bwtgirl` LoRA strongly
  **defaults clothes AND accessories (e.g. headphones) to green/teal** — left unspecified, nearly
  every render comes back green. Name the color explicitly in the prompt (e.g. `white cropped tee`,
  `dusty rose mini dress`, `white headphones`), picking one that contrasts the scene palette (on
  vaporwave pink/cyan, green both fights the brand colors and is the un-chosen default), AND add the
  green variant to negatives (`green headphones`) for stubborn accessories. Now in `characters/mira.md`
  prompt-scaffold notes. May generalize to other girls' LoRAs.
- Run gen as in-session background ([[run-generation-in-session-background]]); kill biggest
  python.exe to free GPU. Real-ESRGAN x4 via `art.py --input <png> --out <png>`.

Related: [[image-gen-model-upgrade]], [[auto-cover-qc-pipeline]], [[lmstudio-gpu-management]].
