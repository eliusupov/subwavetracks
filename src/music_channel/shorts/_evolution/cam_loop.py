"""Loop-aware content camera: each move is a boomerang (forward->pose, reverse->back). Zoom rides
her direction -> PUSH IN during the forward motion, PULL OUT during the reverse motion. WHICH moves
get a zoom is still the likelihood model (same frequency rules). Turnaround (peak) detected per move
by displacement. + handheld tremor. Outputs _loop copies (keeps _ca and _mytake)."""
import cv2, numpy as np, subprocess, math, random, sys

WORK=r"C:/Users/elius/AppData/Local/Temp/claude/C--Users-elius-Documents-projects-youtube-music-channel/aae205f3-bb71-4723-9294-8796bd764043/scratchpad/s23build"
OUTDIR=r"C:/Users/elius/Documents/projects/youtube-music-channel/output/mira_vol1/shorts"
SHORTS={
 "mira_short_01_loop":{"src":"mira_short_01_mytake","seed":3,"seq":
   ["c0_C","c0_Cl","c0_B","c0_C","c0_D","c2_C","c0_Dp","c0_D","c2_D","c0_D","c0_Dp","c2_C","c0_D","c0_Dp"]},
 "mira_short_02_loop":{"src":"mira_short_02_mytake","seed":7,"seq":
   ["c2_D","c0_C","c2_C","c2_Dp","c0_D","c2_Cl","c2_D","c2_C","c2_Dp","c0_C","c2_D","c2_Cl","c2_D","c2_Dp"]},
 "mira_short_03_loop":{"src":"mira_short_03_mytake","seed":11,"seq":
   ["c2_C","c2_B","c2_Cl","c2_D","c1_C","c2_Dp","c0_C","c2_D","c2_C","c0_D","c2_D","c1_C","c2_Dp","c2_D","c2_Dp"]},
}
FULL=(1.00,0.0,0.0,0.0)
def target(kind,s):
    if kind=="full":  return FULL
    if kind=="tight": return (1.27,26*s,14*s,1.2*s)
    return (1.14,22*s,-11*s,0.9*s)
def kind_for_pose(m):
    suf=m.split("_")[1]
    return "full" if suf in ("D","Dp") else ("tight" if suf=="B" else "mid")
def smooth(u): return u*u*(3-2*u)
def tremor(u):
    T=2*math.pi*u
    return (0.004*math.sin(7*T+0.3),2.6*math.sin(5*T)+1.4*math.sin(9*T+1.0),
            2.6*math.sin(6*T+0.5)+1.4*math.sin(8*T),0.16*math.sin(4*T+0.7))
def nframes(f):
    return int(subprocess.check_output(["ffprobe","-v","quiet","-count_frames","-select_streams","v:0",
        "-show_entries","stream=nb_read_frames","-of","csv=p=0",f],text=True).strip())
def turnaround(clip):  # frame of max displacement-from-rest within the move = the boomerang peak
    cap=cv2.VideoCapture(clip); F=[]
    while True:
        r,f=cap.read()
        if not r: break
        F.append(cv2.cvtColor(cv2.resize(f,(160,240)),cv2.COLOR_BGR2GRAY).astype(float))
    cap.release(); f0=F[0]
    return int(np.argmax([np.abs(f-f0).mean() for f in F])), len(F)

LIKELIHOOD=0.60; MIN_HOLD=1.4; PAD_BOOST=2.0
def schedule_moves(seq,bounds,fps,seed):   # which MOVES get a zoom (likelihood model) -> [(k,target)]
    rng=random.Random(seed); pe=bounds; Tlen=pe[-1]/fps; sp=0.13*Tlen; ep=Tlen-0.13*Tlen
    ev=[]; last=0; sgn=1.0; k=0
    while k<len(pe)-1:
        t=pe[k]/fps; held=(pe[k]-last)/fps
        if held>MIN_HOLD:
            p=min(1.0,LIKELIHOOD*(held-MIN_HOLD))
            if t<sp or t>ep: p=min(1.0,p*PAD_BOOST)
            if rng.random()<p:
                sgn=-sgn; ev.append((k,target(kind_for_pose(seq[k]),sgn))); last=pe[k]
                if rng.random()<0.18 and k+1<len(pe)-1:
                    k+=1; sgn=-sgn; ev.append((k,target(kind_for_pose(seq[k]),sgn))); last=pe[k]
        k+=1
    ev.append((len(seq)-1,FULL))    # loop-closer: pull out to full on the last move's reverse
    return ev

def process(name,cfg):
    src=cfg["src"]; seq=cfg["seq"]
    ends=[]; tot=0
    for m in seq: tot+=nframes(f"{WORK}/{src}_{m}.mp4"); ends.append(tot)
    starts=[0]+ends[:-1]; N=ends[-1]
    turns=[starts[k]+turnaround(f"{WORK}/{src}_{seq[k]}.mp4")[0] for k in range(len(seq))]
    ev=schedule_moves(seq,ends,60,cfg["seed"])
    # build transitions: zoom-IN rides the forward phase [start,turn]; zoom-OUT rides reverse [turn,end]
    trans=[]; prev=FULL
    for (k,tgt) in ev:
        if tgt[0] > prev[0]+0.01: ws,we = starts[k], turns[k]      # zooming in  -> forward
        else:                     ws,we = turns[k],  ends[k]       # zooming out -> reverse
        if we-ws<6: we=ws+6
        trans.append((ws,we,prev,tgt)); prev=tgt
    trans.sort()
    def cam(i):
        cur=FULL
        for ws,we,fr,to in trans:
            if i<ws: return cur
            if ws<=i<we: e=smooth((i-ws)/(we-ws)); return tuple(a+(b-a)*e for a,b in zip(fr,to))
            cur=to
        return cur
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
    print(f"{name}: {nb}f | loop {np.abs(a-b).mean():.2f} | {len(ev)} zoom moves "
          f"({sum(1 for _,t in ev if t[0]>1.01)} in / {sum(1 for _,t in ev if t[0]<=1.01)} out-to-full)")

for nm in (sys.argv[1:] or list(SHORTS)):
    process(nm, SHORTS[nm])
print("DONE")
