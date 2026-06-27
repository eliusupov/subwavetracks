"""Wan 2.2 Animate (MOVE mode) via ComfyUI API: drive Mira (reference image) with a video's motion.
Raw driving video -> DWPreprocessor (pose) -> WanAnimateToVideo retargets internally onto Mira +
clip_vision identity. No hand-built FK, no masking. Optional face_video for expression (off here)."""
import json, time, shutil, urllib.request, os, glob, random
SRV="http://127.0.0.1:8188"; COMFY=r"D:\ai-music\ComfyUI"
REF_SRC=r"C:\Users\elius\Documents\projects\youtube-music-channel\output\test\1.png"
DRIVER=r"D:/ai-music/yt-workspace/output/test/8111782-hd_1080_1920_30fps.mp4"
W,H,N = 480,832,49           # mult-of-16, safe-fit first; bump to 704x1280 once it runs
STEPS,CFG = 20,5.0
SEED = random.randint(0,2**31-1)
POS=("anime, 2D cel-shaded anime illustration, clean anime lineart, an anime girl dancing, "
     "smooth lively full-body dance, natural motion, her eyes stay open, clean correct anatomy, "
     "perfect hands, sharp and stable, static locked-off camera, fixed framing, background still")
NEG=("realistic, photorealistic, photograph, 3d render, blurry, distorted anatomy, deformed, "
     "extra limbs, extra fingers, jumbled hands, mangled hands, bad anatomy, camera movement, zoom")

os.makedirs(os.path.join(COMFY,"input"),exist_ok=True)
shutil.copy(REF_SRC, os.path.join(COMFY,"input","mira_ref.png"))

wf={
 "1":{"class_type":"UnetLoaderGGUF","inputs":{"unet_name":"Wan2.2-Animate-14B-Q4_K_M.gguf"}},
 "2":{"class_type":"CLIPLoader","inputs":{"clip_name":"umt5_xxl_fp8_e4m3fn_scaled.safetensors","type":"wan"}},
 "3":{"class_type":"VAELoader","inputs":{"vae_name":"wan_2.1_vae.safetensors"}},
 "4":{"class_type":"CLIPVisionLoader","inputs":{"clip_name":"clip_vision_h.safetensors"}},
 "5":{"class_type":"LoadImage","inputs":{"image":"mira_ref.png"}},
 "6":{"class_type":"CLIPVisionEncode","inputs":{"clip_vision":["4",0],"image":["5",0],"crop":"center"}},
 "7":{"class_type":"VHS_LoadVideoPath","inputs":{"video":DRIVER,"force_rate":16,"custom_width":W,"custom_height":H,
       "frame_load_cap":N,"skip_first_frames":0,"select_every_nth":1}},
 "8":{"class_type":"DWPreprocessor","inputs":{"image":["7",0],"detect_hand":"enable","detect_body":"enable",
       "detect_face":"enable","resolution":512,"bbox_detector":"yolox_l.onnx","pose_estimator":"dw-ll_ucoco_384.onnx"}},
 "9":{"class_type":"CLIPTextEncode","inputs":{"clip":["2",0],"text":POS}},
 "10":{"class_type":"CLIPTextEncode","inputs":{"clip":["2",0],"text":NEG}},
 "11":{"class_type":"WanAnimateToVideo","inputs":{"positive":["9",0],"negative":["10",0],"vae":["3",0],
        "width":W,"height":H,"length":N,"batch_size":1,"continue_motion_max_frames":5,"video_frame_offset":0,
        "clip_vision_output":["6",0],"reference_image":["5",0],"pose_video":["8",0]}},
 "12":{"class_type":"KSampler","inputs":{"model":["1",0],"positive":["11",0],"negative":["11",1],"latent_image":["11",2],
        "seed":SEED,"steps":STEPS,"cfg":CFG,"sampler_name":"uni_pc","scheduler":"simple","denoise":1.0}},
 "13":{"class_type":"VAEDecode","inputs":{"samples":["12",0],"vae":["3",0]}},
 "14":{"class_type":"VHS_VideoCombine","inputs":{"images":["13",0],"frame_rate":16,"loop_count":0,
        "filename_prefix":"mira_anim","format":"video/h264-mp4","pingpong":False,"save_output":True}},
}
def post(path,data):
    try:
        r=urllib.request.urlopen(urllib.request.Request(SRV+path,data=json.dumps(data).encode(),
            headers={"Content-Type":"application/json"}),timeout=30); return json.loads(r.read())
    except urllib.error.HTTPError as e:
        print("[anim] HTTP",e.code,"BODY:",e.read().decode()[:1500],flush=True); raise
print(f"[anim] submitting Wan-Animate... SEED={SEED}",flush=True)
pid=post("/prompt",{"prompt":wf})["prompt_id"]; print("[anim] prompt_id",pid,flush=True)
t0=time.time()
while True:
    time.sleep(5)
    try: h=json.loads(urllib.request.urlopen(SRV+f"/history/{pid}",timeout=30).read())
    except Exception: h={}
    if pid in h: print("[anim] done; status:",h[pid].get("status",{}).get("status_str"),flush=True); break
    if time.time()-t0>1800: print("[anim] TIMEOUT"); break
    print(f"[anim] ... {time.time()-t0:.0f}s",flush=True)
outs=sorted(glob.glob(os.path.join(COMFY,"output","mira_anim*.mp4")),key=os.path.getmtime)
print("[anim] OUTPUT:", outs[-1] if outs else "none",flush=True)
