"""Upscale a finished 9:16 short to 4K vertical (2160x3840) via Real-ESRGAN x4.

PIPED / in-memory (no PNG round-trip): decode the source mp4 in-process, upscale each frame with the
Real-ESRGAN model from art.py (default anime6b), and pipe raw frames straight to ffmpeg's stdin ->
HEVC (NVENC) + the source audio. Eliminates the extract->PNG->read-back disk I/O that bottlenecked
the old frame-file version (the GPU was sitting idle waiting on 4K PNG encode), and leaves no temp
frames. Encoding on NVENC (hardware HEVC) keeps the pipe drained in real-time, so ffmpeg never
buffers raw 4K frames in SYSTEM RAM -- software libx265 couldn't keep up and piled up ~9 GB of raw
frames in ffmpeg's RSS (that was the spill: system memory, NOT VRAM).

Default: upscales the 3 Mira finals in the order 3, 1, 2.
Or: python upscale_4k.py IN.mp4 OUT.mp4   |   python upscale_4k.py 1 2  (only those shorts)."""
import sys, os, subprocess
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # src/music_channel
import art                       # sets the cache env + gives _load_upscaler / _apply_upscale[_group]
import cv2, numpy as np
from PIL import Image

PROJ=r"C:/Users/elius/Documents/projects/youtube-music-channel"
OUT=f"{PROJ}/output/mira_vol1/shorts"
TW, TH = 2160, 3840            # 4K vertical (9:16); ESRGAN x4 of 720x1280 = 2880x5120 -> resize to this
BATCH = 2                      # frames per batched-tile forward (2 = validated optimum; 3 = more system RAM)

def process(model, inp, out):
    cap=cv2.VideoCapture(inp); n=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    print(f"  {n} frames -> pipe", flush=True)
    # Encode with NVENC (hardware HEVC) -- it does 4K in real-time on the GPU's dedicated encoder block,
    # so it DRAINS the pipe as fast as we fill it. That's the real fix: libx265 (sw) couldn't keep up,
    # so ffmpeg buffered the raw 4K frames in SYSTEM RAM (~9 GB observed) -- that was the spill, not VRAM.
    # thread_queue_size also caps the input queue. Still H.265/hvc1; cq19 is visually lossless for this.
    # Carry source audio only if it HAS an audio stream (Wan/raw clips often don't -> mapping 1:a
    # would make ffmpeg exit and break the pipe).
    has_audio = bool(subprocess.run(["ffprobe","-v","error","-select_streams","a","-show_entries",
        "stream=index","-of","csv=p=0",inp], capture_output=True, text=True).stdout.strip())
    audio_args = (["-map","1:a","-c:a","aac","-b:a","192k"] if has_audio else ["-an"])
    # Derive fps from source so a non-60fps clip (e.g. raw 24fps Wan render) keeps its speed.
    fr = subprocess.run(["ffprobe","-v","error","-select_streams","v","-show_entries",
        "stream=r_frame_rate","-of","csv=p=0",inp], capture_output=True, text=True).stdout.strip() or "60"
    p=subprocess.Popen(["ffmpeg","-y","-thread_queue_size","64","-f","rawvideo","-pix_fmt","bgr24",
        "-s",f"{TW}x{TH}","-r",fr,"-i","-","-i",inp,"-map","0:v",*audio_args,
        "-c:v","hevc_nvenc","-preset","p6","-tune","hq","-rc","vbr","-cq","19","-b:v","0",
        "-pix_fmt","yuv420p","-tag:v","hvc1","-shortest",out],
        stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    def flush(frames):
        pils=[Image.fromarray(cv2.cvtColor(f, cv2.COLOR_BGR2RGB)) for f in frames]
        ups=art._apply_upscale_group(model, pils) if len(pils)>1 else [art._apply_upscale(model, pils[0])]
        for up in ups:
            a=cv2.resize(np.asarray(up), (TW,TH), interpolation=cv2.INTER_AREA)   # 2880x5120 -> 2160x3840
            p.stdin.write(np.ascontiguousarray(cv2.cvtColor(a, cv2.COLOR_RGB2BGR)).tobytes())
    buf=[]; done=0
    while True:
        r,f=cap.read()
        if not r: break
        buf.append(f)
        if len(buf)==BATCH:
            flush(buf); done+=len(buf); buf=[]
            if done % 200 == 0: print(f"  {done}/{n}", flush=True)
    if buf: flush(buf); done+=len(buf)
    cap.release(); p.stdin.close(); p.wait()
    print(f"  DONE -> {out}", flush=True)

if __name__=="__main__":
    args=sys.argv[1:]
    model=art._load_upscaler()                      # load ONCE (anime6b default); reused across shorts
    if len(args)==2 and not all(a.isdigit() for a in args):
        process(model, args[0], args[1])            # explicit:  upscale_4k.py IN.mp4 OUT.mp4
    else:
        ks=[int(a) for a in args] if args else [3,1,2]   # `upscale_4k.py 1 2` -> shorts 1,2; default 3->1->2
        for k in ks:
            print(f"=== short {k} -> 4K ===", flush=True)
            process(model, f"{OUT}/mira_short_0{k}.mp4", f"{OUT}/mira_short_0{k}_4k.mp4")
    print("ALL DONE", flush=True)
