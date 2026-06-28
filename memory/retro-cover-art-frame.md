---
name: retro-cover-art-frame
description: Retro box-art cover frame (cover_art.py) wrapping AI art + tracklist for videos after Vol1/Vol2; redesigned 2026-06-17 to a white/blue/red/yellow Gundam-HUD-influenced look
metadata: 
  node_type: memory
  type: project
  originSessionId: afa0e1a4-7247-4d4c-8db0-6492d9f16692
---

For videos *after* `Liquid_DnB_Mix_Vol1/Vol2` (2026-06-17), the user asked for cover art
that goes beyond a bare looping still: a fixed **frame** (retro game-box style, retro font,
originally inspired by a PS1-era box-art reference image they shared — an original design,
not a copy, no real console/brand logos) that shows the tracklist and mix name inside it,
where **only the AI art changes from video to video, the frame stays the same**.

- **`src/music_channel/cover_art.py`** (runs under `.venv` — Pillow already installed, no new
  venv) does this in two parts: `generate_art()` → a square 1024×1024 still via `art.generate()`
  (which has optional `width`/`height`/`negative` params for this) with a `RETRO_STYLE` suffix
  auto-appended; `compose_frame()` (Pillow) composites it into the card with a numbered
  tracklist + crossfade-adjusted total runtime (pulled from the same WAVs/order `video.py`
  uses via its own `_title`/`_duration`/`CROSSFADE_SEC` helpers, so cover and video always
  agree), a brand wordmark, vertical tagline strip, and big rotated title.
- **Template/data split is the core design decision:** `BRAND_NAME`, `TAGLINE`, colors, fonts,
  layout are constants at the top of `cover_art.py` — edit once, every future video inherits
  it automatically. Only `--art-prompt`, `--volume`, `--seed`, and the track list are per-call.
  **Brand finalized: `BRAND_NAME="SUB WAVE TRACKS"`** — see [[channel-brand-identity]].
- Fonts: Audiowide, Orbitron (Bold/Black), Share Tech Mono — Google Fonts, OFL-licensed, in
  `assets/fonts/`.
- No AI-content disclaimer is baked into this frame, or anywhere else in the pipeline — see
  [[channel-brand-identity]].
- Vol1/Vol2 themselves were deliberately NOT retrofitted to this style. See
  [[video-stage-art-and-compile]] for the underlying art.py/video.py pipeline.

## Redesign (2026-06-17): white/blue/red/yellow, Gundam-HUD influence

The original frame was a cream card with red/cyan accents and roman-numeral tracklist. The
user pushed back hard on the follow-up render attempts: didn't like the purple/dark tones the
art was coming out in, wanted lighter/white tones with a "retro rusty, slightly scuffed" feel
and a 90s-anime influence on the illustration, felt the frame itself read too close to the
PS1-box-art reference it was inspired by, and specifically asked for a Gundam-anime-influenced
UI look on the frame (color blocking + HUD panel feel), "but not too much." Also wanted plain
numbers instead of roman numerals on the tracklist.

**Why a separate palette, not a recolor of the existing constants:** `branding.py` imports
`CARD`/`INK`/`RED`/`CYAN` directly from `cover_art.py` for the already-shipped, user-approved
avatar/banner (house style). Changing those constants would have silently changed the
avatar/banner too. So the redesign added **new, frame-only constants** instead —
`FRAME_CARD` (240,241,238 near-white), `FRAME_INK` (28,31,38), `FRAME_BLUE` (41,92,163,
cobalt), `FRAME_RED` (188,44,36), `FRAME_YELLOW` (227,174,41, used sparingly) — and
`compose_frame()` now uses only the `FRAME_*` set. `CARD`/`INK`/`RED`/`CYAN` are untouched and
still feed `branding.py`.
**How to apply:** if the avatar/banner ever need a matching refresh, that's a deliberate
separate decision — don't assume changing one palette should change the other.

**Layout changes for a distinct, more HUD-like silhouette:**
- Card is now a chamfered octagon (`_chamfered_rect`, `CHAMFER=46`), not a rounded rectangle —
  double-line edge (outer blue, inner red) plus small `_rivets` bolt-dots at each vertex.
- `_corner_brackets` — small HUD/viewfinder-style L-marks just outside the art window's
  corners, in blue.
- `_hazard_strip` — a small diagonal yellow/black caution-tape strip directly under the art
  window (rendered by compositing a separately-drawn tile so the diagonal stripes clip
  cleanly, then pasting it onto the canvas).
- `_panel_label` — colored chamfered "data-plate" panels behind the brand wordmark (red) and
  "VOL. NN" (blue), white text on top, instead of bare colored text on the card. This was the
  single biggest legibility win for "make it read as Gundam-UI" — plain recolored text wasn't
  enough, the user said "im not seeing any gundam like elements" until the panels were added.
- Tracklist numbering: `_roman()` removed; now plain `f"{i}."`.
- **Tracklist is FLEX-START (2026-06-20, user: "the tracklist should be flex start, top to
  bottom and not try to take the whole space").** Row height was `(avail) // len(titles)`, which
  STRETCHED the gaps to fill the column — so a 12-track list spread out more than a 14-track one.
  Now `row_h = (avail) // max(len(titles), REF_TRACKS)` with `REF_TRACKS=14`: spacing is fixed to
  a full 14-track list (the channel's max/volume), so shorter lists pack from the top at a
  consistent density and leave the bottom empty. Verified on the 12-track Vol 1 frame.
- **Divider + runtime total are PINNED to the BOTTOM of the column** (user 2026-06-20: "the divider
  and time should stick to the bottom, just tracklist not"). They sit at `foot_y = win[3] - 80`
  (a fixed bottom anchor) rather than following `y` under the last track — so ONLY the tracklist is
  flex-start; a short list leaves a visible gap between the last track and the bottom footer.
- **Number + track-name are baseline-aligned on the same row** (user 2026-06-20: "it needs to be
  aligned perfectly, same row"). The heavy numeral font (Orbitron-Black) and the body font have
  different top metrics, so drawing both from the same top-`y` made the `N.` sit high; a fixed pixel
  nudge wasn't exact. Fix: draw BOTH with PIL `anchor="ls"` (left-baseline) at one shared baseline
  `y + name_font.getmetrics()[0]` (row top + the name font's ascent) — deterministic, size-independent.
- Font sizes were nudged up (2026-06-20, all "+2"): track names `_fit_size start 28/min 15`, numerals
  26, brand wordmark + VOL panel 32, runtime total 42, big rotated title `_fit_size start 90/min 46`.
- **Frame background (outer margin around the card) is now PURE BLACK** (2026-06-20, user: "the bg
  of our frame should be black, its almost black now, but not"). `BG` was `(20,19,23)` (near-black
  dark gray) → `(0,0,0)`. `BG` feeds the `bg` palette role, which is inherited UNCHANGED by both the
  adaptive and static palettes (only the 3 accents adapt), so this one constant controls the margin
  on every frame — black for all future videos.

**`RETRO_STYLE`/`RETRO_NEGATIVE_ADD` reworded** (these feed every future render via
`generate_art()`): dropped "dramatic cinematic lighting" / "muted vintage color grading" —
these were the actual cause of the unwanted dark/purple results, not just bad luck on a seed.
Now: "90s anime poster illustration influence, cel-shaded character art, fine ink linework,
bright airy lighting, light cream and white tones, warm rust-orange accents, faded weathered
paper texture, slightly scuffed and worn, retro VHS box art aesthetic, illustrated, not
photographic". Negative now explicitly excludes "purple, violet, magenta, dark moody
lighting, neon purple glow".
**Why:** purple/dark moody tones kept showing up until the prompt stopped requesting the
qualities that produce them (mood lighting + vintage grading skew warm-to-purple on SDXL).
**How to apply:** if future renders drift purple/dark again, suspect the prompt wording before
assuming it's a seed/model issue.

See [[image-gen-model-upgrade]] for the `art.py` base+refiner swap that ran alongside this
redesign.

## Native 4K render (2026-06-21)

The frame canvas was historically a fixed 1920×1080 (and an EARLIER note here said to leave it
there and let `video.py` upscale — that's now SUPERSEDED). When the video default went to 4K
(see [[video-stage-art-and-compile]] — YouTube tiers audio quality by resolution), upscaling a
1080p frame 2× left the text/panels soft and wasted the high-res art. Fix: a single module
constant **`RENDER_SCALE = 2` (alias `S`)** at the top of `cover_art.py` — the ENTIRE layout
(`CANVAS_W/H`, `MARGIN`, `PAD`, `WIN_W/H`, `CHAMFER`, every inline pixel offset, every font
size, every line width, and the helper defaults `_corner_brackets`/`_rivets`/`_panel_label`/
`_hazard_strip`/`_fit_size`) is multiplied by `S`, so the frame is drawn natively at
**3840×2160**. Crisp text + the art window now consumes the full-res still (e.g. the 5376×3072
Vol-1 inner art) instead of a ~1248px downscale. Set `RENDER_SCALE = 1` for the old 1080p frame.
**How to apply:** any NEW pixel literal added to `cover_art.py` must be `* S` too, or it'll be
half-size at 4K. Verified on the Vol-1 4K rebuild (layout fully intact at 2×).

## Adaptive frame palette (2026-06-18)

The frame's `FRAME_BLUE`/`FRAME_RED`/`FRAME_YELLOW` accents are no longer hardcoded per-video —
`compose_frame()` now derives them from the cover art via `palette_from_image(art_path)`
(DEFAULT; `--static-frame` / passing `palette=STATIC_PALETTE` forces the old fixed look). User's
intent: "make the frame's color palette fit the chosen image"; and explicitly **deterministic
pixel extraction, NOT a vision-model call** (when asked, they picked "deterministic from the
image" over "local vision model").

- **Accents-only (user's choice):** card stays light (`FRAME_CARD`) and tracklist text stays
  dark (`FRAME_INK`) so it's ALWAYS legible on any image; only the three accents adapt.
- `palette_from_image`: PIL `quantize(8)` of a ~200px thumbnail → keep VIVID colors (saturation
  ≥0.25, mid value, drops near black/white/gray) → pick 3 HUE-SEPARATED accents ranked by
  frequency×saturation → contrast guard: the two mapped to blue/red roles (panel fills behind
  WHITE text) are darkened to luma ≤120; the yellow role (hazard stripe vs dark ink) is
  brightened to luma ≥160. PIL-only, no new deps, no model call.
- Plumbing: `compose_frame(..., palette=None)`; the helper fns `_rivets`/`_hazard_strip` gained
  color params; `_corner_brackets` already had one. `STATIC_PALETTE` dict preserves the exact
  pre-2026-06-18 look.
- Wired into the full pipeline by [[full-flow-orchestrator]] (`cover_art.py --art candidate.png`
  → the auto_cover anime/JDM still's palette drives the frame).

## In-progress: first real upload ("Volume 1", 2026-06-17)

Combining all 14 tracks from session `output/20260617_172943` (7 sa3 + 7 ace15, no overlap)
into one full-length video — the channel's actual first YouTube upload (user chose "Volume 1"
over continuing the Vol1/Vol2 numbering; those two stay as local-only unreleased drafts).
Track order was randomized between engines per the user's request (`random.shuffle`, not a
saved/reusable script) — the order baked into the current rendered cover/tracklist is:
Inner Tide (sa3) → Mother Natures Embrace (ace15) → Echoes In The Afterglow (ace15) →
Echoing Collapse Into Space (sa3) → Alt Source Melodies (ace15) → Altman - Gravity Falls (sa3)
→ Psychedelic Quantum Warp Drive (sa3) → Inner Bloom (sa3) → Cosmic Morphing Frequency Shift
(ace15) → Tides Of Time (sa3) → Featherlight Emotive Journey (sa3) → Echo Bloom (ace15) →
Echoing Driftwood Bassline (ace15) → Netherton Shore (ace15). Total ~42:01.

Cover art scene iterated several times chasing the user's direction: lone motorcycle rider →
anime girl on a scooter → anime girl standing next to a classic RX-7-style car. Several more
candidate stills were generated directly via `art.py`/`gen_image.py` at its plain 1344×768
default (not through `cover_art.py`'s square `generate_art()`) — `cover_v3.png`,
`cover_v13.png`, `cover_v14.png` in the same `videos/` dir. **Locked in (2026-06-18): the user
picked `cover_v3.png`** (white/silver RX-7, not the previously-requested red) and asked to
insert it directly into the frame, overriding the earlier "make the car red" direction.

Composited via a new `--art <path>` flag on `cover_art.py` (skips `generate_art()`, composites
an existing still as-is) — added because the old flow only supported prompt→generate→compose.
Also added: `compose_frame()` now **center-crops non-square art to a square before resizing**
(cover_v3.png is 1344×768; without this it'd have stretched to fit the square window). Final
file: `output/20260617_172943/videos/Liquid_DnB_Mix_Vol1_Full_cover.png`, same 14-track
order/runtime as below (42:01).

**Done (2026-06-18):** `video.py` recompile with the locked cover (42:01.75 runtime, matches
cover/tracklist), `metadata.py` (`Liquid_DnB_Mix_Vol1_Full.youtube.md` — title "Dreamy
Liquid Drum & Bass | Neon Reflections", tracklist/timestamps, hashtags, Tags-box keywords),
and the upload itself — private, video id `iJSY4hHJEvs` (a first attempt, `m0RuEl1J2Cs`, was
rejected for exceeding the unverified-channel 15min cap; re-uploaded after the user verified
their channel). See [[youtube-upload-pipeline]] for the upload script + OAuth setup details.

**Resume here:** awaiting the user's review of the private upload; no "publish" helper exists
yet for flipping it public — that's either a manual Studio edit or a future follow-up ask.

## `--title` flag added (2026-06-18)

The big rotated title on the card's right edge used to just repeat `BRAND_NAME` (the
channel name, already shown in the top-right wordmark panel) — there was no field for the
mix's own name at all. Added a required `--title` CLI flag to `cover_art.py`; `compose_frame()`
now takes a `title: str` param and renders it in that big-rotated-text slot instead of
`BRAND_NAME`. `BRAND_NAME` stays put in the top-right panel — same split as a game's title
vs. its publisher's logo. Not yet rendered/confirmed by the user (no test WAVs available to
smoke-test end-to-end in the session that made this change) — verify visually on the next
real cover before assuming the sizing/wrapping looks right with a long title string.
