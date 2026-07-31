import os

os.environ.setdefault("HF_HOME","D:/ai-music/hf-cache")
os.environ.setdefault("HF_HUB_CACHE","D:/ai-music/hf-cache/hub")
import torch
from diffusers import DPMSolverMultistepScheduler, StableDiffusionXLPipeline
from PIL import Image
from safetensors.torch import load_file

OUT="output/lora_girl2/scen_sweep"; os.makedirs(OUT,exist_ok=True)
LORA="D:/ai-music/lora/bwtgirl/bwtgirl.safetensors"
pipe=StableDiffusionXLPipeline.from_pretrained("stablediffusionapi/wai-nsfw-illustrious-sdxl",torch_dtype=torch.float16,use_safetensors=True).to("cuda")
pipe.scheduler=DPMSolverMultistepScheduler.from_config(pipe.scheduler.config,use_karras_sigmas=True)
sd=load_file(LORA); unet_sd={k:v for k,v in sd.items() if k.startswith("lora_unet")}
pipe.load_lora_weights(unet_sd,adapter_name="bwt")
QP="masterpiece, best quality, very aesthetic, absurdres, soft natural lighting, "
NEG="overexposed, blown out highlights, high key, washed out, bright, child, loli, underage, baby face, chibi, multicolored hair, colored hair streaks, six pack, defined abs, muscular, lowres, bad anatomy, worst quality"
scenes=[
 ("beach","bwtgirl, 1girl, solo, summer bikini, tropical beach, holding a drink, looking at viewer, smile, detailed face"),
 ("autumn","bwtgirl, 1girl, solo, cozy knit sweater, autumn park with fallen leaves, sitting on bench, gentle smile, detailed face"),
 ("gym","bwtgirl, 1girl, solo, sports bra and shorts, gym, lifting dumbbell, dynamic pose, detailed face"),
 ("gala","bwtgirl, 1girl, solo, elegant evening gown, red carpet event, confident pose, detailed face"),
 ("rain","bwtgirl, 1girl, solo, raincoat, holding umbrella, rainy city street at night, reflections, detailed face"),
 ("home","bwtgirl, 1girl, solo, oversized hoodie, glasses, reading a book on a couch at home, cozy, detailed face"),
 ("festival","bwtgirl, 1girl, solo, traditional yukata, summer festival at night, paper lanterns, holding fan, detailed face"),
 ("library","bwtgirl, 1girl, solo, white blouse and skirt, library, holding books, soft smile, detailed face"),
 ("hike","bwtgirl, 1girl, solo, hiking outfit, backpack, mountain trail, scenic view, detailed face"),
 ("club","bwtgirl, 1girl, solo, black party dress, neon nightclub, holding a cocktail, looking at viewer, detailed face"),
]
scales=[round(1.49+0.01*i,2) for i in range(12)]
for scale in scales:
    pipe.set_adapters(["bwt"],adapter_weights=[scale]); tag=f"s{round(scale*100):03d}"; imgs=[]
    for i,(name,p) in enumerate(scenes):
        g=torch.Generator(device="cuda").manual_seed(1000+i*37)
        im=pipe(prompt=QP+p,negative_prompt=NEG,width=1024,height=1024,num_inference_steps=50,guidance_scale=7.0,generator=g).images[0]
        im.save(os.path.join(OUT,f"{tag}_{i+1:02d}_{name}.png")); imgs.append(im); print("WROTE",tag,name)
    CELL=300;COLS=5;ROWS=2; sheet=Image.new("RGB",(COLS*CELL,ROWS*CELL),(20,20,24))
    for idx,im in enumerate(imgs):
        r,c=divmod(idx,COLS); sheet.paste(im.resize((CELL,CELL)),(c*CELL,r*CELL))
    sheet.save(os.path.join(OUT,f"_grid_{tag}.png")); print("GRID",tag)
print("DONE")
