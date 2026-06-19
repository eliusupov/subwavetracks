"""Standalone WAI img2img test — processes all images in a folder.
Usage: python test_wai_img2img.py <input_dir> [output_dir] [strength]
"""
import sys
import torch
from pathlib import Path
from PIL import Image
from diffusers import StableDiffusionXLImg2ImgPipeline

input_dir   = Path(sys.argv[1])
output_dir  = Path(sys.argv[2]) if len(sys.argv) > 2 else input_dir
strength    = float(sys.argv[3]) if len(sys.argv) > 3 else 0.6
seed        = 42

prompt = (
    "fit athletic anime girl in stiletto heels, toned abs, dynamic pose, "
    "1girl, masterpiece, best quality"
)
negative = (
    "lowres, bad anatomy, bad hands, missing fingers, extra fingers, "
    "blurry, low quality, watermark, text, soft body, chubby"
)

inputs = sorted(p for p in input_dir.iterdir()
                if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"})
if not inputs:
    print(f"No images found in {input_dir}")
    sys.exit(1)

output_dir.mkdir(parents=True, exist_ok=True)
print(f"Found {len(inputs)} images  strength={strength}  seed={seed}")

print("Loading WAI model...")
pipe = StableDiffusionXLImg2ImgPipeline.from_pretrained(
    "stablediffusionapi/wai-nsfw-illustrious-sdxl",
    torch_dtype=torch.float16,
    use_safetensors=True,
).to("cuda")
pipe.enable_vae_tiling()

for i, img_path in enumerate(inputs, 1):
    init = Image.open(img_path).convert("RGB")
    out_path = output_dir / f"{img_path.stem}_wai{img_path.suffix}"
    print(f"[{i}/{len(inputs)}] {img_path.name}  {init.width}x{init.height} -> {out_path.name}")

    gen = torch.Generator(device="cuda").manual_seed(seed)
    result = pipe(
        prompt=prompt,
        image=init,
        strength=strength,
        negative_prompt=negative,
        generator=gen,
    ).images[0]

    result.save(out_path)
    torch.cuda.empty_cache()

print(f"\nDone. Results in {output_dir}")
