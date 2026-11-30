# 提案：A + C — 面具只用深度鎖形狀、身體用 3D 骨架的 OpenPose 鎖姿勢、衣服照 prompt 從頭畫

2026-11-28 myrealm_07。改兩支既有程式（11-28 已建立），不新增檔案。

## 1. script/rift_3d_render.py — 多輸出兩張圖

在 `bpy.ops.render.render(...)` 之後加：

```python
# --- (A) mask-only depth: hide the body, render depth again (the mask still sits on the posed head) ---
for o in bpy.data.objects:
    if o.type == 'MESH' and o.parent_type != 'BONE':                                 # the body (the mask is bone-parented)
        o.hide_render = True
mask_pts = [o.matrix_world @ v.co for o in bpy.data.objects if o.type == 'MESH' and o.parent_type == 'BONE'
            for v in o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh().vertices]
mr.inputs['From Min'].default_value = min((p - cam.location).y for p in mask_pts)   # depth range = the mask itself
mr.inputs['From Max'].default_value = max((p - cam.location).y for p in mask_pts)
fo.file_slots[0].path = f"{prefix}_maskdepth_"
sc.render.filepath = os.path.join(out, f"{prefix}_maskonly.png")
bpy.ops.render.render(write_still=True)

# --- (C) OpenPose skeleton from the armature: project bone joints with the same camera ---
from bpy_extras.object_utils import world_to_camera_view
from PIL import Image, ImageDraw                                                     # Blender's bundled Python has PIL? (checked before run)
J = {                                                                                # OpenPose COCO-18 point -> (bone, head|tail)
    0: ("headfront", "tail"),         1: ("mixamorig:Neck", "head"),
    2: ("mixamorig:RightArm", "head"), 3: ("mixamorig:RightForeArm", "head"), 4: ("mixamorig:RightHand", "head"),
    5: ("mixamorig:LeftArm", "head"),  6: ("mixamorig:LeftForeArm", "head"),  7: ("mixamorig:LeftHand", "head"),
    8: ("mixamorig:RightUpLeg", "head"), 9: ("mixamorig:RightLeg", "head"), 10: ("mixamorig:RightFoot", "head"),
    11: ("mixamorig:LeftUpLeg", "head"), 12: ("mixamorig:LeftLeg", "head"), 13: ("mixamorig:LeftFoot", "head"),
}                                                                                    # 14-17 (eyes, ears): no bones in this rig -> left out
pt = {}
for k, (bn, end) in J.items():
    pb = arm.pose.bones[bn]
    w = arm.matrix_world @ (pb.tail if end == "tail" else pb.head)                    # world position of the joint
    c2 = world_to_camera_view(sc, cam, w)                                            # 0..1 in the frame
    pt[k] = (c2.x * int(W), (1 - c2.y) * int(H))
LIMBS = [(1, 2), (1, 5), (2, 3), (3, 4), (5, 6), (6, 7), (1, 8), (8, 9), (9, 10), (1, 11), (11, 12), (12, 13), (1, 0)]
COLORS = [(255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0), (170, 255, 0), (85, 255, 0), (0, 255, 0),
          (0, 255, 85), (0, 255, 170), (0, 255, 255), (0, 170, 255), (0, 85, 255), (0, 0, 255)]   # OpenPose's own colour table (format, not data)
img = Image.new("RGB", (int(W), int(H)), "black"); d = ImageDraw.Draw(img)
r = max(1, round(min(int(W), int(H)) / 128))                                         # line width from the picture size
for (a, b), col in zip(LIMBS, COLORS):
    d.line([pt[a], pt[b]], fill=col, width=r * 2)
for k, p in pt.items():
    d.ellipse([p[0] - r * 2, p[1] - r * 2, p[0] + r * 2, p[1] + r * 2], fill=COLORS[k % len(COLORS)])
img.save(os.path.join(out, f"{prefix}_openpose.png"))
```

多種姿勢＝執行時帶不同參數：`<action> <frame>`（Running_Armature / Walking_Armature 的格數）＋頭部 `yaw pitch roll`（沿用 render_maid_mask_full.py 的 Y=左右、X=俯仰、Z=歪頭）。

## 2. script/rift_3d_comfy.py — 改成從空白畫布畫

- 節點 2、12（3D 彩圖 → VAEEncode）拿掉，改 `EmptyLatentImage`（寬高讀 rift_3d.width/height），denoise 1.0。
- 兩個 ControlNet 串接：先 OpenPose（骨架圖），再深度（面具深度圖）。
- union promax 要多一個 `SetUnionControlNetType`（pose / depth）；openpose 專用模型不用。
- 模型名稱從 `rift_3d` 讀：`pose_controlnet`（三個下載好的任選其一）、`controlnet`（深度）。

## 要你決定（Meshy 沒給的值）

1. **OpenPose ControlNet strength / start / end**：Meshy 只給了深度的 0.80～0.85、0～0.85。
2. **三個姿勢模型先用哪一個測**（之後可三個都跑來比）。
3. **姿勢清單**：例如 Walking 第 0、6、12、18 格 × 頭 yaw 0、+25、-25。

骨架圖用的是 OpenPose 規格自帶的 18 點順序與顏色表，屬於格式規定，不是我們的資料。
