# SHORTS_PROCESS.md — Shorts runbook (genre-agnostic)

> ## ⛔ FOLLOW THIS DOC 1:1 — EXACTLY, EVERY STEP, NO SHORTCUTS
> Same binding contract as `docs/FULL_PROCESS.md`: execute **verbatim, in order, in full** — every
> named skill/agent/script, every *Guides* line — **unless the USER explicitly says to skip or change
> a step.** No "good enough" substitutions (free-handing scenarios instead of **`scenario-scout`**;
> hand-picking a hero instead of **`image-validator`**; re-rolling instead of the NO-RE-ROLL policy).
> Deviation is not your call to make silently — do the prescribed step, or ASK. When in doubt: the doc wins.

The one runbook for producing a volume's **Shorts** — the same autonomous shape as `FULL_PROCESS.md`,
scoped to Shorts. Runs hands-off after kickoff, stopping only at the single human gate (final review
before upload). The flow is **identical for every genre** — per-genre differences layer on via the
**addon** (`docs/genres/<genre>.md`). **A Short is a teaser for the mix**, so it is built AROUND the
mix's mastered music, not the other way round.

## Inputs (set at kickoff, then hands-off)
- **Genre** — `dnb`, `citypop`, or `techno`; loads its addon (`docs/genres/<genre>.md`).
- **Girl** — the recurring character who fronts it (`docs/characters/<name>.md`). **Read her sheet first** —
  render recipe, `dj_voice`, hashtags, flirtiness.
- **Mastered tracklist** — the volume's finished `output/<ts>/tracklist/` (Stage 3 of FULL_PROCESS done;
  every track carries its `.mastered` sentinel). The Short's music is picked FROM this — a Short cannot
  be scored against unmastered audio.

## Kickoff — task list BEFORE generating anything
Same as FULL_PROCESS: write the full task list (concrete tasks + sub-tasks, each stating what/how/which
reference governs it) and track it with `TaskCreate`/`TaskUpdate` — a plan checked against the docs
BEFORE any GPU time. Before rendering ANY hero image the sub-task must name her sheet's exact tag
vocabulary (verbatim, no paraphrase), the wardrobe entry matching the scene, the **~44-token scene
budget** (`docs/ENGINE_NOTES.md`), and the standing gates (identity, mirror-coherence, back-view tag).

**REQUIRED kickoff tasks:** (1) a **`scenario-scout` task** — the Shorts visuals ALWAYS begin by
dispatching `scenario-scout` to invent the **3 Shorts hero briefs** together (mutually distinct by
construction), mandatory, never free-handed inline. (2) the **`image-validator`** and
**`animation-validator`** stages as their own tasks. (3) the single human-gate task (final review).

## Human input (the ONLY one — a review, NOT a mid-flow stop)
**Final review.** The flow runs to "Shorts built" with everything prepared (music picked, heroes
rendered + QC'd, clips animated + validated, Shorts composed, captions written), then stops; you review
and nothing uploads until you sign off (`docs/FULL_PROCESS.md`). The driver **never idle-waits**
— it keeps every stage moving to completion so the Shorts are done and waiting at review time.

> **NO go-ahead prompt before generation — launch autonomously (ENFORCED).**
> The show-the-prompt-first rule (`docs/FULL_PROCESS.md`) is HAND-DRIVEN and is SUPERSEDED here; the audit intent
> (see every command+flags) is served by the `PreToolUse(Bash)` hook auto-logging every launch to
> `output/LAUNCH_LOG.md`. The driver just launches (checking GPU first) and relays live progress.

## Genre addon
Choosing a genre loads `docs/genres/<genre>.md`, which overrides ONLY the genre-appropriate hero scene
and the metadata tags — everything else is this file.

## Budget & count
**Default = 3 Shorts per volume** (distinct tracks/hooks each), budgeted at **~2h total wall-clock
across all 3 incl. QC/salvage/re-render** (~40 min/Short average — size hero-render + animation takes
to fit — compute `budget ÷ per-clip-time = max renders` FIRST, then size the batch to it). Fewer than 3 only if the user explicitly
asks, or the budget is genuinely exhausted with a keeper still missing (report which Shorts shipped and
which didn't fit — don't silently drop to 1).

## Stage 1 — Pick each Short's music *(music FIRST — it drives the comp)*
`pick-short-music` analyzes the volume's **mastered** tracklist for the ad-worthy track + beat-aligned
hook — one DISTINCT track per Short, **never repeat a track across the 3** (`pick-short-music --n 3` or
three separate picks). A silent Short isn't final; the music is picked before the hero so the comp is
beat-aligned to it.

**Guides:** `pick-short-music` skill + `.claude/skills/pick-short-music/SKILL.md` (never random music).

## Stage 2 — Shorts hero images *(needs the girl, not the tracklist)*
Fresh vertical **1080×1920** gens — scenario = *her life* (hobbies/work OR just an ordinary moment
around the house / out and about, whatever fits her habitats), **NOT the genre**
(`.claude/skills/character-scenarios/SKILL.md`). Same scene↔outfit coherence rule as the cover (her `### Wardrobe`
occasion tags), and every cover-pool rule applies (rubric, identity gate, animatability, SFW negative,
token budget, season — see FULL_PROCESS Stage 2 Lane A for the full list; they hold verbatim here).

⚠️ **NEVER reuse a `cover/pool/` image for a Short.** The cover pool is 1920×1080 **landscape**; a
Short is 1080×1920 **portrait**. Reusing one forces a bad crop *and* makes every Short look like the
cover — the Short is supposed to be a different moment in her life, not a re-frame of the same one.
Render Shorts heroes fresh, vertical, always.

- **`scenario-scout` invents all 3 briefs together** so they're mutually distinct — reads her sheet,
  researches real-world ideas online, bounds each brief by the animation-capacity rules (one focal
  motion, low-clutter setting, open pose) AND the YouTube-safety ceiling. **Do NOT free-hand scenarios.**
- **Generate ALL 3 heroes in ONE batched dispatch, not one Short at a time.** Pick all 3 scenarios up
  front (distinct from each other), write all 3 prompts, fire them as one `gen_image.py` call with
  repeated `--prompt`/`--out` pairs (one model load, `--count 4` each). Working Short-by-Short serially
  is how a single Short burns the entire budget on rerolls while the others never get a first attempt.
- **Verify the token budget with the ACTUAL CLIP tokenizer, not a word count** — BPE splits words into
  sub-tokens; a "~44-word" scene can tokenize past 77 with the quality prefix + her scaffold (measured:
  58 words → 106 tokens). Check before rendering:
  ```
  D:/ai-music/.venv/Scripts/python.exe -c "
  from transformers import CLIPTokenizer
  tok = CLIPTokenizer.from_pretrained('openai/clip-vit-base-patch32')
  full = 'masterpiece, best quality, very aesthetic, absurdres, ' + HER_IMAGE_TAGS + ', ' + SCENE
  print(len(tok(full)['input_ids']))"
  ```
  (that order matches `art.py`: quality prefix, then her `image_tags`, then your `--prompt`.)
  Trim the SCENE (never the scaffold) until ≤77 total — over budget, the scene tail is what ships lost.
- **Don't reach for a long negative-prompt list to fight identity — the LoRA already carries it.** Keep
  negatives short and targeted at the ONE failure actually seen (e.g. `cleavage, deep neckline` for a
  wardrobe drift), not an exhaustive defensive list.
- **ALWAYS judge each pool with `image-validator` — never hand-pick a hero.** It gates
  identity/integrity/quality, scores survivors against the rubric, and autonomously rerolls a scenario
  with zero survivors (corrected same scenario, then a DIFFERENT scenario). Non-blocking — run in
  parallel with anything else in flight, but "non-blocking" ≠ skip it.

**Guides:** `scenario-scout` agent · `craft-image-prompt` + `character-scenarios` skills · render →
`generate-image` skill (`gen_image.py`) · **`image-validator` agent (MANDATORY)** +
`docs/cover/IMAGE_SELECTION_RUBRIC.md` · identity gate → `.claude/agents/image-validator.md` · animatability
→ `docs/ENGINE_NOTES.md` · **SFW** → WAI is NSFW-trained and will render explicit output from tame
prompts; `art.py` force-applies `NEGATIVE_SFW = "nsfw, child, loli"`, deliberately SHORT (`_fit_negative`
front-loads it and trims the TAIL, so a long list would push her per-character negatives off the 77-token
cap instead of adding safety) — pass any extra terms per-render via `--negative`
(`docs/ENGINE_NOTES.md` § WAI) · token budget →
`docs/ENGINE_NOTES.md` · season → `docs/FULL_PROCESS.md` · `docs/SHORTS_CAMERA_SCENARIOS.md`.

## Stage 3 — Animate each hero *(NO re-rolls — 2026-07-02 policy)*
**Goal: up to 4 keepers per hero — 3 slow + 1 medium motion, RENDER ALL 4 ONCE, VALIDATE ONCE, NO
RE-ROLLS.** Every motion gets exactly one render and one QC pass; whatever passes/salvages/repurposes
ships, whatever fails is dropped for good — no corrected re-roll, no escalation to `animation-scout` for
a replacement, no GPU dispatch after the initial batch. The 4th motion is the safeguard for the stricter
policy (more shots on goal up front). Order per hero:

1. **`animation-scout` plans 4 distinct, in-character motions:** **3 slow/subtle** (blink, head-tilt
   ~15-20°, a soft smile easing in, hair-strand drift — each still carrying the "alive" layer where
   physically appropriate, a gentle breath/fabric response) **+ 1 medium motion pushed to the hard
   ceiling** (torso/whole-body — weight-shift, contrapposto sway, a subtle lean), mirroring the
   idle-cover's "small motions" rule (`docs/ENGINE_NOTES.md`) scaled to 4. Each must be an
   ACTUAL visible movement — not so locked it reads frozen (a frozen-fail can't be re-rolled anymore).
2. **Dispatch all 4 motions back-to-back, one take each** (`--count 1`, or `--count 2` at most as a
   cheap safety margin on a risky motion — lean toward `--count 2` more readily than before, no re-roll
   to fall back on). "Back-to-back" = **sequential, NOT concurrent** — don't stop to validate motion 1
   before dispatching 2-4, but DO wait for motion 1's `--dispatch` task to finish (output file exists)
   before firing motion 2's. **Firing a new `--dispatch` before the prior process exits crashes both**
   (Windows Task Scheduler shares a console; the earlier task's exit sends a window-CLOSE that kills its
   still-running siblings — confirmed 2026-07-02, 4 of 5 back-to-back dispatches died with `forrtl:
   error (200)`). So: fire one, poll for its output file, THEN fire the next — no QC pause between them,
   no concurrent dispatches.
3. **Only once all 4 takes exist**, run `animation-validator` on the batch, ONE pass, no follow-up
   renders. `animation-fixer` then salvages a near-miss (ffmpeg trim/stitch, no GPU) and banks any
   REPURPOSE take under its real role — **but does not re-roll or escalate a clean FAIL**; that motion
   is dropped. **Keep EVERY motion that passes/salvages/repurposes** (all composited together for footage
   variety, not one repeating loop) — a hero can ship with 0 to 4 keepers. Report the exact count and
   which motions didn't make it (diagnosis only, not a fix attempt).

720p vertical 9:16 (720p-native; 480p chaotic). Read her sheet first (motion fits personality).

**Guides:** `animation-scout` + `animation-validator` + `animation-fixer` agents (plan 4 → QC-verdict
once → salvage/repurpose, NO re-roll → keep all passers) · `docs/ANIMATION.md` ·
`docs/SHORTS_ANIMATION_PLAYBOOK.md` · I2V prompt rules → `.claude/agents/animation-scout.md` · QC
loop/budget → `docs/ANIMATION.md` · realism → `.claude/skills/compose-video/SKILL.md` · 60fps + robotic-motion QC →
`.claude/skills/compose-video/SKILL.md`.

## Stage 4 — Compose each Short
Hand ALL kept keepers to the **`video-compositor`** agent, which cuts between them across the Short's
runtime (or loops the ONE keeper if only one survives). It builds the Short to the Stage-1 music (true
9:16, 60 fps via RIFE), realism-touches-up + A/Bs each beat vs the original (keeps the more realistic),
then QCs the OUTPUT vs the ask and re-composes if it fails.

**4K = CLIP-FIRST: RIFE + Real-ESRGAN-upscale each UNIQUE ~65-frame keeper clip ONCE, THEN compose the
runtime from the already-4K clips — NEVER upscale the composed/extended timeline** (it thrashes the GPU
and silently truncates via cv2's flaky HEVC decode; user 2026-07-04). Holds for a single looped clip AND
a multi-clip cut — see `compose-video` §B. Finish via `shorts/upscale_4k.py` (NVENC).

**Guides:** `compose-video` skill §B (never upscale a pre-extended timeline) · **`video-compositor`
agent** · edit ONE clip into a full dance Short (`clip_to_short.py`, no re-render) → `animate-dance-short`
skill · output QC → `.claude/skills/inspect-video/SKILL.md` / `animation-validator` agent · H.265
always → `.claude/skills/compose-video/SKILL.md` ·
effects opt-in, applied LAST → `CLAUDE.md`.

## Stage 5 — Caption, metadata, then gated upload
Caption in HER voice via `caption-character-short` — **FIRST-PERSON, a quiet self-intro invite** (Shorts
= first-person invite), her hashtags. **Stop for review.** After sign-off: upload
`--privacy private` (default). Set the **"Related video"** link to the mix in Studio — the API can't set
it (`.claude/skills/youtube-upload/SKILL.md`).

**Guides:** `caption-character-short` skill + the Shorts section of
`.claude/skills/youtube-metadata/SKILL.md` · `youtube-upload` skill · `.claude/skills/youtube-upload/SKILL.md` ·
`docs/FULL_PROCESS.md`.

## Cross-cutting rules (apply at EVERY stage — not optional, not from memory)
Identical to FULL_PROCESS:
- **GPU:** CHECK before any GPU job (don't assume busy; cloud session = often free → foreground); never
  overlap two model loads; batch a pool as ONE call; recheck after ~5 min if busy →
  `docs/ENGINE_NOTES.md` § GPU serialization.
- **Run style:** long jobs in background, chat stays live, milestones + ASCII bar + ETA →
  `docs/ENGINE_NOTES.md` § Running long jobs + `CLAUDE.md` § Environment. **Launch autonomously — NO
  go-ahead prompt**; every launch auto-logged to `output/LAUNCH_LOG.md`.
- **Seedless everywhere** (`docs/FULL_PROCESS.md`). **Agent writes all text**
  (captions/metadata/prompts/vision-QC) — there is no local text LLM → `docs/FULL_PROCESS.md`.
- **Cleanup:** delete every stage's intermediates as soon as its deliverable exists →
  `CLAUDE.md § Housekeeping`. **Never write on C:** → `CLAUDE.md` § Environment (recurrence root
  causes: `docs/PROCESS_GAPS.md`).
- **Never delete rendered clips** — not even a losing/superseded take →
  `.claude/agents/animation-fixer.md` § Housekeeping.
- **Nothing uploads before the user reviews** → `docs/FULL_PROCESS.md`.
- **After any verified change mid-run, sync the docs it touches in the same turn** →
  `CLAUDE.md` § Behavioral Guidelines.
