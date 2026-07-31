import os

os.environ.setdefault("HF_HOME","D:/ai-music/hf-cache")
os.environ.setdefault("HF_HUB_CACHE","D:/ai-music/hf-cache/hub")
import torch
from diffusers import DPMSolverMultistepScheduler, StableDiffusionXLPipeline
from PIL import Image, ImageDraw, ImageFont
from safetensors.torch import load_file

OUT="output/lora_girl2/sweep6"; os.makedirs(OUT,exist_ok=True)
LORA="D:/ai-music/lora/bwtgirl/bwtgirl.safetensors"
pipe=StableDiffusionXLPipeline.from_pretrained("stablediffusionapi/wai-nsfw-illustrious-sdxl",torch_dtype=torch.float16,use_safetensors=True).to("cuda")
pipe.scheduler=DPMSolverMultistepScheduler.from_config(pipe.scheduler.config,use_karras_sigmas=True)
sd=load_file(LORA); unet_sd={k:v for k,v in sd.items() if k.startswith("lora_unet")}
pipe.load_lora_weights(unet_sd,adapter_name="bwt")
QP="masterpiece, best quality, very aesthetic, absurdres, soft natural lighting, "
NEG="overexposed, blown out highlights, high key, washed out, bright, child, loli, underage, baby face, chibi, multicolored hair, colored hair streaks, six pack, defined abs, muscular, lowres, bad anatomy, worst quality"
scales=[round(1.49+0.01*i,2) for i in range(12)]
probes=[("face",1111,"bwtgirl, 1girl, solo, portrait, close-up, face focus, looking at viewer, gentle smile, detailed face"),
        ("fullbody",2222,"bwtgirl, 1girl, solo, full body, casual sundress, standing, looking at viewer, park, detailed face"),
        ("kimono",3333,"bwtgirl, 1girl, solo, red kimono, cherry blossom park, standing, looking at viewer, detailed face"),
        ("cyber",4444,"bwtgirl, 1girl, solo, leather jacket, cyberpunk neon city street at night, looking at viewer, detailed face"),
        ("profile",5555,"bwtgirl, 1girl, solo, from side, profile view, denim jacket, city street, looking away, detailed face")]
imgs={}
for scale in scales:
    pipe.set_adapters(["bwt"],adapter_weights=[scale]); tag=f"s{round(scale*100):03d}"
    for pname,seed,p in probes:
        g=torch.Generator(device="cuda").manual_seed(seed)
        im=pipe(prompt=QP+p,negative_prompt=NEG,width=1024,height=1024,num_inference_steps=50,guidance_scale=7.0,generator=g).images[0]
        im.save(os.path.join(OUT,f"{tag}_{pname}.png")); imgs[(scale,pname)]=im; print("WROTE",tag,pname)
CELL=240; LAB=110; HDR=50
try: font=ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf",22); fs=ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf",18)
except Exception: font=ImageFont.load_default(); fs=font
W=LAB+CELL*len(scales); H=HDR+CELL*len(probes)
sheet=Image.new("RGB",(W,H),(20,20,24)); d=ImageDraw.Draw(sheet)
for ci,sc in enumerate(scales): d.text((LAB+ci*CELL+CELL//2-22,12),f"{sc:.2f}",font=font,fill=(255,230,120))
for ri,(pname,_,_) in enumerate(probes):
    d.text((6,HDR+ri*CELL+CELL//2-8),pname,font=fs,fill=(120,220,255))
    for ci,sc in enumerate(scales): sheet.paste(imgs[(sc,pname)].resize((CELL,CELL)),(LAB+ci*CELL,HDR+ri*CELL))
sheet.save(os.path.join(OUT,"_contact_sheet.png")); print("SWEEP DONE")
