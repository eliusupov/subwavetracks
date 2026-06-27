"""Animate Mira's DWPose-DETECTED pose into a bounce -> OpenPose control mp4 for Fun Control.
Start pose = detected_kp.json (auto-detected from 9_2.png, NOT hand-authored). Right arm is the
planted pivot (detected); left arm occluded->skipped. Bounce = easing + 2-bone IK on the pivot arm."""
import sys, json, math, argparse
sys.path.insert(0,'src/music_channel')
import music_channel.cache_env  # noqa
import numpy as np
from controlnet_aux.open_pose import Keypoint, BodyResult, PoseResult, draw_poses
import imageio.v2 as imageio

ap=argparse.ArgumentParser()
ap.add_argument("--w",type=int,default=480); ap.add_argument("--h",type=int,default=832)
ap.add_argument("--frames",type=int,default=49); ap.add_argument("--fps",type=int,default=16)
ap.add_argument("--amp",type=float,default=0.13); ap.add_argument("--bounces",type=float,default=2.0)
ap.add_argument("--depress",type=float,default=0.4,help="shoulder depression: shoulders rise (1-d)*body = lat pull-down")
ap.add_argument("--out",default="D:/ai-music/yt-workspace/_scratch/ctrl_bounce.mp4")
a=ap.parse_args(); W,H,N=a.w,a.h,a.frames
SRCW,SRCH=1080,1920   # source image dims for normalizing detected px coords

ORDER=['nose','neck','Rsho','Relb','Rwri','Lsho','Lelb','Lwri','Rhip','Rkne','Rank','Lhip','Lkne','Lank','Reye','Leye','Rear','Lear']
raw=json.load(open('D:/ai-music/yt-workspace/_scratch/detected_kp.json'))
REST={}; PRESENT=set()
for n in ORDER:
    x,y,c=raw[n]
    if c>0.3: REST[n]=(x/SRCW, y/SRCH); PRESENT.add(n)
# LAT-DRIVEN PRESS (natural): she presses DOWN through planted hands -> lats engage -> body lifts.
# Head + body rise on the full curve, but the SHOULDERS DEPRESS (rise LESS = pulled down relative to
# the head, the lat action, no shrug). Arms straighten via IK = the visible downward press.
HEAD=[n for n in ['nose','neck','Reye','Leye','Rear','Lear'] if n in PRESENT]
SHOULDERS=[n for n in ['Rsho','Lsho'] if n in PRESENT]
HIPS=[n for n in ['Rhip','Lhip'] if n in PRESENT]
KNEES=[n for n in ['Rkne','Lkne'] if n in PRESENT]

def px(p): return np.array([p[0]*W, p[1]*H])
def nm(v): return (v[0]/W, v[1]/H)
# pivot arm = right (planted wrist detected). 2-bone IK keeps wrist fixed as shoulder rises.
HAS_RARM = all(k in PRESENT for k in ('Rsho','Relb','Rwri'))
if HAS_RARM:
    L1=float(np.linalg.norm(px(REST['Rsho'])-px(REST['Relb'])))
    L2=float(np.linalg.norm(px(REST['Relb'])-px(REST['Rwri'])))
def ik_elbow(S,Wp,l1,l2,bend):
    S=np.array(S,float); Wp=np.array(Wp,float); d=np.linalg.norm(Wp-S)
    d=min(d,l1+l2-1e-3); d=max(d,abs(l1-l2)+1e-3)
    ca=max(-1,min(1,(d*d+l1*l1-l2*l2)/(2*d*l1))); ang=math.acos(ca)
    dirv=(Wp-S)/(np.linalg.norm(Wp-S)+1e-9); base=math.atan2(dirv[1],dirv[0])
    th=base+bend*ang; return S+l1*np.array([math.cos(th),math.sin(th)])

def hprofile(t):
    ph=(t*a.bounces)%1.0
    if ph<0.32: u=ph/0.32; return 1-(1-u)**2      # ease-out push up
    if ph<0.42: return 1.0                          # float
    u=(ph-0.42)/0.58; return max(0.0,1-u*u)         # gravity fall

def frame(t):
    h=hprofile(t); dy=a.amp*h*H
    P={}
    for n in PRESENT:
        x,y=px(REST[n])
        if n in HEAD: y-=dy                      # head/body lift (full)
        elif n in SHOULDERS: y-=dy*(1-a.depress) # shoulders DEPRESS (lat pull-down, no shrug)
        elif n in HIPS: y-=dy*0.85               # hips lift off the mat
        elif n in KNEES: y-=dy*0.3               # legs follow a little
        P[n]=np.array([x,y])
    if HAS_RARM:
        P['Relb']=ik_elbow(P['Rsho'],P['Rwri'],L1,L2,bend=+1)
    kps=[Keypoint(*nm(P[n]),1.0,i) if n in PRESENT else None for i,n in enumerate(ORDER)]
    return PoseResult(BodyResult(kps,1.0,len(PRESENT)),None,None,None)

frames=[draw_poses([frame(i/(N-1))],H,W,draw_body=True,draw_hand=False,draw_face=False) for i in range(N)]
imageio.mimsave(a.out, frames, fps=a.fps, codec="libx264", quality=9)
print(f"wrote {a.out} from DETECTED pose ({len(PRESENT)}/18 kpts), amp={a.amp}")
