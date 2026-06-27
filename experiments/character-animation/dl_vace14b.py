import music_channel.cache_env
import os
from dotenv import load_dotenv
load_dotenv(r"C:\Users\elius\Documents\projects\youtube-music-channel\.env")  # HF_TOKEN -> faster auth dl
from huggingface_hub import hf_hub_download
GGUF_DIR=r"D:\ai-music\wan-gguf"; os.makedirs(GGUF_DIR, exist_ok=True)
print("[dl] VACE 14B GGUF Q4_K_M (~11.6GB, authenticated)...", flush=True)
p=hf_hub_download("QuantStack/Wan2.1-VACE-14B-GGUF","Wan2.1_14B_VACE-Q4_K_M.gguf",
                  local_dir=GGUF_DIR, token=os.environ.get("HF_TOKEN"))
print("[dl] gguf ->", p, flush=True); print("[dl] DONE", flush=True)
