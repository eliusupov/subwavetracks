import sys, json
sys.path.insert(0,'D:/ai-music/ComfyUI/custom_nodes/comfyui_controlnet_aux/src')
sys.path.insert(0,'src/music_channel')
import music_channel.cache_env  # noqa
from PIL import Image
from custom_controlnet_aux.dwpose import DwposeDetector
det=DwposeDetector.from_pretrained("yzd-v/DWPose","yzd-v/DWPose",
    det_filename=None, pose_filename="dw-ll_ucoco_384.onnx", torchscript_device="cpu")
img=Image.open('output/test/0_0.png').convert('RGB'); W,H=img.size
_, od = det(img, output_type="np", include_body=True, include_hand=False, include_face=False, image_and_json=True)
ppl=od["people"]; bk=ppl[0]["pose_keypoints_2d"]
NAMES=['nose','neck','Rsho','Relb','Rwri','Lsho','Lelb','Lwri','Rhip','Rkne','Rank','Lhip','Lkne','Lank','Reye','Leye','Rear','Lear']
kp={NAMES[i]:(round(bk[i*3],1),round(bk[i*3+1],1),round(bk[i*3+2],3)) for i in range(18)}
kp["_imgsize"]=[W,H]
json.dump(kp, open('D:/ai-music/yt-workspace/_scratch/detected_kp0.json','w'), indent=1)
print("imgsize",W,H,"| detected (px):")
for n in NAMES: print(f"  {n:5s} {kp[n]}")
