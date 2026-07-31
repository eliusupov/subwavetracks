# Mira

> The channel's first cover girl (a.k.a. "Girl 2" during development). Trained as LoRA
> **`bwtgirl`**. Personality was **inferred from her photos after the fact** (her dataset was
> built before we had a personality — the one time we did it backwards; see the playbook).

## Character profile — SINGLE SOURCE OF TRUTH (code reads this)

Code pulls these values directly via `src/music_channel/characters.py`, so personality is
managed **here, in one place** — edit a value and every render / description updates:

- `image_tags` → PREPENDED to **every** prompt by `art.py --character mira` (prepended, not
  appended: CLIP truncates the tail, so her identity survives and a long scene loses its own tail).
  Hers carries her **identity scaffold** — trigger + hair/eyes/bust + `detailed face` — so the
  per-render `--prompt` is **scene only** and never re-types them (duplicates just burn budget).
  Same shape as Nadia's. Keep it **short & scene-agnostic** — the `wai` engine is SDXL with a
  **77-token CLIP limit**, and these ride on top of identity + scene, so a long or scene-specific
  set gets truncated or fights the scene. Draw from the fuller menu in *"How her personality
  comes through in photos"* below per-render when a scene calls for it.
- `dj_voice` + `name` → the YouTube **description** voice, written by the driving agent from this
  sheet and passed via `metadata.py --blurb-file`.
- `hashtags` → her **personal** YouTube hashtags, prepended (ahead of the genre tags) on every
  video she fronts via `metadata.py --character mira`. **The girl is the brand**, so her tags lead
  — `#mira` brands her, `#mirasmix` brands her series. Comma-separated, slug form (lowercase,
  letters/digits only; no `#`, no spaces, no apostrophes — YouTube truncates a hashtag at the
  first non-alphanumeric, so "Mira's Mix" → `mirasmix`). **Every girl gets `<slug>, <slug>smix`.**
  **Keep these genre-NEUTRAL** (brand + mood only: `cozyvibes, lofivibes, dreamy`) — the *genre*
  supplies its own tags (DnB → dnb tags, City Pop → `citypop`/`シティポップ`…), so a girl who fronts
  more than one genre never carries a wrong-genre tag. (Dropped `latenightdnb` 2026-06-29 for exactly
  this — it leaked onto her City Pop Vol 1.)

**Images + description text only — this never touches music generation.**

```yaml
name: Mira
image_tags: bwtgirl, 1girl, solo, black hair, green eyes, medium breasts, large breasts, detailed face
dj_voice: calm, warm and grounded — soft-spoken, quietly confident, mellow and a little introspective; she sounds like a close friend sharing something she loves, never dramatic, flashy or mysterious
hashtags: mira, mirasmix, cozyvibes, lofivibes, dreamy
lora_path: D:\ai-music\lora\bwtgirl\bwtgirl.safetensors
lora_scale: 1.5
cfg: 7
steps: 50
```

> The `lora_*` / `cfg` / `steps` keys above are her **locked render recipe** — `art.py --character
> mira --engine wai` now reads them and loads her LoRA **UNet-only @ her scale** (not just her text
> tags), so the `--character` path renders her as *herself*. Trigger `bwtgirl` still goes in the
> prompt. (A girl with no `lora_path` = tags-only, the old behavior.)

## Identity / appearance (baked into the `bwtgirl` trigger)

- **Hair:** short black bob with blunt bangs
- **Eyes:** green
- **Skin:** fair
- **Build:** slim, slender, fit — soft athletic, *not* muscular (minimal tone, no hard abs)
- **Bust:** **medium-large — the `medium breasts, large breasts` blend tag** (locked 2026-06-22,
  matches the published Vol 1 cover). The old "C-cup / medium breasts" spec was WRONG — it
  rendered too small vs the shipped cover. ⚠️ **Bra sizes (34C/32D/30C…) do NOT work** in this
  model — 30 test samples were indistinguishable; only danbooru tags (`small/medium/large`) and
  their blend move bust. Do **not** add `large breasts, huge breasts` to the negative (that shrinks
  her below the cover).
- **Height:** 166 cm
- **Measurements:** 90 cm bust / 60 cm waist / 90 cm hips
- **Age read:** mid-20s (~25)
- **Nails:** **always done and painted in ONE solid color** — clean and tidy, a single understated
  tone (warm nude / soft pink, occasionally a warm terracotta or orange tying to her accent colors).
  Always **one color**, never mismatched colors, ombré, French tips, or patterns. Effortless,
  **never** bold nail-art, loud colors, or long talons (same "never trying" rule as her jewelry). She
  keeps her nails done as a quiet bit of self-care. When her hands are in frame (holding
  coffee/camera/records), tag the single color + `painted nails` (e.g. `nude painted nails`).
  **The nail color must fit/complement the outfit** (user, 2026-06-29) — pick a tone that goes with
  the clothes (terracotta with a coral dress, soft pink with pastels, warm nude as the safe default),
  never a color that clashes. Pair the nail tag to the wardrobe color you named in the same prompt.

These are **baked into the trigger** — you do NOT need to tag hair/eyes/build to get them; the
reinforcing tags (`black hair, green eyes`, her bust blend) ride in her `image_tags` scaffold on
every `--character mira` render anyway (see playbook §"identity reinforcement").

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

### Flirtiness — subtle (dial: low–moderate)

Mira is quietly **alluring, never overt**. Her flirtiness is the same *"effortlessly sexy, never
trying"* energy as her wardrobe: a soft knowing smile, holding the viewer's gaze a beat longer than
she needs to, a touch of playful shyness, an occasional slow flirty wink. It's **warm and
inviting**, never crude, performed, or attention-seeking — she draws you in by being comfortable in
herself, not by working for it. It never overrides her calm: she's the comfort girl who *happens* to
be a little flirty, not a flirt.

- **In photos** (sparingly, on top of her calm defaults): `soft smile`, `inviting gaze`,
  `looking at viewer`, occasionally `faint blush`, `coy`, `playful` — keep it restrained; one cue,
  not a stack. Avoid `seductive`, `sultry`, `come hither`, anything overt.
- **In motion:** the slow flirty wink + soft gaze glance (already her cover-idle beats — see
  `create-cover-animation`); nothing more aggressive.
- **In copy/captions:** a warm, gently teasing *closeness* ("come spend the afternoon with me",
  "if you want it") — an invitation, never an explicit come-on or a hard sell.

### Emoji voice

Like her `image_tags`, `dj_voice`, and flirtiness, **her caption emoji is derived from her
personality** — not picked generically. It's **inferred fresh per post** from that post's *specific*
mood (the clip/scene supplies the mood; *she* supplies the choice) — **not a fixed glyph, and NOT a
default 🤍** (it keeps collapsing to the heart; resist that). Always soft and understated,
matching her calm warmth, but **let it actually vary** by mood:
- Warm/intimate, tender, close → 🤍 / 🤎 — use the heart **only** when the moment is genuinely
  intimate, NOT for every warm caption
- Friendly, inviting, soft smile → 😊
- Content, serene, unhurried → 😌
- Late-night / dreamy → 🌙 · cozy morning → ☕ · golden hour → 🌅
Pick the ONE that fits *that* short (usually just one), and **prefer one you didn't use on the last
post**. **Never** loud/hype (🔥 💯 😍 🥵), and avoid scene-literal filler (🌊 / 🏖️ on a beach post reads
generic, not *her*). **Use only proper full-color emoji** — avoid legacy text-style dingbats like
`☺` (U+263A) or `❤` (U+2764 without the variation selector), which render as a small monochrome
outline on YouTube; the modern equivalents (😊, ❤️) render correctly.

### Pastimes

**Hobbies:**
- **Film photography** — shoots on a cheap 35mm. Quiet moments: foggy windows, empty train seats, golden-hour side streets. Not for posting — just for herself. ⚠️ **Do NOT use the camera prop in animatable scenarios (Shorts/idle): the held camera is hard to animate** (Wan distorts the hands/device) — keep photography to stills lore, not motion clips (user, 2026-06-29).
- **Vinyl collecting** — Saturday afternoons in second-hand shops, flipping through crates. Small collection, carefully chosen. She knows what she's looking for before she finds it.
- **Yoga & stretching** — easy flowing morning sessions (by a window or in the park at sunrise), an extension of her run-and-coffee mornings. Calm, mindful, unhurried — and it **animates cleanly** (slow whole-body flow = the I2V sweet spot), so it's a go-to for Shorts (added 2026-06-29 as an animation-friendly hobby).

**How she spends her time:**
- Slow Sunday mornings with coffee and zero plans — her favourite kind
- Cooking a proper meal while a playlist runs; she loses track of time
- Walking quiet neighborhoods with headphones in, no destination
- Sitting alone in a low-key café for two hours without feeling weird about it
- Rainy afternoons with a book (fiction; nothing self-help)

**Favorite colors:** warm **orange** and **yellow** — her go-to accent colors (a yellow throw /
mug / lamp, warm accents). Use them for **props and accents**, not her whole wardrobe (clothing
still needs an explicit color in-prompt to beat the LoRA's green default).

### Wardrobe

Three distinct looks — all effortlessly sexy in a way that fits her personality. She's never trying.

**At home**
Cropped fitted hoodie or a plain cropped tee (cream, warm grey, or soft sage) + high-waisted biker shorts or soft cotton short shorts. Bare midriff. Bare feet. The look is "just got back from a run and never changed." Her body does the rest — she's not thinking about it.

*Lazy morning variant:* Oversized button-down shirt, barely buttoned or slipping off one shoulder, worn over briefs or short shorts. Loose. Hair down or in a low bun. The least intentional she ever looks, somehow the most striking.

*Prompt tags:* `crop hoodie, biker shorts, midriff, bare legs, bare feet` / `open shirt, off shoulder, bare legs, loose hair`

**Going out** (café, record shops, film walks, neighborhood wander)
High-waisted dark slim jeans — fitted through the hip and thigh — paired with a fitted ribbed tank or scoop-neck tee tucked in. Simple white canvas low-tops or clean leather sneakers. Small crossbody bag. Optionally an open overshirt or light jacket draped over one shoulder, half-worn. She looks good and she's already thinking about something else.

*Cooler weather:* Fitted mock-neck or turtleneck (warm beige, dusty olive) tucked into the same jeans. Soft structured coat over it. Same shoes.

*Prompt tags:* `fitted jeans, ribbed tank top, canvas sneakers, crossbody bag` / `turtleneck, high-waisted jeans, coat`

**Social occasions** (parties, evenings out, anything where people get dressed)
A fitted ribbed knit mini dress in a muted solid — dusty rose, warm ivory, sage green, or deep midnight blue. Thin straps or short sleeves. Form-hugging. The sexiness is in the silhouette — tasteful cleavage is fine (still YouTube-SFW), no statement pieces. Strappy low heels or strap sandals. Small gold earrings. Hair down, slightly undone.

*Elevated variant:* Fitted satin or silk-look slip top (thin straps) + high-waisted wide-leg tailored trousers in a tonal shade. Strap heels. Looks expensive, takes no effort.

*Prompt tags:* `ribbed mini dress, thin straps, form-fitting, bare arms, strappy heels` / `slip top, wide-leg trousers, heels, evening`

**Accessories / jewelry** — *minimal, warm-metal, understated; the same "never trying" rule.* Small **gold** only. Everyday (at home / going out): tiny gold stud earrings or small gold huggie hoops, barely-there — optionally a thin gold chain. Social: small gold hoops or a delicate gold drop (the "small gold earrings" above), small gold earrings. Hair down or undone lets them peek through. **Never** silver-heavy, costume, statement pieces, or chandelier/dangly/oversized hoops or stacked piercings — those read as "trying."

*Prompt tags:* `small gold stud earrings` / `small gold hoop earrings, thin gold necklace` / `delicate gold drop earrings`

---

- **Default expressions:** gentle/soft smile, calm, relaxed; soft warm gaze. Occasionally a
  shy or playful beat. Rarely angry, shocked, or intense.
- **Habitats that read as "her":** cozy interiors (plants, soft light), cafes, bedrooms,
  golden-hour beaches, quiet city streets at dusk; also gyms / morning workouts (the active
  streak). Warm, soft, natural light.

### How her personality comes through in photos

> **This is the menu; it goes in the PER-RENDER prompt.** Her `image_tags` carries **identity only**
> (trigger + hair/eyes/bust + `detailed face`), prepended by `art.py --character mira` to every
> prompt — mood/setting/pose come from the lists below, picked per scene and typed into that
> render's `--prompt`. Don't put scene-specific tags in `image_tags` (it rides on every render, and
> the `wai` 77-token CLIP budget keeps it tight). Edit identity in **one place** (the profile block
> above), not here and not in code.

Express the personality in the prompt — don't rely on the LoRA alone:

- **Mood/expression tags:** `gentle smile`, `soft expression`, `calm`, `relaxed`, `serene`,
  `dreamy`, occasionally `shy smile` / `playful`, and a **subtle** flirty beat (`inviting gaze`,
  `looking at viewer`, `coy`, rare `faint blush`) — see `### Flirtiness`, keep it low-key, one cue
  not a stack. Avoid `angry`, `shouting`, `dramatic`, and overt come-ons (`seductive`, `sultry`).
- **Setting/lighting tags:** `soft natural lighting`, `golden hour`, `cozy`, `warm light`,
  `lo-fi aesthetic`. Calm, warm scenes over harsh/chaotic ones.
- **Pose tags:** `relaxed`, `sitting`, `leaning`, `looking at viewer` — settled, unhurried
  body language over high-action.

## Render recipe (locked + validated 2026-06-22)

| Setting | Value |
| ------- | ----- |
| Base model | WAI-NSFW-Illustrious-SDXL (`stablediffusionapi/wai-nsfw-illustrious-sdxl`) |
| LoRA | `D:\ai-music\lora\bwtgirl\bwtgirl.safetensors` — **load UNet-only** (see playbook gotcha) |
| LoRA scale | **1.5** (default, set 2026-06-29; sweet spot 1.0–1.5; locks identity hard ≥1.4 — note the green pull is stronger at 1.5, so always green-ban via `--negative`; frying starts ~2.0) |
| CFG | **7** (5 = soft/cinematic, 7 = balanced, 8 = vivid, 9+ over-saturates) |
| Steps / sampler | 50, DPM++ 2M Karras (`use_karras_sigmas=True`) |
| Trigger | `bwtgirl` (+ `1girl, solo`) |
| Cover tagline | **`MIRA SOUND SERIES`** (the girl names the series — `cover_art.py --tagline`) |

> ✅ **Render Mira with `art.py --character mira --engine wai`** — that path reads her recipe above
> and loads her `bwtgirl` LoRA **UNet-only @ her `lora_scale` (1.5)** at **CFG 7 / 50 steps**, so she renders as
> herself. From Claude Code, dispatch it through the detached LM-swap:
> `gen_image.py --engine wai --character mira [--render-res 832x1216] [--count N]`. Her trigger +
> identity scaffold now come from `image_tags` (prepended automatically) — **do NOT re-type them in
> `--prompt`**; the prompt is scene only. Her negatives are still passed per render via `--negative`.
> ⚠️ **Bare `art.py --engine wai` *without* `--character`** is off-recipe — it hardcodes **CFG 8**,
> loads **no LoRA**, and gets **no scaffold**, so that path must still type the identity by hand.

⚠️ **Pending re-validation (2026-07-31):** the scaffold move is a doc/data change made without a
render. Her locked recipe is unchanged (LoRA 1.5 / CFG 7 / 50 steps) but the exact prompt every
render receives now differs slightly (`solo` + `green eyes` are always-on, identity sits at the
prompt HEAD instead of mid-prompt). **Re-validate against a candidate pool before the next volume
ships.**

**Prompt scaffold:**
```
auto-prepended: masterpiece, best quality, very aesthetic, absurdres,   (art.py, ~10 tok)
                bwtgirl, 1girl, solo, black hair, green eyes,
                medium breasts, large breasts, detailed face            (her image_tags, ~21 tok)
--prompt:       soft natural lighting, <personality mood tags>, <outfit>, <scene>, <pose>
negative: overexposed, blown out highlights, high key, washed out, bright,
          child, loli, underage, baby face, chibi, multicolored hair, colored hair streaks,
          six pack, defined abs, muscular, lowres, bad anatomy, worst quality
```
- **YouTube-safe SFW is now CODE-ENFORCED, not just here.** `art.py` front-loads `NEGATIVE_SFW`
  (`nsfw, child, loli` — kept short so it survives CLIP's 77-token cap) into **every wai render** —
  WAI is NSFW-trained and renders topless from a tame prompt without it (`docs/ENGINE_NOTES.md` § WAI). This
  scaffold's negative is documentation; the SFW block is automatic. Wardrobe still matters: avoid
  "open shirt / off-shoulder button-down" (reads as undress even with the SFW negative) — use a
  closed cozy layer, color named.
**CLIP token budget (WAI/SDXL):** CLIP truncates at 77 tokens (BOS + **75 content** + EOS). With
`--character mira --engine wai` the pipeline prepends the quality prefix (**11** real CLIP tokens)
and her `image_tags` scaffold (**24**, incl. the joining comma), so the `--prompt` arg gets
**~40 tokens for SCENE ONLY** (75 − 11 − 24; measured with `CLIPTokenizer`, not a word count).
That is ~the same scene budget as before — the identity tokens didn't grow, they moved out of
`--prompt` into `image_tags` (only `green eyes` is new, ≈3 tokens) — and a typical scenario
(mood + outfit-with-colors + setting/pose ≈ 32 measured) fits. `art.py` prints the exact count
(`[art][wai] prompt: N/77 tokens`) on every render — trust it over this estimate. Count method:
each word + each comma = 1 token (approximate; BPE may split rare words).
- **`detailed face` is in her `image_tags`** — don't re-type it in `--prompt`.
- **Bust = `medium breasts, large breasts` blend (positive)** — her locked canonical size, **carried
  by `image_tags`**. Do NOT put any breast tag in the negative (it shrinks her below the published
  cover). Bra-size tags (34C etc.) are a non-knob in this model — don't use them.
- **`black hair` / `green eyes`** lock hair + eye color (also baked into the trigger; the explicit
  tags reinforce them) — **carried by `image_tags`**, don't re-type.
- **Always specify clothing COLOR** — the `bwtgirl` LoRA strongly **defaults clothes to green/teal**
  (left unspecified, almost every render comes back green). Name the color explicitly in the prompt
  (e.g. `white cropped tee`, `dusty rose mini dress`, `dark slim jeans`) to override it. Pick a color
  that contrasts the scene's palette — on a vaporwave pink/cyan background, a green tee both fights the
  brand colors *and* is the un-chosen default.
- **Brightness control:** the `overexposed, blown out highlights, high key, washed out, bright`
  negatives + `soft natural lighting` + CFG 7 keep WAI/high-scale from blowing out highlights.

## Dataset / training

- Dataset: `D:\ai-music\lora_girl2\train\10_bwtgirl\` (24 imgs = 16 body + 8 face closeups, 10
  repeats). Full 49-image pool backup: `output\lora_girl2\pool\`.
- Trained with kohya `sd-scripts` (`D:\ai-music\sd-scripts`, venv `D:\ai-music\.venv-sdtrain`),
  launch script `D:\ai-music\train_bwtgirl.sh`. ~960 steps, ~30 min on the 4080.
- Checkpoints: `D:\ai-music\lora\bwtgirl\bwtgirl-0000{02,04,06}.safetensors` + final
  `bwtgirl.safetensors`.
