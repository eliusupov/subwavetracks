"""Build camera-free dance seqs + audio for my-take 1/2/3 (continuous, fits the handheld camera).
Then cam_opencv.py applies the winning keyframed handheld camera. 720x1280 review res."""
import os
import subprocess

PROJ=r"C:/Users/elius/Documents/projects/youtube-music-channel"
RAW=f"{PROJ}/output/mira_shorts_pool/fast_wan/test/raw_originals"; TL=f"{PROJ}/output/mira_vol1/tracklist_best"
WORK=r"D:/ai-music/tmp/s23build"   # D:, never C: (project keeps all I/O off C: — was a stale old-session C: scratchpad path)
os.makedirs(WORK,exist_ok=True)
def run(c):
    p=subprocess.run(c,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,text=True)
    if p.returncode: print(p.stderr[-1500:]); raise SystemExit("ffmpeg failed")
def dur(f): return float(subprocess.check_output(["ffprobe","-v","quiet","-show_entries","format=duration","-of","csv=p=0",f],text=True))
def interp(src,out,mode):
    vf="minterpolate=fps=96:mi_mode=mci:mc_mode=aobmc:vsbmc=1" if mode=="mci" else "minterpolate=fps=96:mi_mode=blend"
    run(["ffmpeg","-y","-i",src,"-vf",vf,"-c:v","libx264","-crf","18","-pix_fmt","yuv420p",out])
def move(src,out,peak,mid,be,bm,antic,hit,t1,t2):
    fc=(f"[0:v]trim=end_frame=8,setpts=(PTS-STARTPTS)/{be}[we];"
        f"[0:v]trim=start_frame=8:end_frame={peak},setpts=(PTS-STARTPTS)/{bm},tpad=stop_mode=clone:stop_duration={antic}[wm];"
        f"[0:v]trim=start_frame={mid}:end_frame={peak},reverse,setpts=(PTS-STARTPTS)/{t1}[t1];"
        f"[0:v]trim=end_frame={mid},reverse,setpts=(PTS-STARTPTS)/{t2},tpad=stop_mode=clone:stop_duration={hit}[t2];"
        f"[we][wm][t1][t2]concat=n=4:v=1:a=0[o]")
    run(["ffmpeg","-y","-i",src,"-filter_complex",fc,"-map","[o]","-r","60","-c:v","libx264","-crf","18","-pix_fmt","yuv420p",out])
def best_section(track,length,window=5.0):
    import librosa
    import numpy as np
    y,sr=librosa.load(track,sr=22050,mono=True); win=int(sr*window)
    on=librosa.onset.onset_strength(y=y,sr=sr,hop_length=512); ts,rms,fl=[],[],[]
    for s in range(0,max(1,len(y)-win),win):
        seg=on[int(s/512):int((s+win)/512)]
        ts.append(s/sr); rms.append(float(np.sqrt(np.mean(y[s:s+win]**2)))); fl.append(float(np.mean(seg)) if len(seg) else 0)
    mr,mf=max(rms) or 1,max(fl) or 1; tl=len(y)/sr
    sc=[(t,0.5*r/mr+0.5*f/mf) for t,r,f in zip(ts,rms,fl, strict=False) if t+length<=tl]
    return max(sc,key=lambda x:x[1])[0] if sc else 0.0
def build_seq(cfg):
    name=cfg["name"]; base=f"{WORK}/{name}"; srcs={}
    for clip,mode in cfg["interp"].items():
        s=f"{WORK}/{cfg['stem']}_src{clip}_{mode}.mp4"
        if not os.path.exists(s): interp(f"{RAW}/{cfg['dir']}/{cfg['stem']}_{clip}.mp4",s,mode)
        srcs[clip]=s
    mv={}
    for mn,(c,p,m,be,bm,an,hit,t1,t2) in cfg["moves"].items():
        o=f"{base}_{mn}.mp4"; move(srcs[c],o,p,m,be,bm,an,hit,t1,t2); mv[mn]=o
    lst=f"{base}_seq.txt"; open(lst,"w").write("".join(f"file '{mv[m]}'\n" for m in cfg["seq"]))
    seq=f"{base}_seq.mp4"; run(["ffmpeg","-y","-f","concat","-safe","0","-i",lst,"-c","copy",seq])
    L=dur(seq); start=best_section(cfg["track"],L)
    run(["ffmpeg","-y","-ss",str(start),"-t",str(L),"-i",cfg["track"],f"{base}_au.wav"])
    print(f"{name}: seq {L:.1f}s, audio@{start:.0f}s | {' '.join(cfg['seq'])}")

def N(c,p,m): return (c,p,m,1.30,1.75,0.06,0.10,5,8)
def Lz(c,p,m): return (c,p,m,1.11,1.50,0.10,0.13,5,8)
def Dp(c,p,m): return (c,p,m,1.30,1.75,0.07,0.27,5,8)
def Sm(c,p,m): return (c,p,m,1.5,1.4,0.05,0.05,3.0,3.0)   # smooth/slow/gentle, NO sharp thrust
def Smp(c,p,m): return (c,p,m,1.5,1.4,0.06,0.16,3.0,3.0)   # smooth with a gentle brief hold

S1={ "name":"mira_short_01_mytake","dir":"short 1","stem":"selfie8_07",
  "track":f"{TL}/10 current [liquid_dnb_male_chester_1701046067].wav","interp":{0:"blend",2:"mci"},
  "moves":{"c0_C":N(0,144,58),"c0_B":N(0,96,38),"c0_D":N(0,192,77),"c0_Dp":Dp(0,192,77),
           "c0_Cl":Lz(0,144,58),"c2_C":N(2,160,64),"c2_D":N(2,232,93)},
  "seq":["c0_C","c0_Cl","c0_B","c0_C","c0_D","c2_C","c0_Dp","c0_D","c2_D","c0_D","c0_Dp","c2_C","c0_D","c0_Dp"] }
S2={ "name":"mira_short_02_mytake","dir":"short 2","stem":"selfie7_04",
  "track":f"{TL}/01 horizon [liquid_dnb_male_chester_1590756851].wav","interp":{2:"mci",0:"blend"},
  "moves":{"c2_C":Sm(2,160,64),"c2_B":Sm(2,120,48),"c2_D":Sm(2,240,96),"c2_Dp":Smp(2,240,96),
           "c2_Cl":Sm(2,140,56),"c0_C":Sm(0,170,68),"c0_D":Sm(0,230,92)},
  "seq":["c2_D","c0_C","c2_C","c2_Dp","c0_D","c2_Cl","c2_D","c2_C","c2_Dp","c0_C","c2_D","c2_Cl","c2_D","c2_Dp"] }
S3={ "name":"mira_short_03_mytake","dir":"short 3","stem":"selfie11_05",
  "track":f"{TL}/12 prism [liquid_dnb_more_melody_428467074].wav","interp":{2:"mci",0:"mci",1:"mci"},
  "moves":{"c2_C":N(2,180,72),"c2_B":N(2,120,48),"c2_D":N(2,244,98),"c2_Dp":Dp(2,244,98),
           "c2_Cl":Lz(2,180,72),"c0_C":N(0,180,72),"c0_D":N(0,244,98),"c1_C":N(1,170,68)},
  "seq":["c2_C","c2_B","c2_Cl","c2_D","c1_C","c2_Dp","c0_C","c2_D","c2_C","c0_D","c2_D","c1_C","c2_Dp","c2_D","c2_Dp"] }

for cfg in (S2,): build_seq(cfg)
print("SEQS DONE")
