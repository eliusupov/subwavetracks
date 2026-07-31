---
name: write-lyrics
description: Write track-fitting vocal lyrics from a track's actual sound (BPM, key, energy), NOT a profile's mood list. Agent writes them (no local LLM). Use to write/improve lyrics. NOT the music prompt (craft-music-prompt) or metadata (youtube-metadata).
disable-model-invocation: false
---

# Write fitting lyrics (track-driven)

The knowledge base is the **`docs/lyrics/`** folder; this skill is the operating procedure. Read the docs
before writing — they are the source of truth:

- **`docs/lyrics/LYRIC_CRAFT.md`** — universal craft & rules (the "under" file). The quality bar.
- **`docs/lyrics/genres/<genre>.md`** — genre-specific world + banned clichés (today: `liquid_dnb.md`).
- **`docs/lyrics/TRACK_TO_BRIEF.md`** — turn the track's measured audio into a per-track brief.
- **`docs/lyrics/GUIDELINE_PROMPT.md`** — the distilled writer-facing prompt (with the brief filled in) — the agent writes TO it.

## The core idea

Lyrics are written **after** the track exists and are derived **from the track itself**. We replaced
the old `moods`/`themes` random sampling: the song's key, brightness, energy and structure decide the
feel, imagery and phrasing. Two tracks in the same profile get different lyrics because their *audio*
differs. The writer is the **driving agent** — all project text (lyrics, track names, the YouTube blurb) is written by the agent and fed to the scripts (`ace15.py --lyrics-file`, `metadata.py --blurb-file`); there is no local text LLM (`CLAUDE.md`, `docs/FULL_PROCESS.md`). This skill makes sure the writer is briefed and reviewed.

## Procedure

1. **Identify the tracks + genre.** Usually the user has picked the mix's vocal tracks (e.g. a
   `tracklist/` or the vocal candidates of a session). **Resolve the genre FIRST** — it picks the
   flavor (see Genre dispatch). If the profile/filenames or the user already make it obvious, use that;
   **otherwise ASK which genre** (DnB / City Pop+Mallsoft / Pendulum / Progressive Techno). If the user
   doesn't specify and it can't be inferred, **default to liquid DnB** (the normal flow).
2. **Analyze each track.** Run the existing librosa analysis to get BPM, key+mode, brightness,
   RMS/dynamics, onset density, segments, repetition, duration:
   ```bash
   D:/ai-music/.venv/Scripts/python.exe src/music_channel/analyze_tracklist.py <folder>
   ```
   (or `src/music_channel/features.py` for the fuller feature set).
3. **Build the brief** per `TRACK_TO_BRIEF.md` §3–4: map each signal to a decision (valence from
   mode, imagery from brightness, arc from dynamics, phrasing from BPM, **and SIZE the lyric to the
   target duration** — see the box below), and write out the compact `TRACK BRIEF` block.
4. **Fill the guideline prompt** (`GUIDELINE_PROMPT.md`): system prompt from the genre + voice (it
   carries the **diversity directive** — brainstorm-5-then-commit + skip-the-obvious-tail, `LYRIC_CRAFT.md`
   §14); user prompt with the brief fields **plus the `{avoid}` list** = the hooks/themes already used by
   sibling songs in this batch, **plus `{structure}` = one form picked from the genre file's structure
   pool** (`genres/<g>.md` §4.5), leaned on the track's brief and **rotated across the batch** so no two
   consecutive songs share a form (`LYRIC_CRAFT.md` §14, lever 5 — vary the FORM, not just the words).
   Keep the output contract (`=== TITLES === / === LYRICS ===`, tags, lines < 8 words) — write the
   whole block into the lyrics file: `ace15.parse_lyrics_text` splits it, so the titles become the
   track's NAME candidates and the markers never get sung.
5. **Write the lyrics — the DRIVING AGENT writes them** (to the filled guideline prompt; feed the
   result — titles block included, one file per track for `--lyrics-files` — via
   `ace15.py --lyrics-file` / `--lyrics-files`). There is no local-LLM fallback — a fully
   detached run with no agent in the loop has no lyrics path. Writing a whole batch: thread the avoid-list — feed each new song the `first_hook()` of
   every prior one so no two songs share a situation/hook/opening line.
6. **Review against the checklists** — `LYRIC_CRAFT.md` §13 (per-lyric) + §14 (diversity across songs) +
   the genre file's §8. Per lyric: one voice / one "you" / one moment; verses *show* (action+image+detail);
   a short vowel-forward hook; sparse half-time phrasing for 170–175 BPM; **zero banned clichés (no neon)**;
   nothing forced. Across the batch: **lay the songs side by side — if two share a situation, hook shape,
   opening line or controlling image, rewrite one** (same feeling is fine, same song is not). If a box
   fails, **regenerate or rewrite** — don't ship a weak line; sparse vocals hide nothing.

> **Size the lyric to its target duration.** A vocal track's length is now COUNTED from the lyrics you
> write (`profiles.duration_for`) — there's no structure-pool calibration anymore. You're handed (or
> pick, leaning toward the long end) a **target duration** inside the genre's `vocal_length_range_sec`;
> write enough that the count lands there, using the engine's own rule: **~7 s per sung line + ~18 s per
> empty `[Intro]`/`[Instrumental]`/`[Outro]` section.** Rough math: `(target − 18×instrumental_sections) ÷ 7
> ≈ sung lines to write`. Too short clamps to the range min, too long to the max — aim *inside* the range.
> (Instrumentals don't use this — their duration is a random, long-leaning value and they render the bare
> `[Instrumental]` token while ACE self-arranges.)

## Genre dispatch

**Each genre owns its lyric style in its PROFILE; this skill DERIVES from it.** Resolve the genre in
step 1 (detect from the profile/filenames, or ask). Then **read that genre's
`config/genres/<profile>.yaml` → `vocal.lyric_style` (+ `vocal.voice`) and write to it** — that field
IS the genre's lyric directive (delivery, stance, subject world, key bans). Apply it on top of
`LYRIC_CRAFT.md`, with the matching `docs/lyrics/genres/<genre>.md` as the deep craft (structure, phrasing,
section feel, full ban list). If a profile sets no `vocal.lyric_style`, fall back to the genre `.md` /
the under-file default. The current genres:

| Genre (ask as) | File | Lyric flavor |
|---|---|---|
| **DnB** (liquid) — *default* | `liquid_dnb.md` | female soulful liquid; longing/bittersweet; half-time. **Two registers** (`liquid_dnb.md` §2.5), and the active default is now **MODERN** (user 2026-06-30, set via the profile's `vocal.lyric_style`): the **lift** — anthemic/euphoric/crowd-singalong @174. **Classic** (the ache, intimate/restrained @165–170, = code `DEFAULT_LYRIC_STYLE`) is **parked** pending its own LoRA. **Default to modern**; only write classic if explicitly asked. |
| **City Pop + Mallsoft** | `citypop.md` | **inverts** the under-file: a chopped, slowed, reverb-soaked *found phrase* looped into a feeling — not a coherent song. Mallsoft strain = mostly instrumental/diegetic. **Bilingual EN/JP** (`citypop.md` §6.6, PHASE 3 T2): ~1 in 3 vocal takes drop 1-2 short Japanese found-phrases into the loop, written in real kana/kanji (never romaji — ACE expects native script). Default stays English; roll it, don't force it every song. |
| **Pendulum** (`liquid_dnb_male_pendulum`) | `pendulum.md` | defiant **male** belted anthems, vocal-forward; inner-war/rebellion; shout-back hook. |
| **Progressive Techno** | `progressive_techno.md` | ethereal **hypnotic mantra** — one short repeated phrase; surrender/motion/time-dissolving; cold-tinged. *Instrumental by default* (only on `ALLOW_VOCALS=1`). |

If the genre isn't one of these (or can't be resolved), **default to `liquid_dnb.md`** — the normal
flow. A NEW genre adds its own file (same shape: sound + vocal role, themes, phrasing-vs-tempo, section
feel, banned clichés, references) — mirroring how the music side adds a genre profile — AND distills the
directive into its profile's **`vocal.lyric_style`** (+ `voice`). **That profile field is the single
source this skill derives from on genre detection** (read by the driving agent now — the local lyric
LLM was removed). Every active genre sets it: `liquid_dnb` = the MODERN register,
`liquid_dnb_male_pendulum` = the defiant belted-male-LEAD register, etc. A profile that sets none falls
back to its genre `.md`.

## Authoring / tuning the prompt

The markdown docs are the knowledge; `GUIDELINE_PROMPT.md` is the operational distillation. If you
change a rule (craft or genre), **re-distill the affected lines in `GUIDELINE_PROMPT.md`** so the
model-facing prompt stays in sync. That file is what the driving agent reads at generation time.

## Status / wiring

- **DnB register: MODERN is the active default end-to-end (classic parked).** Because classic is
  parked (`ace_flavour_lock: 0`), every track is modern, so the profile sets `vocal.lyric_style` to the
  modern register and automation writes modern lyrics correctly — no routing needed right now. WHEN
  classic is unparked (both flavours active again), per-track lyric routing becomes a real gap: lyrics
  are written (`ace15.write_lyrics`) BEFORE `generate_one` samples each track's flavour, so a lyric
  can't know if its track renders modern or classic. Fixing it = pre-assign a flavour per track and
  thread it into both `write_lyrics` and `generate_one` (deferred follow-up). Until then, hand-drive
  the register per §2.5.
- **Knowledge base + prompt: done** (`docs/lyrics/`).
- **Code wiring: `profiles.vocal_guideline` is GONE** (removed 2026-06-24 — grep confirms no
  `vocal_guideline` anywhere in `src/` or `config/`; the `Mood: X. Theme: Y.` driver is dead).
  Remaining follow-up: feeding the per-track brief into the lyric writer after track selection, and
  inferring the mix's
  title/description/tags from the chosen songs (`TRACK_TO_BRIEF.md` §5) are done in the wiring step.
  The brief's input signals are already extracted by `analyze_tracklist.py` / `src/music_channel/features.py`.
