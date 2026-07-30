---
name: craft-image-prompt
description: Expand a rough image idea into a dense, specific FLUX/SDXL prompt (art.py/cover_art.py) so the render matches the ask. Use BEFORE generate-image or create-cover-art when the image ask is brief, vague, or a bare concept; skip only if given a fully elaborate prompt to use verbatim. NOT music prompts (craft-music-prompt).
disable-model-invocation: false
---

# Craft an image-generation prompt before rendering

FLUX/SDXL respond far better to a dense, specific prompt than to a 4-6 word idea — a
vague prompt ("neon city") leaves the model to invent setting, lighting, composition
and mood itself, usually generically. Same idea as `craft-music-prompt`'s for audio:
elaborate BEFORE generating, don't try to fix a too-thin result after the fact with
another random seed. This skill only produces the prompt text — it doesn't call
`art.py`/`gen_image.py`/`cover_art.py` itself.

## What NOT to add yourself

- `art.py`'s `NEGATIVE` constant already excludes text/watermark/logo/blur/deformed/
  frame/border on every engine call. Don't restate these as negatives, and don't ask
  the model to "avoid text" in the positive prompt either — that's already handled.
- `cover_art.py` appends its own `RETRO_STYLE` (90s anime poster illustration, cel-shaded,
  ink linework, light cream/white/rust palette, "illustrated, not photographic") and
  `RETRO_NEGATIVE_ADD` (which explicitly negates photo/3D-render/neon-purple/dark-moody)
  to whatever `--art-prompt` you hand it. When crafting a prompt headed for
  `cover_art.py`, describe ONLY the scene/character — don't add your own medium/style
  language (no "photorealistic", "3D render", "neon purple glow", "cinematic" — that
  collides with or gets cancelled by RETRO_STYLE/RETRO_NEGATIVE_ADD). For a plain
  `art.py` still (no frame), there's no house style forced on you — medium/style is
  yours to set, per the method below.

## Method — layer by role, specific over generic

Mirror the user's literal subject/idea, then layer in whatever role a thin prompt is
missing. Don't replace their intent — sharpen it with one concrete, specific choice per
role (skip a role only when the destination script already owns it, like retro style
above):

1. **Subject/focal point** — what's actually in frame, concretely. Not "a cityscape" —
   "a rain-slick rooftop with a lone silhouette leaning against the railing". When multiple
   subjects share the frame (person + vehicle, etc.), describe their spatial relationship
   naturally ("she reaches the car's shoulder", "the hood rises to her waist", "the car
   looms over her") rather than explicit multipliers like "1.4× her height".
2. **Setting/environment** — time of day, weather, location detail.
3. **Lighting** — source(s), direction, color temperature ("magenta neon spill from
   below, cool blue moonlight from above"). Lighting choices carry mood further than
   mood adjectives do.
4. **Atmosphere/mood** — one or two words, earned by the rest of the prompt. Cut stacked
   filler that adds nothing on its own ("cinematic", "epic", "beautiful", "stunning").
5. **Color palette** — 2-3 actual colors/tones, not "vibrant colors".
6. **Composition** — framing/depth (foreground/midground/background, where the subject
   sits in frame, wide vs close). **If this hero will be Wan-animated (any cover still or
   Shorts hero always is), compose it to survive motion, not just to look good frozen.**
   Wan 2.2 is 720p and subtle-motion-only — a busy, high-frequency backdrop crawls/shimmers
   the instant the frame moves, and a clenched, off-balance, or self-obscuring pose gives the
   model nothing clean to animate. Write it into the prompt directly, concretely, not as an
   afterthought:
   - **One held focal point, not a cluttered stage.** "a single brass floor lamp glowing
     warm beside the window" beats "a lamp, bookshelf, plants, and string lights" — every
     extra prop is another surface that can crawl. Say `depth of field` and `simple
     background` so the backdrop reads as soft, low-frequency, and holds still.
   - **An open, stable pose with one clear place to put motion.** Describe her holding
     something steady and readable — a raised arm resting on a barre, a hand loosely
     wrapped around a mug, a foot extended and pointed — rather than a tangled/twisted
     pose where limbs cross and occlude each other; a tangled pose gives an animator no
     single clean beat (a blink, a foot flex, a page turn) to isolate.
   - **Face unmistakably forward and unobstructed** — hair, hands, or props must not cross
     the eyes/mouth, since the blink and expression are almost always the animated beat.
   - **Name the one thing that should visibly move** while composing the still, even
     though this is just the image prompt — e.g. "a loose strand of hair drifting past her
     cheek" tells the still-generator to leave room for it, and tells whoever writes the
     later motion prompt exactly what's already primed to animate.
   - **Subtle ≠ timid** — the still still has to be a catchy cover; aim for an uncluttered
     composition with one clear focal motion, not a bland one.
   - Full detail + the "why" → `docs/ENGINE_NOTES.md` → *Compose for animatability*;
     the rubric's composition axis in
     `cover/IMAGE_SELECTION_RUBRIC.md` penalizes exactly the cluttered/tangled failure mode
     described above.
7. **Medium/style** — plain `art.py` stills only (see above for why `cover_art.py` is
   excluded). **Always use a drawn/illustrated style** — hand-drawn illustration,
   cel-shaded anime, ink linework, painterly, concept art, etc. Never photorealistic,
   never photographic, never 3D render. Be specific: "cel-shaded anime illustration with
   clean ink linework" beats "illustrated style".

**ALWAYS name every clothing color explicitly** (e.g. "navy blue ribbed top", "dark jeans") —
never leave a garment color unstated. The `bwtgirl` character LoRA defaults unstated clothes to
GREEN and at scale 1.0 can even override a weakly-named color (cream/beige/sage all came back
green); pick a strong saturated anti-green color and, on character renders, also negate green via
`gen_image.py --negative "green shirt, green top, green clothes, green nails"`. Name bottoms too —
a top with no named bottom can render pantless. See `image-gen-1080-hidiffusion` memory.

**For a full outfit, follow the combination rules in `docs/WARDROBE_GUIDELINES.md`** — dress the
occasion, ≤3 colors (60/30/10, neutrals count), pair fitted with loose (never a 50/50 blocky split),
one statement piece, complete the look (top + bottom/dress + footwear + ≤1 accessory). Her sheet's
`### Wardrobe` sets the palette; that doc sets how to combine it coherently.

**The scene must read as natural.** Describe what an observer would actually see, not a
spec sheet. Avoid over-directing ("place the car exactly here", "ensure the car is
1.4× her height") — instead write what the scene looks like from inside it. If
something would look staged or artificial when read aloud, rewrite it.

Keep the result **one dense paragraph**, not a list — FLUX/SDXL read it as continuous
text. Long enough to cover every applicable role above, short enough that no clause is
dead weight (roughly 2-4 sentences).

## Rendering a character girl? Dial in her flirtiness (per her sheet)

When the subject is a recurring character (Mira or any girl), read `characters/<name>.md` first and
layer in her personality — including her **`### Flirtiness` level**. Every girl is a little flirty
(it's the brand), but **scaled to her personality**: a calm "comfort" girl gets a *subtle* cue
(`soft smile`, `inviting gaze`, `looking at viewer`, rare `coy`/`faint blush`) — one, not a stack,
never overt (`seductive`, `sultry`); a bolder girl can carry overtly playful/teasing tags. Use her
documented level and her expression/wardrobe tags — don't invent a flirt level that isn't hers, and
don't strip flirtiness out either. (Mira = subtle/low–moderate.)

## Pull genre context for a mix's cover/background

If the image is for a specific genre profile's video (not a one-off), check
`config/genres/<profile>.yaml` first. Several already carry a hand-written
`visual_prompt` (e.g. `liquid_dnb.yaml`: "serene dreamy nighttime landscape, soft neon
reflections on calm water, misty atmosphere, lo-fi aesthetic, cinematic, deep blues and
purples, highly detailed") plus `moods`/`themes` fields — these aren't read by any
script automatically, they're there for exactly this: a starting anchor for that
genre's palette/mood. Use it as the seed, then apply the method above to sharpen it for
the specific video rather than reusing it verbatim every time (verbatim reuse makes
every video in that genre look the same — same failure mode as a too-fixed
`music_prompt`, see `craft-music-prompt`).

## Then generate

Hand the finished paragraph to whichever skill actually renders:

- `generate-image` skill → `--prompt` (add `--count N` for N variations of the same
  crafted prompt — auto-numbered `_0`/`_1`/... files, one model load)
- `create-cover-art` skill → `--art-prompt` (cover_art.py) or `--prompt` (plain art.py)

Show the user the crafted prompt before/as you call the generator (one line is enough)
so they can redirect it before paying the generation time cost — don't silently drift
to a materially different scene than what they asked for.

