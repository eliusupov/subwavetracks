# ENGINE_NOTES.md

Deep reference for the music engines, sound profiles, and image generation. CLAUDE.md keeps
the lean map + hard rules; the parameter rationale lives here. (Mastering → `docs/MASTERING_PLAYBOOK.md`
+ `Mastering/README.md`; Shorts → `docs/SHORTS_ANIMATION_PLAYBOOK.md`; character animation →
`animation-scout` + `animation-validator` agents + `docs/ANIMATION.md`; new genres → `genre-initiator/NEW_GENRE_PLAYBOOK.md`.)

---

## Generation output — naming + seed policy

`run_full_generation.py` scores each take then renames the surviving raw file straight to
`_master.flac` — a **passthrough rename, not a mastering pass** (real mastering is the later
`master_tracklist.py` step, mandatory before video). `name_tracks.py` runs after. **Never pass
`--seed` — every run is seedless**, A/B sweeps included: hold the OTHER variables constant and let
the seed stay random (`docs/FULL_PROCESS.md` § the standing seedless rule). The flag exists only as
a debugging escape hatch for reproducing one specific reported take. `--target N` regenerates each
round on a fresh seed so passers are genuinely distinct songs, not near-duplicates.

## ACE-Step 1.5 (vocals) — `ace15.py`, `.venv-ace15`

XL turbo (4B `acestep-v15-xl-turbo`), **8 steps** (`main()` default; the module `STEPS=20` is only
the slider ceiling — every CLI/orchestrator run uses 8, matching ACE's own UI). **Stay on turbo —
do NOT switch to SFT/base** (the 50-step path degrades output to incomprehensible music; the
separate base CFG script is `ace15_base.py`, below).

**Evidence (2026-06-17, learned the hard way).** 2B turbo vocal take = **PQ 8.13 / CE 7.47**; the same
setup on the 2B `acestep-v15-sft` (50 steps + CFG) = **PQ ~6.0 / CE ~3.7**, "incomprehensible as
music". The *render switch*, not the LM, was the breakage. **Red herring — `audio_code_35847`
repeated ~40× at the tail appears in BOTH good turbo and bad SFT takes**; it is harmless padding, not
the bug. Don't chase it again. XL turbo (4B, wired 2026-06-17) keeps the same 8-step/no-CFG render:
peak **13.04 GB allocated** with `offload_to_cpu=True` (VAE + text encoder offloaded, DiT resident),
test take PQ 7.62 / CE 6.73. **The fix for "vocals too high / autotuned" is the LM INPUT, not the
render** — pin `vocal.keyscale` and use a WARM low-register voice descriptor (breathy/airy/
half-whispered pushes ACE shrill).

### CFG (user 2026-06-26, mirrors ACE's UI — pending ear-validation of our LoRA output)
The DiT's `guidance_scale` is **turbo-IGNORED** (`inference.py`: "Only support for non-turbo
model"), so it stays `GUIDANCE=1.0`. The EFFECTIVE turbo CFG is the **5Hz LM's own**
`lm_cfg_scale=3.0` (`ace15.LM_CFG_SCALE`), which steers the LM via `lm_negative_prompt` = the
genre's real `negative_prompt`. The LM runs whenever `thinking=True`, so this works on turbo where
DiT CFG cannot.

### lm_temperature — LoRA-conditional, with per-profile override
Vs the 0.85 model default: **0.1 with any style LoRA loaded** (the DnB default — `liquid_dnb`,
`liquid_dnb_male_pendulum`, …) so the LM executes the *trained* sound near-literally; **0.7 only on
the base DiT (`--no-lora`)**. `main()` resolves it as **`--lm-temperature` > profile
`lm_temperature:` > LoRA/base default** (`LM_TEMPERATURE_LORA=0.1` / `LM_TEMPERATURE_BASE=0.7`);
`ace15_base.py` is LoRA-free and unaffected. **A profile can override per-genre** — **`vaporwave=0.2`**:
an instrumental genre needs a touch more LM freedom to not repeat itself (its 0.7 LoRA scale keeps
it on-sound).

### Caption reaches the DiT VERBATIM (`use_cot_caption=False`, `ace15.USE_COT_CAPTION`)
ACE's `GenerationParams` default `use_cot_caption=True` makes the 5Hz LM *paraphrase/expand* our
caption via CoT before the DiT sees it. We pass `use_cot_caption=False` so the DiT gets our dense,
A/B-tuned, LoRA-matched caption unmodified (the tutorial's own rule: "want control? write more
details") — independent of the meta bypass (which needs all four metas pinned; duration is now
model-inferred, so it wouldn't fire anyway). `thinking=True` + `use_cot_metas` + `use_cot_language`
stay ON — the LM still plans audio codes and the duration. `--cot-caption` re-enables the rewrite
for A/B experiments. (Verified in the installed source: `inference.py:805` — `dit_input_caption =
lm_generated_metadata.get("caption", …)`; `llm_inference.py:1249` — `has_all_metas`; `:1393` —
`skip_caption = not use_cot_caption`. The `cover` path is a skip-LM task, caption passes straight
through regardless.)

### Cleaner highs at the source (shift + DCW)
The harsh/piercing upper-mid+high "sweep" is a *generation* artifact, not a missing EQ.
`ace15.generate_one` renders turbo with two source-side correctives (per ACE's
`docs/en/INFERENCE.md` + `docs/en/DCW.md`):
- **`shift=3.0`** (`ace15.SHIFT`, `--shift` to override) — ACE's documented turbo recommendation;
  redistributes the denoise budget for cleaner high-frequency detail.
- **Think-tuned DCW** wavelet correction (`_dcw_kwargs`): text2music (`thinking=True`) →
  `dcw_scaler=0.02, dcw_high_scaler=0.06`; cover (`thinking=False`) → `0.05/0.02`.

These reduce how much the pre-video master must repair — they don't replace it.

**Cross-checked against ACE's own UI (2026-06-26, user screenshots) — already matched:** shift 3, DCW
double 0.02/0.06 haar, ode/euler, LM top-k 0 / top-p 0.9, normalization −1 dBFS, `use_cot_caption`
OFF. **NOT adopted — do NOT re-try these** (deliberate divergences from the UI): its
`latent_shift=-0.02` (we keep 0), its LM temperature 0.2 (we keep the LoRA-conditional 0.1), and its
CoT-language OFF (we keep it ON — we pass `vocal_language` explicitly anyway).

### Other pinned settings
- `infer_method="ode"` (deterministic; SDE adds variance), sampler `euler`.
- **LoRA scale = the profile's own `lora.scale`** (precedence `--lora-scale` > profile `lora.scale`
  > `ace15.DEFAULT_LORA_SCALE` 1.0); `--no-lora` disables. Paths/scales/versions → "## LoRA history"
  below.
- **Key PINNED per profile** (`vocal.keyscale`: pendulum=A minor, atmospheric inherits F minor) so a
  volume is harmonically consistent and vocals stop drifting high/atonal. **Exceptions:**
  `vocal.keyscale_pool` (sampled per run, any flavour) — see Sound Profiles below; and
  **`ace_keyscale_pools`** (liquid_dnb, user 2026-06-30) — per-flavour key pools PARALLEL to
  `ace_style_pool`, so the flavour and its key are sampled TOGETHER (`profiles.pick_ace_style` +
  `ace_keyscale_for`, threaded through `ace15`/`ace15_base`): festive flavour → {A,E,F,G,C}m, classic
  → {A,E,D,F}m. This supersedes liquid_dnb's old single F-minor pin (now only the fallback).
- **Duration** → see "### Duration + instrumental structure" below.
- Musical metadata (BPM/key/timesig) goes in **PARAMS, not caption text**; lyrics use ACE's
  capitalized canonical tags `[Intro] [Verse] [Chorus] [Instrumental] [Outro]`; `timesignature="4"`
  (ACE's canonical numerator — valid set `[2,3,4,6]`; "4/4" is NOT valid).
  **ACE's other lyric levers are deliberately NOT wired** — UPPERCASE-for-intensity, `(parens)` backing
  vocals and `[Section - descriptor]` performance tags all exist in ACE, and the user chose **bare
  canonical tags** instead. Don't "improve" the lyric format by re-adding them. The one lever we DID
  take from the tutorial is the syllable rule in `lyrics/LYRIC_CRAFT.md` §9 (~6–10 syllables/line,
  same position ±1–2 — ACE aligns syllables to the beat grid).
- **Flash attention ON** (`use_flash_attention=True` in `init_models`; flash_attn installed + 4080S
  is Ada → FlashAttn-2, SDPA fallback).
- **16-bit (bf16) — NO quantization** (`quantization=None`, pinned explicit in `init_models`): the
  handler only quantizes when explicitly asked, so we were already bf16; the auto-int8 default for
  16 GB GPUs lives only in the GUI's `acestep_v15_pipeline.py` startup (the GUI is launched with
  `--quantization none`).
- Output stays **WAV** (ACE `enable_normalization` defaults ON → −1 dBFS peak, same as the GUI;
  `master_tracklist.py` is the real loudness gate).

### Duration + instrumental structure (`profiles.duration_for` / `instrumental_structure`)

DEFAULT is MODEL-INFERRED (`duration=-1.0`) — the thinking LM plans length from caption+lyrics, not
snapped to 16-bar phrases. With **`--bound-length`**, `profiles.duration_for(genre, lyrics,
instrumental, rng)` binds it. CLAUDE.md "Song length is PER-GENRE" carries the live ranges + the arc
rules; the constants it omits:

- **Instrumental** → `rng.uniform(lo, hi)` over `length_range_sec`, **uniformly random** (the
  `triangular(lo,hi,hi)` long-bias was dropped 2026-07-01 — user asked for plain min–max).
- **Vocal** → `_estimate_vocal_seconds`: **`_SEC_PER_LINE` = 7 s** per sung line + **`_SEC_PER_BREAK`
  = 18 s** per empty `[Intro]`/`[Instrumental]`/`[Outro]` section, clamped to `vocal_length_range_sec`
  (falls back to `length_range_sec`). Agent sizing formula: `sung lines ≈ (target − 18×instr_sections)
  ÷ 7`. No range at all → `-1.0` (model-inferred).
- **`structure.long_track_sec`** — the threshold above which ONE extra `Breakdown→Build→Drop` is
  appended (capped at 2 breakdowns ever): **techno + base DnB 360 s, Pendulum 330 s**.
  `instrumental_structure` is called in `ace15.generate_one` after dur+bpm are picked; `[Outro]` is
  auto-appended; `long_extra` optionally overrides the added trio; `sections:` absent → techno arc.
- ⚠️ **yaml merge is SHALLOW — a fork tweaking ONE structure sub-key must restate the WHOLE
  `structure:` block.** (Pendulum restates `sections:` purely to lower `long_track_sec` to 330.)
- **Length does NOT add stages.** The killed design (`total_bars = dur*bpm/240`, one breakdown per
  ~minute of macro-cycle) was the "too many stages" bug — a breakdown is a rare emotional event, not
  a metronome. Length is carried by the duration PARAM.
- **`structure.sections_pool` / `long_extra_pool`** (PHASE 3, 2026-07-08 — `docs/improver/
  PLAN_2026-07_MUSIC_VARIETY_YT_GROWTH/PHASE_3_structure_and_lyrics.md`): a genre may carry SEVERAL
  archetypes of its one lane instead of a single `sections` list; `instrumental_structure` samples ONE
  per take (`rng`), index-paired with `long_extra_pool` (like `ace_style_pool`/`ace_voice_pools`).
  Pool wins over `sections`. Live: **liquid_dnb 4, progressive_techno 2, citypop_mallsoft 3**.
  Every archetype still obeys the hard cap of **2 breakdowns ever** — that's what `long_extra_pool[i]`
  is for (an archetype already at 2 earns only an extra Build→Drop). This SUPERSEDES the old
  `instrumental_structures`/`pick_instrumental_structure` pools deleted 2026-06-30: those were
  hand-listed whole arrangements picked at random with no cap; these are per-genre, researched,
  capped variants of the same canonical arc. Author them via the **structure-creator-for-genre**
  skill. ACE reads tags as HINTS — tune by ear.
- The vocal lyric FORM is still a pool (`lyrics/genres/<g>.md §4.5`, rotated for variety —
  `lyrics/LYRIC_CRAFT.md §14`), but form no longer drives duration. ACE's absolute `DURATION_MAX` is
  600 s (8-min tracks confirmed working with CPU-offload); trained best ≤~240 s, so judge long tracks
  by ear.

### LoRA scale + effects — settled history (don't re-litigate)

The LoRA scale went **0.35 instr / 0.4 vocal (per-kind split, 2026-06-19)** → **unified 0.403 both
kinds (2026-06-21, after a 0.401–0.405 micro-sweep)** → **per-profile `lora.scale`, no forcing
(2026-07-01)**: `run_engine_takes` no longer hardcodes a per-kind scale, so the prepare/`--takes`
path honours each profile's own value instead of clobbering it. Above ~0.43 the adapter drags output
off-genre. Effects were tuned UP then turned OFF the **same day** (2026-06-19): `pick_effects` was
first made to fire on every run, then the user's "no effects needed at all" set
`profiles.ENABLE_EFFECTS = False`. The `effects_pool` yaml + machinery are kept INTACT but inert
(`EFFECTS=1` re-enables per-run; `NO_EFFECTS=1` force-disables). `profiles.INSTRUMENTAL_ONLY` stays
`True` — vocal takes use the `ALLOW_VOCALS=1` escape hatch, so every other path is
instrumental-by-default.

### Keeper variations (`retake_variance`)
`GenerationParams.retake_variance=0.2–0.4` regenerates a close structural variation of a specific
track — same blueprint, different sample. Use when a track is ~85% right but slightly off, rather
than full re-roll. `0.0` = identical; `1.0` = full random. Also set `retake_seed` to the original
track's seed so ACE uses it as the anchor. Not yet a CLI flag on `ace15.py` — pass directly when
needed. (v0.1.8 feature, confirmed in `inference.py`.)

### Available ACE capabilities we don't wire yet
Per the ACE-Step 1.5 tutorial; documented, not built. **Repaint** — regenerate only a 3–90 s region
of a keeper (surgical fix; better than a full re-roll for a localized defect; also enables
infinite-length + clean stitching). **DiT Lyrics Alignment Score** — ACE's built-in metric for how
well vocals track the lyrics; a candidate add to vocal take-selection for intelligibility (we
currently gate only on Audiobox PQ/CE). Revisit when a volume needs them.

### ACE base — premium A/B render (`ace15_base.py`, `.venv-ace15`)
A SEPARATE standalone script (not a flag on `ace15.py`) for the non-distilled XL 4B base DiT
(`acestep-v15-xl-base`) — CFG path, higher quality ceiling than the 8-step turbo. Premium/final
renders only; ~2–2.5 min/track (slow), NOT a batch-prepare engine. Text2music only (remix/cover
stays on turbo `ace15.py`).

```bash
D:/ai-music/.venv-ace15/Scripts/python.exe src/music_channel/ace15_base.py liquid_dnb [--seed N] [--out-dir DIR] [--instrumental]
```

- **SAFE recipe is EMPIRICAL, not the doc's "best quality" one** (baked in as defaults):
  `inference_steps=50, guidance_scale=7.0, use_adg=False, shift=1.0, DCW OFF, thinking OFF,
  cfg_interval 0–1, infer_method="ode", wav, NO LoRA`. CFG is LIVE, so the genre's real
  `negative_prompt` works (fed as `lm_negative_prompt`; turbo ignores it).
- **The base/sft CFG path is FRAGILE — aggressive guidance/correction renders "alien noise"** (known
  upstream issue: ace-step/ACE-Step-1.5 #1220, Comfy-Org/ComfyUI #12322). A 2026-06-25 bisect
  confirmed the **turbo** quality levers do NOT transfer to base — **`shift=3`, DCW, `use_adg`, and
  cfg ≥ 8 each alien it** (the old `--base` "noise" was the doc recipe + the turbo LoRA). Base wants
  SIMPLE moderate CFG (matches the base README's "50 steps with CFG"). The
  `--adg/--dcw/--shift/--think` flags re-enable those levers for experiment ONLY (expect noise).
- **NO LoRA.** The liquid_dnb LoRA targets the TURBO DiT — riding it on base also renders noise.
  Base is LoRA-free (more generic sound); a base-targeted LoRA is the deferred follow-up. Validated
  by ear (user) + objective music-vs-alien metrics (voiced-frac / f0-jitter), 13 GB VRAM peak.
- **Detecting "alien" objectively: spectral flatness is NOT a noise detector** — alien base output is
  *tonal* (flatness 0.003, same as music). Use **voiced fraction + f0 jitter** against known-good
  anchors instead. The 2026-06-25 bisect ran at a fixed seed: turning off ADG alone, or thinking
  alone, did NOT fix it — `shift=3` / DCW / `cfg≥8` were each independently the breaker.

---

## Two engines, one orchestrator

`run_full_generation.py --engine sa3,ace15` (or `--engine all`) drives both; output lands per engine at
**`output/<timestamp>/<engine>/`**, so takes from the two engines never collide and a run is inspectable
by engine. The orchestrator **shells out to a separate venv per engine** rather than importing both —
their dependency sets genuinely conflict (`.venv` torch cu126 vs `.venv-ace15` cu128, see the
never-cross-install rule). `profiles.py` is deliberately dependency-light (stdlib + yaml) precisely so it
can be imported under BOTH venvs and stay the single source of profile truth.

## Sound Profiles — `config/genres/*.yaml`

Inheritance: `base: <name>` + delta (`prompt_add` appended, other keys override). Fields:
`music_prompt`, `negative_prompt`, `bpm_range`, `prompt_variations`, `length_range_sec`,
`vocal_length_range_sec`, `*_pool` lists. One profile drives both engines: SA3 → `build_prompt`;
ACE-Step 1.5 → `build_caption` (same + voice descriptor). Optional `vocal:` block (`voice`,
`language`, `lyrics`) — SA3 ignores it.

- **Pools** (`key_pool`, `lead_pool`, `mood_pool`): one sampled per run so tracks don't all sound
  the same. ⚠️ **These (and `prompt_variations`) only feed SA3's `build_prompt` — `build_caption`
  (ACE) ignores them.** So an ACE-only genre on the legacy `ace_style` caption path is otherwise
  **identical every run** (only the bpm/key params vary) → it sounds same-y. The ACE-side
  anti-sameness levers are separate, all sampled per run in
  `build_caption`/`pick_bpm`/`vocal_keyscale`:
  - **`ace_style_pool`** — a SMALL set (2–3) of distinct caption flavours appended to `ace_style`;
    the real fix for an instrumental genre repeating itself. Keep textural (a big lead *menu* pulls
    ACE off-genre; name at most the genre's OWN signature leads). Vaporwave has 3.
  - **`prompt_add_pool`** (PHASE 2, 2026-07-08) — the equivalent lever for the **single-prompt**
    path (no `ace_style` — `liquid_dnb`/`liquid_dnb_atmospheric`): `build_caption` samples ONE
    entry and appends it to `music_prompt`, so same-profile takes stop sharing an identical
    caption. Same authoring rules as `ace_style_pool` (short, LoRA-achievable, no console/BPM/key/
    vocal-claim language, avoid re-using `music_prompt`'s own vocabulary). Absent → caption
    unchanged (byte-identical) from before this field existed; profiles without it (citypop,
    progressive_techno, any legacy-`ace_style` profile) are untouched — they never enter that
    branch. Also read generically by SA3's `build_prompt` (every `*_pool` key), so it doubles as
    the SA3 flavour lever too.
  - **`bpm_pool`** (discrete list) — takes priority over `bpm_range`; use it for a NON-uniform /
    multi-modal tempo spread a flat range can't express (vaporwave's bimodal ~70–96 + ~129–162).
    ⚠️ **FORK-INHERITANCE GOTCHA: `bpm_pool` OVERRIDES `bpm_range` in `pick_bpm`, and forks INHERIT
    the pool.** A fork wanting a different tempo must override the **pool**, not just set
    `bpm_range` (the inherited pool shadows it → dead key). This bit `citypop_mallsoft`
    (user 2026-06-30): it set `bpm_range: [60,72]` but inherited citypop's `bpm_pool` 70–162 and
    generated at 70–162 until given its OWN `bpm_pool: [60..72]`. (Note `key_pool` is a pool of
    CHORD-DESCRIPTION TEXT for SA3's `build_prompt`, NOT the ACE keyscale param.)
  - **`ace_flavour_lock: <idx>`** — PARK a flavour: pins `pick_ace_style` to one index instead of
    sampling, keeping the whole pool set (style/key/voice/bpm) intact for later. `liquid_dnb` sets
    `ace_flavour_lock: 0` → MODERN only; the classic flavour [1] returns when it gets its own LoRA.
    Remove the line to re-enable random sampling. Known gap while a flavour is parked-off: lyrics are
    written BEFORE the flavour is sampled, so per-flavour lyric routing only matters once classic is
    unparked (deferred).
  - **Paired pools** (`liquid_dnb`, 2026-06-30) — `ace_keyscale_pools` / `ace_voice_pools` /
    `ace_bpm_pools` are lists PARALLEL BY INDEX to `ace_style_pool`, so one flavour pick drags style
    + key + voice + BPM together (`pick_ace_style` → `ace_keyscale_for` / `ace_voice_for` /
    `ace_bpm_for`, passed as `build_caption(style_override=, voice_override=)`). Legacy-`ace_style`
    path only. Single `vocal.voice` remains the fallback for the single-prompt path + forks.
  - **`vocal.keyscale_pool`** — sampled key per run, priority over a single pinned `vocal.keyscale`;
    vaporwave uses its LoRA dataset's actual key spread (jazzy majors + wistful minors).
- **Per-profile LoRA:** each profile carries a `lora: {path, scale}` block → `profiles.lora_for` →
  `ace15.py`. **Never mix genres in one ACE call.**
- **Length:** ACE infers duration by default (`duration=-1.0`); with `--bound-length`,
  `length_range_sec`/`vocal_length_range_sec` bind — see "Duration + instrumental structure" above.
  Hard cap 600 s.
- **Lyric arc is a per-genre POOL, not one fixed arc** (was "one standard arc" — superseded 2026-06-30):
  vocal takes pick + rotate a section form from `lyrics/genres/<g>.md §4.5`; instrumental takes render
  the bare `[Instrumental]` token (no structure pool — ACE self-arranges). `_select_lyrics` pulls the
  `"lyrics"` key from the dict `write_lyrics` returns. ACE only.
- **Lyric craft is track-driven** (not mood/theme): the driving agent writes from a craft-based
  guideline (the old `lyrics_llm` local-LLM path is dead — CLAUDE.md: no local text LLM) — show-don't-tell, coherence, sparse half-time phrasing, hook
  discipline, explicit cliché bans; the genre's emotional world lives in `lyric_style`. Full
  knowledge base + model-facing prompt: **`lyrics/`** (`LYRIC_CRAFT.md`, `genres/<g>.md`,
  `TRACK_TO_BRIEF.md`, `GUIDELINE_PROMPT.md`); skill: **`write-lyrics`**.
- **Vocal track names come from the agent's lyric titles.** A `--lyrics-file`/`--lyrics-files` file
  may carry the `=== TITLES === / === LYRICS ===` contract (`lyrics/GUIDELINE_PROMPT.md`);
  `ace15.parse_lyrics_text` splits it into the `{"lyrics":…, "titles":[…]}` dict `generate_one`
  reads — so the marker/title lines never reach the singer, `generate_one` drops the candidates in
  `<profile>_<seed>.lyrictitle` beside the track, and `name_tracks._resolve_names` takes the first
  still free in the registry+batch. Same parse in `ace15_base.py`. **A file with no markers is
  unchanged** (lyrics only), and instrumentals — plus any slot whose candidates all collide — keep
  the deterministic vibe+seed fallback name. A `=== TITLES ===` block with no `=== LYRICS ===`
  after it exits the run rather than guess.

### Active profiles
`baked_*` profiles (remix's per-song inspiration profiles, written to `output/remix/profiles/`) are
**excluded from the default generation set** — `run_full_generation.py`/`generate-tracks` only glob
`config/genres/*.yaml`, so a `baked_*` profile is invisible until promoted (copied) into that dir.
Run one explicitly via `remix.py` / `--profile baked_<name>` instead.

- `liquid_dnb` — north-star 174 BPM, atmospheric/soulful/melodic. Two-step breakbeats, Rhodes,
  synth arps, funky guitar licks, chopped vocal samples, soulful female vocal. Single-prompt.
- `liquid_dnb_atmospheric` — cinematic fork. Jazz piano anchor, breakbeats submerged in reverb,
  vast ambient pads, vocals as texture not lead. LTJ Bukem / Good Looking Records style.
- `liquid_dnb_male_pendulum` — Pendulum tenor, own LoRA (ACE-Step 1.5 only). Single-prompt
  (migrated 2026-06-25): Bonham drums, sine sub doubled with cutting synth, guitar walls, belted
  Rob Swire tenor. bpm_range 136–184 (LoRA trained range).
- `vaporwave` + `vaporwave_mallsoft` (instr-only), `vaporwave_citypop` (vocal-capable).

---

## LoRA history — music adapters

The yaml keeps only the CURRENT values (`config/genres/*.yaml` → `lora: {path, scale}`); this is the
ladder behind them. Rollback paths live in each yaml's comment.

### liquid_dnb
| ver | path | best ckpt / loss | dataset |
|---|---|---|---|
| v1 | `D:\ai-music\lora\liquid_dnb\final` | 400 ep, ~0.78 (plateaued) | 20 chapters cut from ONE DJ mix (`7j4WQ5qOBZY`), 66–145 s in-mix slices, 5 s edge-trim |
| v2 | `…\liquid_dnb_v2\final` | e800 / **0.7104** (also e600 0.7121, e750 0.7160) | full standalone songs — fixes v1's vocal register/key defect |
| **v3 (current)** | `…\liquid_dnb_v3\final` | **e20 / 0.7275** @ scale 0.5 | 511 clips (198 vocal / 313 instr), Liquicity COMP001-024 + Reflections |

- **v3's best checkpoint is e20** — loss dipped there then ROSE (25: 0.7331, 30: 0.7524), i.e. e20 is
  the pre-overfit point. Trend 5: 0.7477 · 10: 0.7395 · 15: 0.7407 · **20: 0.7275** · 25 · 30.
  v3 was wired before ear-validation (its WINNER.md still says so) — the Nadia Vol 1 DnB run IS the
  ear test; rollback = point the yaml at `liquid_dnb_v2\final`.
- **v1's root defect = the dataset.** A DJ mix only plays 1–2.5 min of each track, so every clip was a
  thin in-mix drop/groove segment with DJ-mix mastering — that thin/fragmentary vocal data, not the
  scale, is why v1 vocals stayed bad. Trained against `--base-model xl_turbo` so the adapter matches
  the inference DiT (riding a turbo LoRA on base renders noise).
- **Ear-tuning chain (turbo has no live DiT CFG, so the 5 Hz LM's temp/cfg are the ONLY note-choice
  levers):** 0.3/2.5 seeded 2026-06-30 → standardized 0.5/2.5 → **temp 0.4 / cfg 2.6** (user −0.1 temp
  / +0.1 cfg, 2026-07-01) for tighter, more in-key melody. Both are profile-readable in
  `ace15.main()`.
- **Scale sweeps** (`output/lora_sweep*`, `output/vocal_test_0p35/`): instrumentals best 0.30–0.40
  (0.35 "makes banger tracks"), vocals "spot on" 0.39–0.43 with **0.43 the hard max** — beyond it the
  adapter drags output off-genre. One LoRA = one global scalar over 256 modules, so mixing
  0.4-vocals with 0.35-music inside ONE render is impossible; it would need a Demucs stem-swap
  (tooling deleted 2026-06-20) or two independently-scaled adapters via ACE multi-adapter (needs a
  vocal-trained LoRA). Neither is built.

### pendulum (`liquid_dnb_male_pendulum`) — **BENCHED**
Trained to epoch 400 / loss 0.7746 (`D:\ai-music\lora\pendulum\final`, ~161 MB, rank 64). Dataset =
14 tracks (full *In Silico* + 4 *Immersion*) → 28 clips ≤240 s, 26 vocal / 2 instr, BPM
half-time-corrected → `bpm_range [136,184]` (the LoRA's real training range, not the base's 174).
Default scale **0.5** (raised from 0.403, 2026-06-26 — this LoRA wants a stronger blend to land the
rock character).

**Why benched (`disabled: true`, user 2026-07-01):** a full gate batch scored **6.61–7.84 PQ, every
take below the floor**, and the user judged it bad music by ear. `profiles.default_profiles()` skips
`disabled:` profiles, so it's out of the default flow but still runs via an explicit
`--profile liquid_dnb_male_pendulum`. Remove the flag once the LoRA is fixed.

⚠️ **GOTCHA — single-prompt mode DROPS the `vocal.voice` block.** With `ace_style: ""`,
`profiles.build_caption` sends ONLY `music_prompt` to ACE; `vocal.voice` is never appended (no
`voice_pool`/`ace_voice_pools` on that path). This is the root cause of the **Aussie→American accent
bug**: Pendulum sang American because "Australian" lived only in the unused `voice` block. Fix =
put singer accent/character in `music_prompt` itself. **Applies to ANY single-prompt vocal fork.**

---

## Quality gates — why PQ, and only PQ

`quality_gate.py` is authoritative for the per-genre `pq_floor` numbers — read the code, not a doc.
What belongs here is *why* the metric was chosen, so it isn't re-litigated:

- **Audiobox PQ was the ONLY metric that matched the user's ear**, derived empirically on the techno
  scoretest: the hand-picked good takes were the top-PQ ones, while **CE, PMI, CLAP, PAM and FAD all
  failed to separate them**. **PMI actually INVERTED** — the user's "amazing" take was the LOWEST
  PMI. **PAM** (CLAP antonym prompts) ranked that same take LAST. **FAD** is set-level and poorly
  human-correlated by construction. PQ = Meta Audiobox Aesthetics, a learned genre-blind MOS model,
  so it transfers across genres.
- **PQ catches the "off/harsh" PRODUCTION sound, NOT musical/structural taste.** A boring first
  minute is a *structure* problem — fixed by the arc (Duration + instrumental structure above), not
  by the floor.
- **Vocal floors are kind-aware and must be calibrated on DISTINCT-lyric runs.** Sung takes cluster
  higher on PQ than instrumentals; same-lyric batches cluster far too tightly to calibrate against
  (0.11 spread vs 0.44 across distinct lyrics).
- **Techno vocals were dropped** (2026-07-01) — root-caused NOT to lyrics or mix but to the
  `progressive_techno` LoRA being **instrumental-trained** (`instrumental_only: true`, 120 instr
  tracks): it has no vocal to reinforce, so grafted vocals sit on top and don't fit. DnB's
  vocal-trained LoRA fits; this one can't. **LESSON: a vocal genre needs a VOCAL-trained LoRA — an
  instrumental LoRA cannot be talked into fitting vocals via lyric/mix/floor tweaks.** Techno's vocal
  groundwork is kept dormant pending a vocal-techno LoRA.
- **Calibration principle:** the floor moves **DOWN only for a track the USER calls good that was
  wrongly rejected** — never to admit "decent."
- Bug worth not re-introducing (fixed 2026-07-01): the loop's `_WROTE` regex was end-anchored, so
  ace15's `--score-min` stdout (`Wrote <path> score=…`, path mid-line) parsed to 0 files and the loop
  kept nothing.

The older "not broken" floor (`quality.py`, PQ ≥ 6.5 / CE ≥ 5.0) is a different job: 6.5/5.0
separates broken from working, the gate's floor separates good from decent. Its calibration anchors:
pro DnB PQ 7.0–7.9 / CE 6.7–7.4 · SA3 instr 7.88/6.88 PASS · ACE-turbo vocal 8.13/7.47 PASS · broken
ACE-SFT ~6.0/~3.7 FAIL · pure noise 4.76/2.06. **Step count is NOT a quality lever** (measured
2026-06-17, both engines distilled): SA3 is best at 8 steps and DEGRADES with more; ACE turbo is flat
8–50. The real lever is best-of-N.

---

## GPU serialization + running long jobs

**Never let two GPU model-loads overlap on the 16 GB** (user 2026-06-29, after 3 concurrent `art.py`
renders OOM'd).

- **`cache_env.ensure_gpu_free()` holds a CROSS-PROCESS mutex** — an OS file lock at
  `tempfile.gettempdir()/ai_music_gpu.lock` (override `AI_MUSIC_GPU_LOCK`). It takes the lock FIRST,
  then waits for VRAM, so a 2nd job blocks until the 1st process exits even when both are dispatched
  together and both momentarily see free VRAM (the exact race that OOM'd). Every GPU entrypoint calls
  it (`gen_image.py`, `animate_cover.py`, `run_full_generation.py`). OS lock ⇒ a killed process
  releases it automatically; there is no stale-lock case. Check it from a throwaway python:
  `cache_env._acquire_gpu_lock(2,1)` prints "another GPU job holds the lock" if held.
- **Batch a pool as ONE call.** `gen_image.py` dispatches a detached task and returns INSTANTLY, so
  N `gen_image` calls in a row do NOT sequence — they all dispatch at once. Render a pool with ONE
  call carrying multiple `--prompt`/`--out` pairs + `--count N` → one task, one model load, images
  rendered sequentially inside a single `art.py`. The mutex is the backstop; the single call is the
  design.
- **`wmic` is UNRELIABLE here — it returns EMPTY intermittently**, so `wmic … | grep` matches 0 and
  kills silently no-op. **Use `psutil`**: iterate `process_iter(['pid','name','cmdline'])`, match
  `gen_image`/`art.py` in the cmdline, `p.kill()`. (`tasklist` gives PIDs + memory but no cmdline.)
- Stale CUDA memory after a `kill -9` does not release instantly on Windows — confirm `nvidia-smi`
  shows free VRAM before relaunching.

### Running long jobs — branch on session type

| session | how to launch | why |
|---|---|---|
| **interactive** | in-session background command (`run_in_background: true`) | default (user 2026-06-20 "running here should be the default"); no detach dance needed when the GPU is free |
| **remote / headless ("Remote Control")** | fully detached OS process (below) | the environment **REAPS** harness-tracked background jobs |

**Remote-session reaper (observed 2026-07-03):** `run_in_background` Bash jobs are *killed* by the
environment — status `killed`, clean, empty log, no traceback, seconds after launch (a generation job
and its watcher both, repeatedly; one earlier run survived ~27 min then died — so it's an environment
reaper, not a per-turn kill). Detached-launch recipe:

1. Write a small `.ps1` launcher **on D:** that `Start-Process`es the venv python with the args,
   `-WorkingDirectory` the repo, `-RedirectStandardOutput` / `-RedirectStandardError` to a log (must
   be **two DIFFERENT files**), `-WindowStyle Hidden -PassThru`, and writes `$p.Id` to a `.pid` file.
2. Invoke it by FULL PATH from Bash — the `powershell` alias isn't on the git-bash PATH:
   `/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe -ExecutionPolicy Bypass -File
   D:\ai-music\tmp\launch_*.ps1`.
3. The new "Console" process tree survives the reaper. **Poll the log + `tasklist //FI "PID eq
   <pid>"`** — do NOT set a `run_in_background` watcher (it gets reaped too, and a detached process
   sends no completion notification).

⚠️ **`schtasks /tr` truncates at ~261 chars** — this silently ate the tail of
`--params-file <long path>.json` (`.jso`), so python got a bad path and exited 1 with no log. That's
why `run_full_flow.py --mode prepare`'s Task-Scheduler dispatch broke for this repo's long paths, and
why the in-session background run (which sidesteps schtasks) became the default. Fix the 261-char
limit first — short `.bat` wrapper or `schtasks /xml` — before reaching for a true detached
scheduled task.

**Hang heuristic — judge by GPU util, not file count.** Healthy generation sits at **80–100 %**
`nvidia-smi` util; the VRAM-spill freeze shows **~0 % util with VRAM pinned high** and no progress.
A stall WITH the GPU busy is usually a model reload or the lyric phase, not a hang. Only when util
≈ 0 AND no new file for many minutes: kill the multi-GB `.venv-ace15` python to free VRAM and re-run
the take. Conversely, a detached task that isn't progressing while the GPU is **free** is stuck —
kill it and run foreground.

**Reporting progress on a long run — poll, don't block.** Read the log/output dir on each turn and
report milestones, never a sleep/watch loop. Format: a step counter, an ASCII bar and an ETA —

```
[████████░░░░░░░░] 53%  take 4/12 · ~18 min left
```

For a CHAINED render, total steps = `steps × chain` — a bar computed off one segment's step count
reads 100 % four times over. **Denoise ≠ done:** the mp4/flac isn't written until AFTER the VAE
decode, which runs past the last denoise step with no step output at all. Report `100% denoise —
decoding` rather than implying the file exists; a decode tail that looks like a hang is normal.

---

## Image Generation — `art.py` (`.venv`)

Two engines:
- **`flux`** (default): FLUX.1-dev NF4-quantized, GPU-resident, 28 steps, `true_cfg_scale=4.0`,
  ~90–100 s/image, render 1920×1088. Gated HF repo (accept license once).
- **`sdxl`**: DreamShaper XL + refiner. Faster, ungated, render 1280×720.

Both pass through Real-ESRGAN x4 upscale (tiled 512px, ~3.5 GB peak); the generator is freed before
the upscaler loads (can't co-reside in 16 GB). Upscaler default = `anime6b`
(`RealESRGAN_x4plus_anime_6B`) — purpose-built for our anime art; `--upscale-model general` for
photos. Key flags: `--square` (1024² covers), `--render-res WxH`, `--out-res WxH`, `--no-upscale`,
`--input <path>` (upscale-only), `--upscale-batch N` (N=2 for frame sequences),
`--init-image <path> --strength 0.35` (FLUX img2img). **Always call via `gen_image.py` from Claude
Code** (handles the LM Studio detach). `cover_art.py` internally calls `art.py --square`.

### Delivery resolutions + HiDiffusion above 720
Locked output sizes (girl/genre/theme-agnostic):
- **Cover / video still = 1920×1080** (16:9 landscape — the win98/idle-video cover).
- **Short hero = 1080×1920** (9:16 vertical).

**Render rule — above 720 native, pass `--hidiffusion`.** SDXL/WAI is trained at ~1 MP, so rendering
straight at 1920×1080 / 1080×1920 duplicates subjects. `--hidiffusion` patches the UNet (RAU-Net) to
render **directly at `--render-res` in one pass without duplication** — so render at the final size and
add `--no-upscale` (the raw IS final; no x4 needed). At/below ~720 native, skip HiDiffusion and use the
small-bucket + `--out-res` x4 path instead. `--hidiffusion` is wai-only and mutually exclusive with
`--hires`. Pool render (always dispatched through `gen_image.py` — CLAUDE.md; it wraps `art.py` in the
unload/generate/reload cycle) = `gen_image.py --engine wai --character mira --render-res <WxH>
--hidiffusion --no-upscale --count 4` (steps/CFG come from her sheet) (**4 per scenario**, reduced from 10 on 2026-06-29; landscape for S1 cover,
portrait for S2/S3 Shorts — two invocations since
`--render-res` is fixed per run).

**Downscale to 720 before animation.** Wan 2.2 TI2V-5B is **720p-native** (480p goes chaotic — see the
`animation-fixer` agent). Before `animate_cover.py`, downscale the chosen still to Wan's 720 bucket:
Short hero 1080×1920 → **720×1280**; video cover 1920×1080 → **1280×720**. Render/judge/frame at full
1080p; feed Wan the 720 copy, then upscale the animated clip back to 4K (`shorts/upscale_4k.py`).

### Compose for animatability — subtle, uncluttered scenes (user, 2026-06-28)
Any hero that gets **Wan-animated** (the idle cover + Short clips) must be composed **clean and
subtle — no bombastic, no clutter**:
- **Busy backgrounds shimmer.** Wan 2.2 is 720p + subtle-motion-only; high-frequency backdrops
  warp/crawl the moment the frame moves (the anti-shimmer fight — see the `animation-fixer` agent).
  A wall of scanline CRTs, dense neon signage, cables, stacked props = worst case.
- **One focal prop, soft background.** Single CRT not a bank; `depth of field` + `simple background`
  keep the backdrop low-frequency so it holds still; tighter crop (`upper body`) so the subject fills
  the frame and there's less background to move.
- **Muted over neon-blasting.** Understated/cozy palette beats saturated/garish — calmer, more
  on-brand (especially a calm girl like Mira), and animates cleaner. Drop literal `vaporwave`/`neon`
  tags if they pull garish; a CRT + muted pink/cyan still reads the genre.
- The idle motion needs three **stable** things: a prominent face (blink), one hand+prop (the action,
  e.g. pen+notebook), and a background that doesn't move.
- **Always name the clothing color** — the character LoRA may default it (Mira's `bwtgirl` → green);
  see `characters/mira.md`.

Both a **generation** rule (compose it right) and a **selection** rule (`cover/IMAGE_SELECTION_RUBRIC.md`
penalizes cluttered/bombastic frames for any hero that gets animated).

**SUBTLE ≠ TIMID — the COVER hero must also be CATCHY.** Clean/uncluttered is about the BACKGROUND
(animatability); it does NOT license a stiff cropped bust or a half-hearted look. The bar is the
shipped Mira Vol 1 DnB cover (`output/mira_vol1_dnb/cover/framed_cover.png`): **confident relaxed
full/¾-body lounging pose + inviting gaze, leaning INTO sexy** (Vol 1 is cleavage-forward and
shipped), **ONE warm prop, clean low-frequency backdrop, negative space to one side** for the frame's
tracklist. The cover sits at her catchy/confident end; her documented flirtiness dial governs the
idle/Short clips. **Worked failure — the 2026-06-28 off-shoulder batch failed BOTH ways at once**:
busy/bright background (un-animatable) AND a stiff cropped bust ("not sexy enough"). The synthesis is
Vol-1 pose/energy + a dim, clean, single-prop background.

### WAI/SDXL CLIP token budget — 77 tokens hard limit
CLIP ViT-L truncates the prompt silently at 77 tokens (BOS + 75 content + EOS); anything beyond is
dropped. For `--engine wai` with `--character <name>`: `_run_anime` prepends `masterpiece, best
quality, very aesthetic, absurdres,` (~10 tokens) and `--character` **PREPENDS** her `image_tags`
(prepended, not appended — CLIP truncates the TAIL, so her identity must survive). The remaining
budget is therefore per-girl and covers **SCENE ONLY** (never re-type her identity in `--prompt` —
the scaffold already carries it). Measured with `CLIPTokenizer` (quality prefix = 11 real tokens,
75 content tokens available): **Nadia ~35** (her scaffold tokenizes to 29), **Mira ~40** (hers is 24:
`bwtgirl, 1girl, solo, black hair, green eyes, medium breasts, large breasts, detailed face`).
`art.py` prints `[art][wai]
prompt: N/77 tokens` (or a WARNING if over) so you can see the exact count — trust that number over
any estimate here.

**Rule of thumb for spending the scene budget** (what makes the budget actionable — a full prompt is roughly
the sum of these, so one of them has to give):

| Chunk | ~tokens |
|---|---|
| Core identity (her `image_tags`, auto-prepended — NOT spent from the scene budget) | ~15–21 |
| Scene / action | ~8–10 |
| Outfit with colors | ~10–12 |
| Setting + gaze + detail | ~10–12 |

### WAI is NSFW-trained — SFW negative is code-enforced
`wai-nsfw-illustrious-sdxl` will render explicit / topless / open-shirt output **from a completely
tame prompt** (a Shorts coffee-morning pool came back near-topless because the negative had no `nsfw`
term). `art.py` therefore **front-loads `NEGATIVE_SFW = "nsfw, child, loli"` into the wai negative on
EVERY wai render** (`_run_anime` + `_run_anime_hires`), so `gen_image.py --engine wai` is YouTube-safe
by default — no per-prompt nsfw tag needed. A test pins the value.

- **The list is SHORT BY DESIGN — do not lengthen it.** `_fit_negative` orders `NEGATIVE_SFW` FIRST
  and trims the TAIL, so extra safety terms would push the per-character + quality negatives off the
  77-token cap instead of adding safety. Pass extra terms per-render via `--negative`.
- History worth not repeating: it began as a long enumeration (`nude, topless, exposed breasts, open
  shirt, …`), was cut to `child, loli` alone for cap headroom (2026-06-29) — which **silently dropped
  the `nsfw` guarantee the docs still claimed for a month** — and `nsfw` was restored 2026-07-30.
- The per-character negative scaffold in `characters/<name>.md` is **documentation only; code does
  NOT read it.** The real wai negative is `NEGATIVE_SFW + NEGATIVE_SDXL` (+ any `--negative`).
- Wardrobe still matters: "open button-down / off-shoulder shirt" reads as undress on this model even
  with the SFW negative. Prefer a closed cozy layer (knit sweater / cropped tee, color named). Bare
  midriff / shoulders / a fitted tank stay fine.

### Lessons — VRAM, batching, installs (don't repeat these)

- **fp8 + CPU-offload is the WRONG way to fit a big model.** The first FLUX engine stored the
  transformer in fp8 (`enable_layerwise_casting`) and CPU-offloaded the rest
  (`enable_model_cpu_offload`). Correct, but pathologically slow — one image blew past a 30-minute
  timeout without finishing (GPU 100 % util, CPU-time climbing: not hung, just absurdly slow). **Root
  cause = `layerwise_casting` × `cpu_offload` on a 12B model ⇒ constant CPU↔GPU shuttling on top of
  the fp8↔bf16 cast hooks** — the shuttling, not the step count or CFG's 2× cost. Full NF4 quant +
  GPU-resident (no offload at all) took the same 28×2 passes to under 2 min including load.
  **General rule: shrink the weights enough to go fully resident before reaching for any offload
  scheme** — offload looks memory-safe and is the actual perf killer.
- **Generator + upscaler CANNOT co-reside in 16 GB — hence the two-phase batch design.** Together
  they peak **~15.7 GB and thrash**, and the naive "upscale each image inline while the generator
  stays resident" version **froze the process indefinitely with no crash and no log output**, GPU
  pegged near-full. `main()` therefore runs phase 1 (load generator once, render every raw
  sequentially, save each to its final path as it lands, `gc.collect()`+`empty_cache()` per image)
  then phase 2 (free the generator, load Real-ESRGAN once, reload each raw from its on-disk PNG,
  upscale tiled, overwrite in place). Net: a 10,000-image batch has the same peak GPU *and* CPU
  memory as a 1-image one. **If a multi-image run hangs with the GPU pegged, suspect co-residence
  first**, not a logic bug.
- **The upscale is TILED — never make it whole-image again.** Real-ESRGAN VRAM scales with *input*
  pixels; a whole-image forward at 1536×864 overran 16 GB and froze (Windows spills VRAM to system
  RAM ⇒ ~100× slower, no crash, no log). Resolution-driven, not count-driven — a 1-image run froze
  identically. `UPSCALE_TILE=512` + `UPSCALE_OVERLAP=32` caps per-forward VRAM at a constant
  (~3.5 GB allocated / ~5.4 GB reserved) regardless of image size; verified bit-identical to a
  whole-image pass.
- **Install sharp edge:** `pip install spandrel` pulls `torchvision` and silently upgraded `torch`
  away from `torch==2.7.1+cu126`, breaking `stable_audio_3`/`torchaudio`. Fix:
  `pip install --no-deps --force-reinstall torch==2.7.1+cu126 torchvision==0.22.1+cu126 --index-url
  https://download.pytorch.org/whl/cu126` (0.22.1 is the correct pairing for 2.7.1). **Before
  installing anything into `.venv`, `--dry-run` it for the silent torch-upgrade risk.**
- img2img strength, measured on cover iteration: **0.25–0.3 barely reworks** (won't fix a bad hand,
  just cleans), **0.35 = the sweet spot** (genuine cleanup, holds the pose), **0.5+ drifts**
  composition, **0.8–1.0 ≈ a new image**. Masked inpaint was built and RIPPED OUT the same day
  (2026-06-18) — mask placement was fiddly/error-prone and full-frame img2img was the preferred
  workflow. Don't re-add it without a repeated concrete need, and build a mask-placement aid first.

### `gen_image.py` dispatch — debugging record

⚠️ **The QWOPUS / LM-Studio chain this dispatcher was built around is DEAD** (CLAUDE.md: no local
text LLM). The unload/reload dance is a no-op when nothing is loaded, `gen_image.py` remains the
mandated image dispatch, and the bugs below are retained as a **debugging record, not current
procedure**:

1. **`start /min cmd /c` and Git Bash `&` fail SILENTLY** — Claude Code's Bash/PowerShell tool
   sandboxes subprocesses in a Windows **Job Object**; both stayed attached and were killed with it.
   The escape hatch is `schtasks /create` + `/run` (launched by the Task Scheduler service, a
   separate process tree immune to both the job object and the session's death). Compounding bug: the
   old script used a **relative** path to `art.py`, resolved against whatever cwd the detached process
   started in. Use absolute paths only.
2. **UTF-8 decode crash** — `lms load`'s spinner glyphs decoded with the Windows console's legacy
   codepage under `subprocess.run(..., text=True)`, crashing the *reload* step and leaving the LLM
   unloaded with no traceback (nothing logged stderr pre-fix). Fix: explicit
   `encoding="utf-8", errors="replace"` + try/except/**finally** so reload always runs and tracebacks
   land in the log.
3. **Hardcoded model id went stale** — the dispatcher unloaded a name that no longer matched what was
   loaded (a silent no-op) then reloaded the wrong model. Fix: query live (`lms ps --json`) instead
   of hardcoding; skip entirely when nothing is loaded.
4. **One flat `timeout=300` for every subprocess** — fine for the quick CLI calls, far too short for a
   real FLUX render (it timed out twice, once even at a bumped 1800 s). `run()` now takes a per-call
   timeout: generation 1800 s, CLI calls 300 s. If renders get slower, bump the 1800 before assuming
   breakage.
5. **Co-residence freeze at ~15.7 GB** — see the two-phase design above; the symptom is a hang with
   no crash and no log.

### Cover still in the flow — `run_full_flow.py --cover-prompt` (`.venv`)

`run_full_flow.py --mode prepare|remix` renders the volume's cover still itself: the DRIVING AGENT
writes the prompt (`--cover-prompt "…"`, `craft-image-prompt` skill) and `build_cover` dispatches it
through `gen_image.py` in `--params-file` mode — the same unload → `ensure_gpu_free` → `art.py` →
reload path the detached task runs, just synchronously (the flow is already inside its own detached
task and can't wait on a nested one). `--character <name>` renders her on her locked recipe (wai +
her LoRA); output is `<session>/cover/candidate.png` alongside `prompt.txt` and `gen_image.log`.
**One candidate, no automatic pick** — choosing between renders is a judgement call and belongs to
the `image-validator` agent over a `character-scenarios` pool (`.claude/README.md` Lane A).

`auto_cover.py` was the predecessor: a generic "anime girl + named Japanese sports car" flow whose
prompt-writer and vision QC judge were both QWOPUS on LM Studio. It was **DELETED 2026-07-31** along
with `lyrics_llm.py` — the local text LLM does not exist (CLAUDE.md), so with no `--prompt` supplied
the stage failed at prompt generation and aborted the whole flow. Design + full stage list in git
history (`git show c6481aa:src/music_channel/auto_cover.py`).

**Durable finding from it:** the vision judge **intermittently burned its whole token budget
"thinking" and returned empty content on ~40 % of vision calls** — it retried 3× to re-roll that. Any
future vision-QC judge needs the same retry.

### Cover frame — `cover_art.py`
Retro HUD frame (white/blue/red/yellow, chamfered, Gundam-influenced), rendered 4K natively
(`RENDER_SCALE=2`). Accents pulled from cover pixels (`palette_from_image`; `--static-frame` for
fixed). Flex-start tracklist anchored to `REF_TRACKS=14`; outer BG pure black.

**Design-iteration record — why each of those is what it is:**
- **Panel labels were the legibility fix.** Recoloring text to blue/red read as nothing; the user
  said "im not seeing any gundam like elements" until `_panel_label` drew colored chamfered
  data-plates *behind* the brand wordmark (red) and "VOL. NN" (blue) with white text on top. That was
  the single biggest win. Same family: `_chamfered_rect` (CHAMFER=46) + `_rivets`,
  `_corner_brackets`, `_hazard_strip`.
- **Flex-start fixed a stretching bug.** Row height was `avail // len(titles)`, which STRETCHED the
  gaps to fill the column, so a 12-track list spread wider than a 14-track one. Now
  `row_h = avail // max(len(titles), REF_TRACKS)` with `REF_TRACKS=14` (the channel's max) — short
  lists pack from the top at consistent density. The divider + runtime total are separately PINNED to
  a fixed bottom anchor (`foot_y = win[3] - 80`); only the tracklist is flex-start.
- **Baseline alignment, not a pixel nudge.** Orbitron-Black numerals and the body font have different
  top metrics, so drawing both from the same top-`y` sat the `N.` high, and a fixed offset was never
  exact. Fix: draw BOTH with PIL `anchor="ls"` at one shared baseline `y + name_font.getmetrics()[0]`
  — deterministic and size-independent.
- **`RENDER_SCALE = 2` (alias `S`) renders the frame natively at 3840×2160.** Upscaling a 1080p frame
  2× for the 4K video left text/panels soft and wasted the high-res art. ⚠️ **any NEW pixel literal
  added to `cover_art.py` must be `* S`**, or it renders half-size at 4K. `RENDER_SCALE = 1` restores
  the 1080p frame.
- **`palette_from_image` is deterministic pixel extraction, explicitly NOT a vision-model call**
  (user's choice). PIL `quantize(8)` on a ~200 px thumbnail → keep vivid colors (sat ≥0.25, mid
  value; drop near-black/white/gray) → 3 hue-separated accents ranked by frequency×saturation →
  contrast guard (the two behind WHITE text darkened to luma ≤120; the hazard-stripe yellow
  brightened to luma ≥160). **Accents only** — card stays light and tracklist ink stays dark so text
  is legible over any image. `STATIC_PALETTE` preserves the pre-2026-06-18 fixed look.
- **Frame-only constants.** `branding.py` imports `CARD`/`INK`/`RED`/`CYAN` from `cover_art.py` for
  the already-approved avatar/banner, so the redesign added a separate `FRAME_*` set rather than
  recoloring them. Refreshing the avatar/banner is a deliberate separate decision.
- **`RETRO_STYLE` wording is load-bearing:** renders kept coming out dark/purple until "dramatic
  cinematic lighting" and "muted vintage color grading" were REMOVED (they skew warm-to-purple on
  SDXL) and "purple, violet, magenta, dark moody lighting, neon purple glow" were added to the
  negative. **If future renders drift purple/dark, suspect the prompt wording before the seed or
  model.**
- `compose_frame` center-crops non-square art to square before resizing, and its fallback crop takes
  the **RIGHT** side (`left = w - side`), not the center — candidate renders consistently frame their
  subject right-of-center and a center crop cut into it.
