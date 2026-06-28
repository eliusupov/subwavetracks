---
name: agent-does-text-when-driving
description: "When the full flow is driven through a Claude Code terminal session, the AGENT does the text/vision work QWOPUS did — no local lyric LLM swap"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: b0d3b848-297a-4815-b5e8-fc427716fce7
---

When a flow is run **through a Claude Code terminal session** (the agent in the loop), the agent —
this live session — produces every text/vision artifact the local QWOPUS LLM used to. "The model
making the call to action does what the local model would have" (user, 2026-06-28; corrected me twice
to this — it is NOT a cloud-endpoint config swap and NOT a dynamic lms-ps model pick).

**Why:** QWOPUS is 19.6 GB and fights ACE + the WAI image model for the 16 GB card (the whole
unload→load-QWOPUS→reload swap dance exists only for that contention). With the agent supplying the
text, QWOPUS never loads — the GPU is only ever ACE or the image model.

**How to apply — the 5 task-points + their injection hooks:**
- **Lyrics** (vocal takes) → agent writes them → `ace15.py --lyrics-file <f>` (single) or
  `run_full_generation.py --lyrics-file <f>` (batch passthrough, added 2026-06-28; applied to vocal
  profiles only). Ceiling: one `--lyrics-file` = the SAME lyrics for every vocal take in a batch; for
  distinct per-take lyrics, call `ace15.py` per vocal take.
- **Track naming** → agent renames the files directly (skip `name_tracks.py`'s LLM).
- **Metadata / description** → agent writes it → `metadata.py --blurb-file <f>` (added 2026-06-28)
  or hand-write the `<mp4>.youtube.md` sidecar.
- **Cover prompt** → agent writes it → `gen_image/auto_cover --prompt "..."`.
- **Cover vision-QC** → agent `Read`s the rendered PNGs and picks (replaces `auto_cover.inspect_image`).

**Scope:** this is the AGENT-DRIVEN/interactive path. QWOPUS stays wired as the fallback for fully
detached/automated runs with no agent in the loop. The now-dead swap code
(`load_model`/`unload_model`/`loaded_models`/`restore_models` in auto_cover/gen_image/run_full_flow/
animate_cover) is deferred cleanup — delete when convenient, NOT mid-flow. Related: [[lmstudio-models-and-baker-llm]],
[[validate-llm-unload-after-lyrics]], [[lmstudio-gpu-management]].
</content>
