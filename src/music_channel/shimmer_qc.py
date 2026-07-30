import glob
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image


def frames(path,n=16):
    d=tempfile.mkdtemp()
    subprocess.run(["ffmpeg","-y","-i",path,"-vf","scale=320:568","-frames:v",str(n),os.path.join(d,"f%03d.png")],
                   stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    fs=sorted(glob.glob(os.path.join(d,"*.png")))
    return [np.asarray(Image.open(f).convert("L"),dtype=np.float32) for f in fs]
for path in sys.argv[1:]:
    fr=frames(path)
    if len(fr)<3: print(path,"short"); continue
    H,W=fr[0].shape
    bg=np.ones((H,W),bool); bg[int(H*0.05):, int(W*0.30):int(W*0.80)]=False
    diffs=[np.abs(fr[i+1]-fr[i]) for i in range(len(fr)-1)]
    md=np.mean(diffs,axis=0)
    name=os.path.basename(path)
    print(f"{name:30s} whole={md.mean():5.2f}  background={md[bg].mean():5.2f}  {'>> SHIMMER' if md[bg].mean()>1.2 else 'ok'}")
