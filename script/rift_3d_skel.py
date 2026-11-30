"""OpenPose skeleton picture from the keypoints rift_3d_render.py projected from the 3D armature (shared by rift_3d_comfy / rift_3d_anypose)."""
import json
from pathlib import Path
from PIL import Image, ImageDraw


def openpose_image(path):
    """Draw the OpenPose skeleton from the keypoints Blender projected (OpenPose's own limb order and colour table)."""
    d = json.loads(Path(path).read_text()); W, H = d["width"], d["height"]
    p = {int(k): tuple(v) for k, v in d["points"].items()}
    limbs = [(1, 2), (1, 5), (2, 3), (3, 4), (5, 6), (6, 7), (1, 8), (8, 9), (9, 10), (1, 11), (11, 12), (12, 13), (1, 0)]
    cols = [(255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0), (170, 255, 0), (85, 255, 0), (0, 255, 0),
            (0, 255, 85), (0, 255, 170), (0, 255, 255), (0, 170, 255), (0, 85, 255), (0, 0, 255)]
    im = Image.new("RGB", (W, H), "black"); g = ImageDraw.Draw(im)
    r = max(1, round(min(W, H) / 128))                                                # stroke from the picture size
    for (a, b), c in zip(limbs, cols):
        g.line([p[a], p[b]], fill=c, width=r * 2)
    for k, q in p.items():
        g.ellipse([q[0] - r * 2, q[1] - r * 2, q[0] + r * 2, q[1] + r * 2], fill=cols[k % len(cols)])
    return im
