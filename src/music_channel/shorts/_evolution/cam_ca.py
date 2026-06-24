"""Content-aware camera, NATURAL frequency: like a girl filming herself she SETTLES on an angle and
holds it several seconds, then OCCASIONALLY reframes (at a pose-end), irregularly, with a rare quick
re-adjust. Restlessness-driven: longer held -> more likely to reframe. ~4-6 reframes per clip, not 14.
Framing chosen by the pose she just finished. + handheld tremor. Outputs _ca copies (keeps _mytake)."""
import cv2, numpy as np, subprocess, math, sys, random

WORK=r"C:/Users/elius/AppData/Local/Temp/claude/C--Users-elius-Documents-projects-youtube-music-channel/aae205f3-bb71-4723-9294-8796bd764043/scratchpad/s23build"
OUTDIR=r"C:/Users/elius/Documents/projects/youtube-music-channel/output/mira_vol1/shorts"
SHORTS={
 "mira_short_01_ca":{"src":"mira_short_01_mytake","seed":3,"seq":
   ["c0_C","c0_Cl","c0_B","c0_C","c0_D","c2_C","c0_Dp","c0_D","c2_D","c0_D","c0_Dp","c2_C","c0_D","c0_Dp"]},
 "mira_short_02_ca":{"src":"mira_short_02_mytake","seed":7,"seq":
   ["c2_D","c0_C","c2_C","c2_Dp","c0_D","c2_Cl","c2_D","c2_C","c2_Dp","c0_C","c2_D","c2_Cl","c2_D","c2_Dp"]},
 "mira_short_03_ca":{"src":"mira_short_03_mytake","seed":11,"seq":
   ["c2_C","c2_B","c2_Cl","c2_D","c1_C","c2_Dp","c0_C","c2_D","c2_C","c0_D","c2_D","c1_C","c2_Dp","c2_D","c2_Dp"]},
}
FULL=(1.00,0.0,0.0,0.0)
def target(kind,s):
    if kind=="full":  return FULL
    if kind=="tight": return (1.27,26*s,14*s,1.2*s)
    return (1.14,22*s,-11*s,0.9*s)   # mid
def kind_for_pose(move):  # framing chosen by the pose she just finished (content-aware)
    suf=move.split("_")[1]
    if suf in ("D","Dp"): return "full"      # deep pose -> show full frame
    if suf=="B":          return "tight"     # shallow -> push in
    return "mid"
def smooth(u): return u*u*(3-2*u)
def tremor(u):
    T=2*math.pi*u
    return (0.004*math.sin(7*T+0.3),2.6*math.sin(5*T)+1.4*math.sin(9*T+1.0),
            2.6*math.sin(6*T+0.5)+1.4*math.sin(8*T),0.16*math.sin(4*T+0.7))
def nframes(f):
    return int(subprocess.check_output(["ffprobe","-v","quiet","-count_frames","-select_streams","v:0",
        "-show_entries","stream=nb_read_frames","-of","csv=p=0",f],text=True).strip())

# LIKELIHOOD knob: per-second reframe likelihood that builds with how long she's held (restlessness).
# Bump this to make zooms more/less likely (not a hardcoded count).
LIKELIHOOD=0.60
MIN_HOLD=1.4            # won't reframe before this (s)
PAD_BOOST=2.0          # start/end padding: reframe more readily

def schedule(seq, bounds, fps, seed):
    """At each pose-end, REFRAME WITH A PROBABILITY that grows with held time (restlessness) and is
    boosted in the ~13% start/end padding. Irregular by construction; occasional quick re-adjust."""
    rng=random.Random(seed); pe=bounds; Tlen=pe[-1]/fps
    sp=0.13*Tlen; ep=Tlen-0.13*Tlen
    reframes=[(0,FULL)]; last=0; sgn=1.0; k=0
    while k<len(pe)-1:                         # final pose-end reserved for the loop-closing reframe
        t=pe[k]/fps; held=(pe[k]-last)/fps
        if held>MIN_HOLD:
            p=min(1.0, LIKELIHOOD*(held-MIN_HOLD))
            if t<sp or t>ep: p=min(1.0, p*PAD_BOOST)
            if rng.random()<p:
                sgn=-sgn; reframes.append((pe[k],target(kind_for_pose(seq[k]),sgn))); last=pe[k]
                if rng.random()<0.18 and k+1<len(pe)-1:   # occasional quick re-adjust
                    k+=1; sgn=-sgn
                    reframes.append((pe[k],target(kind_for_pose(seq[k]),sgn))); last=pe[k]
        k+=1
    reframes.append((pe[-1],FULL))            # return to full at the end -> seamless loop
    return reframes

def process(name,cfg):
    src=cfg["src"]; seq=cfg["seq"]
    bounds=[]; tot=0
    for m in seq: tot+=nframes(f"{WORK}/{src}_{m}.mp4"); bounds.append(tot)
    N=bounds[-1]; rf=schedule(seq,bounds,60,cfg["seed"]); TW=22
    def cam(i):
        # hold current reframe's target; ease to the next during the last TW frames before its pose-end
        for j in range(len(rf)-1):
            f0,t0=rf[j]; f1,t1=rf[j+1]
            if f0<=i<f1:
                if i>=f1-TW: e=smooth((i-(f1-TW))/TW); return tuple(a+(b-a)*e for a,b in zip(t0,t1))
                return t0
        return rf[-1][1]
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
    print(f"{name}: {nb}f | loop {np.abs(a-b).mean():.2f} | {len(rf)-1} reframes @ {[round(f/60,1) for f,_ in rf[1:]]}s")

for nm in (sys.argv[1:] or list(SHORTS)):
    process(nm, SHORTS[nm])
print("DONE")
