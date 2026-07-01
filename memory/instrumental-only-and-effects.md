---
name: instrumental-only-and-effects
description: Vocals BACK in mixed volumes (12 instr + 12 vocal per prepare run — 6 enabled profiles, pendulum disabled — via ALLOW_VOCALS); LoRA scale = each profile's own lora.scale (default 1.0), NOT forced per-kind (2026-07-01); INSTRUMENTAL_ONLY stays True; effects OFF
metadata: 
  node_type: memory
  type: project
  originSessionId: d1295840-f05e-4ba9-9446-c439705a7383
---

**UPDATE 2026-07-01 (supersedes ALL LoRA-scale numbers below):** No per-kind/forced scale anymore.
`ace15.DEFAULT_LORA_SCALE = 1.0` is only a fallback; **each profile carries its own `lora.scale`**
(`liquid_dnb` 0.7, `male_pendulum` 1.0) and ace15 reads it from the yaml. `run_engine_takes` NO
LONGER hardcodes 0.403/0.30 — it passes `--lora-scale` only when the caller explicitly overrides, so
the prepare/`--takes` path now honors each profile's scale instead of clobbering it. Precedence:
`--lora-scale` > profile `lora.scale` > 1.0. The instr/vocal SPLIT (kind/lyrics/ALLOW_VOCALS) is
unchanged — only the scale forcing is gone. (Count is now **12 instr + 12 vocal**: pendulum was
benched `disabled: true`, so default_profiles() = 6, not 7. The dated 14+14 / "7 profiles" notes
below predate that.) LM temp likewise unified to 0.4 default, profile
overrides (liquid_dnb 0.3). See [[liquid-dnb-lora]].

**UPDATE 2026-06-30 (supersedes ALL length numbers below + the single-arc note):** Durations are now
set to STREAMING/release length (measured refs ran long = club/album edits; user "all except techno
feel long"; Chosic Spotify data → electronic streams cluster 3:30-5:00, melodic-techno avg 4:51):
liquid_dnb `[195,300]` (3:15-5:00) / vocal `[180,270]`; progressive_techno `[210,450]` (3:30-7:30 —
KEPT, user happy; deadmau5 p10 3:29 so NOT a 6-min floor); citypop `[195,270]` (3:15-4:30);
citypop_mallsoft `[240,390]` (4:00-6:30, ambient trimmed for the channel). **Pendulum is the exception
— kept at real ALBUM length `[280,450]` / vocal `[270,420]` (4:40-7:30, In Silico; user "do pendulum
as album").** ACE hard cap = `DURATION_MAX`
600s (8-min tracks confirmed working with CPU-offload+RAM; the with-LM VRAM-tier limits in gpu_config
don't bind us; quality trained best ≤~240s so very long may drift at the end — judge by ear). Bind
with `--bound-length`; default is still LM-inferred. **STRUCTURE pools were REMOVED (2026-06-30)** —
instrumental takes render the bare `[Instrumental]` token (ACE self-arranges); vocal lyric FORM still
varies via the `§4.5 Structure pool` in `lyrics/genres/<g>.md` (a lyric aid, not duration). Duration:
instrumental = random leaning long, vocal = lyric count ([[duration-from-structure]]). See [[lyrics-diversity]], [[genre-initiator]].

**UPDATE 2026-06-22 (supersedes the lengths AND the single-arc lyric note below):**
- **Lengths snapped to clean 16-bar phrase boundaries @ the canonical 174 BPM.** Vocal
  `vocal_length_range_sec: [110, 221]` (1:50–3:41 = 80→160 bars); instrumental
  `length_range_sec: [154, 243]` (2:34–4:02 = 112→176 bars); `liquid_dnb_breakdown` → `[176, 243]`
  (128→176 bars). BPM still varies 170–180, so these are *musically sized* to 174, not
  sample-accurate (ACE isn't bar-locked; the 0.25s crossfade hides endings). We chose NOT to lock
  BPM to 174 (kills tempo variety, doesn't fix per-track phrasing) and NOT (yet) to bar-quantize
  the chosen duration — offered, deferred ("leave it at that for now").
- **Lyric arc is always LONG (2026-06-30 made it the ONLY arc).** The short arc was fully removed —
  `LYRIC_STRUCTURE_SHORT`/`LONG_STRUCTURE_MIN_SEC` deleted, `generate_lyrics_variants` returns
  `{"lyrics", "titles"}` (was `{"long","short",...}`), output contract is now
  `=== TITLES === / === LYRICS ===` (parser keeps `=== LONG ===` as a legacy alias). `_select_lyrics`
  pulls `"lyrics"` from the dict. ACE/vocals only — never SA3/instrumental/music params.
- **Lyrics theme = LOVE** (`DEFAULT_LYRIC_STYLE`, user 2026-06-22): longing/desire/closeness/missing
  someone/falling-and-holding-on + sensory imagery; intimate, romantic, vulnerable. Affects ONLY
  the sung lyrics, not music params. `MAX_TOKENS` doubled 8192→16384 (headroom for the lyrics +
  reasoning). Default LLM is `mythos-nano` everywhere (DEFAULT_MODEL=QWOPUS); fixed the lone gemma
  default in `male_vocal_full_sweep.py` (gemma kept only as the unavailable-fallback in the chain).

**UPDATE 2026-06-21 (lengths superseded by 2026-06-22 above; LoRA scale still current):**
- **LoRA scale is now UNIFIED at 0.403 for BOTH vocals and instrumentals** (was 0.35 instr /
  0.4 vocal). `ace15.DEFAULT_LORA_SCALE = 0.403`; `run_full_generation.run_engine_takes` sets
  `scale = 0.403` for every take. The prepare run STILL splits 14 instrumental + 14 vocal takes
  (the kind/lyrics differ) — they just share one scale now, so the "can't do two scales in one
  render" rationale no longer applies. Chosen after a 0.401–0.405 micro-sweep ([[liquid-dnb-lora]]).
- **Max track length +30s** (mins unchanged): instrumental `length_range_sec: [154, 240]`
  (2:34–4:00), vocal `vocal_length_range_sec: [117, 195]` (1:57–3:15); `liquid_dnb_breakdown` → [180, 240].
- **DEFAULT lyric structure is now the LONGER arc** (`lyrics_llm.generate_lyrics`): `[inst]` →
  verse → `[inst]` → 2nd verse → chorus → `[inst]` → bridge → chorus-reprise → `[inst]` (was a
  single short verse + one-line chorus). Sung lines stay short/sparse over the instrumental bed.
- **Lyrics are GENDER-ORIENTED:** `generate_lyrics` reads the profile's `vocal.voice` and adds a
  first-person perspective — male voice → "a man's perspective", female → "a woman's" ("female"
  checked before "male" since it contains it); instrumental/no-voice → none.

**VOCALS ARE BACK — MIXED VOLUMES (user, 2026-06-19, REVERSES the earlier instrumental-only
call).** Instrumental-only was the policy until the LoRA work showed ACE vocals at **LoRA 0.4**
are "spot on" (instrumentals still best at **0.35**). One LoRA = one global scalar, so you can't
get 0.4-vocals + 0.35-music in a single render → the channel now **splits by track**: a prepare
run makes **14 instrumental @ 0.35 + 14 sung-vocal @ 0.4** (4 takes/profile × 7 profiles) and the
user picks the volume from that mixed pool. Implemented in `run_full_generation.run_engine_takes`:
the LAST 2 takes (`VOCAL_TAKES=2`) of each of the 7 profiles sing via
`generate(vocal=True, lora_scale=0.4)`, the other two takes are instrumental @ 0.35.
`qc_report.md` tags each take `kind` (instr/vocal). (Vocal count bumped 7→14 on 2026-06-20, user:
"generate 7 more vocal tracks per run".) See [[liquid-dnb-lora]] + [[full-flow-orchestrator]].

**Length is ALSO split by kind (user, 2026-06-20).** Instrumental takes target **2:34–3:30**
(`length_range_sec: [154, 210]`); sung-vocal takes target **1:57–2:45**
(`vocal_length_range_sec: [117, 165]`) — vocals run shorter so the lyric line stays coherent.
Both keys live on the `liquid_dnb` base and are inherited by all 7 forks; `profiles.pick_duration(genre,
rng, instrumental=...)` selects the range by the take's kind (vocal falls back to `length_range_sec`
if a profile defines no vocal-specific one), and `ace15.py` passes the take's `inst` flag. SA3 is
always instrumental. `liquid_dnb_breakdown` keeps a tighter instrumental override
(`length_range_sec: [180, 210]` = 3:00–3:30) but inherits the shared vocal range.

`profiles.INSTRUMENTAL_ONLY` **STAYS `True`** — the vocal takes use the `ALLOW_VOCALS=1` escape
hatch (below), so every non-prepare path + the 14 instrumental takes remain instrumental-by-default;
only the 7 flagged takes sing. Generation is **ace15-only**. The vocal voice descriptor was swapped
to **"natural relaxed female vocal, breathy and emotive, live studio take"** (male Pendulum fork
keeps its tenor + the same natural/breathy/live cues) to fight a slightly-robotic delivery; turbo
stays **8 steps** (12 tested, 8 won; `ace15.py` gained a `--steps` flag, default 8). **Vocal takes
load the lyric LLM → must run DETACHED** (prepare already does); never foreground a vocal gen from a
session whose own LM model would be evicted.

**Effects: tuned UP, then turned OFF (same day, two reversals).** First tracks sounded
boring/flat → `pick_effects` was tuned to apply on EVERY run, 2-3 at a time, with the pool
rewritten to all non-vocal DnB effects. Then the user decided **"no effects needed at all"** →
`profiles.ENABLE_EFFECTS = False` (new constant) makes `pick_effects` return `[]` by default.
The `effects_pool` yaml + machinery are kept INTACT but inert; re-enable per-run with `EFFECTS=1`
in the env, or globally by flipping `ENABLE_EFFECTS=True`. (`NO_EFFECTS=1` still force-disables.)
So the CURRENT default channel sound is **clean, no effects**.

**Vocal test escape hatch (2026-06-19):** `is_instrumental()` / `build_caption()` honor an
`ALLOW_VOCALS=1` env var that flips a single run back to sung vocals WITHOUT changing the
instrumental-only channel policy — for one-off vocal experiments (e.g. testing whether the LoRA
+ free key fixed vocals). Paired with `ace15.py --lyrics-file <path>` (fixed lyrics for all
profiles, skips the lyric LLM) to hold lyrics constant across a LoRA-scale A/B. See [[liquid-dnb-lora]].

**Why:** [[mastering-removed-from-pipeline]] (also 2026-06-19) + this = the user wants the raw
generator sound to carry the track on its own, clean (no effects, no bad vocals, no
over-processing). Related: [[liquid-dnb-lora]], [[ace-sft-vocal-settings]]
(the now-superseded vocal-tuning band-aids).
