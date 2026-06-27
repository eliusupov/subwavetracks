import music_channel.cache_env, os, shutil
from dotenv import load_dotenv
load_dotenv(r"C:\Users\elius\Documents\projects\youtube-music-channel\.env")
from huggingface_hub import hf_hub_download
tok=os.environ.get("HF_TOKEN"); M=r"D:\ai-music\ComfyUI\models"
for d in ("unet","clip_vision","vae"): os.makedirs(os.path.join(M,d),exist_ok=True)
def grab(repo,fn,sub,dst_name=None):
    print(f"[dl] {fn} ...",flush=True)
    p=hf_hub_download(repo,fn,token=tok)
    dst=os.path.join(M,sub,dst_name or os.path.basename(fn)); shutil.copy(p,dst); print("  ->",dst,flush=True)
grab("QuantStack/Wan2.2-Animate-14B-GGUF","Wan2.2-Animate-14B-Q4_K_M.gguf","unet")
grab("Comfy-Org/Wan_2.1_ComfyUI_repackaged","split_files/clip_vision/clip_vision_h.safetensors","clip_vision")
grab("Comfy-Org/Wan_2.1_ComfyUI_repackaged","split_files/vae/wan_2.1_vae.safetensors","vae")
print("[dl] DONE",flush=True)
