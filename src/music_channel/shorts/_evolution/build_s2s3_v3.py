"""S2: posing + 'phone searching for angle' camera (smoother). S3: my take, _2 dominant. 720x1280."""
import subprocess, os
PROJ=r"C:/Users/elius/Documents/projects/youtube-music-channel"
RAW=f"{PROJ}/output/mira_shorts_pool/fast_wan/test/raw_originals"; TL=f"{PROJ}/output/mira_vol1/tracklist_best"
OUTDIR=f"{PROJ}/output/mira_vol1/shorts"
WORK=r"C:/Users/elius/AppData/Local/Temp/claude/C--Users-elius-Documents-projects-youtube-music-channel/aae205f3-bb71-4723-9294-8796bd764043/scratchpad/s23build"
os.makedirs(WORK,exist_ok=True)
def run(c):
    p=subprocess.run(c,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,text=True)
    if p.returncode: print(p.stderr[-2000:]); raise SystemExit("ffmpeg failed")
def dur(f): return float(subprocess.check_output(["ffprobe","-v","quiet","-show_entries","format=duration","-of","csv=p=0",f],text=True))
def interp(src,out,mode):
    vf="minterpolate=fps=96:mi_mode=mci:mc_mode=aobmc:vsbmc=1" if mode=="mci" else "minterpolate=fps=96:mi_mode=blend"
    run(["ffmpeg","-y","-i",src,"-vf",vf,"-c:v","libx264","-crf","18","-pix_fmt","yuv420p",out])
def move(src,out,peak,mid,be,bm,antic,hit,t1,t2,fps=60):
    fc=(f"[0:v]trim=end_frame=8,setpts=(PTS-STARTPTS)/{be}[we];"
        f"[0:v]trim=start_frame=8:end_frame={peak},setpts=(PTS-STARTPTS)/{bm},tpad=stop_mode=clone:stop_duration={antic}[wm];"
        f"[0:v]trim=start_frame={mid}:end_frame={peak},reverse,setpts=(PTS-STARTPTS)/{t1}[t1];"
        f"[0:v]trim=end_frame={mid},reverse,setpts=(PTS-STARTPTS)/{t2},tpad=stop_mode=clone:stop_duration={hit}[t2];"
        f"[we][wm][t1][t2]concat=n=4:v=1:a=0[o]")
    run(["ffmpeg","-y","-i",src,"-filter_complex",fc,"-map","[o]","-r",str(fps),"-c:v","libx264","-crf","18","-pix_fmt","yuv420p",out])
def best_section(track,length,window=5.0):
    try:
        import librosa,numpy as np
        y,sr=librosa.load(track,sr=22050,mono=True); win=int(sr*window)
        on=librosa.onset.onset_strength(y=y,sr=sr,hop_length=512); ts,rms,fl=[],[],[]
        for s in range(0,max(1,len(y)-win),win):
            seg=on[int(s/512):int((s+win)/512)]
            ts.append(s/sr); rms.append(float(np.sqrt(np.mean(y[s:s+win]**2)))); fl.append(float(np.mean(seg)) if len(seg) else 0)
        mr,mf=max(rms) or 1,max(fl) or 1; tl=len(y)/sr
        sc=[(t,0.5*r/mr+0.5*f/mf) for t,r,f in zip(ts,rms,fl) if t+length<=tl]
        return max(sc,key=lambda x:x[1])[0] if sc else 0.0
    except Exception as e: print("librosa",e); return 10.0
def camera_vf(kind,FR,L):
    if kind=="handheld2":
        # E = excursion amount: ~0 (full frame, steady) ~30% of the time, rises during moves.
        # slow-deep (f2^3.2) + fast-shallow (f4^2.8) = "sometimes slow, sometimes fast" hand moves.
        # zoom/pan/tilt are ALL gated by E -> full-frame moments are clean & centered (no black, no
        # tilt); when E rises the camera dollies in + pans + tilts (handheld), with margin (no black).
        E=lambda v:(f"max(pow((1-cos(2*PI*2*{v}/{FR}))/2,3.2),"
                    f"0.33*pow((1-cos(2*PI*4*{v}/{FR}+1.0))/2,2.8))")
        return (f"scale=1728:2560,"
                f"rotate=a='0.030*({E('n')})*sin(2*PI*2*n/{FR}+0.3)':c=black,"
                f"zoompan=z='1.0+0.30*({E('on')})':"
                f"x='iw/2-(iw/zoom/2)+55*({E('on')})*sin(2*PI*3*on/{FR}+0.5)':"
                f"y='ih/2-(ih/zoom/2)+55*({E('on')})*sin(2*PI*4*on/{FR}+1.0)':"
                f"d=1:s=864x1280:fps=60,crop=720:1280:(iw-720)/2:0,setpts=PTS-STARTPTS")
    if kind=="handheld":
        # full 3D handheld "hunting for a selfie angle": ROLL/tilt (rotate) + dolly (wide fast zoom,
        # near-full<->tight) + translate (fast multi-dir pan). rotate on a big oversample then trim
        # the rotation border BEFORE zoom/pan so corners never go black. integer freqs -> seamless.
        return (f"scale=2592:3840,"   # 3x oversample: room for tilt + no black + near-full-frame zoom
                f"rotate=a='0.022*sin(2*PI*2*n/{FR})+0.012*sin(2*PI*3*n/{FR}+0.6)':c=black,"  # ~1.9 deg roll
                f"crop=2240:3360:(iw-2240)/2:(ih-3360)/2,"   # trim rotation border (no black)
                f"zoompan=z='1.18+0.08*sin(2*PI*4*on/{FR})+0.04*sin(2*PI*2*on/{FR})':"
                f"x='iw/2-(iw/zoom/2)+34*sin(2*PI*3*on/{FR})+16*sin(2*PI*5*on/{FR}+1.0)':"
                f"y='ih/2-(ih/zoom/2)+34*sin(2*PI*4*on/{FR})+16*sin(2*PI*2*on/{FR}+0.5)':"
                f"d=1:s=864x1280:fps=60,crop=720:1280:(iw-720)/2:0,setpts=PTS-STARTPTS")
    if kind=="search":
        # phone hunting for an angle: wandering multi-freq pan + zoom drift (integer freqs -> loops).
        # freqs bumped ~+50% vs the first pass (1,2,3 -> 2,3,4) for a faster shift.
        return (f"scale=1728:2560,zoompan=z='1.14+0.04*sin(2*PI*2*on/{FR})+0.02*sin(2*PI*3*on/{FR})':"
                f"x='iw/2-(iw/zoom/2)+38*sin(2*PI*2*on/{FR})+18*sin(2*PI*4*on/{FR}+1.0)':"
                f"y='ih/2-(ih/zoom/2)+40*sin(2*PI*3*on/{FR})+18*sin(2*PI*2*on/{FR}+0.5)':"
                f"d=1:s=864x1280:fps=60,crop=720:1280:(iw-720)/2:0,setpts=PTS-STARTPTS")
    return (f"scale=1728:2560,zoompan=z='1.01+0.025*(1-cos(2*PI*on/{FR}))':"
            f"x='iw/2-(iw/zoom/2)+12*sin(2*PI*on/{FR})':y='ih/2-(ih/zoom/2)+9*sin(2*PI*on*2/{FR})':"
            f"d=1:s=864x1280:fps=60,crop=720:1280:(iw-720)/2:0,setpts=PTS-STARTPTS")
def build(cfg):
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
    L=dur(seq)
    # camera period MUST equal the exact rendered frame count (not round(L*60)) or a big-amplitude
    # camera leaves a seam: a 2-frame period error is invisible at small drift, visible at large.
    FR=int(subprocess.check_output(["ffprobe","-v","quiet","-count_frames","-select_streams","v:0",
        "-show_entries","stream=nb_read_frames","-of","csv=p=0",seq],text=True).strip())
    vid=f"{base}_vid.mp4"; run(["ffmpeg","-y","-i",seq,"-vf",camera_vf(cfg.get("camera","breathe"),FR,L),"-c:v","libx264","-crf","16","-pix_fmt","yuv420p",vid])
    start=best_section(cfg["track"],L); au=f"{base}_au.wav"
    run(["ffmpeg","-y","-ss",str(start),"-t",str(L),"-i",cfg["track"],au])
    out=f"{OUTDIR}/{name}.mp4"; run(["ffmpeg","-y","-i",vid,"-i",au,"-c:v","copy","-c:a","aac","-b:a","192k","-shortest",out])
    import cv2,numpy as np
    nb=int(subprocess.check_output(["ffprobe","-v","quiet","-count_frames","-select_streams","v:0",
        "-show_entries","stream=nb_read_frames","-of","csv=p=0",out],text=True).strip())
    run(["ffmpeg","-y","-i",out,"-vf","select=eq(n\\,0)","-frames:v","1",f"{base}_f0.png"])
    run(["ffmpeg","-y","-i",out,"-vf",f"select=eq(n\\,{nb-1})","-vsync","vfr","-frames:v","1",f"{base}_fL.png"])
    a=cv2.imread(f"{base}_f0.png").astype(float); b=cv2.imread(f"{base}_fL.png").astype(float)
    print(f"{name}: {L:.1f}s | audio@{start:.0f}s | loop {np.abs(a-b).mean():.2f} | {' '.join(cfg['seq'])}")

# S2 pose move (smoother: bm 2.2 windup, t 3.2 return), long hold at the pose
P=lambda c,p,m,hold:(c,p,m,2.0,2.2,hold,0.04,3.2,3.2)
N=lambda c,p,m:(c,p,m,1.30,1.75,0.06,0.10,5,8)
Lz=lambda c,p,m:(c,p,m,1.11,1.50,0.10,0.13,5,8)
Dp=lambda c,p,m:(c,p,m,1.30,1.75,0.07,0.27,5,8)
Ns=lambda c,p,m:(c,p,m,1.20,1.45,0.08,0.12,5,8)   # deliberate (slower windup), brief hold
Dps=lambda c,p,m:(c,p,m,1.20,1.45,0.09,0.30,5,8)  # deliberate pose, brief 0.30 hold (no freeze)

SHORT2={ "name":"mira_short_02","dir":"short 2","stem":"selfie7_04","camera":"handheld2",
  "track":f"{TL}/01 horizon [liquid_dnb_male_chester_1590756851].wav",
  "interp":{0:"blend",2:"mci"},
  "moves":{"c0_C":Ns(0,170,68),"c0_B":Ns(0,110,44),"c0_D":Ns(0,230,92),"c0_Dp":Dps(0,230,92),
           "c0_Cl":Lz(0,170,68),"c2_C":N(2,160,64),"c2_D":N(2,240,96)},
  "seq":["c0_C","c0_Cl","c0_B","c0_C","c0_D","c2_C","c0_Dp","c0_D","c2_D","c0_D","c0_Dp","c2_C","c0_D","c0_Dp"] }

# S3 my take — _2 DOMINANT energetic playful dance; _0/_1 variety pops; all mci; 3-phase build
SHORT3={ "name":"mira_short_03","dir":"short 3","stem":"selfie11_05","camera":"handheld2",
  "track":f"{TL}/12 prism [liquid_dnb_more_melody_428467074].wav",
  "interp":{0:"mci",1:"mci",2:"mci"},
  "moves":{"c2_C":N(2,180,72),"c2_B":N(2,120,48),"c2_D":N(2,244,98),"c2_Dp":Dp(2,244,98),"c2_Cl":Lz(2,180,72),
           "c0_C":N(0,180,72),"c0_D":N(0,244,98),"c1_C":N(1,170,68)},
  "seq":["c2_C","c2_Cl","c2_B","c2_D","c0_C","c2_Dp","c2_C","c1_C","c2_D","c0_D","c2_D","c2_Dp","c2_C","c2_D","c2_Dp"] }

# short 3 (breathe) is already good; keep it. Build: short 2 (faster cam) + a short 3 search-cam TEST.
SHORT3_SEARCH={**SHORT3,"name":"mira_short_03_searchcam","camera":"search"}
for cfg in (SHORT2,): build(cfg)
print("DONE")
