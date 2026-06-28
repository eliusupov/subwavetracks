---
name: ace15-pt-backend-unparks-vocals
description: ACE-Step 1.5 runs on Windows without nano-vllm via the pure-PyTorch LM backend; this unparked vocals
metadata: 
  node_type: memory
  type: project
  originSessionId: 46092751-0ded-4956-96db-70bd5f99e733
---

The "vocals parked" blocker (ACE v1.5 needing nano-vllm, which has no Windows build)
is **not real**. ACE-Step 1.5 has a pure-PyTorch LM backend — pass `backend="pt"` to
`LLMHandler.initialize` (CLI: `--backend pt`). No vllm/nano-vllm/triton/flash-attn
needed. torchcodec is also optional: the pipeline tries soundfile first and only falls
back to torchaudio/torchcodec, so its load failure on Windows doesn't matter.

Verified 2026-06-17 on the RTX 4080 SUPER (16 GB): `acestep-v15-turbo` DiT + 
`acestep-5Hz-lm-1.7B` LM with `offload_to_cpu=True` generates a 90s vocal track in ~34s
after load. Driver lives at `src/music_channel/ace15.py`; smoke test at
`D:\ai-music\ACE-Step-1.5\smoke_vocals.py`. Models auto-download to the repo's
`checkpoints/` (~9.4 GB).

See [[two-engine-music-pipeline]] for how this fits the multi-engine runner.
