"""Submit a Wan 2.2 5B Fun-Control pose-driven bounce to the local ComfyUI server (headless API).
ref_image = 9_2.png (Mira), control_video = hand-authored bounce skeleton mp4."""
import json, time, shutil, urllib.request, os, sys, glob, random

SRV="http://127.0.0.1:8188"
COMFY=r"D:\ai-music\ComfyUI"
REF_SRC=r"C:\Users\elius\Documents\projects\youtube-music-channel\output\test\1.png"
CTRL=r"D:/ai-music/yt-workspace/_scratch/ctrl_transfer.mp4"
W,H,N = 704,1280,49
STEPS,CFG = 30,5.0
SEED = random.randint(0, 2**31-1)   # seedless: fresh random each run
POS=("anime, 2D cel-shaded anime illustration, clean anime lineart, an anime girl dancing with her body, hips and legs, her arms relaxed and steady at her sides, her hands stay still and natural, smooth lively dance, her soft breasts bounce with the motion, her eyes stay open, clean correct anatomy, perfect hands, sharp and stable, static locked-off camera, fixed framing, background still")
NEG=("realistic, photorealistic, photograph, 3d render, blurry, distorted anatomy, deformed, "
     "deformed body, melting, warping, extra limbs, extra fingers, mutated, bad anatomy, "
     "blinking, eyes closed, jumbled hands, deformed hands, extra fingers, fused fingers, mangled hands, stretched arm, elongated arm, changing arm length, "
     "camera movement, camera shake, camera pan, zoom, tilt, rotating frame, rotating image, moving camera, moving background, dutch angle, "
     "stiff, rigid, frozen")

# stage the reference image into ComfyUI/input
os.makedirs(os.path.join(COMFY,"input"),exist_ok=True)
shutil.copy(REF_SRC, os.path.join(COMFY,"input","mira_ref.png"))

wf={
 "1":{"class_type":"UnetLoaderGGUF","inputs":{"unet_name":"Wan2.2-Fun-5B-Control-Q8_0.gguf"}},
 "2":{"class_type":"CLIPLoader","inputs":{"clip_name":"umt5_xxl_fp8_e4m3fn_scaled.safetensors","type":"wan"}},
 "3":{"class_type":"VAELoader","inputs":{"vae_name":"Wan2.2_VAE.safetensors"}},
 "4":{"class_type":"CLIPTextEncode","inputs":{"clip":["2",0],"text":POS}},
 "5":{"class_type":"CLIPTextEncode","inputs":{"clip":["2",0],"text":NEG}},
 "6":{"class_type":"LoadImage","inputs":{"image":"mira_ref.png"}},
 "7":{"class_type":"VHS_LoadVideoPath","inputs":{"video":CTRL,"force_rate":16,"custom_width":W,"custom_height":H,
       "frame_load_cap":N,"skip_first_frames":0,"select_every_nth":1}},
 "8":{"class_type":"Wan22FunControlToVideo","inputs":{"positive":["4",0],"negative":["5",0],"vae":["3",0],
       "width":W,"height":H,"length":N,"batch_size":1,"ref_image":["6",0],"control_video":["7",0]}},
 "9":{"class_type":"KSampler","inputs":{"model":["1",0],"positive":["8",0],"negative":["8",1],"latent_image":["8",2],
       "seed":SEED,"steps":STEPS,"cfg":CFG,"sampler_name":"uni_pc","scheduler":"simple","denoise":1.0}},
 "10":{"class_type":"VAEDecode","inputs":{"samples":["9",0],"vae":["3",0]}},
 "11":{"class_type":"VHS_VideoCombine","inputs":{"images":["10",0],"frame_rate":16,"loop_count":0,
       "filename_prefix":"mira_fun","format":"video/h264-mp4","pingpong":False,"save_output":True}},
}

def post(path,data):
    try:
        r=urllib.request.urlopen(urllib.request.Request(SRV+path,data=json.dumps(data).encode(),
            headers={"Content-Type":"application/json"}),timeout=30)
        return json.loads(r.read())
    except urllib.error.HTTPError as e:
        print("[fun] HTTP",e.code,"BODY:",e.read().decode()[:2000],flush=True); raise

print(f"[fun] submitting workflow... SEED={SEED}",flush=True)
res=post("/prompt",{"prompt":wf})
pid=res["prompt_id"]; print("[fun] prompt_id",pid,flush=True)
# poll history
t0=time.time()
while True:
    time.sleep(5)
    try:
        h=json.loads(urllib.request.urlopen(SRV+f"/history/{pid}",timeout=30).read())
    except Exception: h={}
    if pid in h:
        st=h[pid].get("status",{})
        print("[fun] done; status:",st.get("status_str"),flush=True)
        break
    if time.time()-t0>1800: print("[fun] TIMEOUT"); break
    print(f"[fun] ... {time.time()-t0:.0f}s",flush=True)
# locate newest output
outs=sorted(glob.glob(os.path.join(COMFY,"output","mira_fun*.mp4")),key=os.path.getmtime)
print("[fun] OUTPUT:", outs[-1] if outs else "none found",flush=True)
