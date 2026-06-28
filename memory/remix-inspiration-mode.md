---
name: remix-inspiration-mode
description: "Making new tracks from an input song — use ACE \"inspiration\" (analyze style → original), NOT cover; cover is copyright-unsafe"
metadata: 
  node_type: memory
  type: project
  originSessionId: f4684bd5-7b59-495d-8594-18078c43dc0e
---

`src/music_channel/remix.py` (runs under `.venv-baker`, the CLAP venv; moved out of the
deleted `profile_baker/` on 2026-06-26 — its `clap_util`/`features`/`download` helpers came
with it, workspace now on D: under `output/remix/`) makes ORIGINAL DnB tracks from a saved
profile (`--profile`) or **inspired by an input song / YouTube URL** (`--input` / `--url`,
repeatable → one batch each; `--tracks N`). Input-based = analyze the input's style
(librosa bpm/key + CLAP mood/texture/vocal tags) → derive a `baked_<name>_ace15.yaml`
profile → ACE-Step 1.5 text2music with **fresh lyrics**. **No source audio enters the
output.** Bad/short input → `--fallback-profile`.

**Why NOT a literal cover (the load-bearing reason — the user's channel must avoid
takedowns):** ACE's audio-to-audio `cover` task cannot be made copyright-safe. Measured
chroma-similarity to the source (per-frame chroma-cosine; 0.54 = different-song floor,
~1.0 = identical): `cover-noise 0.05→0.50` (ignores source) then a **cliff** to `0.10→0.85`,
`0.20→0.88`, `0.5→0.94` (reproduces the composition); `audio_cover_strength` barely matters
(0.15/0.3/0.5 all ≈0.88). No safe middle, AND a cover embeds the **source audio that YouTube
Content ID fingerprints**. **Inspiration output measured 0.564 vs source = transformative/
safe**, PQ 7.93 / CE 7.18 (passed the gate, with vocals). The raw `cover` path stays in
`ace15.py --cover` for OWNED/licensed material only.

**Why:** the whole point was unique tracks "based on" a track without infringement; covering
copyrighted YouTube audio is strike bait, so the input is used as STYLE inspiration only.

**How to apply:** to make tracks from an input, default to inspiration mode
(`src/music_channel/remix.py --url/--input`), never a cover, unless the user owns the source. Lyrics come fresh from
`lyrics_llm` (qwopus, `max_tokens=4096` so the reasoner emits — qwopus returns EMPTY at small
budgets, same trap as caption gen). Gate is quality-only; ACE vocals are inconsistent so
treat it as ranking and generate more `--tracks`. See [[lmstudio-models-and-baker-llm]],
[[ace-sft-vocal-settings]], [[music-quality-gate]], [[never-use-c-drive-nvme-only]].
