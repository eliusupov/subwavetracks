import sys; sys.path.insert(0,'src/music_channel')
import music_channel.cache_env  # noqa
import numpy as np
from controlnet_aux.open_pose import Keypoint, BodyResult, PoseResult, draw_poses
from PIL import Image

img = Image.open('output/test/9_2.png').convert('RGB'); W,H = img.size
KP = {
 'nose':(0.25,0.135),'neck':(0.32,0.25),
 'Rsho':(0.29,0.31),'Relb':(0.20,0.46),'Rwri':(0.14,0.61),
 'Lsho':(0.45,0.29),'Lelb':(0.47,0.44),'Lwri':(0.44,0.56),
 'Rhip':(0.34,0.64),'Rkne':(0.47,0.80),'Rank':(0.60,0.885),
 'Lhip':(0.42,0.63),'Lkne':(0.52,0.81),'Lank':(0.64,0.89),
 'Reye':(0.235,0.12),'Leye':(0.285,0.118),'Rear':(0.215,0.14),'Lear':(0.31,0.132),
}
ORDER=['nose','neck','Rsho','Relb','Rwri','Lsho','Lelb','Lwri','Rhip','Rkne','Rank','Lhip','Lkne','Lank','Reye','Leye','Rear','Lear']
kps=[Keypoint(KP[n][0],KP[n][1],1.0,i) for i,n in enumerate(ORDER)]
pose=PoseResult(BodyResult(kps,1.0,18),None,None,None)
skel=draw_poses([pose],H,W,draw_body=True,draw_hand=False,draw_face=False)
ov=(0.55*np.asarray(img,float)+0.45*np.asarray(Image.fromarray(skel),float)).clip(0,255).astype('uint8')
Image.fromarray(ov).save('D:/ai-music/yt-workspace/_scratch/skel_overlay.png')
print('saved')
