# PHASE 3 — Structure palette + city pop bilingual EN/JP lyrics

Status: DONE (2026-07-08 — T4 GPU verify WAIVED by user same day, "I trust you, I dont need verification runs"). T1: liquid_dnb + progressive_techno modifier
palettes widened (no new archetype — research found none distinct); smoke check also caught + fixed
a pre-existing breakdown-cap bug in both genres' long-track extension (liquid unreachable today,
techno LIVE). T2: citypop.md §6.6 bilingual EN/JP found-phrases added (kana/kanji per ACE docs, no
romaji); NO code change (ACE handles mixed-language lyrics under a fixed `language` param per its own
docs — confirmed via `D:\ai-music\ACE-Step-1.5\docs\en\ace_step_musicians_guide.md`). T3:
GUIDELINE_PROMPT.md's City Pop override re-distilled with the bilingual note; write-lyrics skill
synced. citypop/mallsoft structure left untouched (valid skip — song-form/loop arcs don't want
build/drop-style modifiers). T4 (GPU verify) intentionally NOT run — GPU serialized by the
coordinating session.

## Goal
(a) Slightly wider, still-genre-true structure variety (modifiers + one new archetype where
research supports it). (b) City pop gains an authentic bilingual EN/JP lyric option and the
plumbing to sing it (user-approved 2026-07-08).

## Why
- Structure archetype pools exist (liquid 4, techno 2, mallsoft 3, citypop 1 fixed song-form) with
  a small modifier palette (`euphoric`/`dreamy`/`high energy`/`driving`). ACE reads
  `[Section - descriptor]` as an intensity/mood hint (validated by ear 2026-07-03,
  `lyrics/LYRIC_CRAFT.md` §10). More palette = more distinct takes, IF each genre's palette rules
  are respected (liquid never aggressive; techno sustains, never "explosive"; city pop wants
  texture words, not energy).
- Real city pop is Japanese; ours is English-only (`vocal.language: en`). Bilingual hooks are both
  more authentic and open the シティポップ search space (pairs with Phase 4 T5 JP localization).

## Hard constraints (do not violate)
- ONE big breakdown per arc, cap 2 ever; length NEVER adds stages (the duration PARAM stretches
  the arc) — the anti-macro-cycle rule in CLAUDE.md Hard rules.
- Only ACE-canonical tags (`[Intro] [Build] [Drop] [Breakdown] [Bridge] [Verse] [Chorus] [Outro]`),
  capitalized; one descriptor max per tag; `[Build]`/`[Outro]` stay plain.
- Author new archetypes via the **`structure-creator-for-genre`** skill (it encodes the research
  method); don't invent arcs freehand.

## Tasks

### T1 — Expand section-modifier palettes + one new archetype per genre (where earned)
1. Research pass per genre (WebSearch; the structure-creator-for-genre skill's method): collect
   2-3 additional descriptor words per genre that real arrangement guides use, filtered by each
   genre's documented palette rule:
   - liquid: smooth/emotional lane (candidates: `soaring`, `intimate`, `weightless`) — NEVER
     aggressive/explosive.
   - techno: sustained-power lane (candidates: `relentless`, `hypnotic`, `stripped` for a
     breakdown) — never explosive.
   - mallsoft/citypop: texture lane only if it helps (citypop's song form may need nothing —
     skipping a genre is a valid outcome; don't add for the sake of adding).
2. Apply: edit the `structure.sections_pool` entries in `config/genres/*.yaml` — vary which
   sections carry a modifier across archetypes (the point is CROSS-TAKE distinctness, not more
   words per take). Keep ≥1 fully-plain archetype per genre (liquid's "Classic Rise" stays RAW —
   documented intent).
3. One NEW archetype per genre max, and only if the research names a real arrangement shape not
   already covered (e.g. liquid "double-drop roller, no bridge"; techno already has 2 — a third
   only if Afterlife/peak-time research supports a distinct third shape). Respect the
   index-pairing: techno's `long_extra_pool[i]` must gain a matching entry for any new
   `sections_pool[i]`.
4. Update each yaml's structure comment block (research source + date, matching existing style).

### T2 — City pop bilingual EN/JP lyric option
1. **Lyric KB**: edit `lyrics/genres/citypop.md` — add a "Bilingual EN/JP found-phrases" section:
   - Register: the same chopped, looped found-phrase style (Eccojams tradition, the file's
     existing rules), where SOME hook lines are short Japanese phrases (write in kana/kanji —
     ACE's ja tokenizer expects native script, NOT romaji; verify against ACE docs in
     `D:\ai-music\ACE-Step-1.5\` before committing this claim, and use romaji only if the docs
     say so).
   - Guidance: 1-2 short JP phrases max per song, loop-like, plain everyday meaning (the same
     paraphrase-test exemption city pop already has); give 3-4 EXAMPLE phrases with translations
     (night drive / summer / can't forget you territory) marked "illustrative, never reuse
     verbatim".
   - Default remains EN; JP is a per-take sampled variant (~1 in 3 vocal takes).
2. **Plumbing**: today `vocal.language: en` is fixed per profile. Find where language reaches ACE
   (grep `language` in `src/music_channel/ace15.py` + `profiles.py`). Lazy path first: if ACE
   handles mixed-language lyrics fine with `language: en` (test it — T4), NO code change is
   needed and this is a lyric-KB-only feature. Only if the JP lines render as gibberish add a
   `--language` per-take override to `ace15.py` (extend the existing script — no new script) and
   set it from the take's lyric (agent decides when writing).
3. **Skill sync**: `write-lyrics` skill — one paragraph pointing at the new bilingual section for
   citypop takes.

### T3 — Re-distill into the model-facing prompt files
Per the sync rule at the top of `lyrics/LYRIC_CRAFT.md`: any change to LYRIC_CRAFT/genre files
must be re-distilled into `lyrics/GUIDELINE_PROMPT.md` (and `lyrics_llm._variants_system` if the
change touches universal rules — T1/T2 here touch genre files only, so likely just
GUIDELINE_PROMPT if it embeds genre specifics; check it first, change nothing if it doesn't).

### T4 — Verify (GPU — ask user first if > ~30 min)
1. GPU check. Generate 1-2 citypop VOCAL takes with a bilingual lyric (agent writes it per the
   new KB section; `ALLOW_VOCALS=1`, seedless, through the PQ gate).
2. Listen check: JP lines are intelligibly sung (not phonetic mush) — this validates T2.2's lazy
   path or triggers the language-override work.
3. Generate 2-3 instrumental takes on one modified-structure genre (liquid or techno) and confirm
   by ear the new modifiers/archetype produce a DIFFERENT-feeling arrangement without genre drift.
4. PQ floors hold; user ear-review is the final gate.

## Verification / Success criteria
- New structure entries pass `profiles.instrumental_structure` smoke (REPL: load each genre, call
  with dur inside + above `long_track_sec`, confirm legal tags + breakdown cap).
- A bilingual citypop take passes the PQ floor and the user calls the JP hook a keeper.
- KB + skill + GUIDELINE_PROMPT in sync; Status set DONE with a note of which genres gained what.
