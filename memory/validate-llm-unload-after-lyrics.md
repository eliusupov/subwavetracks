---
name: validate-llm-unload-after-lyrics
description: "When generating, VALIDATE the lyric LLM actually unloaded after lyrics gen, before loading ACE — don't trust the unload call"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: ce5c33b5-3d2b-42df-baf9-3b524a36d834
---

When running a generation that writes lyrics first (lyric LLM) then renders audio (ACE-Step), you MUST validate that the lyric LLM has actually unloaded after lyrics generation, before loading ACE. Don't trust that `lyrics_llm.unload_model()` / write_lyrics succeeded — verify.

**Why:** 16 GB card. The lyric LLM (LM Studio QWOPUS ~19.6 GB with MoE-CPU-offload) and ACE contend for VRAM. If the LLM is still resident when ACE loads, ACE OOMs / the run silently degrades or hangs.

**Root cause (fixed 2026-06-24):** QWOPUS is loaded as `…aggressive@iq4_xs` (quant suffix, from the GUI "Remember settings" load), but `lyrics_llm.unload_model()` ran `lms unload <base-name>` — which does NOT match the `@iq4_xs` identifier, so the unload was a **silent no-op**. QWOPUS stayed resident (~4 GB VRAM + 19 GB w/ CPU offload) through ACE renders (VRAM hit 15.7/16.4 GB). Fix: `unload_model()` now runs **`lms unload --all`** (unloads regardless of suffix) and **verifies** via `_already_loaded`.

**How to apply:** after the lyrics step, run `lms unload --all` (NOT `lms unload <base-name>` — it misses the quant suffix), then confirm with `lms ps` ("No models are currently loaded") / `nvidia-smi` (VRAM dropped) before init'ing ACE. Same VRAM-handoff discipline as [[lmstudio-gpu-management]] (gen_image.py) and [[run-generation-in-session-background]].
