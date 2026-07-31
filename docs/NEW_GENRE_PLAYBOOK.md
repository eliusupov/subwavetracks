# New-Genre Playbook

Canonical, end-to-end process for adding a **new genre** to the channel — a genre
profile **plus its own trained LoRA** (the part that made DnB actually sound right).
This is what the `genre-initiator` agent and the `new-genre` skill execute. It encodes
the hard-won lessons from building the liquid-DnB sound so a second genre doesn't repeat
the mistakes.

> **Decisions already made for this project (don't re-litigate):**
> - **Per-profile LoRA.** Each `config/genres/<genre>.yaml` carries a `lora: {path, scale}`
>   block; `profiles.lora_for` → `ace15.py` resolves it (falling back to the channel
>   `DEFAULT_LORA`). One genre = one adapter.
> - **Same channel, new series.** New genres ship on **SUB WAVE TRACKS** — reuse the brand,
>   frame, metadata and upload. Only the music, the profile, the LoRA and the cover
>   *illustration* change per genre.
> - **The LoRA is mandatory**, not optional. A genre without a trained adapter is not done.

---

## The stages

```
0 RESEARCH → 1 intake/spec → 2 profile(+forks) → 3 dataset → 4 annotate → 5 preprocess → 6 train → 7 wire → 8 validate → 9 master-refs
```

Heavy audio/tensors live on **D:** (NEVER C: — see the parent CLAUDE.md). Each stage's
artifacts live under the spec's `workspace` on D:.

### 0. RESEARCH the genre (MANDATORY — user, 2026-06-21)

**Before writing anything, research the genre with web search** (`WebSearch`/`WebFetch`) and
confirm findings with the user. Don't guess from the name — assumptions were wrong before
(vaporwave was assumed "no vocals", then "more jazz"; the truth: overwhelmingly instrumental,
and its vocals are chopped/slowed/reverbed *samples* of 80s–90s smooth jazz / city pop / R&B).
Capture, for the spec + profile. **For each of these, GO LOOK IT UP for THIS genre and fill the real
convention in — don't default. Everything must make sense for THIS genre; nothing is inherited
blindly.** The ones that bite hardest (BPM, KEY, lyric flavour, STRUCTURE, DURATION) are mandatory:
- **Tempo (BPM):** search the genre's canonical BPM range/cluster (DnB ~174; vaporwave ~70–90; melodic
  techno ~120–126) → `bpm_pool`/`bpm_range`.
- **DURATION:** search the genre's typical track length and set `length_range_sec` (+
  `vocal_length_range_sec` if it sings) to it — MEASURE real reference tracks (ffprobe) rather than
  guessing, and cross-check vs streaming norms (Chosic Spotify data). ACE hard cap is `DURATION_MAX`
  600s (8-min tracks render fine with CPU-offload+RAM); quality is trained best ≤~240s so very long
  tracks can drift at the very end — judge by ear, no flat cap (user 2026-07-01, reverted the
  4:45/3:45 flat cap tried 2026-06-30). Lean to the genre: pop/DnB 3–6 min, techno/ambient 6–8 min,
  short loop genres lower, album-length genres can run to real album length (e.g. Pendulum 4:40–7:30).
  With `--bound-length` (`profiles.duration_for`):
  INSTRUMENTAL length is **random leaning long** within the range; VOCAL length is **counted from the
  lyrics** the agent writes (no structure pools — see §2 item 4 + `docs/ENGINE_NOTES.md` § Duration).
- **KEY / harmony standards:** **search what keys, scales and modes the genre actually uses** and fill
  them in — don't pick a key blindly. e.g. DnB → minor keys (Am/Em/Fm/Gm…); melodic/prog techno →
  minor/Phrygian/Dorian, often left FREE/modal; city-pop → jazzy maj7/9th, ii-V-I, Lydian-tinged major.
  Then choose the model per §2: a pinned/pooled `vocal.keyscale[_pool]` for singing genres that must not
  drift, or FREE key (leave it unset, ACE auto-detects) for modal/instrumental genres.
- **Vocals + LYRIC FLAVOUR:** does it sing? how? (delivery + the lyrical *world*/subject matter). Then
  **author `docs/lyrics/genres/<genre>.md`** (the genre's lyric character — same shape as `liquid_dnb.md`)
  and distil it into `vocal.voice` (a SOUND profile, no artist names) + `vocal.lyric_style`. Also the
  `vocal_tracks`/`instrumental_only` policy.
- **SONG STRUCTURE:** instrumental takes render the bare `[Instrumental]` token and ACE self-arranges —
  **no `instrumental_structures` pool** (removed 2026-06-30). If it sings, still author a vocal
  `## 4.5 Structure pool` in `docs/lyrics/genres/<genre>.md` — but as a LYRIC-FORM variety aid (the agent
  picks + rotates a form), NOT a yaml pool and NOT a duration driver (vocal length = lyric count). See
  §2 checklist item 4 + `docs/ENGINE_NOTES.md` § Duration.
- **Visual:** the genre's cover aesthetic → the spec's `cover_prompt`.

### 1. Intake — write the genre spec

Copy `templates/genre_spec.template.yaml` → `src/music_channel/training/specs/<genre>.yaml` and fill
it in **with the user**, using the research. The spec drives the LoRA stages. Confirm:
- genre slug + `display_name`; the **reference mix/playlist URL** (source quality = LoRA quality);
  chapters (`selection`); **vocal policy** (`instrumental_only` / `vocal_tracks` if you know the
  vocal tracks by ear — authoritative, beats Whisper auto-detect); `bpm_floor` (0 for slow
  genres — don't double); the per-genre **cover_prompt**.

### 2. Profile(s) — author `config/genres/<genre>.yaml` (+ 2–3 FORKS)

**Use the `craft-music-prompt` skill.** Don't hand-write one long fixed `music_prompt` —
enrich the broad base + the `*_pool` lists (one sampled/run) + `prompt_variations` (two/run).
Start from `templates/genre_profile.template.yaml`. Include the `lora:` block (path =
`lora_out\final`, scale = `lora_scale`).

**Make 2–3 forks** like the DnB family (base + 5 forks), so the genre isn't same-y: a fork is
tiny — `base: <genre>` + `prompt_add` + only the keys that differ (bpm/pools/length/display_name).
Forks **inherit the `lora:` block**, so they all use the one genre LoRA. **Keep forks inside the
tempo/feel range the LoRA actually learned** (e.g. don't make a 115-BPM fork off a LoRA trained
only on slow tracks — it'll fight the adapter). Vaporwave shipped 4: base + `mallsoft`,
`slushwave`, `citypop`.

**Vocals + lyrics are GENRE-AWARE:** the driving agent reads a `style` (the `display_name`) and the
profile's `vocal.voice` + **`vocal.lyric_style`** (the lyric character/subject world from your
research) when writing lyrics/titles/blurb — wired through `ace15.write_lyrics`, `name_tracks.style_for`,
and `metadata`'s blurb. So set `vocal.lyric_style` for any genre that sings, or its lyrics/titles
come out as DnB.

**LESSONS baked in:**
- `bpm_range` = the genre's canonical tempo (DnB 174; vaporwave ~70–90). Sampled into both engines.
- ACE's `build_caption` only reads `display_name`, `bpm_range`, `bass_pool`, `vocal:` — so the
  `display_name` must itself be a strong genre anchor.
- Effects are OFF channel-wide (`ENABLE_EFFECTS=False`); keep `effects_pool` present but inert.
- Length is split by kind; instrumental genres only need `length_range_sec`.

**MANDATORY per-genre checklist — BPM, KEY, LYRIC FLAVOUR, SONG STRUCTURE (codified 2026-06-30).**
Every new genre (and each fork) MUST settle these or it generates off-genre / drifting / same-y:

1. **BPM — always set it**, to the genre's real tempo. `bpm_pool` (discrete, repeat values to weight a
   cluster) or `bpm_range` (uniform). **GOTCHA: `bpm_pool` OVERRIDES `bpm_range`, and forks INHERIT the
   pool** — a fork wanting a different tempo must override the **pool**, not just set `bpm_range` (the
   inherited pool shadows it → dead). Verify with `pick_bpm` after authoring.
2. **KEY — align it to the genre, two valid models:**
   - **Pinned/pooled key** (`vocal.keyscale` or `vocal.keyscale_pool`, ACE-canonical `"<Note> minor|major"`)
     — use when harmony matters and a singing genre's vocals must not drift atonal (DnB).
   - **Free key** (leave `keyscale`/`keyscale_pool` unset — ACE auto-detects) + the LoRA — right for
     **modal / instrumental** genres (techno = free, no key needed). The old chord-description-text
     `key_pool` lever only fed the now-deleted SA3 `build_prompt`; `build_caption` never read it, so
     it's dead since SA3's removal. Don't leave a *singing* genre keyless-and-drifting.
3. **LYRIC FLAVOUR — for any genre that sings:** create `docs/lyrics/genres/<genre>.md` (sound + vocal role,
   emotional world, phrasing-vs-tempo, section feel, **banned clichés**, references, checklist —
   mirror `liquid_dnb.md`) AND distil it into the profile's **`vocal.lyric_style`** (+ a `vocal.voice`
   **sound profile** — describe how it SOUNDS, never name artists). Forks inherit it; give a fork its
   OWN `lyric_style` only if its world differs (e.g. `citypop_mallsoft`). The cross-song diversity
   directive + avoid-list are global (`docs/lyrics/LYRIC_CRAFT.md §14`) — you don't re-add them.
4. **SONG STRUCTURE — vocal lyric-form variety only (NO yaml structure pools).** Instrumental takes
   render the bare `[Instrumental]` token and ACE self-arranges — there is NO `instrumental_structures`
   pool (removed 2026-06-30). If the genre sings, author a `## 4.5 Structure pool` in
   `docs/lyrics/genres/<genre>.md` — 4–6 section arcs the agent picks from and ROTATES across same-style
   siblings (`docs/lyrics/LYRIC_CRAFT.md` §14 lever 5, to avoid the fixed-format diversity collapse), leaning the
   choice on the track brief. Vary the genre's OWN axis: DnB rearranges verse/chorus/drop; techno varies
   *where the mantra surfaces*; vaporwave varies *how the loop decays*. This is a lyric-writing aid only
   — NOT a yaml pool, and it does NOT drive duration (vocal length = lyric count).
5. **DURATION — set `length_range_sec` (+ `vocal_length_range_sec` if it sings) to the genre's real,
   MEASURED track length** (ffprobe over real reference tracks; no flat cap — user 2026-07-01,
   reverted the 4:45/3:45 cap tried 2026-06-30). ACE's absolute `DURATION_MAX` is 600s, but quality is
   trained best ≤~240s so very long tracks can drift at the end — judge by ear. With `--bound-length`
   (`profiles.duration_for`): INSTRUMENTAL length is **random leaning
   long** within the range; VOCAL length is **counted from the agent's lyrics** (~7s/sung line + ~18s/
   empty section) — so when writing vocal lyrics, size them to a target inside the range. Forks inherit
   unless their length differs.

**OPTIONAL — per-flavour pairing (advanced; only if the genre has distinct sub-styles you want sampled
per track, like DnB modern↔classic).** Put the sub-styles in `ace_style_pool`, then add PARALLEL pools
indexed the same way — `ace_keyscale_pools`, `ace_voice_pools`, `ace_bpm_pools` — and they're sampled
**together** (`profiles.pick_ace_style` picks one flavour index; `ace_keyscale_for`/`ace_voice_for`/
`ace_bpm_for` key off it), so a take is coherent (modern flavour → modern key+voice+bpm). `ace_flavour_lock:
<idx>` pins/parks to one flavour without deleting the others. `lm_temperature` + `lm_cfg_scale` are
profile-readable too. See `config/genres/liquid_dnb.yaml` as the worked example.

### 3. Dataset — slice the reference mix

```bash
PY=D:/ai-music/.venv-baker/Scripts/python.exe
$PY src/music_channel/training/build_dataset.py --spec src/music_channel/training/specs/<genre>.yaml --download --list
$PY src/music_channel/training/build_dataset.py --spec src/music_channel/training/specs/<genre>.yaml          # slice
```

**LOCAL-FILES mode** (preferred when you have a curated catalog instead of one DJ mix) — recurses
subfolders, cuts ONE energy-centered window per song (drop picked by RMS peak, `pick_window`):
```bash
$PY src/music_channel/training/build_dataset.py --audio-dir <folder> [<folder2> …] --out $WS\dataset --window-sec 180
```
progressive_techno was built this way: 120 FLAC → one 180 s window each. Self-check:
`tests/test_window_slice.py`. Watch for the odd track whose peak lands at 0:00 (window = 0–180 s) —
force-recut those if they matter.

**LESSONS:** 5 s edge-trim per boundary skips beatmatched crossfades; mixes blend tracks so
expect some transition-contaminated slices — drop the muddy ones. A single mix is a narrow,
homogeneous dataset → **overfitting risk** (see stage 7).

### 4. Annotate — captions + bpm/key + lyrics → `dataset.json`

```bash
$PY src/music_channel/training/annotate.py --spec src/music_channel/training/specs/<genre>.yaml
```

**LESSON (genre-specific BPM):** librosa half-times some genres. DnB needed doubling
(`bpm_floor` ~120); slow genres must NOT be doubled (`bpm_floor: 0`). **Set `bpm_floor` BELOW the
genre's real tempo, not at it** — progressive techno (real pocket 118–124) with `bpm_floor: 120`
octave-DOUBLED librosa's near-correct ~118 reads to 236; the right value is **75**. Rule: floor ≈
half the genre's slowest real BPM, so only genuine half-time detections get doubled. **LESSON
(instrumental):** `instrumental_only: true` tags every track `[Instrumental]` and skips
Whisper entirely.

### 5. Preprocess — audio+annotations → tensors (TWO steps; this one EXITS)

`fixed --preprocess` is **preprocess-ONLY** — it writes the `.pt` tensors and exits (it does
NOT continue into training; the README two-step was right). Run under the **ace15 venv**, cwd
`D:\ai-music` (path-safety root must cover the D: dataset+output), `xl_turbo` base.

> **GOTCHA — preprocess SKIPS tracks that already have tensors** (it keys on the audio, not the
> caption/lyrics). So if you **re-annotate** (change vocal labels/lyrics/captions), you MUST
> `rm -rf <WS>\tensors_xl` first, or it reports "Processed: 0/22" and training reuses the STALE
> tensors.
>
> **Trainer-CLI gotchas (all three hit on the vaporwave run):**
> - **Wrong venv** — the ACE trainer runs under `.venv-ace15`, NOT `.venv` (different torch/cu build).
> - **`--output-dir` is REQUIRED** by `fixed` even for preprocess-only (omitting = exit 2).
> - **Preprocess SKIPS existing tensors** (see above) — `rm -rf tensors_xl` after any re-annotate.

```bash
PYA=D:/ai-music/.venv-ace15/Scripts/python.exe
WS=D:\ai-music\<genre>-tuner-workspace
PYTHONUTF8=1 $PYA D:\ai-music\ACE-Step-1.5\train.py --yes --plain fixed --preprocess \
    --audio-dir   $WS\dataset \
    --dataset-json $WS\dataset\dataset.json \
    --tensor-output $WS\tensors_xl \
    --dataset-dir   $WS\tensors_xl \
    --checkpoint-dir D:\ai-music\ACE-Step-1.5\checkpoints \
    --model-variant acestep-v15-xl-turbo --base-model xl_turbo \
    --output-dir D:\ai-music\lora\<genre>   # REQUIRED by `fixed` even for preprocess-only
```

### 6. Train — the LoRA (~1 hr)

Now train against the tensors (same `xl_turbo` base). Either the raw trainer (logs full detail)
or `src/music_channel/training/train.py` (built-in % bar, but its detail log path is hardcoded to the DnB workspace):

```bash
PYTHONUTF8=1 $PYA D:\ai-music\ACE-Step-1.5\train.py --yes --plain fixed \
    --dataset-dir $WS\tensors_xl --output-dir D:\ai-music\lora\<genre> \
    --checkpoint-dir D:\ai-music\ACE-Step-1.5\checkpoints \
    --model-variant acestep-v15-xl-turbo --base-model xl_turbo \
    --adapter-type lora --rank 64 --epochs 400 --save-every 50
# watch the % bar from TensorBoard in another shell:
$PYA src/music_channel/training/train_progress.py --runs D:\ai-music\lora\<genre>\runs --total-epochs 400 --watch 60
```

The final adapter lands at `D:\ai-music\lora\<genre>\final` (the path the profile's `lora:`
block points at).

**LESSONS:**
- **Train against `xl_turbo`** — that's the DiT `ace15.py` runs at inference. A base
  mismatch wastes the ~1 hr run.
- **GPU contention:** training needs the full 16 GB. The LM Studio model serving *this*
  Claude session contends. Free the GPU first (unload the LLM), and **run training as an
  in-session background command** — NOT a detached Task Scheduler task (the 261-char
  `schtasks` limit breaks those) — and **relay progress to chat** (% + ETA from the bar),
  per the channel's monitoring preference.
- LoKr (`--adapter lokr`) is ~10× faster if a LoRA run is too slow.
- Output adapter → `D:\ai-music\lora\<genre>\final` (the path the profile's `lora:` block
  points at).

### 7. Wire — point the profile at the adapter

The `lora:` block was written in stage 1, so this is mostly verification:

```bash
D:/ai-music/.venv/Scripts/python.exe -c "import sys; sys.path.insert(0,'src'); \
 from music_channel.profiles import lora_for, load_genre; print(lora_for(load_genre('<genre>')))"
```

`ace15.py` resolves the **first profile's** LoRA per call. **LESSON (one LoRA per call):**
all profiles in a single ACE invocation share ONE adapter — never mix genres in one
generation call. Generate a genre with `--profile <genre>` (and its forks) only.

### 8. Validate — does it sound right, and is it ORIGINAL?

1. **Show the prompt first**, then generate validation takes (the channel rule: show the
   full prompt + non-default flags and get the go-ahead before any run). Generate several
   instrumental takes with the new LoRA at the spec's scale:
   ```bash
   D:/ai-music/.venv-ace15/Scripts/python.exe src/music_channel/ace15.py <genre> --out-dir output/_val_<genre>
   ```
2. **Sweep the LoRA scale** (0.30–0.40, as we did for DnB) and pick the sweet spot by ear;
   update `lora.scale`.
3. **Quality gate** (`quality_gate.py`) for a sanity PQ/CE read.
4. **Chroma-check vs the training tracks** to confirm the LoRA generalizes (learned the
   *style*) and did NOT memorize/regurgitate a source melody — the copyright risk with a
   single-mix dataset. Keep anything public-bound private until this passes.

**Worked example — vaporwave (2026-06-21), what a PASS looks like:** adapter
`D:\ai-music\lora\vaporwave\final` (167 MB, rank 64, 400 epochs, final loss 0.686); per-profile
wiring confirmed at runtime (ace15 loaded `…\vaporwave\final` @ 0.35, not the DnB default);
validation take (seed 42, instrumental, 3:05) scored **PQ 8.03 / CE 7.56 PASS**, originality **max
chroma 0.694 vs training = ORIGINAL** (no single track stands out → learned the style, didn't
memorize it).

### 9. Mastering reference envelope — the auto-master TARGET for this genre

The **auto-master** agent grades every track against the genre's **commercial-master envelope**
(`src/music_channel/mastering/<genre>_ref_stats.json` + `<genre>_ref_curve.npy` — loudness/true-peak, tonal
balance, per-band harshness, dynamics, width, punch). A brand-new genre has NONE, so the grader
falls back to DnB's envelope — the wrong loudness/tone/dynamics target. **Build the genre's own so
the auto-master agent can actually master it on-genre.**

1. **SOURCE QUALITY reference masters — the sweep is only as good as the material.** Gather **10–20
   professionally-mastered, INDIVIDUAL commercial tracks** of the genre (like the 20 pro DnB masters).
   **NOT the sliced LoRA mix** — DJ crossfades + beatmatched level-riding poison the loudness/dynamics
   stats. Put them in a folder on **D:**. Include **at least one LOSSLESS rip**: the 8–14 kHz AIR band
   is lossless-anchored (lossy codecs brickwall ~16–20 kHz, above the band), so a lossless anchor keeps
   the air target honest — see the note in `master_grade.py`.
2. **SWEEP them into the envelope — one call writes BOTH files:**
   ```bash
   MPY=D:/ai-music/.venv-matchering/Scripts/python.exe
   $MPY src/music_channel/mastering/build_reference.py "D:\ai-music\<genre>-refs" --out <genre>_ref_stats.json
   # -> src/music_channel/mastering/<genre>_ref_stats.json  AND  <genre>_ref_curve.npy (curve name tracks --out)
   ```
   `build_reference.py` measures every track and aggregates the corpus min/mean/max per lane — that
   statistical envelope IS the grader's PASS/FAIL band (`--subset heavy` / `--filter` to curate).
3. The auto-master agent resolves this genre → passes `--stats <genre>_ref_stats.json` to
   `auto_master_loop.py`/`master_grade.py` automatically. **No envelope = it can't grade the genre
   correctly** (it'll warn + fall back to DnB).

Independent of the LoRA (this is COMMERCIAL masters, not training audio) → can run in parallel with
stages 3–8. If the genre is instrumental, the auto-master agent runs with `--instrumental` (skips the
demucs vocal probe).

### Cover art (per-genre, girl/subject + genre aesthetic)

The retro frame + upload stay on SUB WAVE TRACKS; only the inner illustration changes. Pass
the spec's `cover_prompt` through `gen_image.py` (or `run_full_flow.py --cover-prompt "..."`).
Use the `craft-image-prompt` skill to expand the genre's cover idea. Keep whatever recurring
subject the channel wants across genres.

---

## What's parameterized vs. still DnB-specific

| piece | status |
|---|---|
| `src/music_channel/training/build_dataset.py`, `annotate.py` | **generic** (spec-driven) |
| `src/music_channel/training/train.py`, `train_progress.py` | **already generic** (args) — reused as-is |
| legacy top-level `tuner/` build_dataset/annotate (DnB-only v2 retrain tool) | **DELETED 2026-07-31** |
| per-profile `lora:` resolution (`profiles.lora_for`, `ace15.py`) | **generic** |
| `run_full_flow.py` prepare/assemble, `META_PROFILE`, the 7-profile default glob | **still DnB-scoped** — see below |

**Orchestrator scoping (known limitation):** `run_full_generation.py`'s default profile glob
is "every `config/genres/*.yaml`", and `run_full_flow.py --mode prepare` uses it. Adding a
new genre's yaml to `config/genres/` means the default glob would MIX genres in one ACE call
(one LoRA → wrong). So **always generate a non-DnB genre with explicit `--profile <genre>`**.
**`run_full_generation.py` still has NO `--genre` filter** (true as of 2026-07) — wiring a per-genre
selector into the prepare/assemble flow (a `--genre` prefix filter) is the clean follow-up when the
channel runs multiple genres routinely. Until then, `--profile <genre>` is the only scoping.
