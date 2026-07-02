# FULL_PROCESS.md — autonomous volume runbook (genre-agnostic)

The one end-to-end runbook for an **autonomous** volume: runs hands-off after kickoff, stopping only
at the two human gates below. **You are involved exactly twice** — pick songs in the morning, review
the finished video before upload — and **everything else is done for you, ready and waiting** at each
of those two points. No stage should ever need you in the middle. The flow is **identical for every genre** — the per-genre differences
live in a small **addon** that gets layered on (see *Genre addon*). CLAUDE.md is the pipeline map;
the per-stage how-to lives in the skills/agents this points to. Un-parked 2026-06-30.

## Inputs (set at kickoff, then hands-off)
- **Genre** — `dnb`, `citypop`, or `techno`. Each genre's LoRA/params are already dialed in
  `config/genres/*.yaml`. Choosing the genre **loads its addon** (`docs/genres/<genre>.md`).
- **Girl** — the recurring character who fronts it (`characters/<name>.md`). **Read her sheet first** —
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
**~44-token scene budget** ([[wai-clip-token-budget]]), and the standing gates (identity, mirror-
coherence, back-view tag). Skipping this step is how a "cozy knitting" scenario shipped bright-orange
hair and a doubled fishtail braid instead of Nadia's auburn single russian braid (2026-07-02) — the
prompt was written free-hand against a rough idea instead of against her sheet + the token-budget rule.

## Human gates (the ONLY two touchpoints — everything else is autonomous, without you)
**These two are the ENTIRE human involvement.** You touch the flow exactly twice; every other stage
runs itself and must be **ready and waiting** by the time you arrive at each gate — no questions, no
mid-flow approvals, nothing half-done for you to finish. If a stage would need you, it's not done.

1. **Track pick (morning)** — the candidate pool is generated, PQ-gated, and ready overnight; in the
   morning you choose keepers into `output/<ts>/tracklist/` (prefix files `NN ` — `01 sunbeam.flac` —
   to set a custom DJ order; the prefix is stripped for display). **The pick is NOT a blocker for the
   pipeline** — it gates ONLY the stages that need the actual chosen tracks (Lane B: master → video →
   Shorts music → metadata). **Everything that does NOT need the pick is driven to full completion
   autonomously while you take your time** — all of Lane A (the girl's cover, idle animation, Shorts
   heroes, plus their QC / salvage / re-render loops) runs to done, ready and waiting. Do not idle-wait
   on the pick: push every non-pick-dependent stage as far as it will go before stopping. **After you
   pick, Lane B continues on its own** — masters, composes the video, builds Shorts, writes metadata —
   with no further input.
2. **Final review** — flow stops at "video built" with **everything else already prepared** (mastered
   tracklist, mix video, Shorts, metadata all done); you review the finished video and nothing uploads
   until you sign off ([[no-upload-until-user-reviews]]).

Everything before, between, and after these two gates is autonomous. Seedless on every run ([[always-seedless-generation]]).
The agent writes lyrics/names/metadata/cover-prompt when driving — QWOPUS never loads
([[agent-does-text-when-driving]]).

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
**ear-calibrated per genre** (techno 7.85, liquid_dnb 7.90, citypop 8.15, mallsoft 7.95) and
**kind-aware** — SUNG takes cluster higher, so a genre can carry a separate `pq_floor_vocal`
(liquid_dnb vocal **8.08**; techno is instrumental — vocal deferred until a vocal-techno LoRA, its
current LoRA is instrumental-trained). Move a floor DOWN only for a take the user calls good that it
wrongly rejected, never to admit "decent." **Rejects are DELETED by default** (score logged to
`qc_report.md` first); `--keep-rejects` preserves them only for re-calibrating a floor by ear.
See [[autonomous-quality-gate]] + [[duration-from-structure]].

**Guides:** `generate-tracks` + `write-lyrics` skills · engine params/profiles → `docs/ENGINE_NOTES.md`
· per-genre gen spec → `docs/genres/<genre>.md` · structure authoring → `structure-creator-for-genre`
· **lyrics are ALWAYS written through the `write-lyrics` skill — never free-written**; the skill's
procedure drives `lyrics/LYRIC_CRAFT.md` + `lyrics/genres/<genre>.md` (genre file OVERRIDES the
universal craft) + `lyrics/GUIDELINE_PROMPT.md` + diversity/avoid-list → [[lyrics-diversity]]
· vocal duration sizing → [[duration-from-structure]] · run discipline (check GPU
first, background + live progress) → [[gpu-job-serialization]] + [[run-generation-in-session-background]]
+ [[background-run-monitoring]].

## Stage 2 — Fork into two lanes
On generation done the flow splits:

**Lane A — girl visuals (runs WHILE you pick; needs the girl, not the tracklist):**
- **Cover — a SCENARIO POOL, then the user PICKS (never one auto-picked headshot).** Covers follow the
  **`character-scenarios` skill** + [[cover-image-selection-loop]]: pick a **few** character-true
  scenarios (scene × outfit × pose × time-of-day, each expressing HER personality per
  `characters/<name>.md`) and render **4 candidates per scenario** (`--count 4`) — pick the best of the
  4, re-roll a fresh 4 only if none fit (user 2026-06-29, reduced from ~10-scenarios-×-1). Surface the
  pool and **STOP for the user's pick** — the image analogue of the track pick, and part of gate 1. Do
  NOT auto-pick or ship a single render.
  - **Scenarios read as HER, from her sheet — NOT the genre.** Draw scenes from her habitats +
    hobbies/**work** — but that's not the whole menu: **ordinary moments (making coffee, walking
    somewhere, texting on the couch, just existing in her space) are equally valid**, not every
    scenario needs a named hobby or job (the same "her life, not the video's genre" rule as the Shorts
    heroes, [[shorts-images-separate-from-cover]]). *Guide:* her sheet's `### Habitats` / `### Pastimes` /
    `### Work` + `characters/CHARACTER_PLAYBOOK.md` — plus just picturing her in an everyday moment
    consistent with her habitats even when it's not on those lists.
  - **Optionally dispatch the `scenario-scout` agent FIRST to invent the 1 cover + 3 Shorts scenario
    briefs** — it reads her sheet, researches real-world scenario ideas online (so the pool doesn't
    keep recycling the same handful of scenes), and bounds every brief by the animation-capacity rules
    below (one focal motion, low-clutter setting, open pose) AND the YouTube-safety ceiling, before
    `character-scenarios`/`craft-image-prompt` turn a brief into an actual render prompt. Non-blocking,
    same as `image-validator` — run it whenever you're about to start a new pool. Use it especially
    when a scenario keeps failing (wardrobe/wrong pose fights the model repeatedly, e.g. a hobby
    scenario that keeps drifting risqué) — swap it for a fresh scout-sourced brief instead of rerolling
    the same losing concept again.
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
      clothes). Season-match outdoor scenes ([[seasonal-alignment]]).
    - Use `craft-image-prompt` if a scenario idea is thin — but the personality tags still come from her
      sheet, not the crafter's imagination.
  - **On-recipe render:** `gen_image.py --engine wai --character <name>` (loads HER LoRA UNet-only at
    her scale/CFG/steps + appends her identity scaffold), 1920×1080, `--hidiffusion` above 720,
    `--no-upscale` for the pool (upscale only the pick). Batch ALL scenarios (× 4 candidates each) in
    ONE model load via repeated `--prompt`/`--out` pairs. **QC every candidate against her locked features** (hair/eyes/braid/build)
    as a hard identity gate BEFORE scoring the scene ([[image-qc-check-character-features]]).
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
    **clean** — no frame/overlay/text, she IS the brand ([[dont-cover-the-cover-girl]]) — then feed it to
    the idle animation. **Delete the unused pool renders** (user rule, [[clean-intermediate-cache]]).
  - **`--out` MUST include a file extension** (`…/nadia_cover.png`). `art.py` saves via PIL, which
    infers the format from the extension — a bare stem (`…/nadia_cover`) renders all 50 steps then dies
    at save with `ValueError: unknown file extension` (whole batch wasted). Always end `--out` in `.png`.
  *Guides (cover pool):* scenario ideation → **`scenario-scout` agent** · `character-scenarios` skill · judging → **`image-validator` agent** +
  `cover/IMAGE_SELECTION_RUBRIC.md` + the loop/logging → `cover/docs/COVER_STILL_FLOW.md` +
  [[cover-image-selection-loop]] · identity gate → [[image-qc-check-character-features]] ·
  animatability (uncluttered bg, one prop, still catchy) →
  [[compose-heroes-subtle-animatable]] · YouTube-safe → [[wai-sfw-negative]] · token budget →
  [[wai-clip-token-budget]] · season → [[seasonal-alignment]].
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
  clip) → **`animation-fixer`** acts on it: salvage (`salvage-clip`) → re-render autonomously until a
  keeper, 3 takes per motion, all capped by the wall-clock budget
  ([[animation-qc-loop]]). (The `create-cover-animation`
  skill's "user picks the clips" rule is the HAND-DRIVEN path — in this autonomous flow the QC loop
  picks the keepers; gates 1 and 2 are the only human touchpoints.)
  - **WHICH motions to render is not a free choice** — derive them per the choreography brief
    **`cover/docs/IDLE_ANIMATION.md`**: ANALYZE the chosen still and pick 2–3 small motions that fit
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
  `docs/ANIMATION.md` · motion craft → `docs/ANIMATION_PRINCIPLES.md` · choreography → `cover/docs/IDLE_ANIMATION.md`
  · QC-verdict → `animation-validator` agent; salvage/re-render + budget → `animation-fixer` agent /
  [[animation-qc-loop]] (verdicts incl. **REPURPOSE** — `inspect-video` + `salvage-clip` §0: a clean
  off-ask take is banked for the role it DOES perform, never discarded)
  · realism touch-up + A/B every keeper →
  [[realism-pass-on-every-animation]] · 60 fps + robotic-motion QC tools → [[sixty-fps-and-motion-qc-tools]].
- **Shorts heroes** — fresh vertical 1080×1920 gens + `animation-scout`/`animation-validator`/`animation-fixer`; scenario = *her life*
  (hobbies/work OR just an ordinary moment — around the house, out and about, doing whatever fits her
  habitats), NOT the genre ([[shorts-images-separate-from-cover]]) — same scene↔outfit coherence rule as the cover
  (her `### Wardrobe` occasion tags), and **every cover-pool Guide above applies here too** (rubric,
  identity gate, animatability, SFW negative, token budget, season). Same **`scenario-scout` agent**
  invents all 4 briefs (1 cover + 3 Shorts) together so they're mutually distinct by construction.
  *Guides:* `craft-image-prompt` +
  `character-scenarios` skills · **`image-validator` agent — MANDATORY, same as the cover pool above,
  never hand-pick a Shorts hero yourself** (judges the batched pool, autonomously
  rerolls a scenario that comes back with zero survivors — non-blocking, run it in parallel with
  whatever else is in flight) · `docs/SHORTS_CAMERA_SCENARIOS.md` · clip QC/salvage → [[animation-qc-loop]]
  (repurpose applies here too — an off-ask but clean Short clip can serve a calmer role, e.g. the
  establish/idle beat of the Short, or an idle-loop clip for the mix video).
  - **Generate ALL N Shorts' hero scenarios in ONE batched dispatch, not one Short at a time.** Pick
    all N scenarios up front (distinct from each other AND from the cover), write all N prompts, then
    fire them as one `gen_image.py` call with repeated `--prompt`/`--out` pairs (one model load, `--count
    4` each). Working Short-by-Short serially is how a single Short can burn the entire Shorts time
    budget on reroll after reroll while the other Shorts never even get a first attempt (2026-07-02).
  - **Verify the token budget with the ACTUAL CLIP tokenizer, not a word count.** BPE splits words into
    multiple sub-tokens plus commas, so a scene that "looks like" ~44 words can tokenize past 77 with the
    quality prefix + her scaffold included — a word-count guess undercounts by ~1.5–2×
    (measured 2026-07-02: a 58-word scene hit 106 real tokens). Check for real before rendering:
    ```
    D:/ai-music/.venv/Scripts/python.exe -c "
    from transformers import CLIPTokenizer
    tok = CLIPTokenizer.from_pretrained('openai/clip-vit-base-patch32')
    full = 'masterpiece, best quality, very aesthetic, absurdres, ' + SCENE + ', nvgirl, solo, <rest of her image_tags>'
    print(len(tok(full)['input_ids']))"
    ```
    Trim the scene (not the scaffold) until it's ≤77 total. A truncated scaffold is what shipped
    bright-orange hair and a doubled braid instead of Nadia's auburn single russian braid.
  - **Don't reach for a long negative-prompt list to fight identity — the LoRA already carries it.**
    Stacking many negative tags (2026-07-02: an 11-item hair-color negative list) is fighting the
    symptom; the real fix was the token budget above. Keep negatives short and targeted at the ONE
    failure actually seen (e.g. `cleavage, deep neckline` for a wardrobe drift), not an exhaustive
    defensive list.

**Lane B — tracklist (gated on your pick):** waits for `tracklist/`, then runs Stages 3–6.

## Stage 3 — Master the picked tracklist *(per addon: which path)*
Hands-off, no by-ear gate. Masters the picked `tracklist/` **in place** (a `.mastered` sentinel
prevents double-processing on a re-run). Default = the **auto-master agent**; each genre is graded against its OWN
reference envelope (dnb / techno / citypop), so none are graded against a foreign curve:
- **auto-master agent** — per-song objective studio PASS (`auto_master_loop.py` + `master_grade.py`),
  resolved by `detect_genre.py` → the genre's `*_ref_stats.json`.
- **`master_tracklist.py`** — genre-agnostic de-resonance + tone + −12 LUFS (fallback only, for a genre
  that has no grader envelope yet).

**Guides:** `auto-master` agent + `master-tracklist` skill · `docs/MASTERING_PLAYBOOK.md` · `Mastering/README.md`
· genre-aware grading → [[mastering-genre-aware]].

## Stage 4 — Compose the mix video
**Hard-gated on Stage 3 finishing — do NOT start until every track in `tracklist/` carries its
`.mastered` sentinel (a clean PASS or an accepted best-effort). Two independent reasons, not just one:**
1. **Data dependency** — the mix audio + mix length for this stage IS the mastered tracklist, not the
   raw picked tracks. Compositing against unmastered audio bakes in the harsh ACE/SA3 resonance Stage 3
   exists to fix, and would force re-rendering the video after mastering catches up.
2. **GPU contention** — this stage isn't all CPU. `interpolate.py` (the 60fps step) runs RIFE on the GPU
   via Vulkan, and the 4K upscale step is GPU too; meanwhile Stage 3's mastering loop calls into
   `quality.py` for Audiobox PQ/CE scoring, which is CUDA/torch on the same 4080. The DSP part of
   mastering (Ozone/RX EQ, exciter, impact) is CPU-only, but the PQ/CE grading it calls per-track is
   not — so the GPU can't be assumed free at any point while Stage 3 is running. Starting Stage 4's
   RIFE/upscale concurrently would violate [[gpu-job-serialization]] (never overlap two GPU jobs).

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
cover with an animated art window — and it's hardcoded to `output/mira_vol1/`; update its `S =` path
for a new session). Write `BUILD_LOG.md` in the video folder either way.

**Guides:** `compile-video` skill (the `build_idle_video.py` mechanics) · **`compose-video` skill §A —
the composition rules the `video-compositor` agent runs** (idle schedule, realism touch-up + A/B per
beat, stretch-to-fill/no crop, 60 fps via `interpolate.py`, clean-by-default) · **`upscale-frames`
skill — MANDATORY for the loop's 4K upscale (Real-ESRGAN x4); never substitute a plain ffmpeg lanczos
resize for the deliverable** · [[video-static-only]]
· [[video-always-h265]] · effects only on request, applied LAST after 4K → [[layered-effects-opt-in-applied-last]]
· realism → [[realism-pass-on-every-animation]] · delete `_idle_work/` + frame caches after →
[[clean-intermediate-cache]].

## Stage 5 — Shorts
**Default = 3 Shorts per volume** (distinct tracks/hooks each — `pick-short-music --n 3` or three
separate picks), budgeted at **~2h total wall-clock across all 3 incl. QC/salvage/re-render**
(user 2026-07-02; ~40 min/Short average — size hero-render + animation takes to fit, same
budget-first approach as [[render-time-budget]]). Fewer than 3 only if the user explicitly asks for a
specific count, or the budget is genuinely exhausted with a keeper still missing (report which Shorts
shipped and which didn't fit, don't silently drop to 1 without saying so).

`pick-short-music` (ad-worthy track + beat-aligned hook from the **mastered** tracklist, one DISTINCT
track per Short — never repeat a track across the 3) → fresh vertical Shorts-hero image + animation
per Short (her life scenario — hobby, work, or just an ordinary moment, [[shorts-images-separate-from-cover]],
same identity/wardrobe QC gate as the cover pool) → `compose-video` builds the Short to that music (true 9:16, 60 fps) →
**4K is the last step**. Caption in her voice (`caption-character-short`).

**Goal: up to 4 keepers per hero — 3 slow + 1 medium motion, RENDER ALL 4 ONCE, VALIDATE ONCE, NO
RE-ROLLS (2026-07-02 policy — replaces the old capped-retry-ladder).** Every motion gets exactly one
render and one QC pass; whatever passes/salvages/repurposes ships, whatever fails is dropped for good
— no corrected re-roll, no escalating to `animation-scout` for a replacement motion, no GPU dispatch
after the initial batch. The 4th motion (vs. the old 3) is the safeguard for this stricter policy:
more shots on goal up front, since there's no second chance after. Order of work per hero:
1. `animation-scout` plans **4 distinct, in-character motions**: **3 slow/subtle** (blink, head-tilt
   ~15-20°, a soft smile easing in, hair-strand drift — each still carrying the "alive" layer where
   physically appropriate, a gentle breath/fabric response) **+ 1 medium motion pushed up to the hard
   ceiling** (torso/whole-body — weight-shift, contrapposto sway, a subtle lean to one side), mirroring
   the idle-cover's "small motions" rule ([[compose-heroes-subtle-animatable]]) but scaled to 4. Each
   must be an ACTUAL, visible movement — not so locked/subtle it reads as frozen (a motion that failed
   QC this way can't be re-rolled anymore, so brief it right the first time).
2. **Dispatch all 4 motions back-to-back, one take each** (`--count 1`, or `--count 2` at most as a
   cheap safety margin on a motion you have reason to think is risky — lean toward `--count 2` more
   readily than before, since there's no re-roll to fall back on). "Back-to-back" means **sequential
   dispatches, not concurrent ones** — do NOT stop to validate motion 1 before dispatching motion 2-4,
   but DO wait for motion 1's `--dispatch` task to actually finish (its output file exists) before
   firing motion 2's. **Firing a new `--dispatch` before the prior one's process has exited crashes
   both** (confirmed 2026-07-02: 4 of 5 back-to-back dispatches died mid-render with `forrtl: error
   (200): program aborting due to window-CLOSE event` — Windows Task Scheduler shares a console across
   one-shot tasks fired within seconds of each other, and the earlier task's process exit sends a close
   signal that kills its still-running siblings; `animate_cover.py`'s internal GPU-wait loop does NOT
   protect against this, since the kill happens at the Task Scheduler/console level, before or during
   the render, not from GPU contention). So: fire one `--dispatch`, poll for its output file, THEN fire
   the next — no QC pause needed between them, but no concurrent dispatches either.
3. **Only once all 4 takes exist**, run `animation-validator` on the batch, ONE pass, no follow-up
   renders. `animation-fixer` then salvages a near-miss (ffmpeg trim/stitch, no GPU) and banks any
   REPURPOSE take under its real role — **but does not re-roll or escalate a clean FAIL**; that motion
   is simply dropped. **Keep EVERY motion that passes/salvages/repurposes** (all of them composited
   together for footage variety, not a single repeating loop) — a hero can ship with anywhere from 0
   to 4 keepers. Report the exact count and which motions didn't make it (diagnosis only, not a fix
   attempt) — don't silently pad or silently drop without saying so.

Hand ALL kept keepers to `video-compositor`, which cuts between them across the Short's runtime
instead of looping a single clip (or loops the ONE keeper if only one survives — see the
"upscale-once-then-loop" rule in `compose-video` SKILL.md §B, never upscale a pre-extended timeline).

**Guides:** `pick-short-music` skill + [[pick-short-music]] (never random music) · `animation-scout` +
`animation-validator` + `animation-fixer` agents (plan 4 → QC-verdict once → salvage/repurpose, NO
re-roll → keep all passers) · `compose-video` skill · `docs/SHORTS_ANIMATION_PLAYBOOK.md` ·
`docs/SHORTS_CAMERA_SCENARIOS.md` · output QC →
`inspect-video` skill / `animation-validator` agent · caption voice/format → `caption-character-short`
skill + the Shorts section of [[youtube-title-description-guidelines]] · [[shorts-related-video-link]].

## Stage 6 — Metadata, then gated upload
`youtube-metadata` / `metadata.py --character <name>` *(+ addon's `--genre` pin)* → girl-fronted title,
tracklist + timestamps, her hashtags ahead of genre tags. **Stop for review.** After sign-off:
`youtube_upload.py --privacy private` (default), cover set as the custom thumbnail.

**The TITLE is third-person branding (`<Girl>'s Mix | <Genre> | Vol N`) but the DESCRIPTION must be
FIRST-PERSON, in HER voice** — a quiet self-intro ("It's Mira." / "It's Nadia.", optionally folding in
the release: "It's Nadia — Vol 1 is out."), NOT third-person copy describing her/the mix from outside.
**This has been gotten wrong more than once** (recurred on Nadia Vol 1, 2026-07-02, despite being
documented since 2026-06-22) — before finalizing ANY description, explicitly re-check
[[youtube-title-description-guidelines]] / the `youtube-metadata` skill's blurb-voice rules rather than
assuming the convention is remembered.

**Guides:** `youtube-metadata` + `youtube-upload` skills · [[youtube-title-description-guidelines]]
· [[youtube-upload-pipeline]].

## Stage 7 — Music distribution *(extra revenue — the mix also sells)*
Each volume also ships to **Bandcamp + a distributor** (album/release per volume, direct link in
the YouTube description). One command turns the finished tracklist into the upload sheet:
`release_meta.py --tracklist output/<ts>/tracklist --volume N --genre <profile> --character <name>`
→ writes `release.json` + `release.txt` (artist=SUB WAVE TRACKS, songwriter=Eli Usupov, ℗ SUB WAVE
TRACKS — all baked in; titles/order/length/genre derived). **Two manual touches:** (1) flip any
track it guessed vocal-vs-instrumental wrong (best-guess from filename), (2) **disclose AI** at the
distributor. Accounts are one-time; the sheet doesn't depend on them. See [[music-distribution-identity]].

## Cross-cutting rules (apply at EVERY stage — not optional, not from memory)
- **GPU:** CHECK before any GPU job (don't assume busy; cloud session = often free → foreground); never
  overlap two model loads; batch a pool as ONE call; recheck after ~5 min if busy → [[gpu-job-serialization]].
- **Run style:** long jobs in background, chat stays live, milestones + ASCII progress bar + ETA →
  [[run-generation-in-session-background]] + [[background-run-monitoring]].
- **Seedless everywhere** → [[always-seedless-generation]]. **Agent writes all text** (lyrics/names/
  metadata/cover prompts/vision-QC), QWOPUS never loads → [[agent-does-text-when-driving]].
- **Cleanup:** delete every stage's intermediates (frames, segment clips, window tracks, logs, unused
  pool renders) as soon as its deliverable exists → [[clean-intermediate-cache]]. **Never write on C:**
  → [[never-use-c-drive-nvme-only]].
- **Nothing uploads before the user reviews the finished video** → [[no-upload-until-user-reviews]].
- **After any verified change mid-run, sync the docs it touches in the same turn** →
  [[update-context-files-after-verified-work]].

## Pointers
Engines/params → `docs/ENGINE_NOTES.md` · Mastering → **`auto-master` agent**, `docs/MASTERING_PLAYBOOK.md`
· Animation → `docs/ANIMATION.md`, `docs/SHORTS_ANIMATION_PLAYBOOK.md`, `docs/SHORTS_CAMERA_SCENARIOS.md`,
`docs/ANIMATION_PRINCIPLES.md`, `cover/docs/IDLE_ANIMATION.md` · Lyrics → `lyrics/LYRIC_CRAFT.md` +
`lyrics/genres/` · Cover judging → `cover/IMAGE_SELECTION_RUBRIC.md` + `cover/docs/COVER_STILL_FLOW.md`
· Characters → `characters/CHARACTER_PLAYBOOK.md` · Wardrobe/outfit rules → `docs/WARDROBE_GUIDELINES.md`
· Gaps log → `docs/PROCESS_GAPS.md` · Genre addons → `docs/genres/`.

**Standing rule — the per-stage *Guides* lines are BINDING, not optional reading** (user 2026-07-02):
before executing ANY stage, open its Guides and follow their rules verbatim — a stage run from memory
instead of its guideline doc is how the aggressive-animation scrap happened. And whenever a guideline
doc/skill/memory exists (or is created) for any process or step, **add it to that stage's Guides line
here** so the next run finds it — keeping this runbook's pointers complete is part of doing the work.
