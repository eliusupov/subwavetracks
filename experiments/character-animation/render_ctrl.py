"""Render the hand-authored seated bounce skeleton to an OpenPose control mp4 for Wan Fun Control."""
import sys; sys.path.insert(0,'src/music_channel')
import music_channel.cache_env  # noqa
import math, argparse, numpy as np
from controlnet_aux.open_pose import Keypoint, BodyResult, PoseResult, draw_poses
from PIL import Image
import imageio.v2 as imageio

ap=argparse.ArgumentParser()
ap.add_argument("--w",type=int,default=480); ap.add_argument("--h",type=int,default=832)
ap.add_argument("--frames",type=int,default=49); ap.add_argument("--fps",type=int,default=16)
ap.add_argument("--amp",type=float,default=0.06); ap.add_argument("--bounces",type=int,default=2)
ap.add_argument("--out",default="D:/ai-music/yt-workspace/_scratch/ctrl_bounce.mp4")
a=ap.parse_args(); W,H,N=a.w,a.h,a.frames

KP={'nose':(0.25,0.135),'neck':(0.32,0.25),'Rsho':(0.29,0.31),'Relb':(0.20,0.46),'Rwri':(0.14,0.61),
 'Lsho':(0.45,0.29),'Lelb':(0.47,0.44),'Lwri':(0.44,0.56),'Rhip':(0.34,0.64),'Rkne':(0.47,0.80),
 'Rank':(0.60,0.885),'Lhip':(0.42,0.63),'Lkne':(0.52,0.81),'Lank':(0.64,0.89),
 'Reye':(0.235,0.12),'Leye':(0.285,0.118),'Rear':(0.215,0.14),'Lear':(0.31,0.132)}
ORDER=['nose','neck','Rsho','Relb','Rwri','Lsho','Lelb','Lwri','Rhip','Rkne','Rank','Lhip','Lkne','Lank','Reye','Leye','Rear','Lear']
WEIGHT={'nose':1,'neck':1,'Rsho':1,'Lsho':1,'Rhip':1,'Lhip':1,'Reye':1,'Leye':1,'Rear':1,'Lear':1,
        'Relb':0.5,'Lelb':0.5,'Rkne':0.4,'Lkne':0.4,'Rwri':0.0,'Lwri':0.0,'Rank':0.0,'Lank':0.0}
def fpose(t):
    d=a.amp*(0.5-0.5*math.cos(2*math.pi*a.bounces*t))
    return PoseResult(BodyResult([Keypoint(KP[n][0],KP[n][1]-d*WEIGHT[n],1.0,i) for i,n in enumerate(ORDER)],1.0,18),None,None,None)

frames=[draw_poses([fpose(i/(N-1))],H,W,draw_body=True,draw_hand=False,draw_face=False) for i in range(N)]
imageio.mimsave(a.out, frames, fps=a.fps, codec="libx264", quality=9)
print(f"wrote {a.out}  {W}x{H} x{N}f @{a.fps}fps")
