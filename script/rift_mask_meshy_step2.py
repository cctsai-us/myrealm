"""Meshy step 2 (owner 11-28): turn the 3D mask to the face, render RGBA + depth. Text: file (1).py, Meshy 16:39, 17:06,
17:11, 18:16 (18:20 discarded). Every range Meshy gave is tried at both ends.
Run: ~/anaconda3/envs/mask3d/bin/python script/rift_mask_meshy_step2.py <mask.glb> <out dir> <picture.png> ..."""
import os                                                                      # environment
os.environ.setdefault("PYOPENGL_PLATFORM", "osmesa")                           # CPU render (no GPU outside gpu_mgmt)
import json, sys                                                               # values, arguments
from pathlib import Path                                                       # paths
import cv2                                                                     # file (1)
import numpy as np                                                             # file (1)
import mediapipe as mp                                                         # file (1)
import trimesh                                                                 # file (1)
import pyrender                                                                # file (1)

V = json.loads((Path(__file__).resolve().parents[1] / "backend/data/global/rift_mask_meshy.json").read_text())  # Meshy's values

face_mesh = mp.solutions.face_mesh.FaceMesh(static_image_mode=True, max_num_faces=1,
                                            refine_landmarks=True, min_detection_confidence=0.2)   # file (1)


def get_face_roi(image):                                                       # file (1), as is
    h, w = image.shape[:2]                                                     # file (1)
    crop_y2, crop_x1, crop_x2 = int(h * 0.45), int(w * 0.2), int(w * 0.8)      # file (1)
    return image[0:crop_y2, crop_x1:crop_x2], crop_x1, 0                       # file (1)


def render_mask_overlay(image_path, mask_glb_path, output_path, eye_height):   # file (1) name; tried value
    orig_img = cv2.imread(image_path, cv2.IMREAD_UNCHANGED)                    # file (1)
    h, w = orig_img.shape[:2]                                                  # file (1)
    rgb_img = cv2.cvtColor(orig_img, cv2.COLOR_BGRA2RGB if orig_img.shape[2] == 4 else cv2.COLOR_BGR2RGB)   # file (1)
    results = face_mesh.process(rgb_img)                                       # file (1): whole picture
    offset_x, offset_y, cw, ch = 0, 0, w, h                                    # file (1)
    if not results.multi_face_landmarks:                                       # file (1): retry on the head area
        crop_img, offset_x, offset_y = get_face_roi(rgb_img)                   # file (1)
        ch, cw = crop_img.shape[:2]                                            # file (1)
        results = face_mesh.process(cv2.resize(crop_img, (cw * 2, ch * 2)))   # file (1): 2x
        if not results.multi_face_landmarks:                                   # file (1)
            print("依然無法識別，建議使用動漫專用標註或動態選取"); return False     # file (1)
    landmarks = results.multi_face_landmarks[0].landmark                       # file (1)
    for lm in landmarks:                                                       # file (1): back to the full picture
        lm.x = (lm.x * cw + offset_x) / w                                      # file (1)
        lm.y = (lm.y * ch + offset_y) / h                                      # file (1)
    px = lambda i: np.array([landmarks[i].x * w, landmarks[i].y * h])          # file (1) formula
    p_left = (px(33) + px(133)) / 2.0                                          # 17:06 Q6
    p_right = (px(362) + px(263)) / 2.0                                        # 17:06 Q6
    eyes_mid = (p_left + p_right) / 2.0                                        # 17:06 Q1
    eye_dist_px = np.linalg.norm(p_right - p_left)                             # 17:06 Q4
    roll = np.arctan2(p_right[1] - p_left[1], p_right[0] - p_left[0])          # 18:16 fix 1: roll; pitch 0; yaw 0

    mesh = trimesh.load(mask_glb_path, force='mesh')                           # 16:39 / 17:11: textured glb
    lo, hi = mesh.bounds                                                       # 18:16 三: bounding box
    eye_y = lo[1] + (hi[1] - lo[1]) * eye_height                               # 18:16 三: eye level 55-60 %
    mesh.apply_translation([0.0, -eye_y, 0.0])                                 # 17:11: eye midpoint to 0; 18:16: X = 0
    MASK_EYE_DIST_3D = (hi[0] - lo[0]) * V["eye_width_ratio"]                  # 18:16 三

    focal_length = w * 1.2                                                     # file (1)
    fx = fy = focal_length; cx, cy = w / 2, h / 2                              # file (1) camera
    Z = MASK_EYE_DIST_3D * fx / eye_dist_px                                    # 17:11 / 17:06 Q4
    X = (eyes_mid[0] - cx) * Z / fx                                            # 17:11
    Y = (eyes_mid[1] - cy) * Z / fy                                            # 17:11

    c, s = np.cos(roll), np.sin(roll)                                          # 18:16: roll only
    rmat = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])                        # 18:16
    pose_cv = np.eye(4); pose_cv[:3, :3] = rmat; pose_cv[:3, 3] = [X, Y, Z]    # file (1) / 17:11
    cv_to_gl = np.array([[1, 0, 0, 0], [0, -1, 0, 0], [0, 0, -1, 0], [0, 0, 0, 1]], dtype=np.float64)   # file (1)
    pose_gl = cv_to_gl @ pose_cv                                               # file (1)

    scene = pyrender.Scene(bg_color=[0, 0, 0, 0], ambient_light=[0.35, 0.35, 0.38])   # 16:39
    scene.add(pyrender.DirectionalLight(color=[1.0, 1.0, 0.98], intensity=3.5), pose=np.array(
        [[1.0, 0.0, 0.0, 0.2], [0.0, 0.866, 0.5, 0.5], [0.0, -0.5, 0.866, 1.0], [0.0, 0.0, 0.0, 1.0]]))   # 16:39 key, fixed (Q8)
    scene.add(pyrender.DirectionalLight(color=[0.8, 0.9, 1.0], intensity=2.0), pose=np.array(
        [[-1.0, 0.0, 0.0, -0.5], [0.0, 1.0, 0.0, 0.2], [0.0, 0.0, -1.0, -0.5], [0.0, 0.0, 0.0, 1.0]]))  # 16:39 rim
    scene.add(pyrender.Mesh.from_trimesh(mesh, smooth=True), pose=pose_gl)     # 16:39
    scene.add(pyrender.IntrinsicsCamera(fx=fx, fy=fy, cx=cx, cy=cy, znear=1.0, zfar=5000.0), pose=np.eye(4))   # file (1)
    color, depth = pyrender.OffscreenRenderer(w, h).render(scene, flags=pyrender.RenderFlags.RGBA)   # file (1)
    if color.shape[2] == 3:                                                    # CPU render returns no alpha
        color = np.dstack([color, ((depth > 0) * 255).astype(np.uint8)])      # 17:06 Q9
    if np.sum(color[:, :, 3] > 0) == 0:                                        # file (1)
        print("警告：面具不在相機視椎體內，請檢查 z-depth"); return False           # file (1)
    cv2.imwrite(output_path, cv2.cvtColor(color, cv2.COLOR_RGBA2BGRA))        # file (1)
    m = depth > 0                                                              # 17:06 Q10
    d_min, d_max = depth[m].min(), depth[m].max()                              # 17:06 Q10
    depth_norm = np.zeros_like(depth)                                          # 17:06 Q10
    depth_norm[m] = 255 - ((depth[m] - d_min) / (d_max - d_min + 1e-6) * 255)  # 17:06 Q10: near white
    cv2.imwrite(output_path.replace("_aligned_mask.png", "_aligned_mask_depth.png"), depth_norm.astype(np.uint8))   # 15:21 names
    return True                                                                # file (1)


if __name__ == "__main__":
    glb, out = sys.argv[1], Path(sys.argv[2])                                  # mask, output folder
    out.mkdir(parents=True, exist_ok=True)                                     # once
    for pic in sys.argv[3:]:                                                   # each picture
        for eh in V["eye_height"]:                                             # both ends of Meshy's range
            o = out / f"{Path(pic).stem}_eh{int(eh * 100)}_aligned_mask.png"
            print(o.name, render_mask_overlay(pic, glb, str(o), eh), flush=True)
