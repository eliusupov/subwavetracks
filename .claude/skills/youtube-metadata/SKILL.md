---
name: youtube-metadata
description: Generate the YouTube title, description (tracklist with timestamps, hashtags), and Tags-box keywords for a compiled mix video. Use when the user asks to write/generate a YouTube title, description, tags, tracklist text, or upload metadata for a finished mix video.
---

# Generate YouTube title/description/tags for a mix video

`src/music_channel/metadata.py` writes a single `<out>.youtube.md` file (title,
description, tracklist, hashtags, Tags-box keywords) for a compiled mix —
Module D / PLAN.md Phase 5. It is read-only with respect to the video: it never
re-encodes anything, it only derives text from the same WAV files (and the same
`--crossfade`) you already gave `video.py`.

## When to use

The user has (or is about to have) a compiled mix video and wants the YouTube upload
text: title, description with a tracklist + timestamps, hashtags, and/or the Tags box
content. Not for the cover image (that's `create-cover-art`) and not for actually
uploading (no upload automation exists yet — this only produces the text).

## How it works

- **Title** — Jinja2-templated from the primary track's profile `title_template`
  (e.g. `liquid_dnb.yaml`'s `"{{ mood }} Liquid Drum & Bass | {{ theme }}"`),
  filling in one sampled `mood` + `theme` from the profile's `moods`/`themes` lists.
  Deterministic per seed, no LLM involved.
- **Tracklist + timestamps** — imports `video.py`'s own private helpers
  (`_duration`, `_ffprobe`, `_fmt`, `_title`, `CROSSFADE_SEC`) instead of
  recomputing the crossfade math, so the timestamps here can never drift from the
  actual rendered video. **`--crossfade` must match what you passed `video.py` for
  this exact mix** — if you don't remember it, check the existing
  `<out>.tracklist.md` sidecar or just don't pass `--crossfade` (default matches
  `video.py`'s own default).
- **Hashtags vs. Tags box** — these are two different YouTube mechanisms and this
  script generates both, deliberately differently: a profile's `hashtags:` field (or
  auto-slugged `display_name`/`moods` if it doesn't have one) becomes the inline
  `#hashtags` line in the description; a separate, broader `build_tags()` keyword list
  (genre, mood/theme phrases, BPM) is meant for **manual paste into YouTube Studio's
  Tags field** — there's no API for that field without an authenticated upload, which
  isn't built yet.
- **`--character <name>` — the girls are the brand.** Pass the featured cover girl
  (e.g. `--character mira`) and her personal hashtags from `characters/<name>.md`'s
  profile block (`mira` → `#mira #mirasmix` + her personality-fit tags) are **prepended
  ahead of** the genre hashtags, so the girl leads the tag list and her tags survive the
  12-tag cap. `run_full_flow.py --character <name>` passes this through automatically.
  Each girl has her own tags; see the `create-character` skill / `CHARACTER_PLAYBOOK.md`.
- **Per-track profile lookup** — parses the `[profile_seed]` suffix already embedded
  in mastered/named filenames (e.g. `Inner Bloom [liquid_dnb_more_melody_898518331].wav`)
  and loads each distinct profile via `profiles.load_genre` to aggregate moods/themes/
  hashtags across a mixed-profile session. Tracks must already be **mastered and
  named** (this is normally the last step before/after `video.py`).
- **Intro blurb — the only LLM call.** Everything above is deterministic; the
  description intro paragraph asks the local LLM. Default model is qwopus
  (`--llm qwopus`), with `--llm gemma` or `--llm none` (skip the call, use a templated
  one-liner) as fallbacks. Loaded then unloaded around that one call, same discipline
  as every other LLM caller in this project. **2-3 short sentences**
  (`lyrics_llm._blurb_system`) — short overall, but the middle beat below was added 2026-06-22.
  **Blurb voice rules (locked 2026-06-22, learned from Mira Vol 1):**
  - **Keep it tight — 2-3 short sentences, lean toward shorter.** The user trimmed the Vol 1 draft
    by hand; don't pad. Each beat is one short clause, no filler.
  - Opens with a self-intro so the listener knows who's speaking — she's the DJ. **The intro can
    fold in the release** in the same breath: `"It's Mira — Vol. 1 is finally out."`
  - Intro must be **understated, not performative**: `"It's Mira"` / `"It's Mira — Vol. 1 is finally
    out"`. NOT `"Hey, it's Mira!"` — she doesn't announce herself, she just shows up quietly.
  - **Why she chose to upload THIS mix (added 2026-06-22, user ask).** In character, her *personal*
    reason for putting this particular mix out / sharing it — tied to her personality, NOT a generic
    "I made this for you". This is distinct from "what it's for": it faces *her* (her motive for
    sharing), not the listener's use-case. Keep it to one short clause — don't over-explain or pin it
    to the volume number. (Mira: making a mix is how she says the thing she won't say out loud — so
    uploading one is her quietly letting people hear it.)
  - Closing beat: honest and simple, warm, direct, a little introspective — like a close friend
    sharing something she loves.
  - **No purple prose**: no metaphors about bodies, feelings settling, space between notes,
    or anything that reads like a lyric (first-pass LLM output for Vol 1 was
    `"I kept the bass warm and the spaces between notes wide so you could finally feel what's been settling under your ribs. 🌊"` — exactly what to avoid).
  - Emoji: one per blurb, inferred by the LLM from her personality — **can vary between volumes**.
    Should fit *her* (warm, soft, calm), not the music genre — Mira Vol 1 = 🌸. Not 🌊 or anything
    genre-coded.
  - **Emoji placement (changed 2026-06-22, user hand-edit):** the emoji sits at the **end of the
    why-she-shared beat (the middle sentence)**, NOT at the very end of the blurb. The closing line
    comes *after* the emoji and ends on a **plain period** — the blurb no longer ends on the emoji.
  - **Locked reference — Mira, Vol 1 (the user's hand-finalized blurb; match this register):**
    `It's Mira — Vol. 1 is finally out. I almost kept this one to myself — but a mix is how I say the things I don't say out loud 🌸 Put it on for the late nights when you'd rather feel something than explain it.`
- **Support note — every video, every time, as two separate lines.** Right after the
  blurb: `metadata.SUBSCRIBE_NOTE` ("Subscribe if you enjoyed the vibe!") then a blank
  line then `metadata.SUPPORT_NOTE` ("Support the channel: https://ko-fi.com/subwavetracks",
  URL in `metadata.KOFI_URL`) — **two separate paragraphs, not one combined sentence**
  (the user explicitly corrected an earlier single-line version 2026-06-18: "this is how
  a good description looks like" with them on separate lines). Neither is LLM-generated
  or configurable per-run — exact same two lines, same order, on every mix going forward.
  The full fixed structure after the blurb, always in this order: blank line →
  `SUBSCRIBE_NOTE` → blank line → `SUPPORT_NOTE` → blank line → `Tracklist:` block →
  `_Total: ..._` → hashtags line. Don't collapse or reorder these — match this structure
  exactly for consistency across every video.
- **No AI-content disclaimer** — decided 2026-06-17 not to include one: YouTube's
  "Altered or synthetic content" rule targets realistic/deceptive synthetic media (deepfakes,
  fabricated real people/events), not stylized AI music or illustrated art, and other
  AI-music channels don't disclose either. See the `channel-brand-identity` memory. The
  separate YouTube Studio upload toggle of the same name still exists as a manual option if
  ever wanted, but isn't used by default and this script can't reach it either way.

## Run it

```bash
# Same track list (+ play order) and --crossfade you gave video.py, plus its --out path.
D:/ai-music/.venv/Scripts/python.exe src/music_channel/metadata.py \
    --out output/<session>/videos/Liquid_DnB_Mix_Vol3.mp4 \
    --volume 3 \
    "output/<session>/sa3/Track A [liquid_dnb_898518331].wav" \
    "output/<session>/ace15/Track B [liquid_dnb_vocal_31308859].wav" \
    ...
# --volume N (REQUIRED)   the volume number this mix is part of -> title's "... | Vol N"
#                         (not "Volume N" -- the user corrected this 2026-06-18)
# --crossfade 0.25        match video.py's value for this mix (default already matches)
# --seed N                pin the mood/theme/blurb pick (default: stable hash of --out's filename)
# --llm qwopus|qwopus_fallback|gemma|none default qwopus (mythos-nano); qwopus_fallback is gemma,
#                         gemma is the lighter non-reasoning fallback, none skips the blurb call
```

Writes `<out>.youtube.md` (same stem as the mp4, `.youtube.md` suffix) with `# Title`,
`# Description` (blurb, `Tracklist:`, total, hashtags line), and a final
`# Tags` section to copy into YouTube Studio.

## Gotchas

- **qwopus is a reasoning model — it ALWAYS burns part of its budget "thinking" before
  any visible answer**, even for a one-line intro. Measured 900-1200 `reasoning_tokens`
  for tasks as small as a single track title. `lyrics_llm.py`'s generator functions
  (including `generate_description_blurb`) budget `max_tokens=2500` for exactly this
  reason — if you ever see `"blurb fallback (empty completion...)"` in the output, the
  model hit `finish_reason: "length"` with its entire budget spent reasoning and zero
  content; the fix is more `max_tokens`, not a longer timeout (generation itself runs
  ~75 tok/s, so even a 2500-token budget only costs a few seconds). Neither a
  `/no_think` prompt directive nor `chat_template_kwargs: {"enable_thinking": false}`
  suppressed this on the model in this project — don't waste time retrying those.
- A small fraction of `(seed, prompt)` pairs hit a genuinely pathological reasoning
  loop — confirmed one case where the SAME seed deterministically burned 4096+
  reasoning tokens and never reached `finish_reason: "stop"`. This isn't fixable by
  raising `max_tokens` further (it's not a budget problem, the chain just doesn't
  terminate for that draw) — if you see the blurb fallback message, just rerun with
  a different `--seed`; a fresh sampling draw reliably escapes it.
- If a track's filename doesn't match the `Name [profile_seed].wav` pattern (e.g. it
  hasn't been through `name_tracks.py` yet), its profile can't be resolved and it's
  skipped for moods/themes/hashtags purposes — `_title()` still uses its display name
  for the tracklist line, but make sure tracks are named first for full metadata.
- The script always goes through LM Studio's load → generate → unload cycle unless
  `--llm none`; don't run it back-to-back with another LLM-using step (lyrics, naming)
  without letting each unload first — they all compete for the same 16 GB VRAM.
  `load_model()` checks `/v1/models` first and skips the reload if the model's
  already resident (saves ~15-20s), so calling it redundantly is cheap, not free.

## Reporting back to the user

- Show the title and the first couple of description lines so they can sanity-check
  tone before pasting into YouTube.
- Point out the path to `<out>.youtube.md`.
