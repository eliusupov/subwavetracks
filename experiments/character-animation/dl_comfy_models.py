import music_channel.cache_env, os
from dotenv import load_dotenv
load_dotenv(r"C:\Users\elius\Documents\projects\youtube-music-channel\.env")
from huggingface_hub import hf_hub_download
tok=os.environ.get("HF_TOKEN"); M=r"D:\ai-music\ComfyUI\models"
for d in ("unet","vae","text_encoders"): os.makedirs(os.path.join(M,d),exist_ok=True)
print("[dl] 1/3 Fun-5B Q8_0 transformer ->unet...",flush=True)
hf_hub_download("QuantStack/Wan2.2-Fun-5B-Control-GGUF","Wan2.2-Fun-5B-Control-Q8_0.gguf",
                local_dir=os.path.join(M,"unet"),token=tok)
print("[dl] 2/3 Wan2.2 VAE ->vae...",flush=True)
hf_hub_download("QuantStack/Wan2.2-Fun-5B-Control-GGUF","vae/Wan2.2_VAE.safetensors",
                local_dir=os.path.join(M,"vae"),token=tok)
print("[dl] 3/3 umt5_xxl fp8 ->text_encoders...",flush=True)
hf_hub_download("Comfy-Org/Wan_2.2_ComfyUI_Repackaged","split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors",
                local_dir=os.path.join(M,"text_encoders"),token=tok)
print("[dl] DONE",flush=True)
