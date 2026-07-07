---
name: brand-intro-overlay
description: "Standard beat-synced SUB WAVE TRACKS intro overlay on every MIX video (not Shorts) — brand_intro.py, chroma_glitch style, applied last after 4K"
metadata: 
  node_type: memory
  type: project
  originSessionId: f27b0951-5fa9-4b22-84bf-0bed41775ae4
---

Every **mix video** now opens with a semi-transparent, beat-synced `SUB WAVE TRACKS` brand intro over
the first ~12 s (fades in → dances to the track's beat → fades out); the rest of the runtime is
untouched static cover. This is the **one overlay allowed** on an otherwise-static mix — it is the
documented exception to [[video-static-only]]. **NEVER on Shorts** (Shorts have their own first-person
teaser identity).

**Why:** user asked for a branded, beat-reactive intro sting (2026-07-07) and picked the `chroma_glitch`
treatment as the channel default going forward.
**How to apply:**
- Generator: `src/music_channel/brand_intro.py` (run in `.venv-baker` — needs librosa). Detects the
  song's onset/beat envelope and renders PIL frames → ffmpeg. Styles behind `--styles`; **default =
  `chroma_glitch`** (red/cyan RGB-split + beat-triggered horizontal slice-glitch + scanlines). Rejected
  alternatives were `chroma_bloom`/`chroma_shake` (and earlier `clean/neon/outline/underline`); user
  rejected neon outright.
- `--no-preview` = production run, emits ONLY the ProRes-4444 alpha `.mov` (skips the review mp4). Without
  it you also get `<style>_preview.mp4` = overlay burned over the cover + audio for review.
- **Default/intended behavior (locked 2026-07-07 after a fix):** the wordmark stays **STEADILY VISIBLE
  for the full ~12 s** — it fades in (~0.8 s), holds present the whole time, then does **ONE clean
  fade-out at the very end** (~2.2 s). The **beat only ADDS sparkle on top** (glitch shear, glow flare,
  RGB-split width) — it must NOT gate the wordmark's base visibility. Earlier bug: visibility rode the
  beat, so a quiet bar (~3 s in) made the cream text wash out over bright cover areas and look like it
  "faded then came back." Fix = steady base opacity (0.70) + a constant dark shadow for contrast on
  bright backgrounds + a minimum RGB-split/glow floor, all independent of the beat. If a re-render ever
  looks like it flickers/fades mid-intro, that floor regressed.
- Sting spec: **10–12 s**, fade-in ~0.8 s / fade-out ~2.2 s, steady peak opacity ~0.70, render at the
  video's native res + fps.
- **Prebuilt brand assets** (keyed to *lost myself*'s beat, fine as a generic fallback):
  `assets/branding/intro/chroma_glitch_1080p.mov` and `chroma_glitch_4k.mov`. For true beat-lock on a new
  track, re-render: `brand_intro.py --audio SONG.flac --cover COVER.png --out DIR --styles chroma_glitch
  --no-preview --res 3840x2160 --fps 30`.
- **Applied LAST, after the 4K encode** — same "effects come last" rule as the compose-video 4c layered
  effect. Composite the alpha `.mov` onto the finished video's first ~12 s with
  `overlay=0:0:eof_action=pass`. Short video/single → one pass; long mix → overlay+re-encode only the
  ~15 s head, `concat`-copy the untouched tail. Mechanics live in the **compose-video skill step 6**;
  also wired into CLAUDE.md's STATIC rule + FULL_PROCESS.md video stage.

First shipped on the *lost myself* single (Nadia, liquid_dnb_male_pendulum) — `output/singles/lost myself/`.
