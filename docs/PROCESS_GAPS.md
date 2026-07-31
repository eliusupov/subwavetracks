# Process gaps — found & fixed

A running log of **process gaps**: where the pipeline (or how I ran it) fell short, the root cause, the
fix, and where the fix now lives so it doesn't recur. Newest session on top. This is the "what we
learned" record; the per-stage how-to lives in the skills/agents/docs it points to.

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
- **Fix:** when a procedure exists, follow it; only genuinely user-owned choices get a question.
  ⚠️ The auto-re-render half of this was **REVERSED 2026-07-02 — no re-rolls, ever**: a QC-failed clip
  is salvaged/repurposed if it can be, otherwise dropped and reported (`docs/SHORTS_PROCESS.md` Stage 3,
  `.claude/agents/animation-fixer.md`).
- **Codified:** behavior, not a file.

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
  + CLAUDE.md. ⚠️ Vol 1 was *quick-muxed* onto the already-4K loops (seam not
  beat-aligned); the proper compose-to-music-first flow is now the rule.

### 6. Short titles/descriptions were freelanced — no Shorts metadata guideline existed
- **Symptom:** I hand-wrote Short metadata off-process; `metadata.py` is mix-only (tracklist/Vol N/LLM blurb).
- **Root cause:** the `youtube-metadata` skill + title/description guideline only covered the **mix**.
- **Fix:** extended `youtube-metadata` with a **Shorts teaser section**; the agent hand-writes the Short
  `.youtube.md` to it (agent-writes-all-text — `docs/FULL_PROCESS.md`).
- **Codified:** `.claude/skills/youtube-metadata/SKILL.md`.

### 7. Short metadata VOICE was wrong (twice)
- **Symptom:** first draft = mix-style third-person branding (`Mira — … #Shorts`) and a too-tight
  `It's Mira.` blurb; then I reused the user's *example* lines (which were Mira's DnB Vol 1 copy).
- **Root cause:** no documented Short *voice*; conflated it with the mix blurb; treated an example as a template.
- **Fix:** Short voice = **first-person, in-character INVITE, no girl-name in the title**, fit to her
  personality (a "feeling," not an activity), description = scene→invite→`▶ mix-link`→hashtags, and
  **fresh/unique per Short — never reuse a prior volume's line**.
- **Codified:** `.claude/skills/youtube-metadata/SKILL.md` (Shorts section).

### Still open / manual
- **Related-video link** (Short → parent mix `-CN6_mzZZUE`) is **manual in Studio** — Data API can't set
  it (`.claude/skills/youtube-upload/SKILL.md`).
- **Live description edits** — `youtube_upload.py` implements upload only (the OAuth scope is the full
  `youtube` scope, but there is no update code path), so it can't edit an already-uploaded Short's
  title/description. To change live copy: re-upload, or edit in Studio.
- **`FULL_PROCESS.md`** — un-parked 2026-06-30: now `docs/FULL_PROCESS.md` (genre-agnostic autonomous
  runbook) + per-genre addons `docs/genres/<genre>.md`. This gaps log stays the "what we learned" record.

---

## 2026-06-17 → 07-03 — C: kept getting written to (three separate recurrences)

The rule itself lives in `CLAUDE.md` § Environment (never C: for project I/O — caches, workspace **and
temp/scratch** on D:/E:). What belongs here is *why it came back three times* — each recurrence was a
path the guard didn't cover, not a failure of the rule:

1. **ACE-Step's `ProgressMixin._get_project_root()`** writes `.cache/acestep/progress_estimates.json`
   **relative to `os.getcwd()`** unless `ACESTEP_PROJECT_ROOT` is set. `ace15.py` runs with cwd in the
   repo on C:, so it landed in `<repo>/.cache/acestep/`. Fix: `ACESTEP_PROJECT_ROOT` pinned in
   `cache_env.py` (which is the single source of truth — no per-script copies).
2. **`PIP_CACHE_DIR` was documented but never persisted.** `CLAUDE.md` listed it as the convention,
   but only `HF_HOME`/`HF_HUB_CACHE`/`TORCH_HOME`/`TORCHINDUCTOR_CACHE_DIR`/`TRITON_CACHE_DIR` were
   ever `setx`-ed — so every plain `pip install` filled `C:\Users\elius\AppData\Local\pip\Cache`
   (190 MB found). Fix: `setx PIP_CACHE_DIR "D:\ai-music\pip-cache"`. **A documented env var is not a
   set env var.**
3. **`quality.py` imported `torch`/`torchaudio` BEFORE `cache_env`** (that file was merged into
   `quality_gate.py` 2026-07-31; the guard lives there now) — the documented import order is
   load-bearing: any library that resolves `HF_HOME` once at its own import time gets the wrong path
   permanently for that process. Hadn't visibly bloated C: yet; still a correctness bug. Fix: move the
   `cache_env` import first.

**Verification method (don't re-explain the guard — measure):** when C: grows, `du -sh` the usual
suspects (`~/.cache`, `~/.cache/huggingface`, `AppData/Local/pip/Cache`, `AppData/Local/Temp`,
`AppData/Local/torch_extensions`, `AppData/Local/NVIDIA/ComputeCache`) and cross-check
`reg query "HKCU\Environment"` against what `cache_env.py`/`CLAUDE.md` *claim* is set. Assume the old
fix has a hole until the numbers say otherwise.

---

## 2026-06-18 → 06-20 — YouTube upload lessons (Vol 1)

Mechanics live in `.claude/skills/youtube-upload/SKILL.md`; these are the three things that actually bit:

- **Never launch a second upload off a `wmic`/`tasklist` "no process" check.** A 397 MB resumable
  upload was still in flight, but two `wmic process` scans returned 0 matches and its log was 0 bytes
  (Python block-buffers stdout to a file) — so it *looked* dead, and relaunching created a **duplicate
  video** (`ZgKWu_2P1Ds`). **Wait for the completion notification** (or re-`Read` the `.output` after a
  real delay); never start a duplicate outward-facing action on a single negative process scan. Run
  uploads with `PYTHONUNBUFFERED=1` so progress actually reaches the log.
- **`videos.insert` returning 200 is NOT proof the video will publish.** The first upload
  (`m0RuEl1J2Cs`, 42:01) was rejected *after* backend processing: unverified channels are capped at
  **15-minute** videos. For anything >15 min, confirm the channel is phone-verified (Studio → Settings
  → Channel → Feature eligibility) **before** uploading. The fix is a re-run = a brand-new video id;
  the dead one isn't auto-deleted and `youtube.upload` scope can't delete it → manual Studio cleanup.
- **OAuth "Access blocked: … has not completed the Google verification process"** = the signing-in
  account isn't on the consent screen's **Test users** list. While publishing status is "Testing",
  only listed test users can consent — including the developer's own account. Check that list before
  assuming anything else broke. (Testing-mode refresh tokens also expire ~7 days;
  `get_credentials()` already catches the refresh failure and re-launches the browser flow.)
