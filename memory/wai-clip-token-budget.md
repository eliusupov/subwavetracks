---
name: wai-clip-token-budget
description: WAI/SDXL CLIP hard 77-token limit and the ~52-token budget for --prompt with --character mira --engine wai
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 6119f46b-4622-4d17-8496-646a6c151775
---

WAI/SDXL CLIP truncates the full prompt at 77 tokens — anything beyond is silently dropped.

With `--character <name> --engine wai`:
- art.py prepends `masterpiece, best quality, very aesthetic, absurdres,` ≈ **10 tokens**
- `--character mira` appends her `image_tags` (`gentle smile, soft expression, calm, serene, dreamy, soft natural lighting`) ≈ **15 tokens**
- Leaves **~52 tokens** for the `--prompt` arg

**Why:** user explicitly set this constraint (2026-06-26); prompts over budget silently lose tail tokens (usually scene/pose — the most character-specific part).

**How to apply:** budget every `--prompt` for wai to ≤52 tokens when `--character` is used. Count: each word + each comma ≈ 1 token (BPE may split rare words like `bwtgirl`). `art.py` now logs exact count: `[art][wai] prompt: N/77 tokens`.

**Token count rule of thumb:**
- Core identity (`bwtgirl, 1girl, black hair, medium breasts, large breasts`) = ~16 tokens
- Scene/action = ~8–10 tokens
- Outfit with colors = ~10–12 tokens
- Setting + gaze + detail = ~10–12 tokens
- Total budget: ~52
