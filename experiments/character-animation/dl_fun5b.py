import music_channel.cache_env
import os
from dotenv import load_dotenv
load_dotenv(r"C:\Users\elius\Documents\projects\youtube-music-channel\.env")
from huggingface_hub import snapshot_download
tok=os.environ.get("HF_TOKEN")
print("[dl] Wan2.2-Fun-5B-Control-GGUF: Q8_0 + configs + safetensors (skip other quants)...", flush=True)
d=snapshot_download("QuantStack/Wan2.2-Fun-5B-Control-GGUF", token=tok,
    allow_patterns=["*Q8_0*","*.json","*.safetensors","*.txt","*.md"])
print("[dl] ->", d, flush=True); print("[dl] DONE", flush=True)
