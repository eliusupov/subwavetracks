set -e
export PYTHONUTF8=1
export PYTHONIOENCODING=utf-8
PY=D:/ai-music/.venv-sdtrain/Scripts/python.exe
BASE="D:/ai-music/hf-cache/hub/models--stablediffusionapi--wai-nsfw-illustrious-sdxl/snapshots/e950c83023ac6b0dc6e30cd8e2cf804121ad6b3a"
cd D:/ai-music/sd-scripts
"$PY" -m accelerate.commands.launch --num_processes=1 --num_machines=1 --mixed_precision=bf16 --dynamo_backend=no \
  sdxl_train_network.py \
  --pretrained_model_name_or_path="$BASE" \
  --train_data_dir="D:/ai-music/lora_girl2/train" \
  --output_dir="D:/ai-music/lora/bwtgirl" \
  --output_name="bwtgirl" \
  --resolution="1024,1024" \
  --enable_bucket --min_bucket_reso=512 --max_bucket_reso=1024 --bucket_reso_steps=64 \
  --network_module=networks.lora \
  --network_dim=32 --network_alpha=16 \
  --train_batch_size=2 \
  --max_train_epochs=8 \
  --learning_rate=1e-4 --unet_lr=1e-4 --text_encoder_lr=5e-5 \
  --optimizer_type=AdamW8bit \
  --lr_scheduler=cosine --lr_warmup_steps=0 \
  --mixed_precision=bf16 --save_precision=bf16 \
  --cache_latents --gradient_checkpointing --sdpa --no_half_vae \
  --caption_extension=".txt" \
  --save_every_n_epochs=2 --save_model_as=safetensors \
  --max_data_loader_n_workers=2 --seed=42
echo "=== TRAINING DONE ==="
