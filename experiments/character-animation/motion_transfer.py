"""Motion transfer with FK retargeting: extract a dance (DWPose) and rebuild it on MIRA's OWN bone
proportions (transfer only joint ANGLES, keep her limb lengths) -> no crunching/wrong dimensions.

Caches extracted driver poses + Mira pose to JSON so retarget tweaks re-run instantly (--cached)."""
import sys, os, json, math, argparse
sys.path.insert(0,'D:/ai-music/ComfyUI/custom_nodes/comfyui_controlnet_aux/src')
sys.path.insert(0,'src/music_channel')
import music_channel.cache_env  # noqa
import numpy as np
from controlnet_aux.open_pose import Keypoint, BodyResult, PoseResult, draw_poses
import imageio.v2 as imageio

ap=argparse.ArgumentParser()
ap.add_argument("--char", default="output/test/1.png")
ap.add_argument("--video", default="D:/ai-music/yt-workspace/output/test/8111782-hd_1080_1920_30fps.mp4")
ap.add_argument("--w",type=int,default=480); ap.add_argument("--h",type=int,default=832)
ap.add_argument("--frames",type=int,default=49); ap.add_argument("--fps",type=int,default=16)
ap.add_argument("--start",type=float,default=0.0); ap.add_argument("--dur",type=float,default=3.0)
ap.add_argument("--cached",action="store_true",help="reuse cached poses, skip DWPose extraction")
ap.add_argument("--arm-damp",type=float,default=1.0,help="0=arms fully dance, 1=arms held at Mira's rest (still hands, no jumble)")
ap.add_argument("--out",default="D:/ai-music/yt-workspace/_scratch/ctrl_transfer.mp4")
a=ap.parse_args(); W,H,N=a.w,a.h,a.frames
NAMES=['nose','neck','Rsho','Relb','Rwri','Lsho','Lelb','Lwri','Rhip','Rkne','Rank','Lhip','Lkne','Lank','Reye','Leye','Rear','Lear']
DKP='D:/ai-music/yt-workspace/_scratch/driver_poses.json'; MKP='D:/ai-music/yt-workspace/_scratch/mira_pose.json'

def parse_people(od, iw, ih):
    if not od.get("people"): return None
    bk=od["people"][0]["pose_keypoints_2d"]
    return {NAMES[i]:[bk[i*3]/iw, bk[i*3+1]/ih, bk[i*3+2]] for i in range(18)}

# ---- extraction (slow; cached) ----
if a.cached and os.path.exists(DKP) and os.path.exists(MKP):
    drv=json.load(open(DKP)); mira=json.load(open(MKP)); print("[mt] loaded cached poses",flush=True)
else:
    import cv2
    from PIL import Image
    from custom_controlnet_aux.dwpose import DwposeDetector
    det_nb=DwposeDetector.from_pretrained("yzd-v/DWPose","yzd-v/DWPose",det_filename=None,pose_filename="dw-ll_ucoco_384.onnx",torchscript_device="cpu")
    cim=Image.open(a.char).convert('RGB'); cw,ch=cim.size
    _,cmod=det_nb(cim,output_type="np",include_body=True,include_hand=False,include_face=False,image_and_json=True)
    mira=parse_people(cmod,cw,ch); json.dump(mira,open(MKP,'w'))
    det_b=DwposeDetector.from_pretrained("yzd-v/DWPose","yzd-v/DWPose",det_filename="yolox_l.onnx",pose_filename="dw-ll_ucoco_384.onnx",torchscript_device="cpu")
    cap=cv2.VideoCapture(a.video); fps=cap.get(cv2.CAP_PROP_FPS) or 30
    vw=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); vh=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    idxs=[int((a.start+a.dur*i/(N-1))*fps) for i in range(N)]; drv=[]
    for k,fi in enumerate(idxs):
        cap.set(cv2.CAP_PROP_POS_FRAMES, fi); ok,fr=cap.read()
        if not ok: drv.append(drv[-1] if drv else None); continue
        _,od=det_b(Image.fromarray(cv2.cvtColor(fr,cv2.COLOR_BGR2RGB)),output_type="np",include_body=True,include_hand=False,include_face=False,image_and_json=True)
        drv.append(parse_people(od,vw,vh))
        if k%10==0: print(f"[mt] driver {k}/{N}",flush=True)
    cap.release(); json.dump(drv,open(DKP,'w')); print("[mt] cached poses",flush=True)

# ---- FK retarget: keep MIRA's bone lengths, apply driver bone DIRECTIONS ----
# tree of (parent, child) from the neck hub; child inherits Mira's length, driver's direction.
TREE=[('neck','nose'),('nose','Reye'),('nose','Leye'),('Reye','Rear'),('Leye','Lear'),
      ('neck','Rsho'),('Rsho','Relb'),('Relb','Rwri'),('neck','Lsho'),('Lsho','Lelb'),('Lelb','Lwri'),
      ('neck','Rhip'),('Rhip','Rkne'),('Rkne','Rank'),('neck','Lhip'),('Lhip','Lkne'),('Lkne','Lank')]
ar=H/W  # aspect: work in pixel space so directions/lengths are isotropic
def topx(p): return np.array([p[0]*W, p[1]*H])
mira_px={n:topx(mira[n]) for n in NAMES if mira[n][2]>0.3}
# Mira bone lengths (px); fall back to driver-derived if missing
def mlen(par,ch,dpose):
    if par in mira_px and ch in mira_px: return np.linalg.norm(mira_px[ch]-mira_px[par])
    # fallback: median driver length for this bone, scaled by Mira torso/driver torso
    return None
NECK = mira_px.get('neck', np.array([0.5*W,0.4*H]))  # Mira's neck = fixed root (she stays in place)
# arm bones (held toward Mira's REST direction by --arm-damp so hands don't jumble)
ARM_BONES={('neck','Rsho'),('Rsho','Relb'),('Relb','Rwri'),('neck','Lsho'),('Lsho','Lelb'),('Lelb','Lwri')}
def rest_dir(par,ch):
    if par in mira_px and ch in mira_px:
        v=mira_px[ch]-mira_px[par]; n=np.linalg.norm(v)
        if n>1e-6: return v/n
    return None

def fk_frame(d):
    if d is None: return None
    P={'neck':NECK.copy()}
    for par,ch in TREE:
        if par not in P: continue
        dp=d.get(par); dc=d.get(ch)
        if not dp or not dc or dp[2]<0.3 or dc[2]<0.3:  # driver bone missing -> skip child
            continue
        dirv=np.array([dc[0]*W-dp[0]*W, dc[1]*H-dp[1]*H], float)
        nrm=np.linalg.norm(dirv)
        if nrm<1e-6: continue
        dirv/=nrm
        if (par,ch) in ARM_BONES and a.arm_damp>0:   # blend toward Mira's rest arm pose
            rd=rest_dir(par,ch)
            if rd is not None:
                dirv=(1-a.arm_damp)*dirv + a.arm_damp*rd
                n2=np.linalg.norm(dirv); dirv=dirv/n2 if n2>1e-6 else rd
        L=mlen(par,ch,d)
        if L is None: L=nrm
        P[ch]=P[par]+dirv*L
    kps=[Keypoint(P[n][0]/W,P[n][1]/H,1.0,i) if n in P else None for i,n in enumerate(NAMES)]
    return PoseResult(BodyResult(kps,1.0,len(P)),None,None,None)

print("[mt] FK retargeting (Mira proportions + dance angles) + rendering...",flush=True)
frames=[]
for d in drv:
    pose=fk_frame(d)
    if pose is None: frames.append(np.zeros((H,W,3),np.uint8)); continue
    frames.append(draw_poses([pose],H,W,draw_body=True,draw_hand=False,draw_face=False))
imageio.mimsave(a.out,frames,fps=a.fps,codec="libx264",quality=9)
print(f"[mt] wrote {a.out}  {W}x{H} x{N}f (FK retarget)",flush=True)
