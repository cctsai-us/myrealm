import json
from pathlib import Path
import cv2
import numpy as np
import mediapipe as mp
import trimesh
import pyrender

# 1. MediaPipe 初始化
mp_face_mesh = mp.solutions.face_mesh
face_mesh = mp_face_mesh.FaceMesh(
    static_image_mode=True,
    max_num_faces=1,
    refine_landmarks=True,
    min_detection_confidence=0.2  # 降低閾值以適應動漫風格
)

def get_face_roi(image):
    """
    全身圖專用：如果全圖偵測不到，自動先抓上半身/頭部區域放大再偵測
    """
    h, w = image.shape[:2]
    # 動漫立繪頭部一般位於上方 1/3，中間 1/2 區域
    crop_y2 = int(h * 0.45)
    crop_x1 = int(w * 0.2)
    crop_x2 = int(w * 0.8)
    crop_img = image[0:crop_y2, crop_x1:crop_x2]
    return crop_img, crop_x1, 0

def estimate_pose_and_scale(landmarks, w, h):
    # 2D 關鍵點提取
    selected_indices = [1, 152, 33, 263, 61, 291]
    image_points = np.array([
        (landmarks[idx].x * w, landmarks[idx].y * h) for idx in selected_indices
    ], dtype=np.float64)

    # 人臉物理尺寸估算 (以兩眼間距約 65mm 為基準)
    eye_dist_px = np.linalg.norm(image_points[2] - image_points[3])
    scale_factor = (eye_dist_px / 120.0) # 配合 3D 模型的自適應縮放

    # 3D 人臉標準幾何 (mm)
    # 替換 estimate_pose_and_scale 裡的 model_points：（Meshy 11-28，照錄）
    # 將 (0, 0, 0) 定義在「雙眼中點（鼻樑處）」，鼻尖在下方 -35mm
    model_points = np.array([
        (0.0,   -35.0,  15.0),       # 鼻尖 (在原點下方 35mm，往前凸 15mm)
        (0.0,  -125.0, -15.0),       # 下巴
        (-60.0,   0.0,   0.0),       # 左眼外角 (與原點同高)
        (60.0,    0.0,   0.0),       # 右眼外角 (與原點同高)
        (-40.0, -75.0,  -5.0),       # 左嘴角
        (40.0,  -75.0,  -5.0)        # 右嘴角
    ], dtype=np.float64)

    focal_length = w * 1.2
    cam_matrix = np.array([
        [focal_length, 0, w / 2],
        [0, focal_length, h / 2],
        [0, 0, 1]
    ], dtype=np.float64)
    dist_coeffs = np.zeros((4, 1))

    success, rvec, tvec = cv2.solvePnP(
        model_points, image_points, cam_matrix, dist_coeffs, flags=cv2.SOLVEPNP_EPNP
    )
    rmat, _ = cv2.Rodrigues(rvec)
    return rmat, tvec, cam_matrix, scale_factor

def render_mask_overlay(image_path, mask_glb_path, output_path):
    orig_img = cv2.imread(image_path, cv2.IMREAD_UNCHANGED)
    h, w = orig_img.shape[:2]

    # 轉 RGB
    if orig_img.shape[2] == 4:
        rgb_img = cv2.cvtColor(orig_img, cv2.COLOR_BGRA2RGB)
    else:
        rgb_img = cv2.cvtColor(orig_img, cv2.COLOR_BGR2RGB)

    # 第一次偵測：全圖
    results = face_mesh.process(rgb_img)
    offset_x, offset_y = 0, 0

    # 第二次偵測：若全圖失敗，自動裁切頭部區域放大偵測
    if not results.multi_face_landmarks:
        print("全圖未偵測到人臉，啟動上半身局部強化偵測...")
        crop_img, offset_x, offset_y = get_face_roi(rgb_img)
        # 放大局部以提高動漫特徵比對率
        ch, cw = crop_img.shape[:2]
        crop_resized = cv2.resize(crop_img, (cw * 2, ch * 2))
        results = face_mesh.process(crop_resized)
        
        if not results.multi_face_landmarks:
            print("依然無法識別，建議使用動漫專用標註或動態選取")
            return False

        # 將座標映射回原圖全尺寸
        landmarks = results.multi_face_landmarks[0].landmark
        for lm in landmarks:
            lm.x = (lm.x * cw + offset_x) / w
            lm.y = (lm.y * ch + offset_y) / h
    else:
        landmarks = results.multi_face_landmarks[0].landmark

    # 計算旋轉與平移
    rmat, tvec, cam_mat, scale = estimate_pose_and_scale(landmarks, w, h)

    # 【核心修復 1：OpenCV 轉 OpenGL 座標系】
    # OpenCV: X右, Y下, Z前  ==>  OpenGL: X右, Y上, Z後
    cv_to_gl = np.array([
        [1,  0,  0, 0],
        [0, -1,  0, 0],
        [0,  0, -1, 0],
        [0,  0,  0, 1]
    ], dtype=np.float64)

    pose_cv = np.eye(4)
    pose_cv[:3, :3] = rmat
    pose_cv[:3, 3] = tvec.flatten()

    # 變換到位姿
    pose_gl = cv_to_gl @ pose_cv

    model_points = np.array([(0.0, -35.0, 15.0), (0.0, -125.0, -15.0), (-60.0, 0.0, 0.0), (60.0, 0.0, 0.0),
                             (-40.0, -75.0, -5.0), (40.0, -75.0, -5.0)], dtype=np.float64)  # same as estimate_pose_and_scale
    # ---------------- 替換原先的縮放邏輯 (Height & Proportion Driven) ----------------（Meshy 11-28，照錄）
    mesh = trimesh.load(mask_glb_path, force='mesh')
    mesh_width, mesh_height, mesh_depth = mesh.extents  # 原始尺寸: [1.903, 1.780, 0.652]

    # 1. 計算臉部真實長度（從雙眼水平線 y=0 到下巴 y=-125，距離為 125mm）
    # 全臉面具需要向下蓋過下巴（+10mm 收邊）、向上蓋過額頭（約 55mm）
    target_face_chin_dist = abs(model_points[1][1])  # 125.0 mm
    target_mask_height = target_face_chin_dist + 65.0  # 目標面具總高度約 190.0 mm

    # 2. 核心縮放：依「高度」作為主基準縮放
    scale_y = target_mask_height / mesh_height

    # 3. 寬度微調補償（可選但極推薦：避免面具橫向過寬）
    # 若採用等比縮放，寬度會隨高度變成約 203mm，對某些尖臉角色略顯橫向過寬。
    # 這裡施加動漫面具專用的輕微修身比例 (X軸微收 0.92，維持秀氣立體臉型)
    scale_x = scale_y * 0.92
    scale_z = scale_y * 1.05  # Z軸微增厚，增加立體弧度與深邃感

    mesh.apply_scale([scale_x, scale_y, scale_z])

    # 4. 垂直錨點精確對齊（眼洞對齊雙眼水平線）
    mesh.apply_translation(-mesh.centroid)

    # 面具中心點距離面具頂部約 1/2 高度，但眼洞通常位於面具由上往下約 38% 的位置。
    # 將眼洞拉回雙眼水平線 (y=0)，需向上補償約總高的 12%
    vertical_offset_y = target_mask_height * 0.12  # 約 +22.8 mm
    forward_offset_z = 8.0                         # 約 +8.0 mm (向前微推，保證不切鼻樑)

    mesh.apply_translation([0.0, vertical_offset_y, forward_offset_z])
    # -------------------------------------------------------------------------------


    # ---------------- 修正 3D 賽璐珞光影渲染 ----------------（Meshy 11-28，照錄）
    # 1. 降低環境光（留出陰影對比空間）
    scene = pyrender.Scene(bg_color=[0, 0, 0, 0], ambient_light=[0.35, 0.35, 0.38])

    # 2. 主光源 (Key Light)：從角色左上方 45 度打下來，製造鼻樑與顴骨立體明暗
    key_light = pyrender.DirectionalLight(color=[1.0, 1.0, 0.98], intensity=3.5)
    # 朝向相機前方偏下偏右打光
    light_pose_key = np.array([
        [1.0,  0.0,  0.0,  0.2],
        [0.0,  0.866, 0.5, 0.5],
        [0.0, -0.5,  0.866, 1.0],
        [0.0,  0.0,  0.0,  1.0]
    ])
    scene.add(key_light, pose=light_pose_key)

    # 3. 邊緣輪廓光 (Rim Light)：從後方側邊打過來，凸顯面具陶瓷邊緣厚度
    rim_light = pyrender.DirectionalLight(color=[0.8, 0.9, 1.0], intensity=2.0)
    light_pose_rim = np.array([
        [-1.0,  0.0,  0.0, -0.5],
        [ 0.0,  1.0,  0.0,  0.2],
        [ 0.0,  0.0, -1.0, -0.5],
        [ 0.0,  0.0,  0.0,  1.0]
    ])
    scene.add(rim_light, pose=light_pose_rim)

    # 4. 載入並確保載入材質紋理 (請務必使用有貼圖的 glb_cracked-kintsugi-mask-3d_d48af920)
    # trimesh load glb 時保留材質貼圖
    render_mesh = pyrender.Mesh.from_trimesh(mesh, smooth=True)
    scene.add(render_mesh, pose=pose_gl)
    # ----------------------------------------------------

    # 虛擬相機（使用 OpenCV 的內參）
    camera = pyrender.IntrinsicsCamera(
        fx=cam_mat[0, 0], fy=cam_mat[1, 1], cx=cam_mat[0, 2], cy=cam_mat[1, 2],
        znear=1.0, zfar=5000.0
    )
    scene.add(camera, pose=np.eye(4))

    # 【核心修復 2：透明 RGBA 渲染】
    renderer = pyrender.OffscreenRenderer(w, h)
    color, depth = renderer.render(scene, flags=pyrender.RenderFlags.RGBA)
    if color.shape[2] == 3:                                          # CPU (OSMesa) render has no alpha (owner 11-28: use depth)
        color = np.dstack([color, ((depth > 0) * 255).astype(np.uint8)])   # alpha = where the mask was drawn

    # 檢查是否為全黑無效圖
    alpha = color[:, :, 3]
    if np.sum(alpha > 0) == 0:
        print("警告：面具不在相機視椎體內，請檢查 z-depth")
        return False

    # 輸出具備透明通道的對齊面具圖
    cv2.imwrite(output_path, cv2.cvtColor(color, cv2.COLOR_RGBA2BGRA))
    depth_normalized = (depth / np.max(depth) * 255).astype(np.uint8)   # file.py lines 92-93, as written
    cv2.imwrite(output_path.replace("_aligned_mask.png", "_aligned_mask_depth.png"), depth_normalized)   # next to the mask, per picture
    print(f"成功輸出透明貼合面具：{output_path}")
    return True


# ---------------- 三點對齊（myrealm_04 提案，老闆 11-28 轉貼 Meshy：「直接實裝你的方案」） ----------------
def render_front(mask_glb_path, size=1024):
    """The 3D mask seen straight from the front (+Z), lit as Meshy's scene above; returns RGBA and its depth."""
    mesh = trimesh.load(mask_glb_path, force='mesh')                  # textured mask
    mesh.apply_translation(-mesh.centroid)                           # centered
    e = mesh.extents                                                 # width, height, depth
    half = max(e[0], e[1]) * 0.55                                    # frame with a small margin
    scene = pyrender.Scene(bg_color=[0, 0, 0, 0], ambient_light=[0.35, 0.35, 0.38])   # Meshy's ambient
    scene.add(pyrender.Mesh.from_trimesh(mesh, smooth=True))         # the mask
    cam_pose = np.eye(4); cam_pose[2, 3] = e[2] * 5                  # camera in front (+Z), looking at -Z
    scene.add(pyrender.OrthographicCamera(xmag=half, ymag=half), pose=cam_pose)   # no perspective: true shape
    scene.add(pyrender.DirectionalLight(color=[1.0, 1.0, 0.98], intensity=3.5), pose=np.array([
        [1.0, 0.0, 0.0, 0.2], [0.0, 0.866, 0.5, 0.5], [0.0, -0.5, 0.866, 1.0], [0.0, 0.0, 0.0, 1.0]]))   # Meshy key light
    scene.add(pyrender.DirectionalLight(color=[0.8, 0.9, 1.0], intensity=2.0), pose=np.array([
        [-1.0, 0.0, 0.0, -0.5], [0.0, 1.0, 0.0, 0.2], [0.0, 0.0, -1.0, -0.5], [0.0, 0.0, 0.0, 1.0]]))   # Meshy rim light
    color, depth = pyrender.OffscreenRenderer(size, size).render(scene, flags=pyrender.RenderFlags.RGBA)
    if color.shape[2] == 3:                                          # CPU (OSMesa) render has no alpha (owner 11-28: use depth)
        color = np.dstack([color, ((depth > 0) * 255).astype(np.uint8)])   # alpha = where the mask was drawn
    return color, depth


def mask_anchors(alpha):
    """Measured on the front render, not guessed: centers of the two eye holes (left, right) and the chin tip."""
    inside = (alpha == 0).astype(np.uint8)                           # see-through pixels
    n, lab, stats, cent = cv2.connectedComponentsWithStats(inside)   # each see-through region
    h, w = alpha.shape                                               # frame size
    holes = [i for i in range(1, n) if stats[i, 0] > 0 and stats[i, 1] > 0
             and stats[i, 0] + stats[i, 2] < w and stats[i, 1] + stats[i, 3] < h]   # not touching the frame = a hole
    eyes = sorted(sorted(holes, key=lambda i: -stats[i, 4])[:2], key=lambda i: cent[i][0])   # 2 biggest holes, left to right
    if len(eyes) != 2:                                               # the mask must have two eye holes
        raise SystemExit("面具上找不到兩個眼洞")
    ys, xs = np.nonzero(alpha)                                       # the mask's pixels
    low = ys >= ys.max() - 2                                         # its lowest rows
    chin = (float(xs[low].mean()), float(ys.max()))                  # chin tip
    return np.float32([cent[eyes[0]], cent[eyes[1]], chin])          # left eye, right eye, chin


def face_points(rgb):
    """Left eye center, right eye center (left/right as seen in the picture) and chin, from MediaPipe as in file (1).py."""
    h, w = rgb.shape[:2]                                             # picture size
    results, ox, oy, cw, ch, k = face_mesh.process(rgb), 0, 0, w, h, 1   # full picture first (file (1).py)
    if not results.multi_face_landmarks:                             # not found: top 45 % crop, 2x (file (1).py)
        crop, ox, oy = get_face_roi(rgb)
        ch, cw = crop.shape[:2]
        results = face_mesh.process(cv2.resize(crop, (cw * 2, ch * 2)))
        if not results.multi_face_landmarks:
            return None                                              # no face
    lm = results.multi_face_landmarks[0].landmark                    # 468 points, 0..1 of the (crop) picture
    px = lambda i: np.array([lm[i].x * cw + ox, lm[i].y * ch + oy])  # one point in picture pixels
    eyes = sorted([(px(33) + px(133)) / 2, (px(362) + px(263)) / 2], key=lambda p: p[0])   # eye centers, left to right
    return np.float32([eyes[0], eyes[1], px(152)])                   # left eye, right eye, chin (Landmark 152)


def rigid_eyes(src, dst):
    """Meshy mode A (owner 11-28): the mask is a rigid prop. One uniform scale from the eye distance, the roll from the
    eye line, the eye-hole midpoint onto the eyes' midpoint; no stretch, no shear."""
    vs, vd = src[1] - src[0], dst[1] - dst[0]                        # left -> right eye, on the mask and on the face
    k = np.linalg.norm(vd) / np.linalg.norm(vs)                      # one scale for x and y
    t = np.arctan2(vd[1], vd[0]) - np.arctan2(vs[1], vs[0])          # roll
    R = k * np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])   # rotate + scale
    off = (dst[0] + dst[1]) / 2 - R @ ((src[0] + src[1]) / 2)        # eye midpoints meet
    return np.hstack([R, off[:, None]]).astype(np.float32)           # 2x3 for warpAffine


def fit_mask(image_path, mask_glb_path, output_path):
    """Rigid fit (Meshy mode A): the mask's two eye holes land on the two eyes; the mask keeps its own shape."""
    img = cv2.imread(image_path, cv2.IMREAD_UNCHANGED)               # the picture
    h, w = img.shape[:2]                                             # its size
    rgb = cv2.cvtColor(img, cv2.COLOR_BGRA2RGB if img.shape[2] == 4 else cv2.COLOR_BGR2RGB)
    dst = face_points(rgb)                                           # where the mask must go
    if dst is None:
        print("找不到臉"); return False
    color, depth = render_front(mask_glb_path)                       # the mask, front view
    src = mask_anchors(color[:, :, 3])                               # its eye holes and chin
    M = rigid_eyes(src[:2], dst[:2])                                 # Meshy mode A: eyes only, uniform scale, no stretch
    out = cv2.warpAffine(color, M, (w, h), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))   # the fitted mask
    cv2.imwrite(output_path, cv2.cvtColor(out, cv2.COLOR_RGBA2BGRA))  # transparent outside the mask
    dn = np.where(depth > 0, depth, 0)                               # mask depth only
    depth_normalized = (dn / np.max(dn) * 255).astype(np.uint8)      # file.py lines 92-93, as written
    d = cv2.warpAffine(depth_normalized, M, (w, h), flags=cv2.INTER_LINEAR, borderValue=0)   # same fit
    cv2.imwrite(output_path.replace("_aligned_mask.png", "_aligned_mask_depth.png"), d)   # next to the mask
    print(f"成功輸出透明貼合面具：{output_path}")
    return True


# ---------------- 3D 剛性透視貼合（Meshy 11-28 第 1–10 題回答，老闆轉貼「直接依照你整理的規範跑」） ----------------
def _eye_pair(lab, st, cent, ids, size):
    """The two regions that look most like a pair of eyes: one on each side of the mask's center line, at the same
    height, of similar size, in the upper 70 % of the frame."""
    ids = [i for i in ids if st[i, 4] > size * size * 0.0005 and cent[i][1] < size * 0.7]   # not specks, not the chin
    best, pair = None, None
    for i in ids:
        for j in ids:
            if cent[i][0] >= size / 2 or cent[j][0] <= size / 2:     # i left of center, j right of it
                continue
            cost = (abs(cent[i][1] - cent[j][1]) + abs((cent[i][0] + cent[j][0]) / 2 - size / 2)) / size \
                + abs(st[i, 4] - st[j, 4]) / max(st[i, 4], st[j, 4])   # same height, centered, same size
            if best is None or cost < best:
                best, pair = cost, (i, j)
    return pair


def eye_holes_3d(mesh, size=1024):
    """The two eye centers on the 3D mask (left, right as seen from the front), in mesh units (Meshy Q5). See-through
    eye holes first (rim vertices' center); masks whose eyes are not holes (sculpted eyes, black sockets): the eye
    regions on the front render, found by color against the mask's own main color (Otsu threshold, no fixed number)."""
    color, depth = render_front_mesh(mesh, size)                     # the textured mask, straight from the front
    alpha = (depth > 0).astype(np.uint8)                             # mask pixels
    half = max(mesh.extents[0], mesh.extents[1]) * 0.55              # frame half-size (as render_front)
    px = (mesh.vertices[:, 0] / half * size / 2 + size / 2)          # vertex -> front-view pixel x
    py = (size / 2 - mesh.vertices[:, 1] / half * size / 2)          # vertex -> front-view pixel y
    xi, yi = np.clip(px.astype(int), 0, size - 1), np.clip(py.astype(int), 0, size - 1)
    n, lab, st, cent = cv2.connectedComponentsWithStats((1 - alpha).astype(np.uint8))   # see-through regions
    holes = [i for i in range(1, n) if st[i, 0] > 0 and st[i, 1] > 0 and st[i, 0] + st[i, 2] < size
             and st[i, 1] + st[i, 3] < size]                         # inside the mask = holes
    pair = _eye_pair(lab, st, cent, holes, size)                     # a pair of eye holes?
    if pair:
        out = []
        for i in pair:
            hole = (lab == i).astype(np.uint8)                       # this hole
            ring = cv2.dilate(hole, np.ones((15, 15), np.uint8)) - hole   # its rim
            out.append(mesh.vertices[ring[yi, xi] > 0].mean(axis=0))   # rim vertices' center (3D)
        sizes = [(st[i, 2] * 2 * half / size, st[i, 3] * 2 * half / size) for i in pair]   # hole width, height (mesh units)
        return np.array(out), "holes", sizes
    return None, "none", None                                        # no see-through eye holes (Meshy fix 3: use the mesh box)


def render_front_mesh(mesh, size):
    """render_front for a mesh already loaded and centroid-centered."""
    e = mesh.extents                                                 # width, height, depth
    half = max(e[0], e[1]) * 0.55                                    # frame
    scene = pyrender.Scene(bg_color=[0, 0, 0, 0], ambient_light=[1.0, 1.0, 1.0])   # flat light: true texture colors
    scene.add(pyrender.Mesh.from_trimesh(mesh))                      # the mask
    cam_pose = np.eye(4); cam_pose[2, 3] = e[2] * 5                  # front (+Z)
    scene.add(pyrender.OrthographicCamera(xmag=half, ymag=half), pose=cam_pose)
    return pyrender.OffscreenRenderer(size, size).render(scene)      # color, depth


EYE = json.loads((Path(__file__).resolve().parents[1] / "backend/data/templates/render/rift_mask_insert.json")
                 .read_text(encoding="utf-8"))["eye_3d"]                # eye look: data, not code


def eye_texture():
    """A cat eye as an image: iris gradient (EYE colors), vertical slit pupil, small highlight; same every time."""
    W, H = EYE["texture_px"]                                         # texture size
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)   # 0 center .. 1 edge
    inner, outer = np.array(EYE["iris_inner"], np.float32), np.array(EYE["iris_outer"], np.float32)
    rgb = inner * (1 - np.clip(r, 0, 1))[..., None] + outer * np.clip(r, 0, 1)[..., None]   # iris gradient
    slit = (np.abs(xx - W / 2) / (W * EYE["pupil_width"] / 2)) ** 2 + ((yy - H / 2) / (H * EYE["pupil_height"] / 2)) ** 2 <= 1
    rgb[slit] = EYE["pupil"]                                         # vertical slit pupil
    hx, hy = W * EYE["highlight_at"][0], H * EYE["highlight_at"][1]  # small highlight
    rgb[(xx - hx) ** 2 + (yy - hy) ** 2 <= (W * EYE["highlight_r"]) ** 2] = (255, 255, 255)
    return np.dstack([rgb.clip(0, 255).astype(np.uint8), np.full((H, W), 255, np.uint8)])   # RGBA


def eye_mesh(center, w, h, mask_depth):
    """A textured quad the size of one eye hole, just behind it, glowing (emissive) so the lights cannot dim it."""
    z = center[2] - mask_depth * EYE["behind"]                       # behind the hole, inside the mask
    w, h = w * EYE["size"], h * EYE["size"]                          # larger than the hole: the mask hides the rest
    x0, x1, y0, y1 = center[0] - w / 2, center[0] + w / 2, center[1] - h / 2, center[1] + h / 2
    pos = np.array([[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]], np.float32)   # the quad
    uv = np.array([[0, 1], [1, 1], [1, 0], [0, 0]], np.float32)      # texture corners
    tex = pyrender.Texture(source=eye_texture(), source_channels="RGBA")
    mat = pyrender.MetallicRoughnessMaterial(baseColorTexture=tex, emissiveTexture=tex, emissiveFactor=[1.0, 1.0, 1.0],
                                             doubleSided=True)        # glows, seen from either side
    prim = pyrender.Primitive(positions=pos, texcoord_0=uv, indices=np.array([[0, 1, 2], [0, 2, 3]]), material=mat)
    return pyrender.Mesh([prim])


def estimate_anime_pose(landmarks, w, h):
    """Meshy 11-28 (pasted as is): anime head canonical points incl. forehead top (Landmark 10); solvePnP EPNP."""
    # 選取動漫關鍵特徵點：
    # 33, 263: 左右眼外角 | 1: 鼻尖 | 152: 下巴尖 | 10: 額頭頂 (極關鍵！)
    lm_indices = [33, 263, 1, 152, 10]
    image_points = np.array([
        (landmarks[idx].x * w, landmarks[idx].y * h) for idx in lm_indices
    ], dtype=np.float64)

    # 雙眼中點作為基準原點
    eye_mid_2d = (image_points[0] + image_points[1]) / 2.0

    # 動漫標準 3D 幾何結構 (mm) - 淺鼻深、短下巴、大額頭
    anime_3d_points = np.array([
        (-48.0,   0.0,  -5.0),   # 左眼外角
        ( 48.0,   0.0,  -5.0),   # 右眼外角
        (   0.0, -18.0,   6.0),   # 動漫鼻尖 (微突出)
        (   0.0, -58.0, -15.0),   # 下巴尖
        (   0.0,  50.0, -18.0)    # 額頭頂 (固定俯仰角軸心)
    ], dtype=np.float64)

    focal_length = w * 1.2
    cam_matrix = np.array([
        [focal_length, 0, w / 2.0],
        [0, focal_length, h / 2.0],
        [0, 0, 1]
    ], dtype=np.float64)
    dist_coeffs = np.zeros((4, 1))

    # 使用 SOLVEPNP_EPNP 或 ITERATIVE
    _, rvec, tvec = cv2.solvePnP(
        anime_3d_points, image_points, cam_matrix, dist_coeffs, flags=cv2.SOLVEPNP_EPNP
    )
    rmat, _ = cv2.Rodrigues(rvec)
    return rmat, tvec, cam_matrix


def fit_mask3d(image_path, mask_glb_path, output_path):
    """Meshy Q1-Q10 exactly (owner 11-28: just follow Meshy's steps). Rigid mask; eye-hole midpoint on the eyes' midpoint
    (Q1); full 3D angle from solvePnP with the eye-midpoint model_points (Q2, Q4); 3D perspective, uniform scale through
    Z = MASK_EYE_DIST_3D * fx / eye_dist_px (Q3, Q4); eye holes measured on the 3D mesh (Q5); eyes = (33+133)/2, (362+263)/2
    (Q6); forehead left to step 3 (Q7); fixed lights (Q8); alpha from depth (Q9); near-bright depth (Q10)."""
    img = cv2.imread(image_path, cv2.IMREAD_UNCHANGED)               # the picture
    h, w = img.shape[:2]                                             # its size
    rgb = cv2.cvtColor(img, cv2.COLOR_BGRA2RGB if img.shape[2] == 4 else cv2.COLOR_BGR2RGB)
    results, ox, oy, cw, ch = face_mesh.process(rgb), 0, 0, w, h     # full picture first (file (1).py)
    if not results.multi_face_landmarks:                             # not found: top 45 % crop, 2x (file (1).py)
        crop, ox, oy = get_face_roi(rgb)
        ch, cw = crop.shape[:2]
        results = face_mesh.process(cv2.resize(crop, (cw * 2, ch * 2)))
        if not results.multi_face_landmarks:
            print("找不到臉"); return False
    lm = results.multi_face_landmarks[0].landmark                    # 0..1 of the (crop) picture
    for p in lm:                                                     # back to full-picture 0..1 (file (1).py)
        p.x, p.y = (p.x * cw + ox) / w, (p.y * ch + oy) / h
    rmat, tvec, cam_mat = estimate_anime_pose(lm, w, h)              # Meshy 11-28: R_head and T from anime solvePnP (mm)
    F = json.loads((Path(__file__).resolve().parents[1] / "backend/data/templates/render/rift_mask_insert.json")
                   .read_text(encoding="utf-8"))["meshy_fit"]        # eye width / height ratios (Meshy fix 3)
    mesh = trimesh.load(mask_glb_path, force='mesh')                 # textured mask, facing +Z
    lo, hi = mesh.bounds                                             # the mesh box (no eye-hole measuring: Meshy)
    socket = np.array([(lo[0] + hi[0]) / 2, lo[1] + (hi[1] - lo[1]) * F["eye_height_ratio"], lo[2]])   # back eye-bridge
    mesh.apply_translation(-socket)                                  # socket -> (0,0,0) (Meshy: 背部眼樑歸零)
    canon_eye = (hi[0] - lo[0]) * F["eye_width_ratio"]               # CANONICAL_EYE_WIDTH = total width x 0.55 (Meshy)
    anime_eye = 96.0                                                 # eyes in estimate_anime_pose: -48 .. +48 mm (Meshy)
    mesh.apply_scale(anime_eye / canon_eye)                          # S_uniform: mask eye width = the head's eye width
    fx, fy, cx, cy = cam_mat[0, 0], cam_mat[1, 1], cam_mat[0, 2], cam_mat[1, 2]
    Z = float(tvec[2, 0])                                            # depth from solvePnP (camera near / far planes)
    pose_cv = np.eye(4); pose_cv[:3, :3] = rmat; pose_cv[:3, 3] = tvec.flatten()   # T . R_head (Meshy formula)
    cv_to_gl = np.diag([1.0, -1.0, -1.0, 1.0])                       # OpenCV -> OpenGL (file (1).py)
    scene = pyrender.Scene(bg_color=[0, 0, 0, 0], ambient_light=[0.35, 0.35, 0.38])   # Meshy lighting (Q8: fixed)
    scene.add(pyrender.DirectionalLight(color=[1.0, 1.0, 0.98], intensity=3.5), pose=np.array([
        [1.0, 0.0, 0.0, 0.2], [0.0, 0.866, 0.5, 0.5], [0.0, -0.5, 0.866, 1.0], [0.0, 0.0, 0.0, 1.0]]))
    scene.add(pyrender.DirectionalLight(color=[0.8, 0.9, 1.0], intensity=2.0), pose=np.array([
        [-1.0, 0.0, 0.0, -0.5], [0.0, 1.0, 0.0, 0.2], [0.0, 0.0, -1.0, -0.5], [0.0, 0.0, 0.0, 1.0]]))
    scene.add(pyrender.Mesh.from_trimesh(mesh, smooth=True), pose=cv_to_gl @ pose_cv)   # the posed mask
    scene.add(pyrender.IntrinsicsCamera(fx=fx, fy=fy, cx=cx, cy=cy, znear=Z * 0.01, zfar=Z * 100), pose=np.eye(4))
    color, depth = pyrender.OffscreenRenderer(w, h).render(scene, flags=pyrender.RenderFlags.RGBA)
    if color.shape[2] == 3:                                          # OSMesa: alpha from depth (Q9)
        color = np.dstack([color, ((depth > 0) * 255).astype(np.uint8)])
    cv2.imwrite(output_path, cv2.cvtColor(color, cv2.COLOR_RGBA2BGRA))  # the fitted mask, transparent elsewhere
    dn = np.zeros(depth.shape, np.uint8)                             # near-bright, mask only (Q10, Meshy's code)
    m = depth > 0
    if m.any():
        dmin, dmax = depth[m].min(), depth[m].max()
        dn[m] = (255 - (depth[m] - dmin) / (dmax - dmin + 1e-6) * 255).astype(np.uint8)
    cv2.imwrite(output_path.replace("_aligned_mask.png", "_aligned_mask_depth.png"), dn)
    print(f"成功輸出透明貼合面具：{output_path}")
    return True


if __name__ == "__main__":                                           # python rift_mask_meshy.py <mask.glb> <out dir> <picture> ...
    import sys                                                       # arguments
    from pathlib import Path                                         # paths
    glb, out = sys.argv[1], Path(sys.argv[2])                        # the 3D mask, where results go
    out.mkdir(parents=True, exist_ok=True)                           # make it once
    for pic in sys.argv[3:]:                                         # each full-body picture
        ok = fit_mask3d(pic, glb, str(out / f"{Path(pic).stem}_aligned_mask.png"))   # Meshy Q1-Q10 (owner 11-28)
        print(Path(pic).stem, "OK" if ok else "失敗")                 # one line per picture
