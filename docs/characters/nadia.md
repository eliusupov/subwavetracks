# Nadia

> The channel's **second** cover girl, fronting **progressive / melodic techno**. Built the RIGHT
> way (personality FIRST, then dataset — see the playbook). One name, one person: **Nadia.**
>
> - **Russian** — that's where her hard, stiff, guarded edge comes from. Not a costume, a person.
> - **Origin / home:** from **St. Petersburg, Russia** (cultured, melancholic, white-nights nocturnal);
>   **now lives in Brooklyn, NYC** (Bushwick — the warehouse-techno scene she came for). The émigré
>   distance — far from home, babushka, her roots — feeds the guarded melancholy under the cool.
>
> ✅ **LoRA trained + recipe LOCKED** (2026-06-30). Trained on 177 WAI dataset images
> (`output/test/nadia`), kohya `nvgirl` trigger, ep6 keeper @ **scale 1.0 / CFG 7** UNet-only.
> Validated by epoch sweep (ep4/6/8 equivalent) + a scaffold reval: the bare trigger drifts in
> strong-context scenes (dark leather / neon night → black hair, braid dropped), so her identity
> **scaffold** (`auburn hair, russian braid, teal green eyes`, ordered FIRST in `image_tags` so CLIP
> truncation drops the build-tail, never her identity) reinforces auburn + the braid on every render.
> This is what makes "**always russian braid**" hold.

## Character profile — SINGLE SOURCE OF TRUTH (code reads this)

Code pulls these via `src/music_channel/characters.py` — manage personality **here, one place**:
`image_tags` → appended to every `art.py --character` prompt; `dj_voice` + `name` → the YouTube
**description** voice, written by the driving agent from this sheet and passed via
`metadata.py --blurb-file`; `hashtags` → `metadata.py --character`
prepends them ahead of the genre tags (**the girl is the brand**). Keep `image_tags` **short (~5–6)
& scene-agnostic** (`wai` = SDXL, 77-token CLIP limit). **Keep `hashtags` genre-NEUTRAL** (brand +
mood only) so she can front more than one genre without a wrong-genre tag leaking (the Mira lesson).

**Images + description text only — never music generation.**

```yaml
name: Nadia
image_tags: nvgirl, auburn hair, russian braid, teal green eyes, medium breasts, very fit toned body, 173cm, toned belly
image_negatives: overexposed, washed out, six pack, defined muscles, defined abs, abs, bubbles, green clothes
dj_voice: confident, cool and a little dry — direct and unhurried, clipped where Mira is gushing; guarded and Russian-cool, reserved at first and slow to let you in, but she runs warmer than she seems once she's decided you're worth it; on the decks the wall drops and the warmth comes out
hashtags: nadia, nadiasmix, afterdark, nocturnal, sleek
lora_path: D:\ai-music\lora\nadia\nadia-000006.safetensors
lora_scale: 1.0
cfg: 7
steps: 50
```

> `art.py --character nadia --engine wai` loads her LoRA **UNet-only @ 1.0** and appends her
> `image_tags` scaffold (trigger **`nvgirl`** + `auburn hair, russian braid, teal green eyes`) — renders her
> as _herself_, always braided, no need to type the trigger by hand. Scale 1.0 is the floor of the
> keeper band; bump toward 1.2–1.5 (`--lora-scale`) if a busy scene still pulls her off-identity.
> Cover tagline / series: **`NADIA SOUND SERIES`** (`cover_art.py --tagline`). Only the **ep6**
> keeper (`nadia-000006.safetensors`) is retained; ep2/4/8 pruned after validation (ep8 was equivalent).

## Identity / appearance (will bake into the `nvgirl` trigger)

**Locked features** (exactly as the dataset bakes them — braid in every image):

- **Hair:** **auburn** (darker, brownish ginger — not blonde), worn in a **russian braid**. Cool palette
  girl with warm hair; the braid is her signature.
- **Eyes:** **teal green**
- **Skin:** **fair**
- **Build:** **hourglass figure, very fit, toned** — a strong, lean **ballerina's build** from ballet: real
  fitness with **soft definition** — `flat stomach` (NOT a hard six-pack), `bubble butt`,
  long legs, medium thighs. Feminine, **not** bulky/muscular. **`very fit toned body` + `toned belly` +
  `173cm` are baked into her `image_tags` scaffold** (default on every render); `abs` is in
  `image_negatives` (with `six pack, defined muscles, defined abs`) — suppress ALL visible abs, keep her
  lean/toned not defined (user 2026-07-02).
- **`perky ass` / `bubble butt` = BACK-VIEW tag ONLY** — add it to the _per-render_ prompt only for
  a rear/back-facing shot. **Do NOT put it in the default `image_tags` scaffold**: as an always-on tag it
  forces the butt into every frame, including front-facing shots (contorts the pose). User 2026-07-02.
- **Bust:** **medium — `medium breasts` only** (NOT Mira's medium-large blend). **`medium breasts` is
  baked into her `image_tags` scaffold** so it's appended on EVERY `--character` render by default (like
  Mira) — the dataset alone drifts busty at scale 1.0, so the positive tag holds it. Do **not** add
  `large breasts, huge breasts` to the negative (over-shrinks); positive tag only.
- **Height:** **173 cm** (tall/leggy — taller than Mira)
- **Age read:** late-20s (~27)
- **Nails:** **always solid glossy BLACK, one color** — short-to-almond, clean, never nail-art / ombré /
  French / patterns / loud colors. Black is _her_ signature. When hands are in frame, tag
  `black painted nails`.

Locked dataset identity string (what the LoRA bakes):
`1girl, auburn hair, russian braid, teal green eyes, fair skin, medium breasts, hourglass figure,
very fit, toned, flat stomach, soft abs, bubble butt, long legs, medium thighs, 173cm`

## Personality

**Confident, strong, tough — and quietly approachable.** Nadia is self-possessed and unbothered: she
doesn't shy from anyone and never laughs _at_ anyone — she's inviting and comfortable in her own skin.
But she's **hard** — stiff, guarded, Russian-cool — so she's **hard to like at first** and **grows on
people**. Not warm on contact; warm once you've earned it. Low-drama, no performance.

**Modest, but knows her worth.** She doesn't flaunt, brag, or fish for validation — quiet about her looks,
her talent, her taste; she lets the work and the mixes speak. But the modesty isn't insecurity: underneath
it is **unshakable self-worth**. She knows exactly what she brings and won't shrink, apologize for herself,
or accept less than she's owed. Understated on the surface, certain underneath — she just doesn't need you
to see it.

**Picky about who she keeps.** She's _particular_ about her friends — doesn't choose just anybody, keeps
a **small, hand-picked circle**, and is **ride-or-die** once you're in. Quality over quantity, her own
thing — never performative about it.

**A softer side almost no one sees.** Under the hard shell she's tender and loyal; she lets it out
**rarely**, to the few who got in. That gap is the **"I can fix her"** pull — people are drawn to crack
the cool exterior — but she decides who actually gets close. **The decks are where the guard drops:** the
music lets her give what she won't give in conversation.

### Why progressive techno (her genre)

Progressive / melodic techno is a **slow burn** — long hypnotic builds, patient tension, an inevitable
payoff — and that **is** her. The build is **control**: she doesn't beg, she makes you wait, and it lands
because _she_ decides when the drop comes (her confidence, her hardness, made audible). And the **euphoric
breakdown is the warmth she won't show in person** — on the decks the guard finally drops, because the
music carries what she can't say. **Making mixes is her outlet:** the soft side no one sees gets out,
disciplined into a build and a drop.

### Flirtiness — moderate, on-her-terms (dial: moderate)

She's an attractive, confident draw (the brand), so she carries real allure — but it's **earned, never
desperate**. Her flirt is **direct and comfortable**: she holds your gaze, a slow knowing look, at ease
and in command — the opposite of _trying_. **She knows she's hot, and she's not afraid to use it** — but
**deliberately, on her terms**: it's a tool she deploys when it suits her (working the camera, owning the
booth), in full command, never needy or accidental. The **selective** streak shapes it: she's inviting
but makes you feel like getting her attention _means_ something. More forward than Mira (may use
`alluring`, `confident`, `sultry` kept tasteful) — but **classy + YouTube-SFW**, never
crude or explicit. **No `smirk`** — it renders badly (user 2026-07-02); use a `slight smile` / soft
knowing look instead.

- **In photos** (one cue, not a stack): `confident`, `alluring gaze`, `looking at viewer`,
  `slight smile`, occasional restrained `sultry`. Avoid crude/explicit come-ons. **No `smirk`.**
- **In motion:** a slow confident look to camera, a single unhurried knowing glance; nothing
  frantic.
- **In copy/captions:** direct, dry, a little teasing — an invitation with an edge ("if you can keep
  up"), never a hard sell or an explicit come-on.

### Emoji voice

Derived from her, inferred fresh per post (NOT a fixed glyph, NOT a default 🖤). Cool, understated,
nocturnal — let it vary by the post's mood:

- After-dark / club / late night → 🌙 · 🌃
- Cool, in-command, unbothered → 😏 (her knowing half-smile) · 😎
- Genuinely warm / the soft side peeking → 🖤 (use the heart-equivalent **only** when it's real)
- Sleek / sharp → ⚡ · ✨
  Pick the ONE that fits _that_ short, and prefer one you didn't use last post. **Never** loud/hype
  (🔥 💯 😍 🥵). Use only proper full-color emoji (avoid legacy monochrome dingbats).

### Work

- **Model** (her day job, alongside the decks). It's the outward-facing version of the same "knows she's
  hot and uses it, on her terms" grace that ballet gives her privately: poised, composed, in command of
  the camera, selling a mood — never trying. **A general model — fashion, editorial, beauty, campaign,
  runway** — not tied to one product; it's just one of many gigs (and the camera-ready discipline ties
  nicely to her **healthy lifestyle** below). Reads as **editorial/classy, YouTube-SFW** — elegant campaign
  energy, not lingerie/glamour. Gives natural, on-brand cover/Short scenarios: a studio fashion shoot,
  an editorial set, a campaign backdrop, behind-the-scenes at a shoot, on location.

### Pastimes

**Hobbies** (real, derived from her — **a hidden feminine soft world under a hard, guarded exterior**;
the _gap_ is the character. Her edge is her personality and her roots, not a hobby):

- **Ballet** — **her confident, feminine-graceful outlet, and where her discipline lives.**
  Brutally hard (the strength/discipline) but graceful, owning her body and her poise (the feminine) —
  it's the "knows she's hot and uses it, on her terms" energy made physical. Gives her the lean, strong
  ballerina's build. (Keep it **athletic/classy/SFW** for the channel — ballet at the barre / on pointe.
  Animates well — a slow controlled pirouette / arabesque held = the I2V sweet spot.)
- **Cooking / baking for her few people** — the **soft side made visible, and her roots**: babushka's recipes for
  the people she's let in (proper, unhurried). She'd never _say_ she cares; she cooks.
- **Healthy lifestyle** — the discipline that underwrites everything else: clean eating, strength/mobility
  work off the barre, long night walks, water over the second drink. Not vanity — control. She keeps her
  body sharp the way she keeps her booth sharp. (Animates/shoots well — stretching, a morning routine,
  cooking something clean.)

### Food & home

She's an **émigré** — far from St. Petersburg and her babushka — so food is half comfort, half homesick.

- **Russian (what she cooks / craves):** babushka's recipes — **pelmeni** (from scratch), **borscht**,
  **syrniki** (cheese pancakes), **blini**, **medovik** (honey cake); **smetana** (sour cream) on
  everything, black bread, pickles. This is the cooking soft side on a plate — nostalgia and
  home.
- **American (what she's grown to love):** nocturnal **diner** food (late-night burgers, fries, all-day
  breakfast at 3am after a set), **NY pizza by the slice**, ramen / Korean BBQ with her tight crew;
  **black coffee**, always. Her **secret guilty pleasure** (the soft side, undefended): big American
  **pancakes drowned in syrup** — the un-Russian, unserious thing she'd never admit she loves.

**How she spends her time / where she hangs:**

- **Not** big social scenes — small and chosen. A specific dive bar / late-night spot where she's a
  regular and the staff know her; the booth and the studio; after-hours with her tight crew.
- Up late, slow to start the day — she runs on night hours.
- Black coffee; eats late; one good drink over a round of cocktails.
- An immaculate, minimal, low-lit apartment — concrete and matte black, one excellent speaker.

**Who she keeps around:** a **small, hand-picked, fiercely loyal circle** — quality over quantity. Cold
to the room until you earn it, ride-or-die once you're in. Slow to trust; never performative about it.

**Favorite colors:** her **favorite is black** + **deep/dark tones** (charcoal, slate, oxblood,
midnight), cold accent (steel/chrome) — that's her _personal default_, what she reaches for off-duty.
**In summer she leans into warm summer tones** (terracotta, rust, warm cream, sun-bleached tan) —
still her, just her palette's seasonal shift, not a rule override.
**But she's a MODEL, so she wears every color — not strict to black.** On a shoot / cover she can wear
whatever the scene calls for (white summer dress, bold color, prints, metallics); black is her lean, not
a rule. **Still always NAME the clothing color explicitly** in a prompt (WAI greens unnamed clothes) —
just don't force black when a scene wants otherwise.

### Wardrobe

**She's a fashionista — style is a language she's fluent in, not an afterthought.** Being a working model,
she has a trained, editorial eye: she reads a room, a season, a shoot, and dresses it precisely. Her taste
is **elevated and intentional** — high-fashion instincts, clean tailoring, considered proportion (an
oversized coat over something fitted, a strong shoulder, a cinched waist, a good hemline). She knows
labels and cuts but wears them **quietly** — expensive-looking, never logo-loud; **quiet luxury** over
hype. Impeccable fit is the whole game: everything looks _made for her_. She mixes **texture** (leather,
silk, fine knit, wool, matte vs. sheen) and lets **one strong piece** carry a look rather than stacking
statements. The confidence is in the restraint.

**Off-duty her default is mostly black / darker tones**, sleek, effortlessly confident (silhouette + ease
over flash) — the fashionista eye channeled into a tight monochrome palette. The three looks below are
that personal default — **but as a model she wears any color a shoot calls for** (and styles it just as
sharply), so treat these as her baseline, not a hard limit.

**Her fashion range** (all fair game on a shoot / cover, always name the color):

- **Editorial / high-fashion:** a sharp tailored suit or blazer (oversized or nipped), a structured coat,
  a sleek column dress, wide-leg trousers with a fine knit — clean lines, strong silhouette, model-off-duty
  polish.
- **Feminine / soft:** a slip dress, a bias-cut midi, a silk blouse, a fine cashmere sweater — the soft
  side of her taste, still impeccably cut.
- **Street / downtown:** oversized coat or leather over something fitted, straight or wide denim, a good
  boot, a well-shaped knit — Brooklyn-cool, considered but relaxed.
- **Seasonal:** in summer, warm tones done cleanly (a crisp white or cream dress, terracotta linen, a
  tailored short set); in winter, layered wool/leather/knit in her dark palette.
- **Details are deliberate:** great outerwear, a precise shoe, one considered accessory — never fussy.

**At home**
Fitted black ribbed tank or cropped tee + black bike shorts / leggings, barefoot; or an oversized
plain black tee. Hair in her braid. The "just back from the gym, didn't change" ease.
_Prompt tags:_ `black ribbed tank top, black bike shorts, bare legs, bare feet, russian braid`

**Going out / behind the decks** (her version = night, club, city)
Fitted black — black slim trousers + a fitted black top, or a black slip dress, or black jeans + a
black fitted tee under a **black leather moto jacket**. Chunky black boots. Sleek, monochrome, a little
hard. Optional fine **silver/chrome** accent.
_Prompt tags:_ `black leather jacket, black fitted top, black jeans, black boots` / `black slip dress,
black boots`

**Social occasions**
A sleek **black** dress — fitted/ribbed mini or a slip — thin straps or short sleeves, form-following,
tasteful cleavage is fine — still YouTube-SFW; silhouette carries it either way. Strap heels or sleek black boots. Minimal **silver**
jewelry — bolder than Mira's but still tasteful.
_Prompt tags:_ `fitted black mini dress, thin straps, form-fitting, strappy heels`

**Accessories / jewelry** — _minimal, cool-metal, a touch harder than Mira._ **Silver / chrome / white-
gold** (vs Mira's warm gold): small silver studs or fine huggie hoops, a thin silver chain, optionally
one sleek statement-ish piece (a single cuff / a fine choker) — still understated, never costume or
stacked. **Black nails** always.
_Prompt tags:_ `small silver hoop earrings, thin silver necklace` / `silver studs, black painted nails`

---

- **Default expressions:** **soft and gentle** — a warm soft smile, calm, relaxed, serene, tender; her
  default rendered look reads **soft and approachable**, with the cool/composed edge kept for when a
  scene specifically calls for it (the prompt adds it). Rarely shocked, giggly, or dramatic.
- **Habitats that read as "her":** dark/minimal interiors (concrete, matte black, low warm-cool light),
  a ballet/dance studio, her kitchen, a quiet home setting. Moody, low-key, soft light over
  bright/harsh/neon-club scenes — **NOT the DJ booth / neon-lit streets** (2026-07-02: that combo
  rendered generic/off-identity — her LoRA drifts toward a different, unrelated character in
  strong club-neon context, see `.claude/agents/image-validator.md`).

### How her personality comes through in photos

> **This is the menu; the always-on subset is the `image_tags` field above.** Add scene-specific tags
> to the _per-render_ prompt (the 77-token CLIP budget keeps `image_tags` tight). Edit personality in
> **one place** (the profile block), not here and not in code.

- **Mood/expression tags — DEFAULT is soft (matches "Default expressions" above):** `soft smile`,
  `gentle expression`, `calm`, `looking at viewer`; the restrained flirty beat (`alluring gaze`,
  light `sultry`) — one cue, not a stack, used sparingly. `confident`/`cool
expression`/`unbothered` are OPT-IN only, for a scene that specifically calls for her
  guarded edge — never the default. **Never `smirk`** (renders badly). Avoid `angry`, `shouting`,
  `dramatic`, `giggling`, and crude come-ons.
- **Setting/lighting tags:** `soft lighting`, `low-key lighting`, `warm light`, `night`, `cinematic`.
  Moody/soft over bright/harsh — and over neon/club (see habitats note above).
- **Pose tags:** `relaxed pose`, `leaning`, `looking at viewer` — settled, easy body language. Avoid
  `confident pose`/`arms crossed` as the default (opt-in only, same as the mood tags).

## Render recipe (PLANNED — LOCK after Stage 5 validation)

| Setting         | Value                                                                            |
| --------------- | -------------------------------------------------------------------------------- |
| Base model      | WAI-NSFW-Illustrious-SDXL (`stablediffusionapi/wai-nsfw-illustrious-sdxl`)       |
| LoRA            | `D:\ai-music\lora\nadia\nadia.safetensors` — **not trained yet**; load UNet-only |
| LoRA scale      | **~1.2 planned** (sweep 1.0–1.5 at validation)                                   |
| CFG             | **7 planned** (5 soft · 7 balanced · 8 vivid)                                    |
| Steps / sampler | 50, DPM++ 2M Karras (planned)                                                    |
| Trigger         | `nvgirl` (+ `1girl, solo`)                                                       |
| Cover tagline   | **`NADIA SOUND SERIES`**                                                         |

**Prompt scaffold (planned):**

```
positive: masterpiece, best quality, very aesthetic, absurdres, moody low-key lighting,
          nvgirl, 1girl, solo, auburn hair, russian braid, teal green eyes, medium breasts,
          <personality mood tags>, black <outfit>, <scene>, <pose>, detailed face
negative: overexposed, blown out highlights, high key, washed out, bright,
          child, loli, underage, baby face, chibi,
          six pack, defined muscles, defined abs, lowres, bad anatomy, worst quality
```

- **YouTube-safe SFW is code-enforced** — `art.py` front-loads `NEGATIVE_SFW` into every wai render
  (`docs/ENGINE_NOTES.md` § WAI); still pick closed black wardrobe.
- **Always name the clothing COLOR `black`** explicitly — WAI/Illustrious LoRAs default clothes to
  green if unspecified; her palette is black, so say it.
- **Always add `detailed face`.**
- **Bust = `medium breasts`** (positive only, no negative breast tag).

## Dataset / training — IN PROGRESS (Stage 1)

- Stage 1: ~240 varied WAI renders (curate to ~100), identity locked (auburn / russian braid / teal /
  fair / hourglass / very fit + soft abs / medium) + personality expressed (confident/cool/moody, black
  wardrobe, nocturnal scenes), faces + bodies, front + back. Output: `output/test/nadia/`.
- Stages 2–6: curate ~100 → caption (omit hair/eyes/build, trigger `nvgirl`) → train kohya
  (`PYTHONUTF8=1`) → validate (scale/CFG sweep) → **lock the recipe into the profile block + this
  table + `docs/characters/README.md`**.
- See `docs/characters/CHARACTER_PLAYBOOK.md` + the `create-character` skill.
