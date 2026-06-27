import sys; sys.path.insert(0,'src/music_channel')
import music_channel.cache_env  # noqa
import numpy as np
from controlnet_aux import OpenposeDetector
from controlnet_aux.open_pose import draw_poses
from PIL import Image

img = Image.open('output/test/9_2.png').convert('RGB')
W,H = img.size
print('image', W, H)
det = OpenposeDetector.from_pretrained('lllyasviel/Annotators')
poses = det.detect_poses(np.array(img), include_hand=True, include_face=False)
print('num poses:', len(poses))
if poses:
    b = poses[0].body
    NAMES=['nose','neck','Rsho','Relb','Rwri','Lsho','Lelb','Lwri','Rhip','Rkne','Rank','Lhip','Lkne','Lank','Reye','Leye','Rear','Lear']
    for i,kp in enumerate(b.keypoints):
        if kp is None: print(f'  {i:2d} {NAMES[i]:5s}: MISSING')
        else: print(f'  {i:2d} {NAMES[i]:5s}: x={kp.x:.3f} y={kp.y:.3f} score={kp.score:.2f}')
skel = draw_poses(poses, H, W, draw_body=True, draw_hand=True, draw_face=False)
Image.fromarray(skel).save('D:/ai-music/yt-workspace/_scratch/pose_extracted.png')
print('saved pose_extracted.png')
