"""PROTOTYPE — pose-driven bounce via Wan VACE 14B GGUF Q4 + hand-authored skeleton.
14B GGUF transformer (from_single_file) + REUSE the 1.3B repo's umt5/vae/scheduler/tokenizer
(identical across Wan2.1 VACE). Strong anti-realism negative to fight VACE's realism bias."""
import sys; sys.path.insert(0,'src/music_channel')
import music_channel.cache_env  # noqa
import math, argparse, numpy as np, torch
from controlnet_aux.open_pose import Keypoint, BodyResult, PoseResult, draw_poses
from diffusers import WanVACEPipeline, WanVACETransformer3DModel, GGUFQuantizationConfig, UniPCMultistepScheduler
from diffusers.utils import export_to_video
from PIL import Image

GGUF=r"D:\ai-music\wan-gguf\Wan2.1_14B_VACE-Q4_K_M.gguf"
CFG_REPO="Wan-AI/Wan2.1-VACE-14B-diffusers"     # transformer config (auto-fetched, tiny)
COMP_REPO="Wan-AI/Wan2.1-VACE-1.3B-diffusers"   # reuse umt5/vae/scheduler/tokenizer (identical)

ap=argparse.ArgumentParser()
ap.add_argument("--w",type=int,default=480); ap.add_argument("--h",type=int,default=832)
ap.add_argument("--frames",type=int,default=25); ap.add_argument("--steps",type=int,default=30)
ap.add_argument("--cfg",type=float,default=5.0); ap.add_argument("--seed",type=int,default=42)
ap.add_argument("--flow-shift",type=float,default=None,help="VACE: 3.0@480p / 5.0@720p (auto if unset)")
ap.add_argument("--out",default="output/test/mira_vace14b_bounce.mp4")
ap.add_argument("--amp",type=float,default=0.06); ap.add_argument("--bounces",type=int,default=2)
ap.add_argument("--lora",default=r"D:\ai-music\lora\wan-anime\anti-realistic-720p-rank256.safetensors")
ap.add_argument("--lora-scale",type=float,default=1.0)
a=ap.parse_args(); W,H,N=a.w,a.h,a.frames

KP={'nose':(0.25,0.135),'neck':(0.32,0.25),'Rsho':(0.29,0.31),'Relb':(0.20,0.46),'Rwri':(0.14,0.61),
 'Lsho':(0.45,0.29),'Lelb':(0.47,0.44),'Lwri':(0.44,0.56),'Rhip':(0.34,0.64),'Rkne':(0.47,0.80),
 'Rank':(0.60,0.885),'Lhip':(0.42,0.63),'Lkne':(0.52,0.81),'Lank':(0.64,0.89),
 'Reye':(0.235,0.12),'Leye':(0.285,0.118),'Rear':(0.215,0.14),'Lear':(0.31,0.132)}
ORDER=['nose','neck','Rsho','Relb','Rwri','Lsho','Lelb','Lwri','Rhip','Rkne','Rank','Lhip','Lkne','Lank','Reye','Leye','Rear','Lear']
WEIGHT={'nose':1,'neck':1,'Rsho':1,'Lsho':1,'Rhip':1,'Lhip':1,'Reye':1,'Leye':1,'Rear':1,'Lear':1,
        'Relb':0.5,'Lelb':0.5,'Rkne':0.4,'Lkne':0.4,'Rwri':0.0,'Lwri':0.0,'Rank':0.0,'Lank':0.0}
def fpose(t):
    d=a.amp*(0.5-0.5*math.cos(2*math.pi*a.bounces*t))
    return PoseResult(BodyResult([Keypoint(KP[n][0],KP[n][1]-d*WEIGHT[n],1.0,i) for i,n in enumerate(ORDER)],1.0,18),None,None,None)

print("[vace14b] building skeleton seq...",flush=True)
control=[Image.fromarray(draw_poses([fpose(i/(N-1))],H,W,draw_body=True,draw_hand=False,draw_face=False)) for i in range(N)]
mask=[Image.new("L",(W,H),255)]*N
ref=Image.open('output/test/9_2.png').convert('RGB').resize((W,H))

print("[vace14b] loading 14B GGUF transformer...",flush=True)
tr=WanVACETransformer3DModel.from_single_file(GGUF,quantization_config=GGUFQuantizationConfig(compute_dtype=torch.bfloat16),
    config=CFG_REPO,subfolder="transformer",torch_dtype=torch.bfloat16)
print("[vace14b] building pipeline (reuse 1.3B umt5/vae)...",flush=True)
pipe=WanVACEPipeline.from_pretrained(COMP_REPO,transformer=tr,torch_dtype=torch.bfloat16)
# Official VACE scheduler + flow_shift (3.0 @480p, 5.0 @720p) -- the key quality setting.
fshift=a.flow_shift if a.flow_shift is not None else (5.0 if max(W,H)>=1024 else 3.0)
pipe.scheduler=UniPCMultistepScheduler.from_config(pipe.scheduler.config, flow_shift=fshift)
print(f"[vace14b] UniPC scheduler, flow_shift={fshift}",flush=True)
if a.lora and a.lora_scale>0:
    import os
    if not os.path.exists(a.lora): raise FileNotFoundError(a.lora)
    try:
        pipe.load_lora_weights(a.lora, adapter_name="anime")
        pipe.set_adapters("anime",[a.lora_scale])
        print(f"[vace14b] anti-realistic LoRA @ {a.lora_scale}",flush=True)
    except Exception as e:
        print(f"[vace14b] LoRA load FAILED ({type(e).__name__}: {e}); continuing WITHOUT lora",flush=True)
# sequential_cpu_offload is INCOMPATIBLE with GGUF (accelerate -> meta device drops quant_type ->
# KeyError). So use model_cpu_offload (GGUF-safe) and keep activations small (fewer frames / lower
# res) so transformer(11.6GB)+activations fit 16GB without spilling to shared system RAM.
pipe.enable_model_cpu_offload()

NEG=("realistic, photorealistic, photograph, photo, 3d render, real person, realistic skin, "
     "live action, film still, blurry, distorted, deformed, extra limbs, bad anatomy")
print("[vace14b] generating...",flush=True)
out=pipe(prompt="anime, 2D cel-shaded anime illustration, anime girl on a yoga mat, clean anime lineart, smooth natural motion, best quality",
    negative_prompt=NEG, video=control, mask=mask, reference_images=[ref],
    height=H,width=W,num_frames=N,num_inference_steps=a.steps,guidance_scale=a.cfg,
    generator=torch.Generator().manual_seed(a.seed)).frames[0]
export_to_video(out,a.out,fps=16)
print(f"[vace14b] wrote {a.out}",flush=True)
