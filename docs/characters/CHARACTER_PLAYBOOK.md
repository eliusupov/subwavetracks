# Character Playbook — create & train a recurring cover girl

End-to-end process for adding a new **recurring character girl**: an anime girl with a
**distinct documented personality + name**, backed by a **trained per-character LoRA** so she
renders *consistently as herself* in any pose/scene/outfit. All local on the RTX 4080 (16 GB),
no paid APIs. Mirrors the music `genre-initiator` agent's pattern.

> First character built this way: **Mira** (`bwtgirl`) — see [mira.md](mira.md). (Mira was
> built dataset-first / personality-after, which is the WRONG order — fixed below as Stage 0.)

---

## CRITICAL gotchas (read first — these cost us hours)

1. **Train with `PYTHONUTF8=1`.** kohya prints Japanese labels; Windows' cp1252 console
   crashes on them with `UnicodeEncodeError: 'charmap' codec can't encode` *after* latents
   cache, killing the run. Export `PYTHONUTF8=1` + `PYTHONIOENCODING=utf-8` before launch.
2. **Load the trained LoRA UNet-only in diffusers.** kohya SDXL LoRAs with a trained text
   encoder hit `IndexError: list index out of range` in diffusers' `get_peft_kwargs`
   (empty TE rank dict). Filter the state dict to `lora_unet*` keys and load that — the
   identity lives in the UNet, so UNet-only renders great. (See `_test/test_lora.py` pattern.)
   ```python
   from safetensors.torch import load_file
   sd = load_file(LORA); unet_sd = {k:v for k,v in sd.items() if k.startswith("lora_unet")}
   pipe.load_lora_weights(unet_sd, adapter_name="bwt"); pipe.set_adapters(["bwt"],[scale])
   ```
3. **Caption to DISENTANGLE.** Put the trigger + *variable* tags (outfit/scene/pose/expression)
   in every caption, but **omit her identity tags** (hair/eyes/build). The trigger then absorbs
   "what's constant across all images" = her identity. Caption everything or only-trigger =
   she bakes in the training scenes and becomes rigid.
4. **Same photo = same seed + same dims + same prompt.** Changing the **aspect ratio** (square
   ↔ 16:9) re-rolls the whole composition even at a fixed seed (the seed sizes a noise field to
   the dims). To get an existing square shot as a 16:9 cover, **crop or outpaint it** — never
   re-render at a new aspect and expect the same image.
5. **Run generation as an in-session background command** (no qwen loaded → GPU free). Kill the
   biggest `python.exe` (working set) to free the GPU between runs. The detached Task Scheduler
   path is for when this session's own LM model is resident.
6. **Bra-size tags are a non-knob.** Illustrious isn't trained on bra-size tokens (34C/34D/32C/
   30C…) — 30 side-by-side samples on Mira were indistinguishable. Only the danbooru
   `small/medium/large/huge breasts` tags (and their blend) move bust; if you need finer control
   than that, it has to be baked into the trigger via the dataset (a v2 LoRA), not the prompt.

---

## One-time setup — the trainer toolchain (what this required of us)

Training an SDXL character LoRA needed a **new toolchain** the repo didn't have (the existing
`src/music_channel/training/` is for *audio* ACE-Step LoRAs). This is a **one-time install**; once done, every future
girl reuses it. What we set up (2026-06-21):

- **kohya `sd-scripts`** (the SDXL LoRA trainer) cloned to `D:\ai-music\sd-scripts`.
- A dedicated venv **`D:\ai-music\.venv-sdtrain`** (Python 3.11) — separate because sd-scripts
  pins deps that clash with the other venvs (never cross-install; same rule as the music venvs).
- torch **2.7.1+cu126** (matches the 4080) + sd-scripts `requirements.txt` + `bitsandbytes`
  (for the 8-bit Adam optimizer).
- **Base model already on disk:** WAI-NSFW-Illustrious-SDXL was already pulled into the HF cache
  by `art.py`'s `wai` engine — kohya trains straight from that diffusers snapshot dir
  (`D:\ai-music\hf-cache\hub\models--stablediffusionapi--wai-nsfw-illustrious-sdxl\snapshots\<hash>`),
  no separate download.

Exact install (re-run only if `.venv-sdtrain` is gone):
```bash
git clone --depth 1 https://github.com/kohya-ss/sd-scripts.git D:/ai-music/sd-scripts
C:/Users/elius/AppData/Local/Programs/Python/Python311/python.exe -m venv D:/ai-music/.venv-sdtrain
PY=D:/ai-music/.venv-sdtrain/Scripts/python.exe
"$PY" -m pip install --upgrade pip wheel
"$PY" -m pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu126
cd D:/ai-music/sd-scripts && "$PY" -m pip install -r requirements.txt && "$PY" -m pip install bitsandbytes
# smoke test:
"$PY" -c "import torch,diffusers,transformers,accelerate; print(torch.__version__, torch.cuda.is_available(), diffusers.__version__)"
```

**Other hard requirements:** NVIDIA RTX 4080 SUPER 16 GB (fits SDXL LoRA at batch 2 + grad
checkpointing + AdamW8bit, ~12 GB peak); all data on D:/E: NVMe (never C:); the test/validate
stage runs in the `.venv` (`D:\ai-music\.venv`, has diffusers + Real-ESRGAN).

---

## Stage 0 — Concept & personality FIRST (do NOT skip)

Define the girl **before** generating anything — the personality shapes the dataset, so the
LoRA learns her *vibe*, not just a face.

- **Name** her. **She may have TWO names — a stage/brand name + a real name** (optional but a great
  device): the stage name is the channel-facing brand (cover tagline, hashtags, the `name` field, the
  sheet filename), the real name adds backstory/depth and can be the *source* of a core trait. When she
  has both, the gap *is* a **subtle stage-vs-real contrast** — the difference is her *guard / openness*,
  NOT a personality flip (keep the temperament constant). (Kira Vale = stage / Nadia = real, Russian.)
- **Personality:** temperament, energy, default mood, quirks (1 short paragraph).
- **Origin / nationality & current location:** where she's *from* and where she lives *now*.
  **Nationality/heritage can be the root of a core trait** (Kira is Russian → her hard, guarded edge);
  the relocation/émigré distance is good backstory texture. Pick a hometown that fits her. (Mira =
  American; Kira = St. Petersburg → Brooklyn.)
- **Food:** her **heritage/home cuisine** (comfort + nostalgia, often a soft-side tell) AND her
  **adopted/local foods**, derived from origin + personality, plus a small guilty-pleasure soft spot if
  it fits. Goes in a `### Food` block under Pastimes. (Kira: babushka's pelmeni/borscht + American diner
  food; Mira: cozy homemade / café brunch / baking.)
- **Genre reason:** *why* she likes / makes mixes in her genre — one short hook consistent with
  her personality. Required: she's the channel's DJ for a sound, so the sheet must answer "why
  this genre?". Any reason works (secret, backstory, mood, habit) as long as it's plausible and
  doesn't contradict her temperament; if the genre seems off-fit, reconcile the two. Frame it as
  **how she expresses herself** — making mixes is her outlet, the music is her personality made
  audible. (Mira: liquid DnB = "lo-fi with a heartbeat" — see `mira.md` → "Why she likes DnB".)
- **Appearance:** hair, eyes, skin, build, bust, age-read — as a tight **booru-tag** lock
  (e.g. `short black bob, blunt bangs, green eyes, fair skin, slim slender fit, medium breasts`).
- **How the personality shows in photos:** default **expression** tags, **setting/lighting**
  tags, **pose** tags, **wardrobe** leanings. Write these down — they go into both the dataset
  prompts AND the final render scaffold. Give her `### Wardrobe` **per-occasion** looks (at-home /
  going-out / social) with prompt tags each; those looks should already obey the general combination
  rules in **`docs/WARDROBE_GUIDELINES.md`** (≤3 coherent colors, fitted-with-loose proportion,
  complete outfits) so any scenario drawn from them dresses coherently.
- **Flirtiness — a personality-SCALED dial (required).** Every girl is a little flirty (the girls
  are an attractive draw — the brand), **but the degree and flavor are set by HER personality** —
  some more, some less. Document a `### Flirtiness` subsection in her sheet stating her **level**
  (subtle / moderate / overt) and **how it shows** across photos (expression/gaze/pose tags),
  motion (winks/glances), and copy (tone) — always at her level. Derive it from her temperament,
  never bolt on more than fits: a calm comfort girl is subtly, warmly alluring ("never trying"),
  not sultry; a bolder girl can be overtly playful/teasing. **Never override a girl's character to
  force flirt.** (Mira = subtle/low–moderate — soft knowing smile, gaze held a beat, occasional
  flirty wink; see `mira.md → ### Flirtiness`.)
- **Character-profile block (SINGLE SOURCE OF TRUTH — code reads it).** Add a fenced ```yaml block
  near the top of `docs/characters/<name>.md` with `name`, `image_tags`, `dj_voice`, `hashtags`. Code
  pulls these via `src/music_channel/characters.py`: `image_tags` → `art.py --character <name>`
  **PREPENDS** them to every image prompt (prepended, not appended — CLIP truncates the TAIL, so her
  identity survives and a long scene loses its own tail); `dj_voice` + `name` → the YouTube description, written by the
  driving agent from the sheet and passed via `metadata.py --blurb-file`; `hashtags` →
  `metadata.py --character <name>` prepends them ahead of the genre tags. Manage personality in this
  ONE place — **nothing is duplicated in code**, edit the sheet and renders + descriptions update.
  Keep `image_tags` **short (~5–8) & scene-agnostic** (`wai` = SDXL 77-token CLIP limit). **Every
  girl carries her IDENTITY scaffold there** — trigger + hair/eyes/bust (+ `detailed face`) — so the
  per-render `--prompt` is scene only and never re-types identity (Mira + Nadia both do this).
  **Images +
  description text only — never music generation.**
- **Her hashtags (the girl is the brand).** Every girl carries `hashtags: <slug>, <slug>smix`
  (e.g. Mira → `mira, mirasmix` → `#mira #mirasmix`). These brand each video to *her* and lead the
  tag list. **slug = lowercase, alphanumeric only** — no apostrophes/spaces: YouTube truncates a
  hashtag at the first non-alphanumeric char, so "Mira's Mix" must be written `mirasmix`.

Write all of this into `docs/characters/<name>.md` now (appearance + personality + the planned
recipe). Mira is the template.

## Stage 1 — Build the dataset pool (WAI / Illustrious)

Generate a large varied pool with **identity locked + personality expressed**:

- Base = **WAI-NSFW-Illustrious-SDXL** (anime, tag-driven, great identity consistency at a
  fixed seed). `art.py --engine wai` or a standalone script (see `_test/`).
- **Lock appearance** in a fixed prompt prefix (her booru tags). **Express personality** via
  varied expression/setting tags.
- **Vary** outfit × scene × pose × shot-type × angle × expression for coverage. Include
  **face close-ups** (strong identity signal) AND **full/body** shots. ~50 images.
- Prompt hygiene: WAI auto-prepends `masterpiece, best quality, very aesthetic, absurdres`;
  keep `1girl, solo`; **always `detailed face`**; CLIP truncates at 77 tokens so **front-load
  identity**. WAT sometimes renders 2 girls on `cowboy shot` — add `2girls, multiple girls` to
  the negative if it recurs.
- Note any identity bleed (e.g. `green eyes` tinted the hair green → reinforce `black hair`).

## Stage 2 — Curate

- Cull to **~20–25 keepers**: consistent face, clean hands, no duplicates/2-girl frames, and a
  good **mix** (faces + bodies + varied angles/poses). Tight, alike faces → more coherent LoRA.
- Mira's split: **16 body + 8 face closeups** worked well (face closeups teach the face hard;
  too many over-weight it).

## Stage 3 — Caption (disentangle, bake identity into the trigger)

- One `.txt` per image, same basename (kohya reads these natively).
- Format: `<trigger>, 1girl, solo, <outfit>, <scene>, <pose>, <shot>, <angle>, <expression>`.
- **Omit** hair/eyes/build (so they bake into `<trigger>`). Pick a unique trigger (`bwtgirl`).
- If you generated the pool yourself you can derive captions from the known prompts (fast,
  no tagger). For real accuracy a **WD14 tagger** reads the actual pixels — upgrade if v1 isn't
  flexible enough.

## Stage 4 — Train the LoRA (kohya sd-scripts)

- Venv `D:\ai-music\.venv-sdtrain` (torch 2.7.1+cu126, diffusers 0.32). Repo
  `D:\ai-music\sd-scripts`. Base = WAI **diffusers snapshot dir** (kohya reads it directly).
- Dataset dir = parent containing `NN_<trigger>/` (e.g. `10_bwtgirl/` = 10 repeats).
- Launch script template: `D:\ai-music\train_bwtgirl.sh` (copy + edit per girl). Key args:
  `sdxl_train_network.py`, `--network_dim 32 --network_alpha 16`, `--train_batch_size 2`,
  `--max_train_epochs 8`, `--learning_rate 1e-4 --text_encoder_lr 5e-5`,
  `--optimizer_type AdamW8bit`, `--lr_scheduler cosine`, `--mixed_precision bf16`,
  `--cache_latents --gradient_checkpointing --sdpa --no_half_vae`, `--save_every_n_epochs 2`.
- **`PYTHONUTF8=1`** (gotcha #1). ~960 steps for ~24 imgs (≈30 min on the 4080, ~1.8 s/it);
  ~1960 for ~49 imgs. Saves checkpoints every 2 epochs (test an early one, don't always wait
  for the final epoch).

## Stage 5 — Validate & lock the recipe

Test UNet-only (gotcha #2). Three sweeps, judged by eye on a labeled contact sheet:

- **Unseen scenes** — render her in scenes NOT in training (beach, snow, office…). Must be
  consistent *and* flexible (follows the prompt, not memorizing training scenes).
- **LoRA scale sweep** — fix seed+prompt, vary only scale. Below ~0.7 she drifts (hair/eyes
  slip); **1.0–1.5 is the keeper band**; ~2.0+ fries (oversaturated, anatomy breaks, ignores
  prompt). Higher within the band = more reliable identity at no quality cost — Mira locked
  **1.5**. (Adding explicit identity tags `black hair, green eyes` lets you run a *lower* scale
  with the same identity — useful if high scale over-brightens.)
- **CFG sweep** — `5` soft/cinematic · `7` balanced · `8` vivid · `9–10` over-saturate. Pick
  per look; Mira = **7**.
- **Brightness control** — high scale + high CFG blows out highlights. Fix with CFG↓ +
  negatives `overexposed, blown out highlights, high key, washed out, bright` + positive
  `soft natural lighting`. (These let you keep a higher CFG without the blowout.)
- **Body knobs** — bust via `medium/small breasts` (positive) + `large breasts, huge breasts`
  (negative); abs via `slim stomach, slight tone` + `six pack, defined abs, muscular` negative.

Write the final **scale / CFG / scaffold / negatives** into `docs/characters/<name>.md`.

## Stage 6 — Wire in & document

- Record everything in `docs/characters/<name>.md` + add a row to `docs/characters/README.md`.
- (Planned) expose her as `--character <name>` on `art.py`'s wai engine so `gen_image.py` /
  `cover_art.py` can summon her with one flag (UNet-only load @ her scale + her
  CFG + her negatives). Until then, use the standalone script pattern in `_test/`.

---

## Reusable assets

- Training launch: `D:\ai-music\train_bwtgirl.sh` (copy per girl).
- Test / sweep / scenario scripts: `src/music_channel/character_tools/` (UNet-only load, scale & CFG sweeps,
  contact-sheet builder, 10-scenario validator) — copy and swap the LoRA path + recipe.
- Dataset structure: `D:\ai-music\lora_girl2\train\NN_<trigger>\` (images + `.txt`).
