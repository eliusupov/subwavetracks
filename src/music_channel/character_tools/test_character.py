import os

os.environ.setdefault("HF_HOME","D:/ai-music/hf-cache")
os.environ.setdefault("HF_HUB_CACHE","D:/ai-music/hf-cache/hub")
import torch
from diffusers import DPMSolverMultistepScheduler, StableDiffusionXLPipeline
from safetensors.torch import load_file

OUT="output/lora_girl2/test"; os.makedirs(OUT,exist_ok=True)
LORA="D:/ai-music/lora/bwtgirl/bwtgirl.safetensors"
SCALE=0.85
pipe=StableDiffusionXLPipeline.from_pretrained("stablediffusionapi/wai-nsfw-illustrious-sdxl",torch_dtype=torch.float16,use_safetensors=True).to("cuda")
pipe.scheduler=DPMSolverMultistepScheduler.from_config(pipe.scheduler.config,use_karras_sigmas=True)
sd=load_file(LORA)
unet_sd={k:v for k,v in sd.items() if k.startswith("lora_unet")}
print(f"lora keys total {len(sd)}, unet-only {len(unet_sd)}")
pipe.load_lora_weights(unet_sd,adapter_name="bwt"); pipe.set_adapters(["bwt"],adapter_weights=[SCALE])
QP="masterpiece, best quality, very aesthetic, absurdres, "
NEG="child, loli, underage, baby face, chibi, multicolored hair, colored hair streaks, six pack, defined abs, muscular, lowres, bad anatomy, worst quality"
tests=[
 ("t1_beach","bwtgirl, 1girl, solo, looking at viewer, white sundress, beach, ocean background, standing, soft smile"),
 ("t2_face","bwtgirl, 1girl, solo, portrait, close-up, face focus, looking at viewer, gentle smile"),
 ("t3_snow","bwtgirl, 1girl, solo, winter coat, scarf, snowy city street, walking, looking at viewer"),
 ("t4_office","bwtgirl, 1girl, solo, business suit, office, sitting at desk, looking at viewer"),
 ("t5_cafe","bwtgirl, 1girl, solo, casual hoodie, cafe, holding coffee cup, looking at viewer, smile"),
]
for name,p in tests:
    g=torch.Generator(device="cuda").manual_seed(12345)
    img=pipe(prompt=QP+p,negative_prompt=NEG,width=1024,height=1024,num_inference_steps=50,guidance_scale=8.0,generator=g).images[0]
    fp=os.path.join(OUT,f"{name}.png"); img.save(fp); print("WROTE",fp)
print("DONE scale",SCALE)
