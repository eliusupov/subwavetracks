# `.claude/` — the agent system

This channel is **operated by agents, not by hand**. A volume goes from "pick a genre" to a private
YouTube upload through a fixed set of named steps, and this directory is where those steps live: **30
skills**, **8 subagents**, **2 hooks**, one settings file.

Nothing here is a general-purpose prompt library. Every file exists because a specific step in
`docs/FULL_PROCESS.md` or `docs/SHORTS_PROCESS.md` needs it, and those runbooks name it in a *Guides*
line that is **binding** — a stage run from memory instead of its skill is how the known regressions
happened (`docs/PROCESS_GAPS.md`).

## Three kinds of context, three different jobs

| | Lives in | Costs | Exists to |
|---|---|---|---|
| **Skill** | `skills/<name>/SKILL.md` | frontmatter `description` always loaded; body only when invoked | Carry a **procedure** — commands, flags, gotchas — into the driver's own context so it executes the step correctly |
| **Agent** | `agents/<name>.md` | nothing until dispatched; runs in an **isolated context** | Close an **autonomous loop** — render/judge/fix cycles whose intermediate churn must never enter the driver's context, and whose verdict must be reached without the driver's bias |
| **Hook** | `hooks/*.ps1` (wired in `settings.json`) | runs on every matching tool call | **Deterministic enforcement** of the rules that get forgotten — a hook can't be talked out of it |

The split is the design: a skill tells the driver *how*, an agent decides *whether it's good enough*,
a hook makes sure neither can skip the rule. `skills/author-context/SKILL.md` documents the rationing
rule that keeps it cheap — small always-loaded entry point, big on-demand body.

---

## The routes work actually travels

### 1. A new mix volume — `docs/FULL_PROCESS.md`

```
generate-tracks ──┬─ write-lyrics (vocal takes; the lyric fixes the song's length)
                  └─ quality gate (run_full_generation.py --target N → quality_gate.py PQ floor)
        │
        ├─ Lane B (audio) ── sort-tracklist ─→ name+registry ─→ auto-master AGENT (per track, default)
        │                                                        ⋮ master-tracklist skill (fallback path)
        │
        └─ Lane A (visuals) ── scenario-scout AGENT ─→ craft-image-prompt ─→ character-scenarios
                                    └─ generate-image ─→ image-validator AGENT (picks the cover)
                                          └─ animation-scout AGENT ─→ animate_cover.py
                                                └─ animation-validator AGENT ─→ animation-fixer AGENT
        ▼
compose-video ← video-compositor AGENT (idle loop, realism A/B, 60 fps, upscale-frames → 4K, brand intro)
        ▼
docs/SHORTS_PROCESS.md (Stage 5 — 3 Shorts, gated on the mastered tracklist; see flow 2 below)
        ▼
youtube-metadata ─→ [HUMAN REVIEW] ─→ youtube-upload (private, synthetic-media disclosed)
        ▼
make-cover-for-distribution + release_meta.py (Bandcamp / DistroKid — `docs/DISTRIBUTION.md`)
```

The **fork into two lanes is the point**: visuals need the girl, not the tracklist, so Lane A runs to
completion while the audio is still being picked and mastered. Neither lane idle-waits on a human —
the only stop is the review before upload.

### 2. A volume's Shorts — `docs/SHORTS_PROCESS.md`

```
pick-short-music (music FIRST — a Short is a teaser, the comp is beat-aligned to the hook)
   ▼
scenario-scout AGENT (all 3 briefs at once, mutually distinct) ─→ craft-image-prompt
   ▼
generate-image (all 3 heroes in ONE batched dispatch) ─→ image-validator AGENT
   ▼
animation-scout AGENT (4 motions: 3 slow + 1 medium) ─→ animate_cover.py
   ▼
animation-validator AGENT (one pass, no re-rolls) ─→ animation-fixer AGENT (salvage-clip / interpolate)
   ▼
video-compositor AGENT → compose-video (or animate-dance-short for the one-clip edit) → upscale_4k.py
   ▼
caption-character-short ─→ [HUMAN REVIEW] ─→ youtube-upload
```

Music before pixels, and **no re-rolls after the initial render batch** (2026-07-02 policy) — the
budget is ~2 h for 3 Shorts, so the system buys more shots on goal up front instead of an unbounded
re-render loop.

### 3. A new genre — `genre-initiator/NEW_GENRE_PLAYBOOK.md`

```
new-genre  (or the genre-initiator AGENT, which orchestrates the whole thing)
   ├─ research the real genre (sound, structure, vocals, real track length)
   ├─ craft-music-prompt          → config/genres/<genre>.yaml profile + forks
   ├─ structure-creator-for-genre → the profile's `structure:` block (instrumental arc)
   ├─ research-vocal-profile      → the voice pool
   ├─ train-music-lora            → its own per-genre ACE-Step adapter (~1 hr)
   └─ write-lyrics + generate-tracks → validate by ear, then docs/genres/<genre>.md addon
```

A genre is not a prompt string — it's a profile, an arc, a voice pool, a LoRA, a length range and an
addon doc. The addon is the only thing the volume runbook reads, so **adding a genre changes no flow**.

### 4. A new cover girl — `characters/CHARACTER_PLAYBOOK.md`

```
create-character → characters/<name>.md (tags, dj_voice, flirtiness, hashtags, LOCKED render recipe)
                 → her own WAI/Illustrious LoRA
   ▼
scenario-scout AGENT → character-scenarios → generate-image → image-validator AGENT
```

Her sheet is the single source of truth every downstream step reads — render recipe, voice, hashtags.
`gen_image.py --character <name>` loads it; bare `art.py` is off-recipe.

---

## The 8 agents — each closes a loop a skill can't

An agent exists here for exactly one reason: **the step needs a judgement or a bounded retry loop that
the driver shouldn't make itself, and whose working churn shouldn't land in the driver's context.**
All 8 run on `sonnet` with a deliberately narrow tool list.

| Agent | The loop it closes | What it decides alone | Where it stops |
|---|---|---|---|
| **`scenario-scout`** | invent → research → bound → brief | which scenes she's in (1 cover + 3 Shorts briefs, mutually distinct), bounded by animation capacity + YouTube safety | hands over briefs, never renders (that's `craft-image-prompt`/`character-scenarios`) |
| **`image-validator`** | render → gate → score → **re-render** | pass/fail on request-fidelity, identity, technical, SFW, scene coherence; picks the winner; autonomously rerolls a zero-survivor scenario, then swaps to a different scenario | budget exhausted, or a winner + `VERDICT.md` exists |
| **`animation-scout`** | brief → motion plan → binding Wan prompt | which motion(s) suit *her* personality within the subtle-to-moderate ceiling, and the anti-distortion prompt for each — 4 motions (3 slow + 1 medium) for a Shorts hero, near-static layered beats + a blink for the mix video's idle cover | hands the prompts back; the driver renders |
| **`animation-validator`** | QC each take region-by-region | PASS / SALVAGEABLE (+ exact frame windows) / REPURPOSE (+ the role) / FAIL (+ diagnosis), and the ranking; **frozen fails as hard as distorted** | verdict emitted — it never cuts or renders |
| **`animation-fixer`** | verdict → salvage → interpolate | which windows to trim/stitch (ffmpeg, no GPU), which clip to bank under a different role, what to drop | every keeper is at 60 fps; a FAIL with no salvage path is dropped and reported — **no re-rolls** |
| **`auto-master`** | master → grade → nudge the failing knob → repeat | which specialist tool fixes the failing metric, stems vs 2-buss path, when it's objectively done | `master_grade.py` PASS, or a generation-floor BEST-EFFORT verdict ("regenerate, don't master") |
| **`video-compositor`** | compose → QC the output → recompose | how the keepers are cut/looped to runtime, realism touch-up A/B per beat, whether the finished file meets the ask | output passes its own inspection |
| **`genre-initiator`** | research → author → train → validate | the whole new-genre sequence, dispatching the sub-skills in order | the profile + LoRA validate, or a question for the user |

Read the pattern: **scout → generate → validate → fix.** The generating step is never the step that
judges its own output, and the judging step is never the step that fixes it. That separation is why
"aggressive motion looked fine to the thing that asked for it" stopped happening.

---

## The 30 skills, by the stage they serve

Each `description` is the trigger surface (including its `NOT <x>` disambiguation) — it's the only
part always in context, so the routing is deliberate. Bodies carry the depth.

**Music production**

| Skill | Fires when |
|---|---|
| `generate-tracks` | building a candidate pool for a volume (N takes/profile, or the `--target N` PQ-gate loop) |
| `write-lyrics` | any vocal take — lyrics are written from the track's actual sound, never free-written |
| `remix-songs` | "make something in the style of X" — analyze → original track, no source audio |
| `sort-tracklist` | ordering picked tracks into a DJ arc (energy, key, brightness) |
| `master-tracklist` | the **mandatory** pre-video batch gate over `tracklist/` |
| `pick-short-music` | choosing a Short's track + beat-aligned hook from the mastered tracklist |

**Genre authoring**

| Skill | Fires when |
|---|---|
| `new-genre` | adding a whole genre end-to-end (profile + its own LoRA) |
| `craft-music-prompt` | authoring or repairing one profile's generation prompt |
| `structure-creator-for-genre` | giving a genre its canonical instrumental arc instead of a bare `[Instrumental]` |
| `research-vocal-profile` | adding a real, researched vocal delivery to a genre's voice pool |
| `train-music-lora` | training/retraining a genre adapter from reference tracks |

**Character & stills**

| Skill | Fires when |
|---|---|
| `create-character` | a new recurring cover girl — sheet, dataset, her own LoRA |
| `character-scenarios` | rendering an existing girl across scenarios, 4 candidates each |
| `craft-image-prompt` | the ask is brief/vague and needs expanding to a dense FLUX/SDXL prompt |
| `generate-image` | actually rendering, always via the detached `gen_image.py` unload/generate/reload cycle |
| `create-cover-art` | the mix video's background — plain still, or the retro box-art frame |
| `make-cover-for-distribution` | the square 3000×3000 album cover for Bandcamp/DistroKid |

**Animation**

| Skill | Fires when |
|---|---|
| `craft-motion-prompt` | turning "hair sway" into a full Wan 2.2 I2V prompt (loop-aware, anti-distortion) |
| `create-cover-animation` | the "alive cover" — animating only the frame's art window |
| `inspect-video` | QC'ing a rendered clip against the ask (the `animation-validator` agent's method) |
| `salvage-clip` | a SALVAGEABLE verdict — trim/stitch from the original take, no GPU |
| `upscale-frames` | 4K via Real-ESRGAN x4 — **mandatory**, a lanczos resize is not a substitute |
| `animate-dance-short` | stretching ONE clip into a full-length Short by editing, not re-rendering |

**Video**

| Skill | Fires when |
|---|---|
| `compose-video` | §A the mix video (idle loop, realism A/B, 60 fps, 4K, brand intro), §B a Short |
| `compile-video` | the windowed box-art variant only (`build_idle_video.py`, never `video.py`) |

**Publish**

| Skill | Fires when |
|---|---|
| `youtube-metadata` | keyword-first title, tracklist + timestamps, hashtags — mix or Short |
| `caption-character-short` | a Short's caption, first-person, in *her* voice |
| `youtube-upload` | publishing — private by default, synthetic-media disclosure on |

**Orchestration & meta**

| Skill | Fires when |
|---|---|
| `full-flow` | the whole pipeline in one detached command (`run_full_flow.py --mode prepare\|assemble`) |
| `author-context` | before writing/rewriting any skill or doc — the rule that keeps this directory lean |

---

## Hooks — the rules that can't be forgotten

Both are `PreToolUse(Bash)`, wired in `settings.json`.

- **`hooks/log-launch.ps1`** — pattern-matches every generation/render launch and appends the full
  command to `output/LAUNCH_LOG.md`. Non-blocking by design: it preserves the *audit* intent of the
  old show-the-prompt-first rule without reintroducing a prompt that would stall an autonomous run.
- **`hooks/remind.ps1`** — one **hard block**: `youtube_upload.py` is denied until the user has
  reviewed and signed off. Everything else is a soft reminder injected as context, and the pattern
  list is tied to *documented* repeat-failures only — a noisy hook gets ignored.

`settings.json` also pins `TEMP`/`TMP`/`TMPDIR` to `D:\ai-music\tmp`, because the hardest project rule
(nothing on C:, ever) can't rely on remembering it per-command.

## Conventions

- **Cross-reference by file path**, not wikilinks — a path survives a file being moved.
- **A skill's `description` is the routing table.** Trigger phrases and `NOT <x> (use <y>)` clauses are
  load-bearing; prose is not. Trim the prose.
- **Depth lives in the body or in `docs/`**, never in `CLAUDE.md` — the map points, the docs carry.
- Generic third-party skills (`tdd`, `code-review`, `research`, …) are gitignored; every tracked skill
  in this directory is project-authored.

Start at `CLAUDE.md` for the environment and hard rules, `docs/FULL_PROCESS.md` for the end-to-end run.
