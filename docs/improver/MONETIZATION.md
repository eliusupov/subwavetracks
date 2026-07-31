# MONETIZATION — getting SUB WAVE TRACKS into the YouTube Partner Program

> **Goal:** monetize the channel. Two hurdles, not one: (1) hit the YPP thresholds, and
> (2) pass the human "Inauthentic Content" review that follows — which is where AI music
> channels usually get rejected. Everything below is designed so the channel *already* looks
> legit the day we cross the threshold (you can't fix it retroactively).
>
> **The throughline:** a reviewer must open the channel and see *"this is Mira's channel — a
> character with a voice, putting out curated original mixes,"* **not** "AI DnB upload #40."
> The recurring named girl is both the brand AND the monetization defense.

---

## 1. The YPP thresholds (the mechanical part)

**Baseline (always required):**
- 1,000 subscribers
- Linked AdSense, 2-step verification on, no active Community Guidelines strikes
- Active, real-looking channel

**Plus ONE of these paths:**
- **Watch-time path:** 4,000 valid **public** watch-hours in the trailing 12 months
- **Shorts path:** 10,000,000 valid **public** Shorts views in the trailing 90 days

**Early-access tier** (fan funding only — memberships / Super Thanks, *not* ad revenue):
~500 subs + lower watch-hour/Shorts bar. Ad revenue still needs the full thresholds above.

### Consequence: the clock only runs while videos are PUBLIC
Everything is private/unlisted right now, so **nothing is counting yet.**
- **Build a 3–4 volume buffer first, then flip public** so the watch-hour clock starts and
  never has a gap.
- Long mixes feed the **watch-hour** path; character Shorts feed the **subscriber + Shorts**
  path. We run both.

---

## 2. AI disclosure — NOT required for this channel

YouTube's "altered or synthetic content" disclosure toggle is narrowly about content that could
**mislead a viewer into thinking something real happened** (a real person made to say/do things,
faked real events, photorealistic fake footage). Our content is exempt on both counts:
- **The music** is a creative/artistic work, not a realistic depiction of a real event/person.
- **The cover girls** are stylized anime, not photorealistic real people (animated/unrealistic
  content is explicitly exempt).

**→ Leave the disclosure toggle OFF. No AI disclaimer needed.**

⚠️ **Do not confuse this with the monetization review.** "No disclosure needed" does NOT mean the
"Inauthentic Content" review (§4) is satisfied — that's a separate rule about looking
mass-produced, and it still applies.

---

## 3. Upload schedule

### Full mixes
- **Now (one genre, building from zero): a new Mira volume every 2–3 days.** At zero subs the
  bottleneck is public watch-hours + catalog depth, so more *distinct* long videos = more
  watch-hour surface. Fast cadence is correct here.
- **Same day-of-week slots** when possible (trains the algorithm + subscribers).
- **The one hard rule that keeps fast cadence safe:** every volume must be visibly **its own
  thing** — different cover scenario, different mood, genuinely different tracklist. Fast is only
  dangerous when uploads look *templated*; varied uploads carry no penalty at any speed.
- **When genre #2 arrives: stagger, don't stack** — e.g. DnB Mon, genre-2 Wed — so each *series*
  breathes while the *channel* still posts every ~2 days.

### Shorts
- **2–4×/week**, each fronted by Mira, each advertising a volume. Cheap to produce, strongest
  lever for subscribers + discovery. See §5.

### Buffer-then-public
Queue 3–4 volumes, audit the channel (§4d), **then** go public. Don't start the clock on a thin
channel.

---

## 4. Passing the human review (design for it NOW)

Once thresholds are hit, a human checks the channel against the **"Inauthentic Content"** policy
(2025 successor to "Reused/Repetitious content"). What they weigh, and how we satisfy it:

**a. "Templated content farm, or a real creative series?"** — *the* deciding question for AI
channels.
- ✅ **The recurring named character.** "Mira's series — her look, her voice, her mixes" is a
  creative work. Keep every upload distinct and Mira consistent.

**b. "Original / transformative value?"**
- ✅ Original generated music (never reused), original cover art, curated tracklists, the retro
  frame, Mira's written voice. Keep music on the **chroma-safe original path** — never the
  high-similarity cover path on anything public.

**c. "Reused or repetitious content?"**
- ✅ Use **original Shorts visuals** (fresh renders), not recycled video clips.
- ℹ️ **Nuance:** using our *own* Vol 1 music in our *own* Shorts to promote our *own* video is
  **not** "reused content" — that's normal cross-promotion. "Reused" = others' content, or the
  same thing reposted without transformation. Fresh Mira renders + a CTA = clearly transformative.

**d. "Real channel or an auto-upload pipe?"** — channel-level signals to audit before going public:
- Filled-out About/description, channel banner + avatar (`branding.py`)
- **Organized playlists** ("Mira — Vol 1, 2, 3…") read as a curated series
- **Varied** titles/descriptions in Mira's voice — not identical boilerplate every upload

**e. Clean record:** no copyright strikes, no Community strikes, AdSense linked, 2-step on.

**f. Genuine Shorts:** animated (not stills — see §5). Stills *hurt* this review.

---

## 5. Shorts strategy — "Mira presents her mix"

Each Short = **15–21s vertical (1080×1920) seamless loop**: a *fresh* Mira render (new scenario,
never the cover), subtly animated, over a catchy hook from a volume, with a text CTA framing Mira
as personally putting you onto her mix.

| Ingredient | Choice | Why |
|---|---|---|
| **Visual** | NEW Mira render, vertical, fresh scenario | Original, on-brand, not reused |
| **Motion** | Subtle Wan I2V → seamless boomerang loop | Clears all static-image risks; cheap |
| **Audio** | ~15–21s hook (instrumental / wordless / `horizon`) | Avoids male-voice-over-Mira clash |
| **CTA text** | Mira's voice: "my Vol 1 is out 🎧 — full mix in bio" | This is the *advertising* — funnels to the long video |

**Everything Mira-facing — captions, description, the images, AND the animation — derives from
her personality in `docs/characters/mira.md`** (calm, warm, grounded; cozy/golden-hour/café/dusk
habitats; soft reversible idle motion). No generic anything.

### Why NOT static images (the four stacked risks)
1. **Monetization:** a still + audio is the textbook "low-effort / inauthentic" pattern — can get
   Shorts throttled and *poisons* the §4 review we're trying to pass.
2. **Retention:** Shorts live on the first ~1s + on looping. A still gives the eye nothing →
   instant swipe → algorithm stops showing it.
3. **Reused-content adjacency:** a still is less original than a fresh animated render.
4. **Loop seam:** a still loops trivially but boringly; a *seamless* animated loop racks up
   replays (= counted watch time).

**→ Floor: never ship a true still. Minimum viable Short = fresh render + subtle motion + seamless
loop.**

### Production chain (within GPU budget)
GPU budget: **Wan 5B only, 8-bit, 3.5–3.7s clips** (do not switch models).
1. `art.py` — fresh Mira still, vertical 9:16, prompt from `mira.md`
2. `animate_cover.py` — ~3.6s Wan 5B 8-bit subtle idle
3. `loopify.py` — boomerang (fwd + reversed): raw clip's first≠last frame (~6.5 diff) would snap;
   boomerang makes start==end → ~7.1s seamless pendulum loop
4. ffmpeg `-stream_loop` ×2–3 → ~15–21s (seams invisible: each repeat starts where the last ended)
5. ffmpeg — mux ~15–21s audio hook (fade in/out)
6. ffmpeg `drawtext` — burn in CTA caption in Mira's voice
7. Output 1080×1920

> **Motion constraint from the boomerang:** motion must read in reverse → reversible idles only
> (breathing, hair sway, slow gaze drift). No one-shot gestures (wink/wave) — they look wrong
> reversed. This happens to match Mira's calm personality anyway.

> **NOT the mix path** — that's the long landscape 4K mix compile. Shorts looping is `loopify.py`
> + ffmpeg.

---

## 6. Copyright (ongoing, even after monetization)
- Content ID claims **redirect revenue** to the claimant even on a monetized channel. Keep all
  public music on the **chroma-safe original path** (~0.56 sim). The high `--cover-strength` path
  (~0.85) is a landmine — keep private.
- Fully original generated instrumentals are the safest revenue.

---

## Checklist before flipping public
- [ ] 3–4 volume buffer queued, each visibly distinct
- [ ] Channel banner + avatar + About filled (`branding.py`)
- [ ] Playlists organized as a Mira series
- [ ] Titles/descriptions varied, in Mira's voice (not boilerplate)
- [ ] All music on chroma-safe original path; no Content ID claims piling up
- [ ] AdSense linked, 2-step on, no strikes
- [ ] First batch of animated (never static) Mira Shorts ready to cross-promote
