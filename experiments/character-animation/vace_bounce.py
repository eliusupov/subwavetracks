"""PROTOTYPE — pose-driven bounce via Wan VACE 1.3B + hand-authored skeleton.
Animate a hand-authored seated skeleton into a bounce, drive Mira (reference image) with it."""
import sys; sys.path.insert(0,'src/music_channel')
import music_channel.cache_env  # noqa
import math, numpy as np, torch
from controlnet_aux.open_pose import Keypoint, BodyResult, PoseResult, draw_poses
from diffusers import WanVACEPipeline
from diffusers.utils import export_to_video
from PIL import Image

MODEL="Wan-AI/Wan2.1-VACE-1.3B-diffusers"
W,H = 480,832          # vertical, /16
N  = 49                # frames (~3s @16fps)
A  = 0.06              # bounce amplitude (normalized up-displacement)
NB = 2                 # number of bounces over the clip

# hand-authored seated pose (normalized), her right arm planted (screen-left).
KP={'nose':(0.25,0.135),'neck':(0.32,0.25),'Rsho':(0.29,0.31),'Relb':(0.20,0.46),'Rwri':(0.14,0.61),
 'Lsho':(0.45,0.29),'Lelb':(0.47,0.44),'Lwri':(0.44,0.56),'Rhip':(0.34,0.64),'Rkne':(0.47,0.80),
 'Rank':(0.60,0.885),'Lhip':(0.42,0.63),'Lkne':(0.52,0.81),'Lank':(0.64,0.89),
 'Reye':(0.235,0.12),'Leye':(0.285,0.118),'Rear':(0.215,0.14),'Lear':(0.31,0.132)}
ORDER=['nose','neck','Rsho','Relb','Rwri','Lsho','Lelb','Lwri','Rhip','Rkne','Rank','Lhip','Lkne','Lank','Reye','Leye','Rear','Lear']
# vertical weight per joint: planted hands/feet fixed, upper body full, joints between partial
WEIGHT={'nose':1,'neck':1,'Rsho':1,'Lsho':1,'Rhip':1,'Lhip':1,'Reye':1,'Leye':1,'Rear':1,'Lear':1,
        'Relb':0.5,'Lelb':0.5,'Rkne':0.4,'Lkne':0.4,'Rwri':0.0,'Lwri':0.0,'Rank':0.0,'Lank':0.0}

def frame_pose(t):
    delta = A*(0.5-0.5*math.cos(2*math.pi*NB*t))   # 0 -> up -> 0, NB cycles
    kps=[]
    for i,n in enumerate(ORDER):
        x,y=KP[n]; y=y-delta*WEIGHT[n]
        kps.append(Keypoint(x,y,1.0,i))
    return PoseResult(BodyResult(kps,1.0,18),None,None,None)

print("[vace] building bounce skeleton sequence...",flush=True)
control=[Image.fromarray(draw_poses([frame_pose(i/(N-1))],H,W,draw_body=True,draw_hand=False,draw_face=False)) for i in range(N)]
control[0].save('D:/ai-music/yt-workspace/_scratch/ctrl_f0.png')
control[N//2].save('D:/ai-music/yt-workspace/_scratch/ctrl_mid.png')
mask=[Image.new("L",(W,H),255)]*N                  # white = generate everything (pose-guided)
ref=Image.open('output/test/9_2.png').convert('RGB').resize((W,H))

print("[vace] loading VACE 1.3B...",flush=True)
pipe=WanVACEPipeline.from_pretrained(MODEL,torch_dtype=torch.bfloat16)
pipe.enable_model_cpu_offload()

print("[vace] generating...",flush=True)
out=pipe(prompt="anime girl on a yoga mat, smooth natural motion, best quality",
         negative_prompt="blurry, distorted, deformed, extra limbs, bad anatomy",
         video=control, mask=mask, reference_images=[ref],
         height=H,width=W,num_frames=N,num_inference_steps=25,guidance_scale=5.0,
         generator=torch.Generator().manual_seed(42)).frames[0]
export_to_video(out,'output/test/mira_vace_bounce.mp4',fps=16)
print("[vace] wrote output/test/mira_vace_bounce.mp4",flush=True)
