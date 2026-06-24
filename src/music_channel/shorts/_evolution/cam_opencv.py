"""Keyframed handheld camera: FAST snappy eased zooms + HANGS (with micro-adjust tremor) + a curved
hand path during moves (non-linear pixel shift). Per-frame OpenCV on a continuously-playing dance
seq -> 720x1280 + audio. Loop-clean (full-frame hang spans the seam). ~30% full frame."""
import cv2, numpy as np, subprocess, math, sys

WORK=r"C:/Users/elius/AppData/Local/Temp/claude/C--Users-elius-Documents-projects-youtube-music-channel/aae205f3-bb71-4723-9294-8796bd764043/scratchpad/s23build"
OUTDIR=r"C:/Users/elius/Documents/projects/youtube-music-channel/output/mira_vol1/shorts"

# (t, zoom, dx, dy, deg). Repeated state = HANG. Moves ~1.69% of the loop (30% faster, then +10% slower).
KF=[(0.00,1.00,  0,  0, 0.0),(0.090,1.00,  0,  0, 0.0),
    (0.1069,1.30, 30,-18, 1.3),(0.230,1.30, 30,-18, 1.3),
    (0.2469,1.16,-26, 12,-1.1),(0.360,1.16,-26, 12,-1.1),
    (0.3769,1.00,  0,  0, 0.0),(0.470,1.00,  0,  0, 0.0),
    (0.4869,1.28,-22,-20,-1.3),(0.610,1.28,-22,-20,-1.3),
    (0.6269,1.18, 28, 14, 1.0),(0.740,1.18, 28, 14, 1.0),
    (0.7569,1.34,-30, 16, 1.4),(0.860,1.34,-30, 16, 1.4),
    (0.8769,1.00,  0,  0, 0.0),(1.00,1.00,  0,  0, 0.0)]

def smooth(u): return u*u*(3-2*u)               # accel in + decel out = snappy
def base(u):
    for i in range(len(KF)-1):
        ta,za,xa,ya,ra=KF[i]; tb,zb,xb,yb,rb=KF[i+1]
        if ta<=u<=tb:
            local=(u-ta)/(tb-ta) if tb>ta else 0.0; e=smooth(local)
            z=za+(zb-za)*e; dx=xa+(xb-xa)*e; dy=ya+(yb-ya)*e; deg=ra+(rb-ra)*e
            if abs(zb-za)+abs(xb-xa)+abs(yb-ya) > 0.01:   # MOVE -> curved (non-linear) hand path
                s=1.0 if i%2==0 else -1.0; c=math.sin(math.pi*local)
                dx+=24*c*s; dy+=18*c*(-s); deg+=0.6*c*s
            return z,dx,dy,deg
    return KF[-1][1:]
def tremor(u):  # subtle micro-adjust while holding (integer freqs -> loop-safe)
    T=2*math.pi*u
    return (0.004*math.sin(7*T+0.3), 2.6*math.sin(5*T)+1.4*math.sin(9*T+1.0),
            2.6*math.sin(6*T+0.5)+1.4*math.sin(8*T), 0.16*math.sin(4*T+0.7))

def process(name):
    seq=f"{WORK}/{name}_seq.mp4"; au=f"{WORK}/{name}_au.wav"; out=f"{OUTDIR}/{name}.mp4"
    cap=cv2.VideoCapture(seq); N=int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); W,H=864,1280; CW=720; x0=(W-CW)//2
    p=subprocess.Popen(["ffmpeg","-y","-f","rawvideo","-pix_fmt","bgr24","-s",f"{CW}x{H}","-r","60",
        "-i","-","-i",au,"-map","0:v","-map","1:a","-c:v","libx264","-crf","16","-pix_fmt","yuv420p",
        "-c:a","aac","-b:a","192k","-shortest",out],stdin=subprocess.PIPE,stderr=subprocess.DEVNULL)
    i=0
    while True:
        r,f=cap.read()
        if not r: break
        u=i/N; z,dx,dy,deg=base(u); dz,tx,ty,td=tremor(u)
        z+=dz; dx+=tx; dy+=ty; deg+=td
        M=cv2.getRotationMatrix2D((W/2,H/2),deg,z); M[0,2]+=dx; M[1,2]+=dy
        warp=cv2.warpAffine(f,M,(W,H),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REFLECT101)
        p.stdin.write(np.ascontiguousarray(warp[:,x0:x0+CW]).tobytes()); i+=1
    cap.release(); p.stdin.close(); p.wait()
    nb=int(subprocess.check_output(["ffprobe","-v","quiet","-count_frames","-select_streams","v:0",
        "-show_entries","stream=nb_read_frames","-of","csv=p=0",out],text=True).strip())
    subprocess.run(["ffmpeg","-y","-i",out,"-vf","select=eq(n\\,0)","-frames:v","1",f"{WORK}/_a.png"],stderr=subprocess.DEVNULL)
    subprocess.run(["ffmpeg","-y","-i",out,"-vf",f"select=eq(n\\,{nb-1})","-vsync","vfr","-frames:v","1",f"{WORK}/_b.png"],stderr=subprocess.DEVNULL)
    a=cv2.imread(f"{WORK}/_a.png").astype(float); b=cv2.imread(f"{WORK}/_b.png").astype(float)
    print(f"{name}: {nb} frames | loop diff {np.abs(a-b).mean():.2f}")

for nm in sys.argv[1:] or ["mira_short_03"]:
    process(nm)
print("DONE")
