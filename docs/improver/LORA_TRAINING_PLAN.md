# Plan: Train a liquid-DnB LoRA for ACE-Step 1.5 (PARKED — for later)

**Status:** parked plan, not started. Decided 2026-06-19 after the cover-mode/inspiration
approach was abandoned (even `--cover-strength 0.02` stayed ~0.996 chroma-sim to the source
→ not original enough, and cover mode VAE-encodes the source audio → copyright exposure).

## Why a LoRA (vs. what we tried)

- No off-the-shelf ACE-Step 1.5 finetune exists for DnB/liquid (searched HF/GitHub 2026-06-19;
  only raspy-vocal / acoustic-guitar / Chinese-rap LoRAs + a generic experimental "electronic"
  CAA steering vector exist).
- **LoRA = Low-Rank Adaptation:** freeze the base model, train a tiny (~0.1–1% size) set of
  low-rank "delta" matrices injected beside the big weights. Fits 16 GB, ~1 hr to train on
  8–20 tracks, output is a small `.safetensors` loaded on top of the base (base untouched,
  swappable, scale slider 0–100%).
- **Originality win:** the model learns the *style*, then generates fully ORIGINAL,
  full-length tracks from a text prompt — **no source audio in the output** → copyright-clean.
  This is the whole point the user wanted: "create whole original full tracks from source
  material," which cover mode failed to deliver.

## Confirmed feasibility (2026-06-19)

- ACE-Step 1.5 supports LoRA training + loading natively (per the repo's
  `docs/en/ace_step_musicians_guide.md`).
- Real example LoRAs (`m125148/ACE-Step-v1.5-raspy-vocal-and-instrumental-5-LoRAs`) confirm
  the format works with OUR exact stack: trained against `acestep-v15-base` + `acestep-5Hz-lm-4B`,
  used at inference with `acestep-v15-turbo` + `acestep-5Hz-lm-1.7B` (which we already run).
  LoRA file = `adapter_model.safetensors` + shared `adapter_config.json`. One LoRA at a time
  (loading a new one replaces the old). Scale: 50% = blended style, 100% = strong.
- Hardware: "~1 hour on a good GPU", 8GB+ sufficient → comfortable on the 4080 Super (16 GB).
  Cloud-API Claude sessions leave the local GPU fully free for training.

## Vocals vs. instrumental — one LoRA or two? (added 2026-06-19)

**Vocals are a big part of the style to train on**, not an afterthought — the liquid-DnB feel
the user wants includes the vocal delivery (soulful female / Pendulum-style male), not just the
instrumental bed. So the question: train ONE whole-track LoRA, or TWO (vocals + instrumental)?

**A LoRA is specifically wanted to FIX the current vocal defect:** out of the box ACE-Step
spits vocals out **too high-pitched and in the wrong key.** We already band-aid this at the LM
input (pinning `vocal.keyscale`, default "F Minor", + a warm/low `DEFAULT_VOICE` — see
`docs/ENGINE_NOTES.md` and CLAUDE.md's "Vocal tuning"), but it's a workaround, not a
cure. Training the LoRA on real liquid-DnB vocals should teach the model the correct vocal
register/pitch/key behaviour directly, so it stops drifting sharp. This makes the vocal dataset
(register, key, delivery) a **primary training objective**, not just flavour — favour training
clips with clear, well-pitched vocals in the target key, and validate output pitch/key against
the training tracks (not just genre fit).

**Generation is ACE-Step-1.5-ONLY now, and the model decides vocals vs. instrumental
(user, 2026-06-19).** We no longer drive SA3/YuE for this; everything is `ace15`. At
generation time we will **sometimes pass NO lyrics** and let the model decide whether to sing
or stay instrumental — so the LoRA must be good at BOTH. Implication for the dataset: keep a
real mix of **vocal tracks (with lyrics)** and **instrumental tracks (lyrics = `[instrumental]`)**
so the model learns both modes (our 20 = 11 vocal + 9 instrumental, satisfies this). Lyric
*accuracy* on the vocal tracks is therefore a secondary concern (the point is teaching vocal
register/pitch/key + the instrumental mode), so a quick local transcription is fine — no need
to hand-perfect every line.

**Can we run two LoRAs at once at inference? NO.** ACE-Step 1.5 loads **one adapter at a time**
— loading a new one replaces the previous (per the musicians guide). No live stacking.

**BUT you can MERGE two LoRAs into one, offline, at chosen strength ratios.** The raspy example
repo (`m125148/...-5-LoRAs`) is direct precedent for exactly this: it ships a **separate male-
vocals LoRA (7 tracks)** and a **separate instrumental LoRA (21 tracks)**, **plus 3 pre-merged
combinations at different strength ratios**, and includes a `MERGE-LORA.py` script to combine
adapters with custom weights. So the real-world workflow is **train separately → merge → load
the merged single adapter**.

**Options / tradeoff:**
- **A. One whole-track LoRA** (train on full liquid-DnB tracks with vocals). Simplest; vocal +
  instrumental style learned jointly and always applied together. Downside: no independent dial
  — can't push "more vocal character" without also pushing the instrumental, and can't reuse the
  instrumental style for an instrumental-only track.
- **B. Two LoRAs (vocal + instrumental), merged before use.** More work (two datasets, two
  trainings, a merge step) but gives **independent strength control** (e.g. 70% instrumental /
  40% vocal) and lets each be reused/re-merged differently. Still loads as ONE adapter at
  inference (the merged file), so it respects the one-at-a-time limit. This is the path the
  raspy repo took and is the recommended approach if vocal control matters.
- **Recommendation:** start with **A (one whole-track LoRA)** for a first proof it works, then
  graduate to **B** if we find we need to tune vocal vs. instrumental independently. Datasets
  for B would need clean stems or vocal-forward vs. instrumental-forward track selections
  (Demucs would split stems if we go that route — note the old `.venv-ace`/Demucs tooling
  was deleted 2026-06-20, so it'd need re-installing).

## Dataset (need to re-source — refs/ was cleaned 2026-06-19)

- 8–20 liquid-DnB reference tracks matching the north-star feel:
  the loved `2000427540` track (~170–175 BPM atmospheric/soulful/melodic), plus
  Technimatic, Camo & Krooked, Flite/Kairos, Ekko & Sidetrack, etc.
- Captions: use ACE's built-in Dataset Builder (auto-analyzes + labels), OR reuse our existing
  CLAP/librosa analysis (`src/music_channel/clap_util.py` / `features.py`) to auto-caption.

### Candidate source: a single DJ mix (e.g. `7j4WQ5qOBZY`) — time & risks (added 2026-06-19)

The user asked about training on one whole liquid-DnB mix (`7j4WQ5qOBZY` — the same mix we
sliced for Vol 2/3, ~14 tracks).

**Time — roughly half a day wall-clock, ~1–1.5 hr of it unattended GPU:**

| Step | Est. |
|---|---|
| Download + segment the mix into per-track clips | ~10–20 min (we've done this mix) |
| Auto-caption ~14 slices | ~5–15 min |
| **LoRA training run** | **~1 hr** (guide's figure for 8–20 tracks on a good GPU; 4080 fine) |
| Validation generations + listening + likely 1–2 re-rolls | ~0.5–2 hr |

Cloud-API Claude sessions leave the local GPU free, so training won't contend with anything.

**Risks (single-mix specific):**
1. **Overfitting / memorization → copyright leak (biggest risk).** One mix = narrow,
   homogeneous data (one DJ's selection, same mastering, ~14 tracks). LoRA can overfit and
   **regurgitate recognizable melodies/hooks** — re-introducing source-derived material into the
   "original" output, the exact Content-ID problem we left cover mode to escape. Mitigation:
   eval set + chroma-check every output vs. training tracks; keep uploads private until verified.
2. **DJ-mix segmentation is messy.** Beatmatched mixes blend tracks; segment boundaries land
   mid-transition with two songs layered → muddy double-track training data. Mitigation: use only
   the cleanest ~12 slices, trim transition-contaminated heads/tails.
3. **Style monotony.** Learns that one mix's specific vibe/master EQ, not "liquid DnB" broadly.
   Fine if that exact sound is the goal; limiting for range. Mitigation: sprinkle in a few
   distinct tracks for diversity.
4. **Base-compatibility gamble** (see Open questions) — a wasted ~1 hr run if XL-turbo won't take
   a `v15-base`-trained LoRA.
5. **Caption quality** — generic auto-captions on mix slices → weak style conditioning.

**Verdict:** one mix is a usable *starting* dataset (curated, on-genre, ~14 tracks ≈ the 8–20
sweet spot), but use the cleanest ~12 slices, ideally add a few distinct tracks, and gate the
result with chroma-similarity checks before trusting any output as "original."

## Steps (when we pick this up)

1. **Collect dataset** — curate ~15 liquid-DnB tracks → a folder under
   `D:\ai-music\` (NOT C:). Re-download via yt-dlp (the remix/baker download path exists).
2. **Caption** — run ACE Dataset Builder or our CLAP/librosa captioner → per-track labels;
   review/edit.
3. **Train LoRA** — run ACE-Step 1.5's LoRA trainer against `acestep-v15-base` (+ the 5Hz LM),
   ~1 hr; output `adapter_model.safetensors` + `adapter_config.json` to
   `D:\ai-music\lora\liquid_dnb\`.
4. **Wire into the pipeline** — add `--lora <path>` + `--lora-scale <0-100>` to `ace15.py`
   (load adapter onto the resident `acestep-v15-xl-turbo` DiT before generation; one LoRA at a
   time). Default scale ~50–70%, tune by ear + the Audiobox PQ/CE gate.
5. **Validate** — generate full-length originals from text prompts (NO source audio), score with
   `quality_gate.py`, listen, and chroma-check vs. the training tracks to confirm it's original
   (general style, not memorized copies).
6. **Document** — update CLAUDE.md + `docs/ENGINE_NOTES.md` once verified.

## Open questions to resolve at start

- Exact ACE-Step 1.5 LoRA trainer entrypoint/CLI in the vendored repo at
  `D:\ai-music\ACE-Step-1.5` (the example LoRAs mention `INIT_SERVICE=--init_service false`
  for the Web UI; find the headless/CLI training path).
- Whether the XL-turbo 4B DiT we use accepts a LoRA trained on `acestep-v15-base`, or whether
  we must train against the same XL base for compatibility.
- Caption schema ACE expects vs. what our CLAP analyzer emits.
