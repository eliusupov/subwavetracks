---
name: create-character
description: Create a NEW recurring cover girl end-to-end — name, personality, dataset, and her own WAI/Illustrious LoRA so she renders consistently. Use to add a character girl. NOT one-off stills (create-cover-art); NOT genre LoRAs (new-genre).
disable-model-invocation: false
---

# Create a character (personality + trained LoRA)

Adds a **recurring character girl**: a named anime girl with a **distinct, documented
personality**, backed by a **trained per-character LoRA** so she renders *as herself* in any
pose/scene/outfit. All local on the RTX 4080 (16 GB). This is the image analogue of the
`new-genre` skill.

**Full process + every gotcha lives in [`docs/characters/CHARACTER_PLAYBOOK.md`](../../../docs/characters/CHARACTER_PLAYBOOK.md). Read it before starting.**
Per-girl character sheets live in `docs/characters/<name>.md` (template: `docs/characters/mira.md`).

## Hard rules (user)

1. **Personality FIRST, then photos.** Define name + personality + appearance + "how it shows
   in photos" BEFORE generating the dataset — the personality shapes the dataset so the LoRA
   learns her *vibe*, not just a face. (Mira was built backwards — dataset first, personality
   inferred after — don't repeat that.)
2. **Every girl gets a name and a distinct personality**, documented in `docs/characters/<name>.md`.
   The girl also **names the cover series**: the retro frame's left-edge vertical tagline is
   `<GIRL> SOUND SERIES` (e.g. `MIRA SOUND SERIES`), passed via `cover_art.py --tagline`
   (default stays the generic constant; set it per cover to the active girl).
   - **A girl MAY have two names — a stage/brand name + a real name.** When she does, use the gap
     as a built-in, **SUBTLE stage-vs-real contrast** — the difference is her *guard / how open she
     is*, **not** a personality flip (keep both selves the same temperament; never bubbly-on-stage /
     ice-cold-off). The **stage name is the channel-facing brand** (cover tagline, hashtags, the
     `name` field used in copy + DJ voice) and the **file name** (`docs/characters/<stage>.md`,
     `--character <stage>`); the **real name** adds backstory/depth and can be the *source* of a core
     trait. (**Kira Vale** = stage / **Nadia** = real, Russian — on the decks the guard's down
     (magnetic Kira), off it the wall's up (reserved Nadia); see `docs/characters/kira.md`.)
3. **The personality must come through in the photos** — encode it in the prompt's expression /
   pose / setting / lighting tags, every render (not just at training). **Wire this in via the
   sheet, not code:** her `docs/characters/<name>.md` carries a fenced ```yaml **character-profile
   block** (single source of truth) with an `image_tags` field; `art.py --character <name>` pulls
   it live (`src/music_channel/characters.py`) and appends it to every prompt. **No tag string
   lives in `art.py`** — edit the sheet and renders update. Keep `image_tags` **short (~5–6) &
   scene-agnostic** (the `wai` engine is SDXL → **77-token CLIP limit**; tags ride on top of
   identity+scene, so a long/scene-specific set truncates or fights the scene — put scene-specific
   tags in the per-render prompt). **Images only** — this never touches music generation.
4. **Every girl needs a documented reason WHY she likes / makes mixes in her genre.** A character
   isn't just a face — she's the channel's DJ for a sound, so the sheet must answer "why this
   genre?" in a way that's consistent with her personality. The reason can be anything (a secret,
   a backstory, a mood, a habit) as long as it's plausible and doesn't contradict her temperament
   — even when the genre seems off-fit at first glance, give it a reason that reconciles the two.
   Frame the genre as **how she expresses herself** — making mixes is her outlet, the music is
   her personality made audible, not a hobby bolted on. (Mira: liquid DnB = "lo-fi with a
   heartbeat" — the emotion her calm surface usually holds down, finally allowed to move; a Mira
   mix is her saying the thing she won't say out loud. See `docs/characters/mira.md` → "Why she
   likes DnB".)
5. **Every girl needs documented hobbies and everyday life texture — she's a person, not a mood
   board.** The sheet must include two things under `### Pastimes` in the Personality section:
   - **1–2 real hobbies** she actively does (not just aesthetic synonyms of her image tags).
   - **A few everyday preferences / routines** that make her feel lived-in (how she spends a
     Sunday, what she eats, where she sits alone).
   Both must be *derived from her personality* — consistent with who she already is, not bolted
   on. Avoid generic-cozy filler ("she likes sunsets"). The test: would a real person with her
   temperament plausibly do this? (Mira: film photography + vinyl collecting — both private and
   analog, matching her introspective, unhurried nature.) Use `docs/characters/mira.md → Pastimes` as
   the format template.
6. **Every girl's wardrobe is documented in three distinct looks** — home, going out, and social
   occasions. Write all three under `### Wardrobe` in her sheet (right after `### Pastimes`). Each
   look must be:
   - Derived from her personality (not generic or bolted-on).
   - Effortlessly sexy in a way consistent with her character — never flashy or performed; the
     sexiness comes from her confidence and silhouette, not from the outfit's intention.
   - Described with **specific prompt tags** so renders can draw from it directly.
   Include variants per look where the scene calls for it (e.g. lazy morning vs. post-run at
   home; cooler weather vs. summer going out). Use `docs/characters/mira.md → Wardrobe` as the
   format template.
7. **The personality must come through in written copy too** — via the **same profile block**,
   not code. The character-profile block carries a `dj_voice` field (+ `name`); when a character
   is the channel's DJ voice, the driving agent reads `dj_voice` + `name` from her sheet and writes
   the description in that voice, passed via `metadata.py --blurb-file`. The voice must be derived from her documented
   personality — specific adjectives, NOT generic ("slightly mysterious" ≠ Mira; her actual voice
   is "calm, warm, grounded, soft-spoken, quietly confident, mellow, a little introspective —
   sounds like a close friend sharing something she loves, never dramatic, flashy or mysterious").
   Do NOT reuse one girl's voice for another; each gets her own `dj_voice`. Edit the sheet and the
   description voice updates — no voice string is hardcoded in code, the agent reads it live.
8. **Every girl gets her own hashtags — the girls ARE the brand.** This is how the channel is
   different from every other AI-music channel: each volume is fronted by a recurring named girl,
   so her hashtags brand the video to *her*. The profile block carries a `hashtags` field that
   `metadata.py --character <name>` prepends **ahead of** the genre tags (they lead the list and
   survive the 12-tag cap). Two parts:
   - **Brand pair (always):** `<slug>` + `<slug>smix` — her name and her series (Mira →
     `mira, mirasmix` → `#mira #mirasmix`).
   - **Personality-fit tags (think these up per girl):** a few extra hashtags that match HER
     vibe/genre, not generic channel tags — they should read as *her* taste. (Mira, the calm
     lo-fi "comfort girl" who makes liquid DnB, fits things like `#cozyvibes`, `#latenightdnb`,
     `#chillbeats`, `#dreamy`.) Derive them from the personality you just wrote, the same way
     `dj_voice` and `image_tags` are derived.
   - **slug rule:** lowercase, alphanumeric only — no apostrophes/spaces (YouTube truncates a
     hashtag at the first non-alphanumeric char, so "Mira's Mix" must be `mirasmix`).
9. **Lock & SAVE the tuned render recipe — mandatory.** Once validation settles her LoRA
   **scale** and **CFG** (+ steps/sampler, trigger, UNet-only load), you MUST write them into her
   `docs/characters/<name>.md` **locked recipe table** AND the `docs/characters/README.md` row, in Mira's
   format. The recipe is per-character and load-bearing — it differs per girl, and an un-saved
   recipe is a lost recipe (you'll re-tune from scratch). Also record there that
   `art.py --engine wai` is **off-recipe** (hardcodes CFG 8, loads no LoRA) so future renders use
   her sheet's recipe, not bare `--engine wai`.
10. **Every girl is a little flirty — but SCALED to her personality (some more, some less).** The
    girls are an attractive draw; that's the brand. So each girl carries flirtiness, but the
    **degree and flavor are derived from her temperament**, never bolted on uniformly. Document a
    `### Flirtiness` subsection in her sheet: her **level** (subtle / moderate / overt) and **how it
    shows** across (a) photos — expression/gaze/pose tags, (b) motion — winks/glances, (c)
    copy/captions — tone. A calm "comfort" girl is **subtly, warmly alluring** ("never trying," a
    soft knowing smile, gaze held a beat, the occasional flirty wink) — NOT sultry/explicit; a
    bolder girl can be overtly playful/teasing — and if it fits her, **she can know she's hot and use
    it, on her terms** (deliberate, in command, never desperate — Kira). **Never push a girl past her
    character to force more flirt.** This dial then flows into every render (`craft-image-prompt`,
    `character-scenarios`), animation (`craft-motion-prompt`), and caption (`caption-character-short`)
    — at HER level. (Mira = subtle/low–moderate; Kira = moderate/uses-it-on-her-terms. See each sheet's
    `### Flirtiness`.)
11. **Document her origin/nationality, where she lives now, and her food** — she's a person from
    somewhere, not a floating mood.
    - **Origin + current location:** where she's *from* and where she lives *now*.
      **Nationality/heritage can be the ROOT of a core trait** (Kira is Russian → her hard, stiff,
      guarded edge) and the relocation/émigré distance is good backstory texture (homesickness, roots).
      Document both; pick a hometown that fits her (Kira: St. Petersburg → Brooklyn). Mira is American.
    - **Food (a `### Food` block under Pastimes):** her **heritage / home cuisine** (comfort +
      nostalgia — often a soft-side *tell*, e.g. cooking it for her few people) AND her **adopted /
      local foods**, both derived from her origin + personality — plus a small **guilty-pleasure soft
      spot** if it fits. (Kira: babushka's pelmeni/borscht/syrniki + American late-night diner food,
      secret pancakes-drowned-in-syrup. Mira, American: cozy homemade, café brunch, baking.) See
      `docs/characters/kira.md → ### Food & home` and `docs/characters/mira.md → Pastimes`.

## The stages (see playbook for detail)

0. **Concept** — name(s) (stage + real if she has both — Rule 2), personality,
   **origin/nationality + where she lives now (Rule 11)**, appearance booru-tag lock, the
   expression/setting/pose tags that express her, **her pastimes** (hobbies + everyday life — Rule 5),
   **her food** (Rule 11), wardrobe (Rule 6) and flirtiness (Rule 10). Write `docs/characters/<name>.md`
   (file under the stage/brand name). Include **height (cm) and measurements (bust/waist/hips cm)**
   under `## Identity / appearance` — derive from her build and a cover precedent (Mira: 166 cm,
   90/60/90; Kira: ~172 cm, 86/61/90 medium bust).
1. **Dataset** — **~100** varied WAI renders, identity locked + personality expressed (faces +
   bodies, varied outfit/scene/pose/angle/expression). **Bigger pool = a stronger LoRA** (user
   2026-06-29; was ~50).
2. **Curate** — cull to **~40–50 best** (consistent face, clean, varied; ~2:1 body:face ≈ ~32 body
   + 16 face).
3. **Caption** — trigger + variable tags, **omit identity tags** (they bake into the trigger).
4. **Train** — kohya `sd-scripts`, SDXL LoRA, **`PYTHONUTF8=1`** (else cp1252 crash).
5. **Validate** — unseen-scene test + LoRA-scale sweep (keeper band 1.0–1.5) + CFG sweep
   (5 soft / 7 balanced / 8 vivid) + brightness control; lock the recipe.
6. **Document** — fill in `docs/characters/<name>.md` (**including the locked render recipe: LoRA
   scale/CFG/steps/sampler/trigger — Hard Rule 7**) + add a row to `docs/characters/README.md`.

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

- Playbook: `docs/characters/CHARACTER_PLAYBOOK.md`
- Per-girl sheet template: `docs/characters/mira.md`
- Test/sweep/validator scripts: `src/music_channel/character_tools/`
- Training launch template: `D:\ai-music\train_bwtgirl.sh`
- Train venv: `D:\ai-music\.venv-sdtrain`; kohya: `D:\ai-music\sd-scripts`
