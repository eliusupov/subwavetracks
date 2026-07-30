"""One-time: convert Wan 2.2 TI2V-5B's fp32 transformer to bf16 on disk (RAM-safe).

The repo ships the transformer in fp32 (~19 GB). Loading+casting all of that on every
run spikes system RAM past free and Windows swaps to the C: pagefile -> whole-PC freeze
(34 GB RAM, ~27 GB free here). bf16 is the precision Wan actually runs inference in, so
this is lossless for our use; we just pay the conversion once and load ~10 GB thereafter.

Only the transformer is converted -- the text encoder is already bf16 on disk and the VAE
stays fp32 (Wan's VAE produces NaN/black frames in fp16). Done as a single component so RAM
peak is just the transformer (~19 GB < free RAM), never the whole 33 GB pipeline at once.

    D:/ai-music/.venv/Scripts/python.exe src/music_channel/convert_wan_bf16.py

Writes D:\\ai-music\\wan-bf16\\transformer; animate_cover.py loads from there if present.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from music_channel import cache_env  # noqa: E402, F401, I001  pin caches/temp to NVMe (import first, before torch/diffusers below -- isort would merge/reorder this into the block after them)

import torch  # noqa: E402
from diffusers import WanTransformer3DModel  # noqa: E402

MODEL = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
OUT = Path(r"D:\ai-music\wan-bf16\transformer")


def main() -> None:
    if (OUT / "config.json").exists():
        print(f"[convert] already present: {OUT} -- nothing to do")
        return
    print("[convert] loading transformer (fp32 -> bf16, ~19 GB read)...", flush=True)
    transformer = WanTransformer3DModel.from_pretrained(
        MODEL, subfolder="transformer", torch_dtype=torch.bfloat16)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    print(f"[convert] saving bf16 transformer -> {OUT}", flush=True)
    transformer.save_pretrained(OUT)
    print(f"Wrote {OUT}", flush=True)


if __name__ == "__main__":
    main()
