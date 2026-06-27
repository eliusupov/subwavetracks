"""Quality seated-bounce skeleton: planted-hand pivots + 2-bone arm IK + asymmetric easing.
Renders an OpenPose control mp4 for Wan Fun Control, plus overlay previews to judge biomechanics.

Coordinates: keypoints are normalized [0,1]; IK is done in PIXEL space (x*W, y*H) so bone lengths
are correct, then converted back. Both wrists + ankles are planted (the body pushes off them)."""
import sys; sys.path.insert(0,'src/music_channel')
import music_channel.cache_env  # noqa
import math, argparse
import numpy as np
from controlnet_aux.open_pose import Keypoint, BodyResult, PoseResult, draw_poses
from PIL import Image
import imageio.v2 as imageio

ap=argparse.ArgumentParser()
ap.add_argument("--w",type=int,default=480); ap.add_argument("--h",type=int,default=832)
ap.add_argument("--frames",type=int,default=49); ap.add_argument("--fps",type=int,default=16)
ap.add_argument("--amp",type=float,default=0.14,help="peak hip lift, fraction of frame height")
ap.add_argument("--bounces",type=float,default=2.0)
ap.add_argument("--lean",type=float,default=0.012,help="forward torso lean at peak (x shift)")
ap.add_argument("--out",default="D:/ai-music/yt-workspace/_scratch/ctrl_bounce.mp4")
ap.add_argument("--preview",action="store_true",help="also save skeleton-on-image overlays")
a=ap.parse_args(); W,H,N=a.w,a.h,a.frames

# rest pose (normalized), seated side-on, BOTH hands planted on the mat
REST={'nose':(0.25,0.135),'neck':(0.32,0.25),'Rsho':(0.29,0.31),'Relb':(0.20,0.46),'Rwri':(0.14,0.61),
 'Lsho':(0.45,0.29),'Lelb':(0.47,0.44),'Lwri':(0.46,0.60),'Rhip':(0.34,0.64),'Rkne':(0.47,0.80),
 'Rank':(0.60,0.885),'Lhip':(0.42,0.63),'Lkne':(0.52,0.81),'Lank':(0.64,0.89),
 'Reye':(0.235,0.12),'Leye':(0.285,0.118),'Rear':(0.215,0.14),'Lear':(0.31,0.132)}
ORDER=['nose','neck','Rsho','Relb','Rwri','Lsho','Lelb','Lwri','Rhip','Rkne','Rank','Lhip','Lkne','Lank','Reye','Leye','Rear','Lear']
# torso group rises rigidly with the hips (head/eyes/ears/neck/shoulders/hips)
TORSO=['nose','neck','Rsho','Lsho','Rhip','Lhip','Reye','Leye','Rear','Lear']
KNEES=['Rkne','Lkne']  # rise partially (thighs pivot up a little)

def px(p): return np.array([p[0]*W, p[1]*H])
def nm(v): return (v[0]/W, v[1]/H)

# rest bone lengths (pixel space) for 2-bone IK on each arm
def blen(a_,b_): return float(np.linalg.norm(px(REST[a_])-px(REST[b_])))
ARMS={'R':('Rsho','Relb','Rwri'),'L':('Lsho','Lelb','Lwri')}
BONES={s:(blen(sh,el),blen(el,wr)) for s,(sh,el,wr) in ARMS.items()}

def ik_elbow(shoulder, wrist, l1, l2, bend_sign):
    """2-bone IK in pixel space: place elbow given shoulder+wrist + bone lengths. bend_sign = which
    side the elbow bows (+1 / -1). If unreachable (arm straight), elbow sits on the line."""
    S=np.array(shoulder,float); Wp=np.array(wrist,float)
    d=np.linalg.norm(Wp-S)
    d=min(d, l1+l2-1e-3); d=max(d, abs(l1-l2)+1e-3)
    a1=(d*d+l1*l1-l2*l2)/(2*d*l1)          # cos angle at shoulder
    a1=max(-1,min(1,a1)); ang=math.acos(a1)
    dirv=(Wp-S)/ (np.linalg.norm(Wp-S)+1e-9)
    base=math.atan2(dirv[1],dirv[0])
    th=base+bend_sign*ang
    return S+l1*np.array([math.cos(th),math.sin(th)])

def bounce_h(t):
    """height profile 0..1 over the clip: `bounces` cycles, each = fast ease-out push, brief float,
    accelerating (gravity) fall + small settle. Off-beat: cycles slightly uneven."""
    # map t in [0,1] to a cycle index with mild off-beat jitter
    ph=(t*a.bounces) % 1.0
    if ph<0.32:                      # push up (ease-out)
        u=ph/0.32; return 1-(1-u)**2
    if ph<0.42:                      # float at top
        return 1.0
    # fall under gravity (accelerating) then tiny settle bounce
    u=(ph-0.42)/0.58
    fall=1-u*u
    return max(0.0, fall)

def frame_pose(t):
    h=bounce_h(t); dy=a.amp*h*H               # pixel lift (up = -y)
    lean=a.lean*h*W                            # forward lean (toward screen-left, -x), peaks at top
    P={}
    for n in ORDER:
        x,y=px(REST[n])
        if n in TORSO:
            y-=dy; x-=lean*0.6
        elif n in KNEES:
            y-=dy*0.45
        # wrists + ankles stay planted (anchors)
        P[n]=np.array([x,y])
    # arm IK: wrists fixed, shoulders moved -> straighten arms (elbow bows outward/down)
    P['Relb']=ik_elbow(P['Rsho'],P['Rwri'],*BONES['R'],bend_sign=+1)
    P['Lelb']=ik_elbow(P['Lsho'],P['Lwri'],*BONES['L'],bend_sign=-1)
    kps=[Keypoint(*nm(P[n]),1.0,i) for i,n in enumerate(ORDER)]
    return PoseResult(BodyResult(kps,1.0,18),None,None,None)

frames=[draw_poses([frame_pose(i/(N-1))],H,W,draw_body=True,draw_hand=False,draw_face=False) for i in range(N)]
imageio.mimsave(a.out, frames, fps=a.fps, codec="libx264", quality=9)
print(f"wrote {a.out}  {W}x{H} x{N}f @{a.fps}fps  amp={a.amp} bounces={a.bounces}")

if a.preview:
    base=Image.open('output/test/9_2.png').convert('RGB').resize((W,H))
    pk=int(np.argmax([bounce_h(i/(N-1)) for i in range(N)]))
    for tag,idx in [('rest',0),('peak',pk)]:
        ov=(0.5*np.asarray(base,float)+0.5*frames[idx].astype(float)).clip(0,255).astype('uint8')
        Image.fromarray(ov).save(f"D:/ai-music/yt-workspace/_scratch/skelq_{tag}.png")
    print("saved overlays skelq_rest.png skelq_peak.png")
