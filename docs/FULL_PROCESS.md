# FULL_PROCESS.md — autonomous volume runbook (genre-agnostic)

> ## ⛔ FOLLOW THIS DOC 1:1 — EXACTLY, EVERY STEP, NO SHORTCUTS (user 2026-07-05)
> This runbook is BINDING and must be executed **verbatim, in order, in full** — every stage, every
> named skill/agent/script, every *Guides* line — **unless the USER explicitly says to skip or change
> a step.** Do NOT substitute a "good enough" shortcut for a prescribed step (e.g. `master_tracklist.py`
> instead of the Stage-3 **auto-master** studio path; hand-ordering instead of running the
> **`sort-tracklist`** skill; skipping the **Kickoff TaskCreate** task list; free-handing scenarios
> instead of **`scenario-scout`**). If a step seems unnecessary or a shortcut seems fine, that is NOT
> your call to make silently — **do the prescribed step, or ASK the user first.** Every deviation this
> project has regretted came from quietly deciding a documented step didn't matter. When in doubt: the
> doc wins.
>
> **Why (the Nadia Vol 1 run, 2026-07-05 — all four shortcuts above are its actual regressions):** on
> that ONE run the driver used `master_tracklist.py` (−12 LUFS baseline) instead of the Stage-3
> auto-master studio path, hand-ordered the mix instead of running `sort-tracklist`, skipped the
> Kickoff `TaskCreate` list, and free-handed early scenarios instead of dispatching `scenario-scout`.
> Every one was caught by the USER, not by the driver, and every one forced a costly redo.

The one end-to-end runbook for an **autonomous** volume: runs hands-off after kickoff, stopping only
at the two human gates below. **You are involved exactly twice** — pick songs in the morning, review
the finished video before upload — and **everything else is done for you, ready and waiting** at each
of those two points. No stage should ever need you in the middle. The flow is **identical for every genre** — the per-genre differences
live in a small **addon** that gets layered on (see *Genre addon*). CLAUDE.md is the pipeline map;
the per-stage how-to lives in the skills/agents this points to. Un-parked 2026-06-30.

## Inputs (set at kickoff, then hands-off)
- **Genre** — `dnb`, `citypop`, or `techno`. Each genre's LoRA/params are already dialed in
  `config/genres/*.yaml`. Choosing the genre **loads its addon** (`docs/genres/<genre>.md`).
- **Girl** — the recurring character who fronts it (`docs/characters/<name>.md`). **Read her sheet first** —
  render recipe, `dj_voice`, hashtags, flirtiness. Genre is chosen first, girl second.

## Kickoff — break the run into tasks + sub-tasks BEFORE generating anything
Before Stage 1 starts (and before any render/generation call for a later stage), the driving agent
writes the **full task list for this run** — not just the 6 pipeline stages, but concrete tasks +
sub-tasks, each stating (a) exactly what to do, (b) exactly how to do it (the command/flags/recipe),
and (c) which reference material governs it (the skill/doc/character sheet section it must follow).
Track it live with `TaskCreate`/`TaskUpdate`. This is a plan checked against the docs **before** any
GPU time is spent, so a documented rule (token budget, scene↔outfit coherence, mirror-coherence,
back-view tag, identity vocabulary, etc.) is applied on the FIRST render, not discovered after a bad
batch. Concretely, before rendering ANY character image, the sub-task must name: her sheet's exact tag
vocabulary to pull from verbatim (no paraphrase), the wardrobe entry matching the scene, the
**~44-token scene budget** (`docs/ENGINE_NOTES.md`), and the standing gates (identity, mirror-
coherence, back-view tag). Skipping this step is how a "cozy knitting" scenario shipped bright-orange
hair and a doubled fishtail braid instead of Nadia's auburn single russian braid (2026-07-02) — the
prompt was written free-hand against a rough idea instead of against her sheet + the token-budget rule.

**REQUIRED kickoff tasks — the task list MUST include these every launch** (so a stage can't be
skipped from memory): (1) a **`scenario-scout` task** — the Lane-A visuals ALWAYS begin by dispatching
the `scenario-scout` agent to invent the 1 cover + 3 Shorts briefs (mandatory, user 2026-07-03: don't
free-hand scenarios inline — Stage 2 Lane A). Create this task at kickoff and make the cover-pool +
Shorts-hero tasks depend on it. (2) the two human-gate tasks (track pick, final review). Add other
required-agent stages (`image-validator`, `animation-validator`) as their own tasks too.

## Human inputs (the ONLY two — and NEITHER halts the flow)
**These two are the ENTIRE human involvement — but they are ASYNC inputs, NOT stops.** The flow
**never pauses to wait for you.** You supply two things whenever you get to them (hours apart is fine):
your **track pick** and your **final sign-off before upload**. Everything else runs itself, continuously,
and is **ready and waiting** by the time each input arrives — no questions, no mid-flow approvals,
nothing half-done for you to finish. **The driver NEVER idle-waits on a human input** — it keeps every
other stage moving to completion. If the flow is ever blocked solely because it's "waiting for you," that
is a BUG in how it was run: re-check what can proceed without the input and push it. If a stage would
*need* you mid-build, it's not done.

> **NO go-ahead prompt before generation in this flow — launch autonomously (ENFORCED).** The standing
> show-the-prompt rule is: before a **hand-driven one-off** gen (`animate_cover.py`, `art.py`/
> `gen_image.py`, music, remix), quote the complete prompt string + any non-default flags (frames/steps/
> quant/loop/chain) in chat and wait for a go-ahead (user 2026-06-20) — generation costs minutes per run,
> so a wrong or weak prompt gets caught before you pay the render time, not after. That rule is
> **scoped to the hand-driven path and is SUPERSEDED inside this autonomous runbook** (user 2026-07-03:
> "it's an autonomous flow… i am not supposed to talk here") — stopping to ask "shall I launch?"
> before a music/image/animation run **violates the two-gates contract above**. Instead the *audit*
> intent of that rule (be able to see the exact command+flags of every run) is served **without a stop**:
> a `PreToolUse(Bash)` hook (`.claude/hooks/log-launch.ps1`, registered in `.claude/settings.json`)
> **auto-records every generation/render launch** — the fully-resolved command + flags, timestamped — to
> `D:\ai-music\yt-workspace\output\LAUNCH_LOG.md`, non-blocking, **on every launch**. So the driver
> **just launches** (checking GPU first per the cross-cutting rules) and relays live progress; the user
> reviews the launch log if they want, and redirects at gate 1/2 — never by being asked mid-flow.

1. **Track pick (async — NOT a stop)** — the candidate pool is generated, PQ-gated, and ready
   (typically overnight); **whenever you get to it** (the user 2026-07-03: "in a few hours I will pick the
   tracks, the rest can go on without me") you choose keepers into `output/<ts>/tracklist/` (prefix files
   `NN ` — `01 sunbeam.flac` — to set a custom DJ order; the prefix is stripped for display). *For a
   coherent order, the **`sort-tracklist`** skill suggests one by energy arc / key compatibility /
   brightness — run it on the picked folder to get a starting NN order.* **The pick NEVER halts the
   pipeline** — it gates ONLY the stages that need the actual chosen tracks (Lane B: name → master →
   video → Shorts music → metadata). While the pick is outstanding, the driver **keeps running and drives
   ALL of Lane A to full completion** — the girl's cover pool, idle animation, Shorts heroes, plus their
   QC / salvage / re-render loops — so it's done and waiting, not idling. **The driver must NOT sit at the
   pick** — Lane B simply parks at its first data-dependency (the tracklist) and **auto-resumes the moment
   the pick lands** (detect `tracklist/` populated → run Stage 2.5 naming → 3–6), then runs to done with
   no further input. Report status ("Lane A complete; Lane B parked on the pick") — never "waiting for
   you" as if stopped.
2. **Final review** — flow stops at "video built" with **everything else already prepared** (mastered
   tracklist, mix video, Shorts, metadata all done); you review the finished video and nothing uploads
   until you sign off.

Everything before, between, and after these two gates is autonomous.

**Seedless on every run — never pass `--seed`** (user 2026-06-28, standing rule for music, image AND
animation; the scripts already default to a fresh `random.randint` when it's omitted, so the rule is
just: leave it off). *Why:* the user wants the natural spread of fresh random seeds every take —
pinning one collapses exactly the variation they're after (this came out of chasing the "music sounds
same" problem). **Caveat:** for an A/B comparison (LoRA-scale sweeps etc.) hold the *other* variables
constant and let the seed stay random — do **NOT** reintroduce a fixed `--seed` to control the test.

**The agent writes all text/vision when driving — QWOPUS never loads.** When the flow runs through a
Claude Code session, this live session produces every artifact the local LLM used to ("the model making
the call to action does what the local model would have", user 2026-06-28). *Why:* QWOPUS is 19.6 GB
and fights ACE + the WAI image model for the 16 GB card — with the agent supplying the text the GPU is
only ever ACE or the image model. The five task-points and their injection hooks:

| task | hook |
|---|---|
| Lyrics (vocal takes) | agent writes → `ace15.py --lyrics-file <f>`, or `run_full_generation.py --lyrics-file <f>` for batch passthrough (vocal profiles only). **Ceiling:** one `--lyrics-file` = the SAME lyrics for every vocal take in the batch — for distinct per-take lyrics, call `ace15.py` per take. |
| Track naming | agent renames the files directly (skip `name_tracks.py`'s LLM path) |
| Metadata / description | agent writes → `metadata.py --blurb-file <f>`, or hand-write the `<mp4>.youtube.md` sidecar |
| Cover prompt | agent writes → `gen_image.py --prompt "…"`, or `run_full_flow.py --cover-prompt "…"` |
| Cover vision-QC | agent `Read`s the rendered PNGs and judges (the `image-validator` agent) |

## Genre addon
Choosing a genre loads `docs/genres/<genre>.md`, which overrides ONLY these slots — everything else
is this file:
- **generation** — candidate count, vocal/instrumental split, profiles, entry script, lyric world
- **mastering** — which master path (Stage 3)
- **cover scene** — the genre-appropriate scene for the girl (she stays full-frame, on-recipe, clean)
- **metadata** — genre tags + any required `--genre` pin

Adding a genre = drop a new `docs/genres/<g>.md` addon; the flow below is unchanged.

## Stage 1 — Generate the candidate pool *(per addon: count / split / profiles / entry)*
Generate per the addon's spec; LoRA/temp/length come from the genre profile, and per-take
**arrangement** from the profile's `structure:` block (a data-driven section skeleton for the genres
that carry one — techno / DnB / citypop / mallsoft; genres without one render the bare
`[Instrumental]` token and ACE self-arranges). Output to `output/<ts>/candidates/`. No `--seed`.

**Minimize model reloads — on ALL generations, always batch.** Every generation run (`--target` gate
mode AND `--takes` pick-from-many mode) should load the ACE engine as FEW times as possible: reloading
per take wastes the ~load cost each time. ACE gen (`.venv-ace15`) and PQ scoring (`.venv`) are
cross-venv subprocesses so the model can't stay resident across the whole run, but **`--batch`
(default 6)** is the reload lever in both modes:
- **`--target`** — N takes/profile/round on ONE model load; the gate scores the whole batch (GPU is
  free again once the gen subprocess exits, so scoring needs no CPU fallback), then reloads only for
  the next batch. Extra passers past `--target` within a round are kept.
- **`--takes`** — each same-kind block (all-instrumental, then the last `vocal_takes` sung) is issued
  as ONE call chunked to `--batch` takes/profile, instead of one reload per take — e.g. the default
  6-profile x 4-take prepare run drops from 4 reloads to 2 (one instrumental batch, one vocal batch).

Raise `--batch` for even fewer reloads; drop to `--batch 1` only when you need exact per-take control
(e.g. re-calibrating a floor by ear on individual takes). Same principle everywhere: batch a pool as
ONE call, don't reload per item.

**Optional autonomous quality gate (the good/bad selector).** Generation can run through the
per-genre PQ gate (`run_full_generation.py --target N`, `quality_gate.py` — Audiobox **PQ** floor +
artifact veto, the ONE metric that matched the user's ear; PMI/CE/CLAP/PAM/FAD all failed) so the
human track-pick (gate 1) chooses from vetted takes instead of the raw pool. Floors are
**ear-calibrated per genre** (techno 7.95, liquid_dnb 7.95, citypop 8.15, mallsoft 7.95 — `quality_gate.py`
`GENRE_GATES` is authoritative, these numbers move) and
**kind-aware** — SUNG takes cluster higher, so a genre can carry a separate `pq_floor_vocal`
(liquid_dnb vocal **8.08**; techno is instrumental — vocal deferred until a vocal-techno LoRA, its
current LoRA is instrumental-trained). Move a floor DOWN only for a take the user calls good that it
wrongly rejected, never to admit "decent." **Rejects are DELETED by default** (score logged to
`qc_report.md` first); `--keep-rejects` preserves them only for re-calibrating a floor by ear.
See `docs/ENGINE_NOTES.md` (why PQ won, and § Duration).

**Guides:** `generate-tracks` + `write-lyrics` skills · engine params/profiles → `docs/ENGINE_NOTES.md`
· per-genre gen spec → `docs/genres/<genre>.md` · structure authoring → `structure-creator-for-genre`
· **lyrics are ALWAYS written through the `write-lyrics` skill — never free-written**; the skill's
procedure drives `docs/lyrics/LYRIC_CRAFT.md` + `docs/lyrics/genres/<genre>.md` (genre file OVERRIDES the
universal craft) + `docs/lyrics/GUIDELINE_PROMPT.md` + diversity/avoid-list → `docs/lyrics/LYRIC_CRAFT.md §14`
· vocal duration sizing → `docs/ENGINE_NOTES.md` § Duration · run discipline (check GPU
first, background + live progress) → `docs/ENGINE_NOTES.md` § GPU serialization + § Running long jobs
+ `CLAUDE.md` § Environment.

## Stage 2 — Fork into two lanes
On generation done the flow splits:

**Lane A — girl visuals (runs WHILE you pick; needs the girl, not the tracklist):**
- **Cover — a SCENARIO POOL, then the user PICKS (never one auto-picked headshot).** Covers follow the
  **`character-scenarios` skill** + `docs/cover/docs/COVER_STILL_FLOW.md`: pick a **few** character-true
  scenarios (scene × outfit × pose × time-of-day, each expressing HER personality per
  `docs/characters/<name>.md`) and render **4 candidates per scenario** (`--count 4`) — pick the best of the
  4, re-roll a fresh 4 only if none fit (user 2026-06-29, reduced from ~10-scenarios-×-1). **This does
  NOT halt Lane A** (user 2026-07-03: the flow keeps running without you): the mandatory `image-validator`
  agent picks the **working cover** autonomously so idle animation + downstream proceed to completion, and
  the pool is **surfaced for optional async override** — the same async-pick shape as the tracks. If the
  user later swaps the cover, the idle animation re-runs on the new pick; until/unless they do, the
  validator's pick stands and Lane A finishes. Do NOT sit and wait on a cover pick, and do NOT ship a
  single un-validated render.
  - **Scenarios read as HER, from her sheet — NOT the genre.** Draw scenes from her habitats +
    hobbies/**work** — but that's not the whole menu: **ordinary moments (making coffee, walking
    somewhere, texting on the couch, just existing in her space) are equally valid**, not every
    scenario needs a named hobby or job (the same "her life, not the video's genre" rule as the Shorts
    heroes, `.claude/skills/character-scenarios/SKILL.md`). *Guide:* her sheet's `### Habitats` / `### Pastimes` /
    `### Work` + `docs/characters/CHARACTER_PLAYBOOK.md` — plus just picturing her in an everyday moment
    consistent with her habitats even when it's not on those lists.
  - **MANDATORY, and the FIRST Lane-A step: dispatch the `scenario-scout` agent to invent the 1 cover +
    3 Shorts scenario briefs** (all 4 together, so they're mutually distinct by construction) — it reads
    her sheet, researches real-world scenario ideas online (so the pool doesn't keep recycling the same
    handful of scenes), and bounds every brief by the animation-capacity rules below (one focal motion,
    low-clutter setting, open pose) AND the YouTube-safety ceiling, before `character-scenarios`/
    `craft-image-prompt` turn a brief into an actual render prompt. **Do NOT free-hand the scenarios
    yourself** (user 2026-07-03: a run drafted them inline and skipped the scout — don't) — the scout is
    a required stage with its own kickoff task (see *Kickoff*). It's non-GPU + non-blocking (run it while
    generation is still going), but "non-blocking" means don't idle-wait on it, NOT skip it. Use it
    especially when a scenario keeps failing (wardrobe/wrong pose fights the model repeatedly, e.g. a
    hobby scenario that keeps drifting risqué) — swap it for a fresh scout-sourced brief instead of
    rerolling the same losing concept again.
  - **Scene ↔ outfit MUST be coherent — dress the occasion, not at random.** Her `### Wardrobe` is
    keyed BY occasion (At home / Going out–behind the decks / Social) with its own prompt tags per
    entry — MATCH the outfit to the scenario. A home scene gets her **at-home** look
    (`black ribbed tank top, black bike shorts, bare feet`), not a going-out slip dress; a social/beach
    scene gets the dress; the decks get the going-out look. Don't put a cocktail dress in her kitchen
    (Nadia rendered in a slip dress "at home" 2026-07-02 — the outfit ignored the scene). *Guide:* her
    sheet's `### Wardrobe` (per-occasion tags) + `### Food & home` for the home scene's props/setting,
    and **`docs/WARDROBE_GUIDELINES.md`** for the general combination rules (3-color/60-30-10, proportion,
    fit, complete-the-look) that keep the outfit coherent under her palette.
  - **READ her sheet FIRST and use her EXACT documented tag vocabulary — do NOT paraphrase.** Every
    girl's sheet carries a `### How her personality comes through in photos` menu (mood/expression,
    setting/lighting, pose tags) + a `### Flirtiness` block. Pull tags **verbatim** from those lists;
    don't substitute generic synonyms (e.g. Nadia's flirty beat is her documented `alluring gaze,
    slight smile, looking at viewer` / rare warm `soft genuine smile` — NOT an invented `confident
    alluring gaze`, and **never `smirk`** which renders badly for her). The tags are load-bearing:
    they're what makes the render read as *her*, and they're tuned to her LoRA.
    - **Default expression is her sheet's default** (e.g. Nadia = soft/gentle; her cool/confident/
      `arms crossed` edge is **opt-in only**, for a scene that specifically calls for it — the
      decks, a hard-look beat — never the pool default).
    - **Flirtiness = her documented level, applied HER way** — only **a couple** of the pool carry
      **one** restrained cue from her flirty list; never the whole pool, never overt (`seductive`/crude),
      never above her dial. Name every clothing color (black is Nadia's palette; WAI greens unnamed
      clothes).
    - **Season-match the scene — CHECK TODAY'S DATE FIRST, then theme scenario + wardrobe + light to
      that real-world season** (user 2026-06-29: "its summer currently, we cant make winter videos or
      shorts, it needs to make sense"). N. hemisphere: Jun–Aug summer, Dec–Feb winter, etc. Summer =
      bright airy light, greenery, open windows, iced drinks, light clothing (cropped tee, tank,
      sundress); AVOID snow, frost, bare trees, turtlenecks/heavy sweaters, "cozy fireplace winter".
      **Put the season IN the prompt** — WAI drifts off-season on its own (a generic "cozy morning"
      pulled a **winter** kitchen: snow out the window, cable-knit turtleneck), so write "bright summer
      kitchen, green plants, sunlight". Season-neutral interiors (record shop, café) are fine
      year-round. Applies to the Shorts heroes too.
    - Use `craft-image-prompt` if a scenario idea is thin — but the personality tags still come from her
      sheet, not the crafter's imagination.
  - **On-recipe render:** `gen_image.py --engine wai --character <name>` (loads HER LoRA UNet-only at
    her scale/CFG/steps + appends her identity scaffold), 1920×1080, `--hidiffusion` above 720,
    `--no-upscale` for the pool (upscale only the pick). Batch ALL scenarios (× 4 candidates each) in
    ONE model load via repeated `--prompt`/`--out` pairs. **QC every candidate against her locked features** (hair/eyes/braid/build)
    as a hard identity gate BEFORE scoring the scene (`.claude/agents/image-validator.md`).
  - **ALWAYS judge the pool with the `image-validator` agent — never pick a candidate by eyeballing
    it yourself.** Gates identity/image-integrity/overall-quality first (the three that matter most —
    the integrity gate is a region-by-region artifact scan, explicitly including hands/fingers AND any
    object/prop in frame that doesn't belong), scores survivors against the rubric, and if a scenario
    comes back with zero survivors it autonomously rerolls (corrected same scenario, then a DIFFERENT
    scenario if that also fails) rather than just reporting a dead batch. **Mandatory, not optional** —
    the driving agent picking manually is exactly how a hallucinated prop (an ice-cream blob sitting by
    her hand in an unrelated "reading" scene) slipped through as a shipped pick 2026-07-02: it read as
    "minor" to a quick human-style glance but is precisely the kind of artifact the agent's systematic
    checklist exists to catch. **This stage is a non-blocker** — dispatch it whenever a pool exists; it
    runs in parallel with any other stage already in flight (mastering, video compose, etc.) — but
    "non-blocking" means don't wait idle for it, not "skip it."
  - **After the pick:** upscale the chosen one, compose full-frame via `cover_art.py --style plain` (4K),
    **clean** — no frame/overlay/text, she IS the brand (`.claude/skills/create-cover-art/SKILL.md`) — then feed it to
    the idle animation. **Delete the unused pool renders** (user rule, `CLAUDE.md § Housekeeping`).
  - **`--out` MUST include a file extension** (`…/nadia_cover.png`). `art.py` saves via PIL, which
    infers the format from the extension — a bare stem (`…/nadia_cover`) renders all 50 steps then dies
    at save with `ValueError: unknown file extension` (whole batch wasted). Always end `--out` in `.png`.
  *Guides (cover pool):* scenario ideation → **`scenario-scout` agent** · `character-scenarios` +
  `craft-image-prompt` skills · render mechanism (detached unload-LLM/generate/reload) → `generate-image`
  skill (`gen_image.py`) · compose the pick full-frame → `create-cover-art` skill (`cover_art.py --style
  plain`) · judging → **`image-validator` agent** +
  `docs/cover/IMAGE_SELECTION_RUBRIC.md` + the loop/logging (incl. the green-leak negatives + the
  render-1080-hidiffusion→downscale rationale) → `docs/cover/docs/COVER_STILL_FLOW.md` · identity gate →
  `.claude/agents/image-validator.md` · animatability (uncluttered bg, one prop, still catchy —
  **subtle ≠ timid**, the cover still has to be catchy) → `docs/ENGINE_NOTES.md` · YouTube-safe: WAI is
  NSFW-trained and will render explicit output from a tame prompt, and the nudity terms are **not**
  auto-applied (`art.py` force-applies only `NEGATIVE_SFW = "nsfw, child, loli"`), so pass any extra
  terms per-render via `--negative` → `docs/ENGINE_NOTES.md` § WAI · token budget →
  `docs/ENGINE_NOTES.md` · season → the season rule above.
  - **Don't repeat `art.py`'s quality prefix in `--prompt`.** `art.py` already prepends `masterpiece,
    best quality, very aesthetic, absurdres` to every wai render, and appends the character's identity
    scaffold (`nvgirl, auburn hair, single braid, teal eyes`) AFTER your prompt. CLIP truncates at 77
    tokens, so a bloated scene prompt pushes the identity tags off the end → she renders **off-identity**
    (wrong hair, braid dropped — happened to Nadia 2026-07-02). Keep the scene ≤ ~44 tokens; verify the
    full prompt fits with the CLIP tokenizer if unsure. Watch the log for `truncated because CLIP can
    only handle sequences up to 77 tokens` — if the truncated part is her scaffold, the render is void.
- **Idle-loop animation** — `create-cover-animation` / `animate_cover.py` (Wan is 720p-native:
  downscale the still to the 720 bucket → animate → upscale the clip back to 4K via `upscale-frames`);
  **`animation-validator`** QCs the pool (`inspect-video`) → per-take verdict incl. **repurpose** (a take
  that misses its ask but is clean/alive → keeper for another role, e.g. a no-blink "blink" = an idle
  clip) → **`animation-fixer`** acts on it: salvage (`salvage-clip`) → repurpose → interpolate the
  keepers to 60 fps. **NO RE-ROLLS** (user policy 2026-07-02): the fixer never dispatches the GPU, so a
  FAIL with no salvage/repurpose path is dropped and reported and its slot stays empty. Buy the shots on
  goal UP FRONT — 3 takes per motion in the FIRST batch, capped by the wall-clock budget
  (`docs/ANIMATION.md`). (The `create-cover-animation`
  skill's "user picks the clips" rule is the HAND-DRIVEN path — in this autonomous flow the QC loop
  picks the keepers; gates 1 and 2 are the only human touchpoints.)
  - **WHICH motions to render is not a free choice** — derive them per the choreography brief
    **`docs/cover/docs/IDLE_ANIMATION.md`**: ANALYZE the chosen still and pick 2–3 small motions that fit
    what's actually in frame, **+ a blink always**; near-static, many small layered beats, never big.
  - **The motion prompt MUST be built by the `animation-scout` agent's rules — they are BINDING, not
    reference** (violated 2026-07-02: a "dancing, arms swaying, braid drifting, chest moving" prompt
    stacked multiple movers + energy words → way-too-aggressive takes, whole sweep scrapped). The
    non-negotiables: **ONE clear action** per clip (extra movers only as physics *consequences* of that
    action, never as their own verbs); **subtle-to-moderate is a HARD CEILING** (no "dancing/bold/
    rhythmic/lively" energy words — that IS the aggressive band and it distorts); **locks front-loaded**
    (head/face early; **eyes locked explicitly** — the #1 identity-breaker); anti-shimmer recipe for a
    detailed background (pre-resize init to the exact render bucket + environment lock + steps 50).
    Use `craft-motion-prompt` to turn a motion idea into the prompt when in doubt.
  *Guides (BINDING for the prompt):* `animation-scout` agent · `craft-motion-prompt` skill ·
  `docs/ANIMATION.md` · motion craft → `docs/ANIMATION_PRINCIPLES.md` · choreography → `docs/cover/docs/IDLE_ANIMATION.md`
  · QC-verdict → `animation-validator` agent; salvage/repurpose + budget (no re-rolls) → `animation-fixer` agent /
  `docs/ANIMATION.md` (verdicts incl. **REPURPOSE** — `.claude/skills/inspect-video/SKILL.md` +
  `.claude/skills/salvage-clip/SKILL.md` §0: a clean
  off-ask take is banked for the role it DOES perform, never discarded)
  · realism touch-up + A/B every keeper →
  `.claude/skills/compose-video/SKILL.md` · 60 fps + robotic-motion QC tools → `.claude/skills/compose-video/SKILL.md`.
- **Shorts heroes** — fresh vertical 1080×1920 gens (her life, NOT the genre). **The Shorts hero
  render + animation spec now lives in `docs/SHORTS_PROCESS.md` (Stage 2)** — one source of truth,
  don't duplicate it here. In this full-volume flow the **`scenario-scout` agent invents all 4 briefs
  (1 cover + 3 Shorts) together** so they're mutually distinct by construction, and the Shorts heroes
  can render during Lane A (they need only the girl). Then follow `docs/SHORTS_PROCESS.md` for the
  Shorts themselves (music-first, so their compose stage gates on the mastered tracklist from Stage 3).
  *Guides:* **`docs/SHORTS_PROCESS.md`** · `scenario-scout` agent (all 4 briefs together).

**Lane B — tracklist (gated on your pick):** waits for `tracklist/`, then runs **Stage 2.5 (name) →
Stages 3–6**.

## Stage 2.5 — Name the picked tracks + persist to the registry *(first Lane-B step, after the pick)*
Generation ran with **`--no-name`** (candidates keep their `<profile>_<seed>` strain names so you can
pick by ear), so the picked tracks are **still unnamed** — name them now, BEFORE mastering. Everything
downstream (`cover_art.py`, `metadata.py`, `build_idle_video.py`) parses the flow's
**`NN <Title> [profile_seed].flac`** form, and mastering preserves that exact name (the `[profile_seed]`
tag is how Stage 3 maps a tracklist file back to its RAW candidate) — so naming is a hard prerequisite,
not cosmetic.

- **Agent-written titles (QWOPUS never loads — see the agent-writes-all-text table above).** The DRIVING AGENT
  assigns each title from the track's OWN content: a **vocal track → a title pulled from its lyrics'
  hook** (`src/music_channel/name_tracks.py` — the `=== TITLES ===` marker convention + `.lyrictitle`
  sidecar; the vocal-slot gen log maps each passing
  `liquid_dnb_<seed>.flac` to the lyric it rendered); an **instrumental track → a short vibe title**.
  Sanitize (lowercase-safe, short — mostly one word, two at most).
- **The SQLite name registry is MANDATORY — `output/track_names.db` (`name_registry.py`).** It holds
  **every name ever assigned across all volumes** so names never repeat. Two calls, both required:
  (1) **`name_registry.load_names()`** BEFORE naming → the exclusion set (don't reuse any past name);
  (2) **`name_registry.save_names([(name, profile, volume), …])`** AFTER naming → persist this volume's
  names. **Skipping the save is a silent collision bug** (a later volume can re-pick these names). Rename
  each `tracklist/` file to `NN <Title> [profile_seed].flac` (the `NN ` DJ-order prefix is preserved),
  and write a `track_names.md` summary next to the folder.
- **`name_tracks.py`** does load+name+**save** correctly for a `candidates/` layout (the non-`--no-name`
  path). There is **no script for the hand-built `tracklist/` layout** — the old `name_tracklist.py`
  variant was deleted 2026-07-31 (it named via the dead local LLM, was hardcoded to
  `output/mira_vol1/tracklist`, wrote `.wav`, and never called `name_registry.save_names`). In this
  agent-driven flow **the agent names the `tracklist/` files itself and calls `save_names` explicitly.**

**Guides:** `src/music_channel/name_tracks.py` (title conventions) / `name_registry.py` (the registry API).

## Stage 3 — Master the picked tracklist *(per addon: which path)*
Hands-off, no by-ear gate. Masters **from the RAW take** (`candidates/`), not an existing master (avoids
double-processing), and writes back to `tracklist/` keeping the SAME name + length. Default = the
**auto-master agent**; each genre is graded against its OWN reference (dnb n=199 / techno n=360 / citypop
n=43 / pendulum n=12 — all REAL commercial tracks), never a foreign curve.
- **Pass which tracks are VOCAL — not only genre.** For every track the caller tells its auto-master agent
  BOTH the genre AND whether it's **vocal or instrumental**. Vocal-ness comes from the generation kind
  (the gen log / qc_report tags each take `instr`/`vocal`); if the tracklist was curated/renamed so
  provenance is lost, measure it — `demucs_tool.py --mode ratio` per track, or reuse `vocal_detect.json`
  if Step 7a already ran ("the filename tag lies" — don't guess from the name). **VOCAL tracks default to
  the STEM path** (`stem_master.py` — de-ess/seat the vocal on its isolated stem); **INSTRUMENTAL tracks
  default to the 2-buss `--optimize` loop.**
- **Parallel: one agent per track, up to 8 at once per batch** (the tested PC ceiling — CPU-bound above that);
  more tracks → successive batches of ≤ 8. ⚡ First start the **perceptual daemon** (`perceptual.py --serve`, one
  resident Audiobox on 127.0.0.1:8765) — every `--perceptual`/`master_try` grade transparently routes to it, so
  the GPU holds ONE model (~1.8 GB) instead of each agent loading its own (VRAM clog: 16 ≈ 10.5 GB); the batch of
  8 then runs clean. Kill the daemon when the batch finishes. See `docs/MASTERING_PLAYBOOK.md` (perf appendix). Each instance writes ALL intermediates to its
  OWN work dir **on D:** (`$OUT`, a sibling of its deliverable under `output/` → D:) — **never the C: scratchpad**
  (`docs/PROCESS_GAPS.md`); cleans it on finish.
- **The VOCAL tracks in the batch take the STEM path — pre-extract them all in ONE**
  `ace15_extract.py src1 src2 … --tracks vocals backing_vocals drums bass synth` call (one model load
  for all N, ~60s saved per additional source) before forking the per-track agents, so each vocal agent
  just runs `stem_master.py --no-extract` against its own cached stems. Instrumental tracks skip this.

**The 2026-07-03 studio-quality system (full detail → `docs/mastering/STUDIO_MASTER_PLAN.md`):**
- **SHAPE-MATCH, not band-averages** — match the genre's tonal CURVE (`*_ref_curve.npy`). Fixed the "muffle"
  (openness bell + steep low-pass). Tilt knobs in `ozone_tune.py` (`--brilliance/--lowpass/--narrow-high`).
- **GUARDRAILS not targets** (`master_grade.py --score`, 0-100 + `worst`) — each song is UNIQUE: tone/width
  cost nothing INSIDE the real-master range, penalized only outside. **Loudness aimed HOT** (no genre cap) →
  as loud as detail allows, braked by the CREST detail-guardian (crest vs the genre's COMMERCIAL mean = the
  release target; verified static peaks −10). **Density** (`--comp/--tape/--clip`) is the clean loud path.
  (A multi-metric-vs-source guardian was tested + REMOVED 2026-07-03 — it over-braked → masters too quiet.)
- **PQ & CE are NOT master gates (2026-07-03)** — both are Audiobox *generation* traits, inert to mastering
  (proven: static PQ 8.18→8.17 across the master; an iron head-to-head scoring each recipe with vs without the
  PQ lane picked the IDENTICAL winner — the crest brake steers, PQ can't). The grader still measures + prints
  them as **diagnostics**, but the only perceptual GATE/lane is **sharpness** (harshness). The per-genre PQ floor
  lives at the GENERATION gate (`quality_gate.py`, raw take), NOT the master — re-gating a loud master there would
  false-reject a take that barely cleared the floor and lost ~0.05 PQ to loudness. Master = "sounds like a real
  commercial master" (curve + crest + sharpness + guardrails), not a PQ number.
- **`auto_master_loop.py --optimize` is the per-track default (2026-07-08, Phase 4 of
  `docs/improver/auto-master-upgrade/`)** — ONE call runs the whole ladder in-process: baseline →
  gate-loop → density × drive-coupled `--sweep-lufs` sweep → targeted refinement → deadlock guard,
  budget-capped (default 14 scored candidates), then a **clean pass** (`--clean-budget` 6, user decision
  2026-07-08: cleanliness OUTRANKS score — de-harsh the winner with spectral tools, accept a score drop,
  ship the lowest-sharp render if it can't fully pass). Replaces the old hand-driven "propose → `master_try` →
  read `worst` → sweep by hand" grind; `--sweep-lufs` itself is now drive-coupled (the old form silently
  rendered identical files past −14). `master_grade.py` is curve-aware (`SHAPE/tilt` vs `*_ref_curve.npy`)
  and the loop starts from the measured tilt baseline, not flat. See the `auto-master` agent's T5.
- **STEM path is the DEFAULT for VOCAL tracks** (`stem_master.py`) and opt-in "studio quality" on
  instrumentals — instrumentals otherwise take the 2-buss loop above. Extraction is a
  genre-aware reduced set on DnB/techno (~5 min; full 12-track set on citypop/unknown, ~9 min), cached,
  with parallel per-stem renders; batch pre-extract (above) amortizes the model load across a tracklist.
  Stems also **sweep loudness by default** (final buss only, same drive-coupled rungs, winner graded at
  its knee; `--no-sweep` opts out) — they no longer stop at −14 (closed the Phase-5.4 score gap).
- **NO macro-dynamics stage — B1 (`dynamics_expand.py`) was REMOVED 2026-07-03.** It downward-expanded a
  FLAT track's "quiet" sections toward the genre LRA, but keyed purely on the energy percentile it could not
  tell a musical BUILD from a genuinely low section — so it flattened builds and PUMPED the level (the volume
  lurched up/down; broke 9 of 16 techno masters). It's unwired from BOTH master paths (`run_full_flow` no
  longer passes `--dynamics-stats`; the `auto-master` agent's T3 no longer runs it). **Get LRA the right way
  instead:** (1) from the ARRANGEMENT — the `structure:` arc gives real build/drop contrast; generate/SELECT
  takes that already measure dynamic (favor higher-LRA raw takes); (2) don't destroy it — master to −14 with
  light density, NOT a −11 loud-war that crushes LRA then needs faking back. LRA is a RESULT of arrangement +
  sane loudness, never a number to chase with a post-hoc envelope ride. A genuinely flat take is a
  REGENERATION problem. See `docs/MASTERING_PLAYBOOK.md` / `docs/improver/MASTERING_TODO.md`.
- **`master_tracklist.py`** — genre-agnostic de-resonance + tone + −12 LUFS (fallback only, no grader envelope).

**Guides:** `auto-master` agent + `master-tracklist` skill · `docs/MASTERING_PLAYBOOK.md` · `docs/mastering/README.md`
· `docs/mastering/STUDIO_MASTER_PLAN.md` (the shape-match/release plan — B1 macro-dynamics, the warm
live-tuning session and the multi-metric guardian were all built and REVERSED; none are active) ·
genre-aware grading → `.claude/agents/auto-master.md`.

## Stage 4 — Compose the mix video
**Hard-gated on Stage 3 finishing — do NOT start until every track in `tracklist/` carries its
`.mastered` sentinel (a clean PASS or an accepted best-effort). Two independent reasons, not just one:**
1. **Data dependency** — the mix audio + mix length for this stage IS the mastered tracklist, not the
   raw picked tracks. Compositing against unmastered audio bakes in the harsh ACE resonance Stage 3
   exists to fix, and would force re-rendering the video after mastering catches up.
2. **GPU contention** — this stage isn't all CPU. `interpolate.py` (the 60fps step) runs RIFE on the GPU
   via Vulkan, and the 4K upscale step is GPU too; meanwhile Stage 3's mastering loop calls into
   `quality.py` for Audiobox PQ/CE scoring, which is CUDA/torch on the same 4080. The DSP part of
   mastering (Ozone/RX EQ, exciter, impact) is CPU-only, but the PQ/CE grading it calls per-track is
   not — so the GPU can't be assumed free at any point while Stage 3 is running. Starting Stage 4's
   RIFE/upscale concurrently would violate GPU serialization (never overlap two GPU jobs —
   `docs/ENGINE_NOTES.md` § GPU serialization).

If Stage 3 is still running, wait for it (or work Lane A instead — cover/animation/Shorts-hero stages
don't need the tracklist at all).

**Default path (plain full-frame cover, the current standard) = `compose-video` §A, driven by the
`video-compositor` agent**: build ONE master idle loop from the QC-passed keepers (opens on the cover
still), realism-pass + A/B each beat, QC the loop, 60 fps (RIFE), **upscale the LOOP once to 4K via
the `upscale-frames` skill (Real-ESRGAN x4) — a plain `ffmpeg scale=…:flags=lanczos` resize is NOT
an acceptable substitute for the deliverable** (it hits the 3840×2160 pixel count but carries only the
source's native detail, smoothed — shipped once by mistake 2026-07-02, user caught it from the visible
softness), then stream-loop to mix length + crossfaded audio (the **mastered** tracks) → **static**
full mix (no zoom/EQ/overlays), 4K H.265 + AAC 320k. **`compile-video` / `build_idle_video.py` is ONLY the windowed-frame variant** (retro/win98
cover with an animated art window — pass `--session output/<session>`; it defaults to
`output/mira_vol1/`). Both paths now ship the same **60 fps / 10-bit** encode: the windowed builder
RIFEs each short idle segment to 60 before concatenating. Write `BUILD_LOG.md` in the video folder either way.

**Then the brand intro — LAST, after 4K (STANDARD on every mix video, NOT Shorts).** Burn the
semi-transparent, beat-synced `SUB WAVE TRACKS` wordmark over the first ~12 s (fades in → dances to the
beat → fades out); the one overlay allowed on the otherwise-static mix. Default style **`chroma_glitch`**
(`src/music_channel/brand_intro.py`); prebuilt alpha overlays `assets/branding/intro/chroma_glitch_{1080p,4k}.mov`,
or re-render per track for true beat-lock. Mechanics = `.claude/skills/compose-video/SKILL.md` **step 6**.

**Guides:** `compile-video` skill (the `build_idle_video.py` mechanics) · **`compose-video` skill §A —
the composition rules the `video-compositor` agent runs** (idle schedule, realism touch-up + A/B per
beat, stretch-to-fill/no crop, 60 fps via `interpolate.py`, clean-by-default) · **`upscale-frames`
skill — MANDATORY for the loop's 4K upscale (Real-ESRGAN x4); never substitute a plain ffmpeg lanczos
resize for the deliverable** · `CLAUDE.md`
· H.265 flags + the mandatory `ffprobe codec_name=hevc` pre-ship check → `.claude/skills/compile-video/SKILL.md`
· effects only on request, applied LAST after 4K → `CLAUDE.md`
· realism → `.claude/skills/compose-video/SKILL.md` · delete `_idle_work/` + frame caches after →
`CLAUDE.md § Housekeeping`.

## Stage 5 — Shorts *(its own runbook)*
**The Shorts flow is split out into `docs/SHORTS_PROCESS.md`** — a standalone runbook with the same
autonomous shape as this file, scoped to Shorts (music-first pick → hero images → animate → compose →
caption/gated upload). It gates on the **mastered** tracklist (Stage 3 done) since a Short teases the
mix. Run it verbatim, in full, per its own *Guides* lines. Default = 3 Shorts per volume,
budgeted ~2h total.

**Guides:** **`docs/SHORTS_PROCESS.md`** (the Shorts runbook — binding, 1:1).

## Stage 6 — Metadata, then gated upload
`youtube-metadata` / `metadata.py --character <name>` *(+ addon's `--genre` pin)* → **keyword-first
title** (search use-case leads, girl brand kept after — user decision 2026-07-08, supersedes the old
brand-first format), tracklist + timestamps, her hashtags ahead of genre tags. **Stop for review.**
After sign-off: `youtube_upload.py --privacy private` (default), cover set as the custom thumbnail.

**TITLE = `<Genre> Mix — <use-case phrase> | <Girl>'s Mix Vol <N>`** (e.g. `Liquid Drum & Bass Mix —
late night focus | Mira's Mix Vol 5`) — `render_title` samples one `usecase_pool` entry per profile
(`config/genres/*.yaml`); a profile with no `usecase_pool` falls back to the old girl-first form (no
crash on un-migrated genres). **The DESCRIPTION must be FIRST-PERSON, in HER voice** — a quiet
self-intro ("It's Mira." / "It's Nadia.", optionally folding in the release: "It's Nadia — Vol 1 is
out."), NOT third-person copy describing her/the mix from outside, and the genre name is now woven
naturally into the first two lines (T3) so the description also carries
search intent — never a bolted-on SEO sentence. **This has been gotten wrong more than once**
(recurred on Nadia Vol 1, 2026-07-02, despite being documented since 2026-06-22) — before finalizing
ANY description, explicitly re-read **`docs/BRAND.md` § Description blurb voice** (the canonical rules;
`.claude/skills/youtube-metadata/SKILL.md` points there) rather than assuming the convention is
remembered.

**Citypop uploads may add Japanese localized metadata**: `youtube_upload.py --localize-ja-file
<path>` (first line = JP title, blank line, then JP description body — agent-written natural JP, not
a machine translation) adds `localizations.ja` to the upload request. `--dry-run` prints the request
body JSON and exits (no auth/network) — the verification hook for this logic.

**Thumbnail A/B (Phase 5 T1) — zero extra GPU cost.** At cover-selection time
(`cover-image-selection-loop`), keep the **TOP 3** candidates from the existing 4-candidate pool
instead of discarding the runners-up — they become the A/B/C thumbnail variants. Pick the 3 so they
differ on **one axis each** where possible: framing closeness (face-forward vs full scene),
expression, or background color contrast (bright-vs-dark reads better at postage-stamp size).
**Same brand rule as the cover itself: NO text/badge/scrim/overlay on her, ever — variation is
different RENDERS only.** Stage the 3 as `output/<ts>/thumbs/thumb_a.png|thumb_b.png|thumb_c.png`,
each downscaled to compliant **1280×720, ≤2 MB**:
```bash
ffmpeg -i candidate.png -vf "scale=1280:720" -q:v 3 output/<ts>/thumbs/thumb_a.png
```
After upload, in **Studio → your video → Editor/Details → Thumbnail → "Test and compare"**, load
all 3 and let it run (~2 weeks of impressions to a verdict — not same-session). One-time per
channel: verify Test & Compare is available (Studio → the thumbnail panel shows the option, or
Settings → Channel → feature eligibility — it needs channel history/subscriber thresholds YouTube
doesn't publish exactly). **If unavailable, fall back to sequential thumbnail swaps** logged the
same way, weaker signal. Record the winning variant + which axis won in `GROWTH_LOG.md` (Phase 6).

**Playlists (Phase 5 T2) — auto-add every upload.** `youtube_upload.py --playlists "<name1>,<name2>"`
find-or-creates each named playlist (public, keyword description) and adds the upload to it.
**Needs the full `youtube` OAuth scope** (`playlists.insert`/`playlistItems.insert` — the original
`youtube.upload`-only scope can't write playlists); `SCOPES` in `youtube_upload.py` was broadened
2026-07-08. **A token.json minted under the old scope must be re-consented once** — delete it and
re-run any upload (or `--dry-run` won't trigger auth; use a real, tiny private test upload) to open
the browser consent screen again: `rm token.json` then re-run the normal upload command. Scheme (map
genre → playlists so the agent passes the right `--playlists` value):
- Per girl+genre series: `Mira's Liquid DnB Mixes` (repeat-viewer signal).
- Per use-case: `Music for Late Night Focus`, `Night Drive Mixes`, `Study & Deep Work Mixes`.
- Per genre: `Liquid Drum & Bass Mixes`, `City Pop Mixes`, `Melodic Techno Mixes`.

**End screens + cards + pinned comment (Phase 5 T3) — manual Studio checklist, API can't do these.**
After publish:
1. End screen (last 20s, our outro is a static cover — no layout conflict): 1 element → "Best for
   viewer" (or the previous volume), 1 element → the girl's series playlist.
2. Card at ~40% duration → the series playlist.
3. Pinned comment in her voice — one line + a question inviting replies (e.g. which track to extend
   next volume). The agent drafts this as a `pinned_comment:` block alongside the metadata; the user
   pastes it after publish.

**Chapters (Phase 5 T4) — verified compliant, no fix needed.** `metadata.py`'s `build_tracklist`
(`src/music_channel/metadata.py:122`) already starts the first line at `0:00` (`_fmt(0.0)`, imported
from `video.py`) with each subsequent track's crossfade-adjusted timestamp — YouTube's chapter
requirements are: first timestamp `0:00`, ≥3 chapters, each ≥10s apart, ascending order. Any mix with
3+ tracks qualifies automatically; nothing to fix. On the first published video after this phase,
manually confirm chapter segments render on the progress bar (one-time spot check, not per-volume).

**Guides:** `youtube-metadata` + `youtube-upload` skills · `.claude/skills/youtube-metadata/SKILL.md`
· upload lessons (the `wmic`/`tasklist` false-negative that caused a duplicate upload, the 15-min
unverified-channel cap, the OAuth Test-users gotcha) → `docs/PROCESS_GAPS.md`.

### Compliance (Phase 6 T1) — channel-hygiene checklist under YouTube's inauthentic-content policy

**1. Synthetic-media disclosure — verdict (re-verified 2026-07-08).** `youtube_upload.py` sets
`status.containsSyntheticMedia`. Checked YouTube's official GenAI disclosure help page
(support.google.com/youtube/answer/14328491, fetched 2026-07-08): its examples table lists
**"AI generated music" as requiring disclosure**, as a standalone item — separate from, and not
gated on, the realistic-video examples (a real tennis match, etc). Our anime cover art is
unrealistic and would be exempt on its own, but the AI-produced music on every track is not, so
every upload discloses as a whole. The channel's old default (`containsSyntheticMedia=False`,
reasoned "animation + production-tool exemption covers it") was **wrong under current policy** and
has been corrected: **default is now `True`** on every upload (`--no-synthetic-media` opts out, for
an upload with zero AI-generated audio — doesn't happen here today). See the updated comment in
`src/music_channel/youtube_upload.py:113-127` and `docs/PROCESS_GAPS.md`.

**2. Human-curation evidence** — what separates this channel from a mass-produced AI farm under the
2026 inauthentic-content policy. Confirm each item true per volume (already true by process, this is
the checklist that makes sure it stays true, not new work):
- [ ] Unique, hand-picked tracklist (human track-pick gate at `--mode prepare` → `tracklist/`).
- [ ] Original per-volume cover art (fresh character render, never reused across volumes).
- [ ] Hand-written, in-voice description (first-person, her voice — not templated boilerplate).
- [ ] `BUILD_LOG.md` exists for the video (tracks, animation clips, command, output, issues).
- [ ] Custom thumbnail set (not YouTube's auto-pick).
- [ ] Upload cadence stays deliberate — volumes spaced out, never a same-day bulk dump.

**3. Risk symmetry.** Do NOT add fake "commentary," filler narration, or manufactured human-ness to
*look* curated — that reads as deceptive if discovered and is its own risk. The defense is the real
curation signals above (quality + a human picking, describing, and pacing every release), not
decoration on top of them.

After every publish, log the volume in `docs/improver/GROWTH_LOG.md` (Phase 6 T2) and fill its
+7d/+28d rows from Studio — see that file's review procedure for the decision rules feeding the next
volume's packaging choice.

## Stage 7 — Music distribution *(extra revenue — the mix also sells)*
Each volume also ships to **Bandcamp + a distributor** (album/release per volume, direct link in
the YouTube description).

**Step 7a — DistroKid lyrics (MANDATORY for any volume with vocals).** The distributor wants
per-song lyrics. First run, in **`.venv-baker`** (shells demucs):
`distrokid_lyrics.py --tracklist output/<ts>/tracklist --lyrics output/<ts>/lyrics`
→ measures vocal-vs-instrumental from the AUDIO (demucs vocal-stem energy — the filename tag lies,
an "instrumental"-tagged take can be fully sung), then for each vocal track transcribes the stem and
fuzzy-matches (distinctive-word overlap) the authored `lyrics/*.txt` to recover the clean text,
writing `lyrics for distrokid/NN Title.txt` (DistroKid rules: no tags/names, capitalized lines, no
trailing punctuation, repeats written out) + `vocal_detect.json`. **A track it can't confidently
match is flagged `NO CONFIDENT MATCH` — drop that one lyric in by hand** (it never mis-assigns).

**Step 7b — the upload sheet.** Then `release_meta.py --tracklist output/<ts>/tracklist --volume N
--genre <profile> --character <name>` → writes `release.json` + `release.txt` (artist=SUB WAVE TRACKS,
songwriter=Eli Usupov, ℗ SUB WAVE TRACKS — all baked in; titles/order/length/genre derived). It
reads `vocal_detect.json` so the vocal/instrumental column is **measured, not guessed** (falls back
to a filename guess only if 7a wasn't run). **One manual touch:** **disclose AI** at the distributor.
Accounts are one-time; the sheet doesn't depend on them. Artist/songwriter/PRO/rights strings are
load-bearing and legal — take them from `docs/DISTRIBUTION.md`, never retype from memory.

**Cover art for the release** — the distributor/Bandcamp needs a **square 3000×3000** album cover
(NOT the looping video cover). Produce it per mix with the **`make-cover-for-distribution`** skill: a
fresh on-character girl render, judged from a pool (the `image-validator` agent) and upscaled ONLY the
winner to 3000². **Guides:** `release_meta.py` + `make-cover-for-distribution` skill · `docs/DISTRIBUTION.md`.

**Store link in the YouTube description** — once the distributor generates the release's landing page
(DistroKid **HyperFollow** — one link, all stores, captures pre-saves), it goes in the mix video's
description **directly after the `Subscribe if you enjoyed the vibe!` line** (and in the pinned comment).
Use this block, `{link}` = that release's HyperFollow URL:

```
🎧 Stream / download this mix on every platform:
► {link}
```

The link is **per-release** (each volume gets its own), so paste it at upload time. Add all stores at
distribution (flat fee, no downside); late-added stores just miss launch-day momentum on that store.

## Cross-cutting rules (apply at EVERY stage — not optional, not from memory)
- **GPU:** CHECK before any GPU job (don't assume busy; cloud session = often free → foreground); never
  overlap two model loads; batch a pool as ONE call; recheck after ~5 min if busy →
  `docs/ENGINE_NOTES.md` § GPU serialization.
- **Run style:** long jobs in background, chat stays live, milestones + ASCII progress bar + ETA →
  `docs/ENGINE_NOTES.md` § Running long jobs + `CLAUDE.md` § Environment. **Launch autonomously — NO
  go-ahead prompt** (the two gates are the only stops); every launch is auto-logged to `output/LAUNCH_LOG.md`
  by the `PreToolUse` hook (see the Human-gates box). Showing the prompt for confirmation is hand-driven-only.
- **Seedless everywhere; agent writes all text** (lyrics/names/metadata/cover prompts/vision-QC) and
  QWOPUS never loads → both rules in full under the Human-inputs section above.
- **Cleanup:** delete every stage's intermediates (frames, segment clips, window tracks, logs, unused
  pool renders) as soon as its deliverable exists → `CLAUDE.md § Housekeeping`. **Never write on C:**
  (rule at `CLAUDE.md`; recurrence root causes + the verification method → `docs/PROCESS_GAPS.md`).
- **Nothing uploads before the user reviews the finished video**.
- **After any verified change mid-run, sync the docs it touches in the same turn** →
  `CLAUDE.md` § Behavioral Guidelines.

## Pointers
Shorts → **`docs/SHORTS_PROCESS.md`** (the split-out Shorts runbook) ·
Engines/params → `docs/ENGINE_NOTES.md` · Mastering → **`auto-master` agent**, `docs/MASTERING_PLAYBOOK.md`
· Animation → `docs/ANIMATION.md`, `docs/SHORTS_ANIMATION_PLAYBOOK.md`, `docs/SHORTS_CAMERA_SCENARIOS.md`,
`docs/ANIMATION_PRINCIPLES.md`, `docs/cover/docs/IDLE_ANIMATION.md` · Lyrics → `docs/lyrics/LYRIC_CRAFT.md` +
`docs/lyrics/genres/` · Cover judging → `docs/cover/IMAGE_SELECTION_RUBRIC.md` + `docs/cover/docs/COVER_STILL_FLOW.md`
· Characters → `docs/characters/CHARACTER_PLAYBOOK.md` · Wardrobe/outfit rules → `docs/WARDROBE_GUIDELINES.md`
· Gaps log → `docs/PROCESS_GAPS.md` · Genre addons → `docs/genres/`.

**Standing rule — the per-stage *Guides* lines are BINDING, not optional reading** (user 2026-07-02):
before executing ANY stage, open its Guides and follow their rules verbatim — a stage run from memory
instead of its guideline doc is how the aggressive-animation scrap happened. And whenever a guideline
doc/skill exists (or is created) for any process or step, **add it to that stage's Guides line
here** so the next run finds it — keeping this runbook's pointers complete is part of doing the work.
