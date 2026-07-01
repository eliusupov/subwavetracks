---
name: genre-initiator
description: "How to add a NEW genre to the channel (profile + its own trained LoRA) — the genre-initiator folder, new-genre skill, and genre-initiator agent"
metadata: 
  node_type: memory
  type: project
  originSessionId: fe76482f-90d8-48e8-91ba-6a0fd9e4ba20
---

Added 2026-06-21 so the channel can ship genres beyond liquid DnB, each with **its own
trained LoRA** (the part that made DnB land). Triggered by the **`new-genre` skill** (or the
**`genre-initiator` agent** for the long unattended LoRA build); full process in
`genre-initiator/NEW_GENRE_PLAYBOOK.md` (8 stages).

**2026-06-30 — genre creator now MANDATES researching + filling BPM, KEY, LYRIC FLAVOUR, SONG STRUCTURE,
and DURATION (user: "everything has to make sense for THIS genre, nothing inherited blindly").** Stage 0
RESEARCH must look up the genre's REAL conventions and fill them (don't default): canonical BPM; the
genre's actual KEY/scale/mode standards (DnB minor; melodic techno minor/modal-often-free; city-pop
jazzy maj7/9th) → pinned/pooled `vocal.keyscale` for singing genres OR free + chord-text `key_pool` for
modal/instrumental; the LYRIC FLAVOUR — author `lyrics/genres/<genre>.md` + distil to `vocal.lyric_style`
(+ a `vocal.voice` SOUND profile, no artist names); **SONG STRUCTURE** — no yaml pools (removed 2026-06-30:
instrumental takes render the bare `[Instrumental]` token, ACE self-arranges); a singing genre still gets a
vocal `## 4.5 Structure pool` in the genre lyric file as a lyric-FORM variety aid (not duration); and
**DURATION** (instrumental = random leaning long, vocal = lyric count; no flat cap — user 2026-07-01,
reverted the 4:45/3:45 cap tried 2026-06-30) — research/MEASURE the genre's real track length (ffprobe)
→ `length_range_sec` (+ vocal); ACE's absolute `DURATION_MAX` is 600s, quality trained best ≤~240s so
judge longer tracks by ear (the earlier "silently clamped at 240" claim was a myth, corrected 1f53d3d).
Stage 2 has a MANDATORY checklist (5 items now; BPM gotcha: `bpm_pool`
overrides `bpm_range`, forks override the pool) + an OPTIONAL per-flavour pairing block (`ace_style_pool`
+ parallel `ace_keyscale_pools`/`ace_voice_pools`/`ace_bpm_pools`, `ace_flavour_lock`). Template
`genre_profile.template.yaml` carries stubs for all of it. The existing genres' durations were also refit
to the ~240 cap + their real lengths (liquid 180-240/vocal 150-230, techno 215-240, citypop 175-235,
mallsoft 200-240). See [[ace-caption-anti-sameness-pools]], [[lyrics-diversity]].

**Decisions locked (user):** per-profile LoRA (each `config/genres/<genre>.yaml` carries a
`lora: {path, scale}` block; `profiles.lora_for` → `ace15.py` resolves it, falling back to the
old hardcoded `DEFAULT_LORA`; liquid_dnb got an explicit block so behavior is unchanged) +
**same channel, new series** (reuse SUB WAVE TRACKS brand/frame/upload; only music+profile+LoRA+
cover *illustration* change per genre).

**What's generic:** `genre-initiator/tuner/build_dataset.py` + `annotate.py` (spec-driven, read
`genre-initiator/specs/<genre>.yaml`; self-reconfigure stdout to UTF-8 for non-cp1252 track
names); `tuner/train.py`/`train_progress.py` were already genre-agnostic (reused as-is). The
top-level `tuner/` stays liquid-DnB-hardcoded and untouched.

**Real ACE trainer CLI — TWO steps** (cwd `D:\ai-music`, ace15 venv, PYTHONUTF8=1, base
`xl_turbo`): (1) preprocess-ONLY exits after writing tensors — `train.py --yes --plain fixed
--preprocess --audio-dir <dataset> --dataset-json <…/dataset.json> --tensor-output <tensors_xl>
--dataset-dir <tensors_xl> --checkpoint-dir <ACE>/checkpoints --model-variant acestep-v15-xl-turbo
--base-model xl_turbo --output-dir D:\ai-music\lora\<genre>` (`--output-dir` is REQUIRED by
`fixed` even for preprocess-only — omitting it = exit 2); (2) train — same `fixed` minus the preprocess flags, plus `--adapter-type
lora --rank 64 --epochs 400 --save-every 50 --output-dir D:\ai-music\lora\<genre>` (final adapter
→ `<output-dir>\final`). `tuner/train.py` wraps step 2 with a % bar but hardcodes its detail-log
path to the DnB workspace.

**Lessons carried from DnB** (see [[liquid-dnb-lora]]): train against `xl_turbo`; D: drive only;
don't auto-double BPM for slow genres (spec `bpm_floor: 0`); ONE LoRA per ACE call so generate a
genre with explicit `--profile <genre>` (the default profile glob would mix genres → wrong);
chroma-check validation takes vs training tracks for originality; sweep LoRA scale 0.30–0.40.

**Orchestrator caveat (follow-up):** `run_full_generation.py`/`run_full_flow.py prepare` default
to "every `config/genres/*.yaml`" + `META_PROFILE=liquid_dnb`, so they're still DnB-scoped. A
per-genre selector (`--genre` prefix filter) is the clean next step for routine multi-genre runs.

**First genre built via this (2026-06-21): `vaporwave`** — MIXED vocals (user corrected an
initial "no vocals"): some mix tracks sing, so `instrumental_only: false` + **auto vocal
detection** in annotate.py (Whisper transcribes each track; ≥ `vocal_min_chars` text → vocal,
else instrumental — better than slug-guessing). LoRA from the `QRMPfEnltdM` 22-track mix (67 min,
all 22 sliced), `bpm_floor: 0` (slow genre), profile has a dreamy reverb vaporwave `voice`; covers
stay girl-centric but vaporwave-themed via the spec's `cover_prompt`. See [[two-engine-music-pipeline]].

**RESEARCH the genre FIRST — MANDATORY (user, 2026-06-21).** WebSearch the sound (tempo,
instrumentation, sub-styles), vocals (does it sing? delivery + lyrical subject world) and visual
aesthetic; confirm with the user. NEVER assume from the name — vaporwave was wrongly assumed "no
vocals" then "more jazz"; truth (researched) = overwhelmingly INSTRUMENTAL, its vocals are
chopped/slowed/reverb-soaked SAMPLES of 80s-90s smooth jazz / city pop / R&B. Stage 0 of the playbook.

**Author 2–3 FORKS per genre** (like the DnB base+5), kept inside the tempo/feel the LoRA learned
(don't make a fast fork off a slow-trained LoRA). Forks inherit the `lora:` block.

**ALWAYS populate `ace_style` for an ACE-generated genre (lesson 2026-06-21).** ACE (`build_caption`)
IGNORES `music_prompt` — it keys its caption off `display_name` + `ace_style` + bpm + `bass_pool`
(+ vocal). The vaporwave base shipped with an EMPTY `ace_style`, so every generated take's caption
was just `<display_name>, <bpm>, <bass>, instrumental, no vocals` — NO genre character at all. Fix:
a SHORT `ace_style` of core quality/texture words (NOT a lead-instrument menu — that pulls ACE
off-genre, the DnB lesson). Give each fork its own `ace_style` when its character differs (mallsoft
= cavernous/distant/empty-mall; citypop = bright/songful city-pop). Vaporwave research specs (deep
WebSearch 2026-06-21): 70–90 bpm (typ. 75–85), sources slowed 20–40% + pitched down 4–8 semitones,
chopped-and-screwed loops, hall/plate reverb 4–8s, tape wow/flutter + vinyl, jazzy maj7/9/11/13 +
parallel-minor borrowed chords, DX7/Juno/Rhodes-w-chorus, soft brushed/absent drums, highs rolled
off ~14–16 kHz; vocals = chopped/slowed reverb-soaked SAMPLES, never wall-to-wall.

**Lyrics/naming/blurb were DnB-HARDCODED — fixed 2026-06-21 to be GENRE-AWARE.** `lyrics_llm`
(SYSTEM/user prompts for `generate_lyrics`, `generate_name(s)`, `generate_description_blurb`) now
takes a `style` (=`display_name`) + the profile's `vocal.voice` + new **`vocal.lyric_style`** (the
lyric character/subject world from research). Wired via `ace15.write_lyrics`,
`name_tracks.style_for` (resolves base: inheritance), and `metadata` blurb (style defaults to
display_name). Defaults = liquid DnB so existing behavior is unchanged. So a singing genre MUST set
`vocal.lyric_style` or its lyrics/titles come out as DnB.

**Rebranded to City Pop (2026-06-29): ships 2 profiles — `citypop` (base, VOCAL-capable, overrides
`voice` + `lyric_style`) + `citypop_mallsoft` (diegetic mall-PA). The old base `vaporwave` profile was
DROPPED (drifted to noise).** LoRA dataset still includes the 6 vocal
source tracks so the adapter can sing for citypop. (`vaporwave_slushwave` was made then dropped to
hit the 2+1 count.)

**Vaporwave LoRA TRAINED + VALIDATED (2026-06-21):** adapter at `D:\ai-music\lora\vaporwave\final`
(167 MB, rank 64, 400 epochs, final loss 0.686). Per-profile LoRA wiring confirmed at runtime
(ace15 loaded `...\vaporwave\final` @0.35, not the DnB default). Validation take (seed 42, instr,
3:05): quality **PQ 8.03 / CE 7.56 PASS**; originality **max chroma 0.694 vs training = ORIGINAL/
safe** (no track stands out → learned style, not memorized). Gotchas hit + fixed this run: wrong
venv (ace15 needs `.venv-ace15` not `.venv`), `--output-dir` required on preprocess, preprocess
SKIPS existing tensors so `rm -rf tensors_xl` before re-preprocessing after a re-annotate.
