"""'Alive' slow stretch-back + head-tilt-back, driven from the DETECTED pose (0_0.png).
Rotation-based: upper body arches backward around the hip center; head tilts back extra around the
neck. Slow ease-in-out single stretch. Outputs an OpenPose control mp4 for Wan Fun Control."""
import sys, json, math, argparse
sys.path.insert(0,'src/music_channel')
import music_channel.cache_env  # noqa
import numpy as np
from controlnet_aux.open_pose import Keypoint, BodyResult, PoseResult, draw_poses
import imageio.v2 as imageio

ap=argparse.ArgumentParser()
ap.add_argument("--w",type=int,default=480); ap.add_argument("--h",type=int,default=832)
ap.add_argument("--frames",type=int,default=49); ap.add_argument("--fps",type=int,default=16)
ap.add_argument("--tilt",type=float,default=0.055,help="chin-up: nose/eyes rise, fraction of H (NO rotation)")
ap.add_argument("--lift",type=float,default=0.022,help="subtle chest lift (neck/shoulders), fraction of H")
ap.add_argument("--oneway",action="store_true",help="ease to stretched and hold (default: out-and-back)")
ap.add_argument("--out",default="D:/ai-music/yt-workspace/_scratch/ctrl_stretch.mp4")
ap.add_argument("--preview",action="store_true")
a=ap.parse_args(); W,H,N=a.w,a.h,a.frames

raw=json.load(open('D:/ai-music/yt-workspace/_scratch/detected_kp0.json'))
SW,SH=raw["_imgsize"]
ORDER=['nose','neck','Rsho','Relb','Rwri','Lsho','Lelb','Lwri','Rhip','Rkne','Rank','Lhip','Lkne','Lank','Reye','Leye','Rear','Lear']
REST={}; PRESENT=set()
for n in ORDER:
    x,y,c=raw[n]
    if c>0.3: REST[n]=np.array([x/SW*W, y/SH*H]); PRESENT.add(n)
def curve(t):
    if a.oneway:  # ease-out to stretched, hold
        return 1-(1-t)**2
    return math.sin(math.pi*t)  # out-and-back (rest->stretched->rest)

def frame(t):
    k=curve(t)
    dtilt=a.tilt*k*H   # chin-up: front of face rises
    dlift=a.lift*k*H   # subtle chest lift
    P={n:REST[n].copy() for n in PRESENT}
    # CHIN UP (no rotation): nose/eyes rise most, ears least (face lifts toward ceiling)
    if 'nose' in P: P['nose'][1]-=dtilt
    for n in ('Reye','Leye'):
        if n in P: P[n][1]-=dtilt*0.85
    for n in ('Rear','Lear'):
        if n in P: P[n][1]-=dlift+dtilt*0.25      # ears follow chest + a little
    # subtle chest stretch: neck + shoulders lift slightly (pure translation, frame stays put)
    for n in ('neck','Rsho','Lsho'):
        if n in P: P[n][1]-=dlift
    # hips, legs, and everything else stay EXACTLY put -> the photo frame never moves/rotates
    kps=[Keypoint(P[n][0]/W,P[n][1]/H,1.0,i) if n in PRESENT else None for i,n in enumerate(ORDER)]
    return PoseResult(BodyResult(kps,1.0,len(PRESENT)),None,None,None)

frames=[draw_poses([frame(i/(N-1))],H,W,draw_body=True,draw_hand=False,draw_face=False) for i in range(N)]
imageio.mimsave(a.out, frames, fps=a.fps, codec="libx264", quality=9)
print(f"wrote {a.out} chin-up stretch from DETECTED 0_0 ({len(PRESENT)}/18), tilt={a.tilt} lift={a.lift}")

if a.preview:
    from PIL import Image
    base=Image.open('output/test/0_0.png').convert('RGB').resize((W,H))
    pk=N-1 if a.oneway else N//2
    ov=(0.5*np.asarray(base,float)+0.5*frames[pk].astype(float)).clip(0,255).astype('uint8')
    Image.fromarray(ov).save("D:/ai-music/yt-workspace/_scratch/stretch_peak.png")
    Image.fromarray(frames[0]).save("D:/ai-music/yt-workspace/_scratch/stretch_rest.png")
    print("saved stretch_peak.png / stretch_rest.png")
