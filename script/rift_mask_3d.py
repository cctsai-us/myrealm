"""Rift mask, steps 1-2 of doc/rift_mask_meshy_method.md (owner's file.py, 11-28): MediaPipe Face Mesh head pose -> the 3D
mask (Meshy .glb) rotated onto the face, rendered on CPU (OSMesa, no GPU) -> aligned mask RGBA + depth, same size as his picture.
Fixes to file.py: head crop upscaled before detection (anime faces are small in a full-body picture), OpenCV->OpenGL axes, the
mask's own size/offset matched to the face model (eye line, nose), one face only.
PYOPENGL_PLATFORM=osmesa LD_LIBRARY_PATH=$HOME/anaconda3/envs/mask3d/lib ~/anaconda3/envs/mask3d/bin/python script/rift_mask_3d.py <mask.glb> <out dir> <picture.png>..."""
import sys
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
import pyrender
import trimesh

GLB, OUT, PICS = Path(sys.argv[1]), Path(sys.argv[2]), [Path(p) for p in sys.argv[3:]]
OUT.mkdir(parents=True, exist_ok=True)
FM = mp.solutions.face_mesh.FaceMesh(static_image_mode=True, max_num_faces=1, refine_landmarks=True, min_detection_confidence=0.3)
MODEL = np.array([(0.0, 0.0, 0.0), (0.0, -330.0, -65.0), (-225.0, 170.0, -135.0), (225.0, 170.0, -135.0),
                  (-150.0, -150.0, -125.0), (150.0, -150.0, -125.0)])          # file.py face model (nose, chin, eyes, mouth), mm
IDX = [1, 152, 33, 263, 61, 291]                                                 # matching Face Mesh landmarks
GL_FROM_CV = np.diag([1.0, -1.0, -1.0, 1.0])                                     # OpenCV camera (y down, z fwd) -> OpenGL (y up, z back)

SCENE = trimesh.load(GLB)                                                        # textured mask, faces +Z, y up, about [-1,1]
B = SCENE.bounds; W_MASK = B[1, 0] - B[0, 0]                                     # mask width (units)
SCALE = 780.0 / W_MASK                                                           # mask eye-to-bottom = face eye-to-chin (anime faces are long below the eyes)
EYE_Y = B[0, 1] + (B[1, 1] - B[0, 1]) * 0.63                                     # eye-hole height on the mask (from its front render)
FIT = np.eye(4); FIT[:3, :3] *= SCALE                                            # mask units -> mm
FIT[:3, 3] = (0.0, 170.0 - EYE_Y * SCALE, -B[1, 2] * SCALE + 20.0)               # eye holes on the eye line, front just over the nose


def head_crop(rgba):
    """The head square (top of the figure, 28% of its height), upscaled to 1024, and where it came from."""
    a = rgba[:, :, 3]; ys, xs = np.nonzero(a > 0); top = ys.min(); s = int((ys.max() - top) * 0.28)
    cx = int(np.median(xs[ys < top + s])); x0 = max(0, cx - s // 2)
    return (x0, top, s), cv2.resize(rgba[top:top + s, x0:x0 + s], (1024, 1024), interpolation=cv2.INTER_CUBIC)


for pic in PICS:
    rgba = cv2.cvtColor(cv2.imread(str(pic), cv2.IMREAD_UNCHANGED), cv2.COLOR_BGRA2RGBA)
    (x0, y0, s), crop = head_crop(rgba)
    rgb = (crop[:, :, :3] * (crop[:, :, 3:4] / 255.0) + 255 * (1 - crop[:, :, 3:4] / 255.0)).astype(np.uint8)
    res = FM.process(rgb)
    if not res.multi_face_landmarks:
        print(pic.name, "沒找到臉", flush=True); continue
    lm = res.multi_face_landmarks[0].landmark
    img_pts = np.array([(lm[i].x * 1024, lm[i].y * 1024) for i in IDX])
    K = np.array([[1024.0, 0, 512], [0, 1024.0, 512], [0, 0, 1]])                # file.py camera (focal = width)
    ok, rv, tv = cv2.solvePnP(MODEL, img_pts, K, np.zeros((4, 1)), flags=cv2.SOLVEPNP_ITERATIVE)
    R, _ = cv2.Rodrigues(rv); pose = np.eye(4); pose[:3, :3] = R; pose[:3, 3] = tv.ravel()
    sc = pyrender.Scene(bg_color=[0, 0, 0, 0], ambient_light=[0.7, 0.7, 0.7])
    for node_name, geom in SCENE.geometry.items():                               # the mask, placed on the face
        sc.add(pyrender.Mesh.from_trimesh(geom), pose=GL_FROM_CV @ pose @ FIT)
    cam = pyrender.IntrinsicsCamera(fx=1024.0, fy=1024.0, cx=512, cy=512, znear=10.0, zfar=100000.0)
    sc.add(cam, pose=np.eye(4)); sc.add(pyrender.DirectionalLight(intensity=2.0), pose=np.eye(4))
    col, depth = pyrender.OffscreenRenderer(1024, 1024).render(sc, flags=pyrender.RenderFlags.RGBA)
    if col.shape[2] == 3:                                                        # OSMesa gives RGB: alpha = where the mask is
        col = np.dstack([col, ((depth > 0) * 255).astype(np.uint8)])
    small = cv2.resize(col, (s, s), interpolation=cv2.INTER_AREA)                # back to his picture's scale
    full = np.zeros_like(rgba); h, w = full.shape[:2]
    full[y0:y0 + s, x0:x0 + s] = small[:min(s, h - y0), :min(s, w - x0)]
    cv2.imwrite(str(OUT / f"{pic.stem}_aligned_mask.png"), cv2.cvtColor(full, cv2.COLOR_RGBA2BGRA))
    d = np.zeros((h, w), np.uint8); dz = depth > 0
    if dz.any():
        dn = np.zeros_like(depth); dn[dz] = 255 - 200 * (depth[dz] - depth[dz].min()) / max(1e-6, np.ptp(depth[dz]))
        d[y0:y0 + s, x0:x0 + s] = cv2.resize(dn.astype(np.uint8), (s, s))[:min(s, h - y0), :min(s, w - x0)]
    cv2.imwrite(str(OUT / f"{pic.stem}_aligned_mask_depth.png"), d)
    ov = rgba.copy(); a = full[:, :, 3:4] / 255.0; ov[:, :, :3] = (ov[:, :, :3] * (1 - a) + full[:, :, :3] * a).astype(np.uint8)
    cv2.imwrite(str(OUT / f"{pic.stem}_overlay.png"), cv2.cvtColor(ov, cv2.COLOR_RGBA2BGRA))   # rough pre-composite (check)
    print(pic.name, "對齊完成", flush=True)
