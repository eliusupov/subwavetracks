import sys
sys.path.insert(0,'D:/ai-music/ComfyUI/custom_nodes/comfyui_controlnet_aux/src')
sys.path.insert(0,'src/music_channel')
import music_channel.cache_env  # noqa
import numpy as np
from PIL import Image
from custom_controlnet_aux.dwpose import DwposeDetector
print("[dw] loading DWPose (yolox_l + dw-ll_ucoco_384)...",flush=True)
det=DwposeDetector.from_pretrained("yzd-v/DWPose","yzd-v/DWPose",
    det_filename="yolox_l.onnx", pose_filename="dw-ll_ucoco_384.onnx", torchscript_device="cpu")
img=Image.open('output/test/9_2.png').convert('RGB')
print("[dw] detecting on 9_2.png...",flush=True)
pose_img, od = det(img, output_type="np", include_body=True, include_hand=True, include_face=False, image_and_json=True)
people = od.get("people", []) if isinstance(od,dict) else []
print(f"[dw] people detected: {len(people)}")
if people:
    bk=people[0].get("pose_keypoints_2d", [])
    n=sum(1 for i in range(0,len(bk),3) if bk[i+2]>0.3)
    print(f"[dw] body keypoints with conf>0.3: {n}/18")
Image.fromarray(pose_img).save("D:/ai-music/yt-workspace/_scratch/dw_detected.png")
ov=(0.5*np.asarray(img.resize((pose_img.shape[1],pose_img.shape[0])),float)+0.5*pose_img.astype(float)).clip(0,255).astype('uint8')
Image.fromarray(ov).save("D:/ai-music/yt-workspace/_scratch/dw_overlay.png")
print("[dw] saved dw_detected.png + dw_overlay.png")
