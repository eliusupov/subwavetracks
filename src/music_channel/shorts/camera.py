"""Snap-masking camera: each move is a boomerang; its TURNAROUND can show a jarring reversal (cloth
flips forward then back). Detect that per move (snap score = reversal velocity around the peak), BIAS
the same likelihood budget onto the snappy turnarounds, and on a selected move run a push-in->pull-out
that STRADDLES the turnaround so the camera is moving exactly when the cloth flips -> masks it.
Keeps the frequency/likelihood logic. Outputs _mask copies (keeps _loop/_ca/_mytake)."""
import math
import random
import subprocess
import sys

import cv2
import numpy as np

WORK=r"D:/ai-music/tmp/s23build"   # D:, never C: (project keeps all I/O off C: — was a stale old-session C: scratchpad path)
OUTDIR=r"C:/Users/elius/Documents/projects/youtube-music-channel/output/mira_vol1/shorts"
SHORTS={
 "mira_short_01_mask":{"src":"mira_short_01_mytake","seed":3,"seq":
   ["c0_C","c0_Cl","c0_B","c0_C","c0_D","c2_C","c0_Dp","c0_D","c2_D","c0_D","c0_Dp","c2_C","c0_D","c0_Dp"]},
 "mira_short_02_mask":{"src":"mira_short_02_mytake","seed":7,"seq":
   ["c2_D","c0_C","c2_C","c2_Dp","c0_D","c2_Cl","c2_D","c2_C","c2_Dp","c0_C","c2_D","c2_Cl","c2_D","c2_Dp"]},
 "mira_short_03_mask":{"src":"mira_short_03_mytake","seed":11,"seq":
   ["c2_C","c2_B","c2_Cl","c2_D","c1_C","c2_Dp","c0_C","c2_D","c2_C","c0_D","c2_D","c1_C","c2_Dp","c2_D","c2_Dp"]},
}
FULL=(1.00,0.0,0.0,0.0)
def push_target(move,s):   # how far the masking push-in goes, by pose depth
    suf=move.split("_")[1]
    if suf in ("D","Dp"): return (1.12, 14*s, -8*s, 0.7*s)   # deep already big -> gentle push
    if suf=="B":          return (1.27, 26*s, 14*s, 1.2*s)   # shallow -> tighter
    return (1.18, 22*s, -11*s, 0.9*s)
def smooth(u): return u*u*(3-2*u)
def tremor(u):
    T=2*math.pi*u
    return (0.004*math.sin(7*T+0.3),2.6*math.sin(5*T)+1.4*math.sin(9*T+1.0),
            2.6*math.sin(6*T+0.5)+1.4*math.sin(8*T),0.16*math.sin(4*T+0.7))
def nframes(f):
    return int(subprocess.check_output(["ffprobe","-v","quiet","-count_frames","-select_streams","v:0",
        "-show_entries","stream=nb_read_frames","-of","csv=p=0",f],text=True).strip())
def turn_and_snap(clip):   # turnaround frame + snap score (reversal velocity around the peak)
    cap=cv2.VideoCapture(clip); F=[]
    while True:
        r,f=cap.read()
        if not r: break
        F.append(cv2.cvtColor(cv2.resize(f,(160,240)),cv2.COLOR_BGR2GRAY).astype(float))
    cap.release(); f0=F[0]
    disp=[np.abs(f-f0).mean() for f in F]; turn=int(np.argmax(disp))
    vel=[0.0]+[np.abs(F[i]-F[i-1]).mean() for i in range(1,len(F))]
    a,b=max(0,turn-6),min(len(F),turn+7); snap=float(np.mean(vel[a:b]))
    return turn, len(F), snap

LIKELIHOOD=0.60; MIN_HOLD=1.4; PAD_BOOST=2.0
def schedule(seq,ends,snaps,fps,seed):
    """Likelihood model, but per-move probability is WEIGHTED by the snap score so zooms get spent on
    the jarring turnarounds. Weights are mean-normalized -> total count ~unchanged. Returns move idxs."""
    sn=np.array(snaps); w=0.5+1.0*((sn-sn.min())/(np.ptp(sn)+1e-9))   # 0.5..1.5
    w=w/ w.mean()                                                    # mean 1 -> keep the budget
    rng=random.Random(seed); Tlen=ends[-1]/fps; sp=0.13*Tlen; ep=Tlen-0.13*Tlen
    last=0; sel=[]; k=0
    while k<len(ends)-1:
        t=ends[k]/fps; held=(ends[k]-last)/fps
        if held>MIN_HOLD:
            p=min(1.0, LIKELIHOOD*(held-MIN_HOLD)*w[k])
            if t<sp or t>ep: p=min(1.0,p*PAD_BOOST)
            if rng.random()<p: sel.append(k); last=ends[k]
        k+=1
    # ISLAND FILL: a moving turnaround left BARE between two masked moves pops by contrast (the 0:11
    # case). Mask it too -- but only if it actually has motion (calm moves stay un-zoomed).
    ss=set(sel); thr=0.85*sn.mean()
    for k in range(1,len(ends)-1):
        if k not in ss and (k-1) in ss and (k+1) in ss and snaps[k]>=thr: ss.add(k)
    return sorted(ss)

def process(name,cfg):
    src=cfg["src"]; seq=cfg["seq"]
    ends=[]; tot=0; turns=[]; snaps=[]
    for m in seq:
        nf=nframes(f"{WORK}/{src}_{m}.mp4"); start=tot
        tr,_,sn=turn_and_snap(f"{WORK}/{src}_{m}.mp4")
        turns.append(start+tr); snaps.append(sn); tot+=nf; ends.append(tot)
    starts=[0]+ends[:-1]; N=ends[-1]
    sel=set(schedule(seq,ends,snaps,60,cfg["seed"]))
    # per selected move: push-in (full->depth) peaking just AFTER the turnaround, then pull-out->full.
    # camera is in motion across the turn -> masks the cloth snap.
    exc=[]
    for k in sel:
        s=1.0 if k%2==0 else -1.0; pk=min(ends[k]-3, turns[k]+7)   # peak slightly past the turn
        exc.append((starts[k], pk, ends[k], push_target(seq[k],s)))
    exc.sort()
    def cam(i):
        for s0,pk,e0,tg in exc:
            if s0<=i<e0:
                if i<pk: u=smooth((i-s0)/max(1,pk-s0)); return tuple(a+(b-a)*u for a,b in zip(FULL,tg, strict=False))
                u=smooth((i-pk)/max(1,e0-pk));          return tuple(a+(b-a)*u for a,b in zip(tg,FULL, strict=False))
        return FULL
    seqv=f"{WORK}/{src}_seq.mp4"; au=f"{WORK}/{src}_au.wav"; out=f"{OUTDIR}/{name}.mp4"
    cap=cv2.VideoCapture(seqv); W,H=864,1280; CW=720; x0=(W-CW)//2
    p=subprocess.Popen(["ffmpeg","-y","-f","rawvideo","-pix_fmt","bgr24","-s",f"{CW}x{H}","-r","60",
        "-i","-","-i",au,"-map","0:v","-map","1:a","-c:v","libx264","-crf","16","-pix_fmt","yuv420p",
        "-c:a","aac","-b:a","192k","-shortest",out],stdin=subprocess.PIPE,stderr=subprocess.DEVNULL)
    i=0
    while True:
        r,f=cap.read()
        if not r: break
        z,dx,dy,deg=cam(i); dz,tx,ty,td=tremor(i/N)
        z+=dz; dx+=tx; dy+=ty; deg+=td
        M=cv2.getRotationMatrix2D((W/2,H/2),deg,z); M[0,2]+=dx; M[1,2]+=dy
        warp=cv2.warpAffine(f,M,(W,H),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REFLECT101)
        p.stdin.write(np.ascontiguousarray(warp[:,x0:x0+CW]).tobytes()); i+=1
    cap.release(); p.stdin.close(); p.wait()
    nb=nframes(out)
    subprocess.run(["ffmpeg","-y","-i",out,"-vf","select=eq(n\\,0)","-frames:v","1",f"{WORK}/_a.png"],stderr=subprocess.DEVNULL)
    subprocess.run(["ffmpeg","-y","-i",out,"-vf",f"select=eq(n\\,{nb-1})","-vsync","vfr","-frames:v","1",f"{WORK}/_b.png"],stderr=subprocess.DEVNULL)
    a=cv2.imread(f"{WORK}/_a.png").astype(float); b=cv2.imread(f"{WORK}/_b.png").astype(float)
    order=np.argsort(snaps)[::-1]
    print(f"{name}: {nb}f | loop {np.abs(a-b).mean():.2f} | {len(sel)} masking zooms on moves {sorted(sel)} "
          f"| snappiest moves {list(order[:4])}")

for nm in (sys.argv[1:] or list(SHORTS)):
    process(nm, SHORTS[nm])
print("DONE")
