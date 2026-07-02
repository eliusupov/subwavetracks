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
wrongly rejected, never to admit "decent."
See [[autonomous-quality-gate]] + [[duration-from-structure]].

**Guides:** `generate-tracks` + `write-lyrics` skills · engine params/profiles → `docs/ENGINE_NOTES.md`
· per-genre gen spec → `docs/genres/<genre>.md` · structure authoring → `structure-creator-for-genre`.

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
    hobbies/**work** (the same "her life, not the video's genre" rule as the Shorts heroes,
    [[shorts-images-separate-from-cover]]). *Guide:* her sheet's `### Habitats` / `### Pastimes` /
    `### Work` + `characters/CHARACTER_PLAYBOOK.md`.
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
    `--no-upscale` for the pool (upscale only the pick). Batch all ~10 in ONE model load via repeated
    `--prompt`/`--out` pairs. **QC every candidate against her locked features** (hair/eyes/braid/build)
    as a hard identity gate BEFORE scoring the scene ([[image-qc-check-character-features]]).
  - **After the pick:** upscale the chosen one, compose full-frame via `cover_art.py --style plain` (4K),
    **clean** — no frame/overlay/text, she IS the brand ([[dont-cover-the-cover-girl]]) — then feed it to
    the idle animation. **Delete the unused pool renders** (user rule, [[clean-intermediate-cache]]).
  - **`--out` MUST include a file extension** (`…/nadia_cover.png`). `art.py` saves via PIL, which
    infers the format from the extension — a bare stem (`…/nadia_cover`) renders all 50 steps then dies
    at save with `ValueError: unknown file extension` (whole batch wasted). Always end `--out` in `.png`.
  - **Don't repeat `art.py`'s quality prefix in `--prompt`.** `art.py` already prepends `masterpiece,
    best quality, very aesthetic, absurdres` to every wai render, and appends the character's identity
    scaffold (`nvgirl, auburn hair, single braid, teal eyes`) AFTER your prompt. CLIP truncates at 77
    tokens, so a bloated scene prompt pushes the identity tags off the end → she renders **off-identity**
    (wrong hair, braid dropped — happened to Nadia 2026-07-02). Keep the scene ≤ ~44 tokens; verify the
    full prompt fits with the CLIP tokenizer if unsure. Watch the log for `truncated because CLIP can
    only handle sequences up to 77 tokens` — if the truncated part is her scaffold, the render is void.
- **Idle-loop animation** — `create-cover-animation` / `animate_cover.py` (Wan is 720p-native:
  downscale the still to the 720 bucket → animate → upscale the clip back to 4K); QC (`inspect-video`)
  → salvage → re-render autonomously until a keeper ([[autonomous-rerender-on-qc-fail]]).
  *Guides:* `animate-character` skill · `docs/ANIMATION.md` · motion craft → `docs/ANIMATION_PRINCIPLES.md`.
- **Shorts heroes** — fresh vertical 1080×1920 gens + `animate-character`; scenario = *her hobbies/life*,
  NOT the genre ([[shorts-images-separate-from-cover]]) — same scene↔outfit coherence rule as the cover
  (her `### Wardrobe` occasion tags). *Guides:* `craft-image-prompt` + `character-scenarios` skills ·
  `docs/SHORTS_CAMERA_SCENARIOS.md`.

**Lane B — tracklist (gated on your pick):** waits for `tracklist/`, then runs Stages 3–6.

## Stage 3 — Master the picked tracklist *(per addon: which path)*
Hands-off, no by-ear gate. Default = the **auto-master agent**; each genre is graded against its OWN
reference envelope (dnb / techno / citypop), so none are graded against a foreign curve:
- **auto-master agent** — per-song objective studio PASS (`auto_master_loop.py` + `master_grade.py`),
  resolved by `detect_genre.py` → the genre's `*_ref_stats.json`.
- **`master_tracklist.py`** — genre-agnostic de-resonance + tone + −12 LUFS (fallback only, for a genre
  that has no grader envelope yet).

**Guides:** `auto-master` agent + `master-tracklist` skill · `docs/MASTERING_PLAYBOOK.md` · `Mastering/README.md`
· genre-aware grading → [[mastering-genre-aware]].

## Stage 4 — Compile the mix video
`compile-video` / `build_idle_video.py`: idle cover loop + mastered tracks → **static** full mix
(no zoom/EQ/overlays), 60 fps (RIFE), 4K H.265 + AAC 320k. Write `BUILD_LOG.md` in the video folder.

**Guides:** `compile-video` skill + `video-compositor` agent · [[video-static-only]] · [[video-always-h265]].

## Stage 5 — Shorts
`pick-short-music` (ad-worthy track + beat-aligned hook from the **mastered** tracklist) →
`compose-video` builds the Short to that music (true 9:16, 60 fps) → **4K is the last step**. Caption
in her voice (`caption-character-short`).

**Guides:** `pick-short-music` + `animate-dance-short` + `compose-video` skills · `docs/SHORTS_ANIMATION_PLAYBOOK.md`
· `docs/SHORTS_CAMERA_SCENARIOS.md` · [[shorts-related-video-link]].

## Stage 6 — Metadata, then gated upload
`youtube-metadata` / `metadata.py --character <name>` *(+ addon's `--genre` pin)* → girl-fronted title,
tracklist + timestamps, her hashtags ahead of genre tags. **Stop for review.** After sign-off:
`youtube_upload.py --privacy private` (default), cover set as the custom thumbnail.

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

## Pointers
Engines/params → `docs/ENGINE_NOTES.md` · Mastering → **`auto-master` agent**, `docs/MASTERING_PLAYBOOK.md`
· Animation → `docs/ANIMATION.md`, `docs/SHORTS_ANIMATION_PLAYBOOK.md`, `docs/SHORTS_CAMERA_SCENARIOS.md` · Wardrobe/
outfit rules → `docs/WARDROBE_GUIDELINES.md` · Gaps log → `docs/PROCESS_GAPS.md` · Genre addons → `docs/genres/`.
