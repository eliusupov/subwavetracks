# ENGINE_NOTES.md

Deep reference for the music engines, sound profiles, and image generation. CLAUDE.md keeps
the lean map + hard rules; the parameter rationale lives here. (Mastering → `docs/MASTERING_PLAYBOOK.md`
+ `Mastering/README.md`; Shorts → `docs/SHORTS_ANIMATION_PLAYBOOK.md`; character animation →
`animation-scout` + `animation-validator` agents + `docs/ANIMATION.md`; new genres → `genre-initiator/NEW_GENRE_PLAYBOOK.md`.)

---

## ACE-Step 1.5 (vocals) — `ace15.py`, `.venv-ace15`

XL turbo (4B `acestep-v15-xl-turbo`), **8 steps** (`main()` default; the module `STEPS=20` is only
the slider ceiling — every CLI/orchestrator run uses 8, matching ACE's own UI). **Stay on turbo —
do NOT switch to SFT/base** (the 50-step path degrades output to incomprehensible music; the
separate base CFG script is `ace15_base.py`, below).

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
for A/B experiments. (Verified in installed `inference.py` + `llm_inference.py`.)

### Cleaner highs at the source (shift + DCW)
The harsh/piercing upper-mid+high "sweep" is a *generation* artifact, not a missing EQ.
`ace15.generate_one` renders turbo with two source-side correctives (per ACE's
`docs/en/INFERENCE.md` + `docs/en/DCW.md`):
- **`shift=3.0`** (`ace15.SHIFT`, `--shift` to override) — ACE's documented turbo recommendation;
  redistributes the denoise budget for cleaner high-frequency detail.
- **Think-tuned DCW** wavelet correction (`_dcw_kwargs`): text2music (`thinking=True`) →
  `dcw_scaler=0.02, dcw_high_scaler=0.06`; cover (`thinking=False`) → `0.05/0.02`.

These reduce how much the pre-video master must repair — they don't replace it.

### Other pinned settings
- `infer_method="ode"` (deterministic; SDE adds variance), sampler `euler`.
- LoRA `D:\ai-music\lora\liquid_dnb\final` @ 0.353 instrumental / 0.403 vocal (`--no-lora` to
  disable; pendulum's own LoRA defaults to 0.5). **v2 trained 2026-06-26**
  (`D:\ai-music\lora\liquid_dnb_v2`, 800 ep, best loss 0.7104 @e800 — also strong: e600/0.7121,
  e750/0.7160); NOT yet wired — awaiting ear-validation (scale sweep + quality gate + chroma-check)
  before switching the default off v1.
- **Key PINNED per profile** (`vocal.keyscale`: pendulum=A minor, atmospheric inherits F minor) so a
  volume is harmonically consistent and vocals stop drifting high/atonal. **Exceptions:**
  `vocal.keyscale_pool` (sampled per run, any flavour) — see Sound Profiles below; and
  **`ace_keyscale_pools`** (liquid_dnb, user 2026-06-30) — per-flavour key pools PARALLEL to
  `ace_style_pool`, so the flavour and its key are sampled TOGETHER (`profiles.pick_ace_style` +
  `ace_keyscale_for`, threaded through `ace15`/`ace15_base`): festive flavour → {A,E,F,G,C}m, classic
  → {A,E,D,F}m. This supersedes liquid_dnb's old single F-minor pin (now only the fallback).
- **Duration:** DEFAULT is MODEL-INFERRED (`duration=-1.0`) — the thinking LM plans length from
  caption+lyrics, not snapped to 16-bar phrases. With **`--bound-length`** the length is set by
  **`profiles.duration_for` (NO structure pools, 2026-06-30):** an INSTRUMENTAL take gets a **random
  length that LEANS LONG** (triangular biased to the max of `length_range_sec`) and renders the bare
  `[Instrumental]` token so ACE self-arranges; a VOCAL take's length is **COUNTED from the agent's
  lyrics** (~7 s/sung line + ~18 s/empty `[Intro]`/`[Instrumental]`/`[Outro]` section), clamped to
  `vocal_length_range_sec` (falls back to `length_range_sec`). The agent is handed a target duration
  when writing the lyrics so the count lands in range (**write-lyrics** skill). **Ranges are PER-GENRE,
  from measured reference tracks** (user 2026-07-01, reverted the flat ~4:45/3:15 coherence cap tried
  2026-06-30) — see CLAUDE.md "Song length is PER-GENRE" for the live numbers. ACE's absolute
  `DURATION_MAX` is 600s, but quality is trained best ≤~240s, so judge longer tracks by ear. (Replaced
  both the old `rng.uniform` sampler AND the short-lived structure-calibrated `duration_for`.)
- **No structure pools (removed 2026-06-30).** Instrumental takes render the bare `[Instrumental]`
  token and ACE self-arranges (the old `instrumental_structures` + `pick_instrumental_structure` are
  gone). The vocal lyric FORM is still guided by the genre **`§4.5 Structure pool`** in
  `lyrics/genres/<g>.md` (the agent picks + rotates a form for variety — `LYRIC_CRAFT.md §14`), but
  there's no yaml `vocal_structures` and form no longer drives duration (that's now the lyric count —
  see Duration above). See **write-lyrics** / **new-genre**.
- Musical metadata (BPM/key/timesig) goes in **PARAMS, not caption text**; lyrics use ACE's
  capitalized canonical tags `[Intro] [Verse] [Chorus] [Instrumental] [Outro]`; `timesignature="4"`
  (ACE's canonical numerator — valid set `[2,3,4,6]`; "4/4" is NOT valid).
- **Flash attention ON** (`use_flash_attention=True` in `init_models`; flash_attn installed + 4080S
  is Ada → FlashAttn-2, SDPA fallback).
- **16-bit (bf16) — NO quantization** (`quantization=None`, pinned explicit in `init_models`): the
  handler only quantizes when explicitly asked, so we were already bf16; the auto-int8 default for
  16 GB GPUs lives only in the GUI's `acestep_v15_pipeline.py` startup (the GUI is launched with
  `--quantization none`).
- Output stays **WAV** (ACE `enable_normalization` defaults ON → −1 dBFS peak, same as the GUI;
  `master_tracklist.py` is the real loudness gate).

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

---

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
  - **`vocal.keyscale_pool`** — sampled key per run, priority over a single pinned `vocal.keyscale`;
    vaporwave uses its LoRA dataset's actual key spread (jazzy majors + wistful minors).
- **Per-profile LoRA:** each profile carries a `lora: {path, scale}` block → `profiles.lora_for` →
  `ace15.py`. **Never mix genres in one ACE call.**
- **Length:** ACE infers duration by default (`duration=-1.0`); with `--bound-length`,
  `length_range_sec`/`vocal_length_range_sec` bind and the length is inferred from the song's
  structure (`profiles.duration_for`, not random — see the Duration bullet above). Hard cap 600s.
- **Lyric arc is a per-genre POOL, not one fixed arc** (was "one standard arc" — superseded 2026-06-30):
  vocal takes pick + rotate a section form from `lyrics/genres/<g>.md §4.5`; instrumental takes render
  the bare `[Instrumental]` token (no structure pool — ACE self-arranges). `_select_lyrics` pulls the
  `"lyrics"` key from the dict `write_lyrics` returns. ACE only.
- **Lyric craft is track-driven** (not mood/theme): QWOPUS writes from a craft-based guideline
  (`lyrics_llm._variants_system`) — show-don't-tell, coherence, sparse half-time phrasing, hook
  discipline, explicit cliché bans; the genre's emotional world lives in `lyric_style`. Full
  knowledge base + model-facing prompt: **`lyrics/`** (`LYRIC_CRAFT.md`, `genres/<g>.md`,
  `TRACK_TO_BRIEF.md`, `GUIDELINE_PROMPT.md`); skill: **`write-lyrics`**.
- **Vocal track names are inferred from the lyrics:** the same `generate_lyrics_variants` call
  returns FOUR evocative title candidates; `generate_one` drops them in `<profile>_<seed>.lyrictitle`
  beside the wav; `name_tracks._resolve_names` takes the first still free in the registry+batch,
  falling back to vibe-based `generate_names` (instrumentals always use the fallback). Sidecars
  deleted after naming.

### Active profiles
- `liquid_dnb` — north-star 174 BPM, atmospheric/soulful/melodic. Two-step breakbeats, Rhodes,
  synth arps, funky guitar licks, chopped vocal samples, soulful female vocal. Single-prompt.
- `liquid_dnb_atmospheric` — cinematic fork. Jazz piano anchor, breakbeats submerged in reverb,
  vast ambient pads, vocals as texture not lead. LTJ Bukem / Good Looking Records style.
- `liquid_dnb_male_pendulum` — Pendulum tenor, own LoRA (ACE-Step 1.5 only). Single-prompt
  (migrated 2026-06-25): Bonham drums, sine sub doubled with cutting synth, guitar walls, belted
  Rob Swire tenor. bpm_range 136–184 (LoRA trained range).
- `vaporwave` + `vaporwave_mallsoft` (instr-only), `vaporwave_citypop` (vocal-capable).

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
`--hires`. Pool render = `art.py --engine wai --character mira --render-res <WxH> --hidiffusion --steps
50 --no-upscale --count 10` (landscape for S1 cover, portrait for S2/S3 Shorts — two invocations since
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

### WAI/SDXL CLIP token budget — 77 tokens hard limit
CLIP ViT-L truncates the prompt silently at 77 tokens (BOS + 75 content + EOS); anything beyond is
dropped. For `--engine wai` with `--character <name>`: `_run_anime` prepends `masterpiece, best
quality, very aesthetic, absurdres,` (~10 tokens) and `--character` appends her `image_tags` (~15
tokens for Mira) — leaving **~52 tokens** for the `--prompt` arg. `art.py` prints `[art][wai]
prompt: N/77 tokens` (or a WARNING if over) so you can see the exact count. Budget the `--prompt`
to ≤52 tokens when using `--character mira --engine wai`.

### Auto Cover — `auto_cover.py` (`.venv`)
One cover still: anime girl in heels + named Japanese sports car. Six-stage QC loop: QWOPUS writes
prompt → base engine ×10 (default `sdxl`; `--engine wai` for the WAI anime fine-tune) → vision QC
scores each → FLUX img2img ×3 on the best raw → vision picks best → upscale winner →
`output/covers/<ts>/candidate.png`. Detached; wired into `run_full_flow.py` via `build_cover()`.

### Cover frame — `cover_art.py`
Retro HUD frame (white/blue/red/yellow, chamfered, Gundam-influenced), rendered 4K natively
(`RENDER_SCALE=2`). Accents pulled from cover pixels (`palette_from_image`; `--static-frame` for
fixed). Flex-start tracklist anchored to `REF_TRACKS=14`; outer BG pure black.
