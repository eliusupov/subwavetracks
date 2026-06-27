import music_channel.cache_env  # pins HF cache to D:
from huggingface_hub import snapshot_download
print("[dl] VACE 1.3B diffusers (full repo ~19GB: 3GB transformer + umt5 + vae)...", flush=True)
d=snapshot_download("Wan-AI/Wan2.1-VACE-1.3B-diffusers")
print("[dl] ->", d, flush=True)
print("[dl] DONE", flush=True)
