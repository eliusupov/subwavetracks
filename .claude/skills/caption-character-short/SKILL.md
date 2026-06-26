---
name: caption-character-short
description: Write the caption (title + description) for a character girl's YouTube Short and publish it — voiced AS the character, tied to the actual scene she's in, advertising her mix with a link. Use whenever uploading/captioning a Short fronted by a recurring girl (Mira or any future character). The caption's VOICE, LENGTH, wording, and emoji are all derived from her character sheet, not from generic promo defaults. NOT for building the Short video (animate-dance-short / animate-character) and NOT for full-mix metadata with tracklists (youtube-metadata).
---

# Caption a character Short (in her voice)

A Short fronted by a girl is a brand touchpoint — **the caption has to sound like HER**, tie to
where she physically is in the clip, and point people to her mix. The whole channel differentiator
is the girls (see CLAUDE.md "Brand focus"); a caption written in generic creator-voice breaks that.

## The core rule: derive the caption from her character sheet, not from promo habit

Read `characters/<name>.md` FIRST (`dj_voice`, Personality, `hashtags`). Then let her personality
set **every** dimension of the caption — this is the part that's easy to get wrong:

- **Voice/wording** — match `dj_voice` exactly. A soft-spoken girl doesn't hype or hard-sell.
- **LENGTH** — derive it from her, don't default to the marketer's "scene paragraph + pitch +
  CTA" shape. *Soft-spoken / mellow / introspective → short* (≈2 short lines). A bold/loud/playful
  character could justify longer or punchier. **If you can't say why the length fits her, it's
  wrong.** (Mira lesson: the first draft ran 3 sentences with "Come float with me" — that was promo
  cadence, not Mira. Cutting to two quiet lines is what fit.)
- **Call-to-action** — quiet characters *offer*, never push: "Vol 1's up, if you want it" beats
  "Go listen now!". Match the pressure level to her personality.
- **Emoji — a personality-derived prompt like any other, INFERRED, never hardcoded.** Treat the
  emoji exactly like her image tags / `dj_voice` / flirtiness / caption voice: **it comes from WHO
  SHE IS** (her `characters/<name>.md` "Emoji voice" palette is the source of truth), applied to the
  mood the watched clip shows. Personality picks the emoji; the clip only supplies the context/mood
  (read it off the sampled frames — see "Tie it to the actual short"). So: read her sheet → take the
  clip's mood → choose the ONE emoji from her palette that *she* would use for *this* moment. Fresh
  per post, never a fixed glyph, prefer one she didn't use last time. Pick one she'd genuinely use; **drop scene-literal ones that
  don't read as *her*** even if they fit the scene; use sparingly (one is quieter than two). The
  same girl will use different emoji across posts — that's correct, and **prefer one she didn't use
  on the last post** (don't let it collapse back to a single favorite). (Mira leans soft/understated
  and her heart 🤍 is for *genuinely intimate* moments only — friendly/inviting → 😊, content → 😌,
  dreamy → 🌙, golden hour → 🌅; never loud `🔥💯😍`; `🌊` was scene-right but too generic for her.)
- **Exclamation / hype words** — usually none for a calm girl.
- **Flirtiness — at her level (per `### Flirtiness` in her sheet).** Every girl's caption can carry
  a little flirty warmth (the brand), scaled to her. A calm "comfort" girl = a *warm, gently teasing
  closeness* — an invitation ("come spend the afternoon with me", "if you want it"), never an
  explicit come-on; a bolder girl can be more overtly playful. Keep it consistent with her voice and
  her documented level. (Mira = subtle.)

## The TITLE: it's HER mix and she wants you to hear it

The Short exists because *she made a mix and wants you to hear it* — the **title** must carry that,
not just describe the scene. Two jobs in a few words: (1) it's **hers**, (2) a soft **invitation**
to hear it. Keep it short (≈4–6 words) and in her register — a quiet offer for a calm girl, never a
shouty "GO LISTEN NOW". (Mira lesson: a scene-only title like `warm sand, slow beats` was pretty but
didn't say it was *her mix for you*; the chosen `made you a mix for days like this 🤍` does both — it's
hers, it's an offer, it ties to the scene, still short. Other good Mira forms: `my mix, if you want
it 🤍`.)

## Show her ENJOYING the moment

Include a beat of her actually *enjoying* where she is — but in **her** register. For a calm girl
"having fun" is quiet contentment, not hype: `happiest I've been all week, honestly` / `I could stay
out here all day`, not `SO much fun!!`. It makes her feel real and present in the scene, and warms
the invite. (Match the intensity to personality — a playful character could read more excited.)

## Tie it to the actual short (WATCH it — don't guess from one frame)

**RULE: sample SEVERAL frames across the whole clip and read what she's actually DOING and her
EXPRESSION before writing anything.** One frame misleads — a single grab read as a "wave you over"
when the full 33s clip was actually a held, soft, faintly-blushing **selfie to camera** (2026-06-24);
the caption and emoji were wrong until the whole short was watched. Sample ~5 frames end-to-end:

```bash
V=<short>.mp4
for t in 1 8 16 24 31; do ffmpeg -y -ss $t -i "$V" -frames:v 1 <scratch>/f_$t.jpg -loglevel error; done
```

Then `Read` them and note: the **place** (beach / café / street at dusk), what she's **doing** (held
selfie, walking, lounging, waving), and her **expression/mood across the clip** (soft smile, faint
blush, shy, content, playful). **Both the caption AND the emoji are inferred from THIS** — anchor the
first line in the place + what she's doing, write in her voice, and pick the emoji that mirrors the
mood the clip actually shows (a held shy soft-smile selfie → ☺️; a tender intimate gaze → 🤍; a
content lounge → 😌). Never pick the caption or emoji from a guess or a single frame.

## Always advertise the mix — with the live link

The Short exists to pull people to her mix. Include:

- One in-voice line connecting the moment to the mix ("Made a mix for days like this").
- The **mix link** — confirm the current/live video id (for Mira's Vol 1, check the
  `youtube-upload-pipeline` memory; it's re-uploaded often, so don't trust an old id). Short link
  form: `https://youtu.be/<id>`.
- **A few hashtags, brand-first (≤5).** Lead with her personal ones, then genre, then `#shorts`
  (`#mira #mirasmix #liquiddnb #dnb #shorts`). Keep it to ~3–5 — **>15 hashtags makes YouTube ignore
  ALL of them**, and only the brand ones (`#<slug> #<slug>smix`) + `#shorts` really matter. Don't
  stuff. The girl still leads the list.

## Don't over-tag a Short — the title/hook/audio do the work

Tags are a **minor** signal here; resist the urge to pile them on:

- **Shorts discovery is feed/algorithm-driven, not search-driven** — what moves a Short is the hook
  (first ~1s), watch-through/replays, audio, and the title, NOT a long tag list. YouTube itself says
  tags "play a minimal role" (mostly misspellings).
- **Tags box:** keep a tight, relevant set (~5–8 max), don't sweat it. A couple of WHERE-SHE-IS
  scene words is fine for a little context (beach → `beach, summer`; café → `cafe, cozy`), but a long
  location list adds almost nothing. Don't expand it for its own sake.
- Put the real effort into the **title** (it's-her-mix + invite), the **opening frame**, and the
  caption voice — those are what actually carry a character Short.

## Mechanics — sidecar + upload

`youtube_upload.py` parses title/description/tags from a `<video>.youtube.md` sidecar (headings
`# Title`, `# Description`, `# Tags`). For a one-off Short, write it by hand next to the mp4:

```
# Title
<short, her-voice — it's HER mix + a soft invite to hear it + her emoji>

# Description
<line 1: the scene/moment + her enjoying it (in her register)>

<line 2: the mix offer + her per-post inferred emoji>

▶ <Girl>'s Mix · <Genre> · Vol N: https://youtu.be/<id>

#<slug> #<slug>smix #<genre> #shorts   (~3–5 total; >15 = all ignored)

# Tags
<her slugs>, <genre>, shorts, <1–2 scene words>   (tight; tags are a minor signal for Shorts)
```

Then upload (private by default — standing user rule; they flip public themselves):

```bash
PY=D:/ai-music/.venv/Scripts/python.exe
PYTHONUNBUFFERED=1 $PY src/music_channel/youtube_upload.py \
    --video output/.../shorts/<name>_short_NN.mp4 --privacy private
```

- Shorts don't need `--thumbnail` (YouTube uses an in-video frame).
- **There is NO API flag to mark a video as a Short.** YouTube auto-classifies from the file alone:
  **vertical/square aspect + duration ≤ 3 min** (our shorts are 2160×3840 / ≤30s, so they qualify).
  Classification happens during processing and can lag — let it finish before assuming it failed.
  **`#Shorts` in the title did NOT force it** (tried 2026-06-24, no effect) and just clutters the
  title — don't add it; rely on the file meeting the criteria. If a qualifying video still won't
  classify after processing, the remaining lever is re-encoding H.265→**H.264** (last resort).
- **Editing a caption after upload = re-upload.** Our OAuth scope is `youtube.upload` only — it
  can't `videos.update`. To change a published caption, edit the sidecar and re-run the upload (new
  video id), then delete the old id in Studio (the scope can't delete it either). Or edit manually
  in Studio.

## Put a TAPPABLE link on the Short → the mix (required, manual in Studio)

The description link is NOT visible in the Shorts player. To give viewers a clickable on-player
link to the full mix, set YouTube's **"Related video"** on the Short — it renders a tappable
banner that jumps to the chosen video. **This is Studio-only; the Data API can't set it**, so it's
a manual once-per-Short step the user does after upload (Studio → Content → Shorts → the Short →
Details → "Related video" → pick the mix → Save). End screens/cards don't work on Shorts, so this
is the only on-player link option. **Full details + steps: the `shorts-related-video-link` memory.**
Tell the user to do this after every character-Short upload.

## Process

1. **Read `characters/<name>.md`** — voice, personality, hashtags.
2. **WATCH the short** — sample ~5 frames across its full length and read where she is, what she's
   doing, and her expression/mood across the clip (NOT one frame — it misleads).
3. **Confirm the live mix id** to link (don't reuse a stale one).
4. **Draft the caption** — derive voice + length + CTA-pressure + emoji from her personality **and
   the watched clip's mood**; anchor to what she's actually doing; offer the mix. Justify the length
   against her character.
5. **Show the user the caption** and confirm privacy before uploading (outward-facing).
6. **Write the sidecar, upload `--privacy private`.** Report the id + Studio link; note the old id
   to delete if this was a re-upload.
7. **Tell the user to set the Short's "Related video" to the mix in Studio** (the tappable
   on-player link — manual, API can't; see the "Related video" section above).

## Related

- `animate-dance-short` / `animate-character` (build the Short video itself)
- `youtube-metadata` (full-mix title/description/tracklist) · `youtube-upload` (the upload script)
- `characters/<name>.md` + `character-lora-pipeline` memory (the girl is the brand; per-girl hashtags)
- `shorts-related-video-link` memory (the tappable on-player Short→mix link; Studio-only)
