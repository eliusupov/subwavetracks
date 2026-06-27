import music_channel.cache_env, os, shutil
from dotenv import load_dotenv
load_dotenv(r"C:\Users\elius\Documents\projects\youtube-music-channel\.env")
from huggingface_hub import hf_hub_download
tok=os.environ.get("HF_TOKEN")
dst=r"D:\ai-music\ComfyUI\models\text_encoders\umt5_xxl_fp8_e4m3fn_scaled.safetensors"
if os.path.exists(dst) and os.path.getsize(dst)>6e9:
    print("[dl] umt5 already present",flush=True)
else:
    print("[dl] umt5_xxl fp8 (6.74GB)...",flush=True)
    p=hf_hub_download("Comfy-Org/Wan_2.2_ComfyUI_Repackaged",
        "split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors", token=tok)
    shutil.copy(p, dst)   # copy from cache to flat ComfyUI location
    print("[dl] placed ->",dst,flush=True)
print("[dl] DONE",flush=True)
