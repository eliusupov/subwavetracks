"""One-time: convert quanhaol/Wan2.2-TI2V-5B-Turbo (raw original-Wan `model.pt`, a 4-step
Self-Forcing distill of our TI2V-5B) into a diffusers `WanTransformer3DModel` in bf16, saved to
**D:** so animate_cover.py can load it in place of the base transformer for 4-step / no-CFG renders.

The .pt is the original-Wan `WanModel` state dict with a `model.` prefix (825 tensors). Conversion =
strip prefix → apply the official diffusers Wan→diffusers key rename (SPECIAL_KEYS is empty for the
plain transformer, so no tensor reshaping) → load_state_dict into WanTransformer3DModel → save bf16.

RAM-safe: mmap the source and cast each tensor to bf16 incrementally (peak ~bf16 result, not 2×33GB),
so it won't swap to the C: pagefile.

    D:/ai-music/.venv/Scripts/python.exe src/music_channel/convert_wan_turbo.py
"""
import glob
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from music_channel import cache_env  # noqa: E402, F401, I001  pin caches/temp to NVMe (import first, before torch/diffusers below -- isort would merge/reorder this into the block after them)

import torch  # noqa: E402
from accelerate import init_empty_weights  # noqa: E402
from diffusers import WanTransformer3DModel  # noqa: E402

OUT = Path(r"D:\ai-music\wan-turbo\transformer")

# Exact diffusers config of the base Wan2.2-TI2V-5B transformer (same architecture as the distill).
DIFFUSERS_CONFIG = {
    "_class_name": "WanTransformer3DModel",
    "added_kv_proj_dim": None, "attention_head_dim": 128, "cross_attn_norm": True,
    "eps": 1e-06, "ffn_dim": 14336, "freq_dim": 256, "image_dim": None, "in_channels": 48,
    "num_attention_heads": 24, "num_layers": 30, "out_channels": 48, "patch_size": [1, 2, 2],
    "pos_embed_seq_len": None, "qk_norm": "rms_norm_across_heads", "rope_max_seq_len": 1024,
    "text_dim": 4096,
}

# Official diffusers Wan->diffusers transformer key map (TRANSFORMER_KEYS_RENAME_DICT). Applied as
# sequential str.replace per key, in this order (the norm2/3 swap relies on order).
RENAME = {
    "time_embedding.0": "condition_embedder.time_embedder.linear_1",
    "time_embedding.2": "condition_embedder.time_embedder.linear_2",
    "text_embedding.0": "condition_embedder.text_embedder.linear_1",
    "text_embedding.2": "condition_embedder.text_embedder.linear_2",
    "time_projection.1": "condition_embedder.time_proj",
    "head.modulation": "scale_shift_table",
    "head.head": "proj_out",
    "modulation": "scale_shift_table",
    "ffn.0": "ffn.net.0.proj",
    "ffn.2": "ffn.net.2",
    "norm2": "norm__placeholder",
    "norm3": "norm2",
    "norm__placeholder": "norm3",
    "img_emb.proj.0": "condition_embedder.image_embedder.norm1",
    "img_emb.proj.1": "condition_embedder.image_embedder.ff.net.0.proj",
    "img_emb.proj.3": "condition_embedder.image_embedder.ff.net.2",
    "img_emb.proj.4": "condition_embedder.image_embedder.norm2",
    "img_emb.emb_pos": "condition_embedder.image_embedder.pos_embed",
    "self_attn.q": "attn1.to_q",
    "self_attn.k": "attn1.to_k",
    "self_attn.v": "attn1.to_v",
    "self_attn.o": "attn1.to_out.0",
    "self_attn.norm_q": "attn1.norm_q",
    "self_attn.norm_k": "attn1.norm_k",
    "cross_attn.q": "attn2.to_q",
    "cross_attn.k": "attn2.to_k",
    "cross_attn.v": "attn2.to_v",
    "cross_attn.o": "attn2.to_out.0",
    "cross_attn.norm_q": "attn2.norm_q",
    "cross_attn.norm_k": "attn2.norm_k",
    "attn2.to_k_img": "attn2.add_k_proj",
    "attn2.to_v_img": "attn2.add_v_proj",
    "attn2.norm_k_img": "attn2.norm_added_k",
}


def main() -> None:
    if (OUT / "config.json").exists():
        print(f"[convert_turbo] already present: {OUT}")
        return
    snap = glob.glob(r"D:\ai-music\hf-cache\hub\models--quanhaol--Wan2.2-TI2V-5B-Turbo\snapshots\*")[0]
    pt = os.path.realpath(os.path.join(snap, "model.pt"))
    print(f"[convert_turbo] loading {pt} (mmap)...", flush=True)
    sd = torch.load(pt, map_location="cpu", mmap=True, weights_only=False)

    print("[convert_turbo] renaming + casting to bf16 (incremental)...", flush=True)
    new = {}
    for k in list(sd.keys()):
        t = sd[k]
        if not hasattr(t, "shape"):
            continue
        nk = k[len("model."):] if k.startswith("model.") else k
        # the distill was trained with FSDP / checkpointing / compile -> strip wrapper infixes
        for wrap in ("_fsdp_wrapped_module.", "_checkpoint_wrapped_module.", "_orig_mod."):
            nk = nk.replace(wrap, "")
        for a, b in RENAME.items():
            nk = nk.replace(a, b)
        new[nk] = t.to(torch.bfloat16)
        sd[k] = None  # drop the mmap reference as we go

    print(f"[convert_turbo] {len(new)} tensors. Building model + loading...", flush=True)
    with init_empty_weights():
        model = WanTransformer3DModel.from_config(DIFFUSERS_CONFIG)
    missing, unexpected = model.load_state_dict(new, strict=False, assign=True)
    print(f"[convert_turbo] missing={len(missing)} unexpected={len(unexpected)}")
    if missing:
        print("  missing[:8]:", missing[:8])
    if unexpected:
        print("  unexpected[:8]:", unexpected[:8])
    # any meta tensors left = a key that didn't get filled -> conversion bug
    metas = [n for n, p in model.named_parameters() if p.is_meta]
    print(f"[convert_turbo] meta (unfilled) params: {len(metas)}", metas[:5])
    if metas:
        print("[convert_turbo] ABORT: unfilled params -> rename map mismatch, NOT saving")
        return

    OUT.parent.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(OUT)
    print(f"Wrote {OUT}", flush=True)


if __name__ == "__main__":
    main()
