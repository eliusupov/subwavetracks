# WARDROBE_GUIDELINES.md — dressing a character girl (general clothing rules)

How to pick a COHERENT, flattering outfit when writing an image/animation prompt for one of the
cover girls. These are the **general "does this outfit make sense" rules**; they sit UNDER each
character's own `### Wardrobe` + `### Favorite colors` (her sheet decides the *palette* and the
*occasion looks* — this file decides how to *combine* garments so a render doesn't look random,
blocky, or off). When the two conflict, **her sheet wins on palette/vibe; this file wins on
combination mechanics.**

Read this whenever you SELECT clothing for a character render — cover pool, Shorts hero, animation.

## 1. Dress the occasion (scene ↔ outfit coherence)
Match the outfit to the scene. At-home = an at-home look (tank + shorts), NOT a going-out slip
dress; a beach/social scene = a dress; the decks / a night out = a going-out look. A cocktail dress
in her kitchen reads wrong. This is the first gate — get it right before styling.

Her sheet's per-occasion `### Wardrobe` entries are the **default starting point, not a hard
floor** — reach for them first, but don't feel locked to the exact listed garment every time. To
keep the wardrobe pool varied across volumes, it's fine to WebSearch real-world outfit ideas for the
occasion and pull in a garment that isn't literally written on her sheet, as long as it still
**somewhat fits her** (same rough silhouette/formality/vibe + her documented palette, nothing her
sheet explicitly rules out via `image_negatives` or absolute bans). The occasion match (this
section) still governs — a new garment still has to make sense for the scene.

## 2. The 3-color rule (60 / 30 / 10)
Keep an outfit to **at most 3 colors**, in roles:
- **~60% dominant** — the base garment (dress, trousers + top).
- **~30% secondary** — a supporting shade that shares the dominant's temperature (both warm or both cool).
- **~10% accent** — ONE pop, in ONE spot only (a belt, a lip, jewelry, shoes). Spreading the accent
  over two pieces is what makes 3 colors read like five.
- **Neutrals count as a color** (black, white, grey, navy, beige, denim). A pattern counts as ONE
  color — then pull the other pieces FROM the pattern's colors.

Most of the girls have a tight signature palette (e.g. Nadia = black + dark tones, silver accent),
which already satisfies this — a monochrome black look is 1 color and always safe. Only reach for a
2nd/3rd color deliberately.

## 3. Color harmony
Pick colors that share an attribute (all warm, all cool, all muted, or all bright):
- **Neutral base + one accent** — safest, most elevated (black + silver; camel + white; navy + rust).
- **Analogous** (adjacent on the wheel, shared undertone) — cobalt/teal/sage, or camel/rust/terracotta.
- **Complementary** (opposite on the wheel) — navy + burnt orange, olive + burgundy. Higher contrast, use sparingly.
- Avoid muddy mixes of warm + cool at equal weight. Keep whites consistent (don't mix stark white with cream).

## 4. Proportion & balance
- **Never split the body 50/50** — it looks blocky. Aim **1:2 or 2:1** (short top over long bottom,
  or fitted top with a longer/looser bottom, or a dress that reads as one long line).
- **Pair fitted with loose** — a slim top under a structured jacket, a fitted top with wider trousers.
  All-baggy reads sloppy; all-tight reads cheap. One close, one relaxed.
- A dress solves proportion on its own (one continuous line) — good default for a clean cover.

## 5. Fit beats everything
Clothing should fit — not pulling, not sagging. In a prompt, prefer `fitted`, `well-fitted`,
`tailored`, `form-following` over vague terms; a garment described as fitted renders cleaner lines.
Fit is the foundation the color/proportion rules sit on.

## 6. Complete the look (prompt hygiene)
- **Name every garment AND its color explicitly** — top, bottom (or dress), footwear, and at most one
  accessory. An unnamed garment renders random (WAI/Illustrious defaults unnamed clothes to GREEN —
  see `wai-sfw-negative`), and a top with no named bottom can render pantless. See `craft-image-prompt`.
- **One statement piece, not three.** Let one thing lead (the dress, or the jacket, or the accessory) —
  the rest supports.
- **Season-match** outdoor scenes (summer scene = summer fabrics/colors; no wool coat on a beach). See `seasonal-alignment`.
- **Keep it YouTube-SFW / classy** — closed, tasteful wardrobe; flirtiness comes from her documented
  level and expression, not from stripping the outfit down.

## Quick reliable combos (when a scene is thin)
- Monochrome (all-black / all-white / all-cream) + one metal accent — always safe.
- Neutral base + single bold accent (black dress + red lip; white dress + tan sandals).
- Denim + white + one warm accent.
- Analogous earth tones (camel + rust + brown) for warm/daytime; cool (navy + teal + grey) for night.

---
*Sources for the general rules:* [The 3-Color Rule — NeceSera](https://www.necesera.com/blogs/news/the-3-color-principle-in-fashion) ·
[3-color rule — une femme](https://unefemme.net/3-color-rule-outfits.html) ·
[Three-Color Rule — PureWow](https://www.purewow.com/fashion/three-color-rule) ·
[Color & Proportion — The Vivienne Files](https://www.theviviennefiles.com/2015/04/color-and-proportion-how-color-affects.html/) ·
[Outfit proportions — EILEEN FISHER](https://www.eileenfisher.com/a-sustainable-life/journal/a-simple-wardrobe/three-easy-proportions.html) ·
[Dress your body shape — The Well Dressed Life](https://thewelldressedlife.com/how-to-dress-your-body-shape/)
