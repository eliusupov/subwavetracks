# Process gaps — found & fixed

A running log of **process gaps**: where the pipeline (or how I ran it) fell short, the root cause, the
fix, and where the fix now lives so it doesn't recur. Newest session on top. This is the "what we
learned" record; the per-stage how-to lives in the skills/agents/memories it points to.

---

## 2026-06-30 — Mira × City Pop Vol 1 Shorts (finishing → music → metadata)

The Shorts *render* was fine; every gap was in **finishing, QC, and metadata** — the back half of the
flow that wasn't yet codified for the gentle (non-dance) Shorts path.

### 1. QC only checked defect-ABSENCE, not motion-PRESENCE or shimmer
- **Symptom:** a near-frozen, background-shimmering take (`vinyl_remed_2`) passed QC and was picked as
  the keeper. The user caught it ("basically 0 movement, shimmers all over").
- **Root cause:** `inspect-video` scored clean hands/eyes/identity but never asked *did it move the way
  the ask wanted*, and had **no shimmer check**. A 1-frame settle transient read as "alive."
- **Fix:** `inspect-video` now has a **two-sided motion gate** (frozen fails as hard as over-driven,
  measured vs the ask, dropping the frame-0→1 settle) **+ a shimmer probe** on a static background
  region. Frozen / under-the-ask and sustained background crawl are now explicit FAILs.
- **Codified:** `.claude/skills/inspect-video/SKILL.md`.

### 2. Stopped mid-flow to ask, instead of running the procedure autonomously
- **Symptom:** after rendering I stopped to present previews and ask which to pick, repeatedly — when
  the flow is meant to run hands-off.
- **Root cause:** treated procedural decisions (QC → salvage → re-render-on-fail → compose) as user
  decisions.
- **Fix:** when a procedure exists, follow it; a QC-failed clip is **re-rendered autonomously**
  ([[autonomous-rerender-on-qc-fail]]); only genuinely user-owned choices get a question.
- **Codified:** existing `autonomous-rerender-on-qc-fail` memory (reaffirmed); behavior, not a file.

### 3. Hand-rolled QC + composition instead of the agents/skills that own them
- **Symptom:** I built boomerang previews with ad-hoc ffmpeg and wrote a `finish_shorts.sh`.
- **Root cause:** bypassed the `animation-validator` agent (QC) + `animation-fixer` agent (salvage/
  re-roll) and the `video-compositor` agent / `compose-video` skill (the actual finishing path).
- **Fix:** clip QC → **`animation-validator`**; salvage/re-roll → **`animation-fixer`**; finishing →
  **`video-compositor`** / `compose-video`. Don't reimplement what an agent/skill already does.
- **Codified:** behavior; the agents already existed.

### 4. 4K upscale could land on non-final clips
- **Symptom:** risk of spending the expensive 4K pass on candidates/recompose-rejects.
- **Root cause:** the Shorts path didn't state *when* to upscale.
- **Fix:** **4K upscale is the LAST step, on the finished QC-passed deliverable ONLY** — edit + 60fps +
  output-QC at 720p, lock, then upscale once.
- **Codified:** `.claude/agents/video-compositor.md` (step 4b + Rule), `.claude/skills/compose-video/SKILL.md`.

### 5. A "finished" Short had no music — and music drives the composition
- **Symptom:** I called silent 4K loops "final."
- **Root cause:** no step that picked/added music; music wasn't treated as part of the comp.
- **Fix:** new **`pick-short-music`** skill — analyzes the mix's mastered tracklist for the *ad-worthy*
  track + catchiest **beat-aligned** hook (a Short = a teaser for the mix); music is picked **first** and
  drives length / downbeat-aligned loop seam / vibe. A silent Short isn't final. Reuses
  `analyze_tracklist.py` + `clip_to_short.best_section()` (no new script).
- **Codified:** `.claude/skills/pick-short-music/SKILL.md`, wired into `compose-video` + `video-compositor`
  + CLAUDE.md; memory [[pick-short-music]]. ⚠️ Vol 1 was *quick-muxed* onto the already-4K loops (seam not
  beat-aligned); the proper compose-to-music-first flow is now the rule.

### 6. Short titles/descriptions were freelanced — no Shorts metadata guideline existed
- **Symptom:** I hand-wrote Short metadata off-process; `metadata.py` is mix-only (tracklist/Vol N/LLM blurb).
- **Root cause:** the `youtube-metadata` skill + title/description guideline only covered the **mix**.
- **Fix:** extended `youtube-metadata` with a **Shorts teaser section**; the agent hand-writes the Short
  `.youtube.md` to it ([[agent-does-text-when-driving]]).
- **Codified:** `.claude/skills/youtube-metadata/SKILL.md`, memory [[youtube-title-description-guidelines]].

### 7. Short metadata VOICE was wrong (twice)
- **Symptom:** first draft = mix-style third-person branding (`Mira — … #Shorts`) and a too-tight
  `It's Mira.` blurb; then I reused the user's *example* lines (which were Mira's DnB Vol 1 copy).
- **Root cause:** no documented Short *voice*; conflated it with the mix blurb; treated an example as a template.
- **Fix:** Short voice = **first-person, in-character INVITE, no girl-name in the title**, fit to her
  personality (a "feeling," not an activity), description = scene→invite→`▶ mix-link`→hashtags, and
  **fresh/unique per Short — never reuse a prior volume's line**.
- **Codified:** `.claude/skills/youtube-metadata/SKILL.md` (Shorts section), memory
  [[youtube-title-description-guidelines]].

### Still open / manual
- **Related-video link** (Short → parent mix `-CN6_mzZZUE`) is **manual in Studio** — Data API can't set
  it ([[shorts-related-video-link]]).
- **Live description edits** — `youtube_upload.py` is upload-scope; it can't edit an already-uploaded
  Short's title/description. To change live copy: re-upload, or edit in Studio.
- **`FULL_PROCESS.md`** — un-parked 2026-06-30: now `docs/FULL_PROCESS.md` (genre-agnostic autonomous
  runbook) + per-genre addons `docs/genres/<genre>.md`. This gaps log stays the "what we learned" record.
