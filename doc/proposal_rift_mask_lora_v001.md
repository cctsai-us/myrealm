# 提案：Rift 面具 LoRA（v001，2026-11-27，等老闆說「可以」才動手）

## 目的
Rift 戰鬥圖＝他的便服 2.5D 圖，**只重畫臉**，由模型自己畫出他那一級的面具。遮罩外的像素逐一沿用原圖（頭髮、帽子、衣服、去背輪廓完全不變）。

## 一、訓練資料（只用現有的圖，不新產）
- 來源：`/media/cctsai/ai-data-02/cctsai/myrealm/rift/masks/`
  - 正面 5 張：`mask_level_1..5.png`；
  - 視角 60 張：`views/`，每個面具 12 張＝左 3/4、右 3/4、側面、上方，各有大中小。
- 每個面具 13 張，共 65 張。背景改成淺灰，尺寸 1024×1024。
- 說明文字＝觸發詞＋面具名稱（取自 `figures/rift/templates/levels.json` 的 en）＋視角。不寫畫風字。
  - 例：`riftmask_fox, a white fox mask with red markings and a thin gold crack, three-quarter view from the left`
- 觸發詞：`riftmask_white`、`riftmask_gray`、`riftmask_crimson`、`riftmask_fox`、`riftmask_oni`。名稱取自 views 的檔名。

## 二、訓練設定（照 `~/dev/lora_train/train_anima_style.sh`，就是訓練 mymaid25d 那一次用的）
- 工具：DiffSynth-Studio，conda env `lora_train`，基底 `anima-preview3-base`。
- 設定：rank 32、lr 1e-4、資料重複 3 次、4 輪、每輪存一個檔；資料和輸出都放在 19 TB 硬碟。
- 時間：上次 100 張 × 3 約 9 分鐘一輪；這次 65 張 × 3，預估 4 輪共約 25 分鐘。
- 轉檔：用 `convert_anima_lora.py` 轉成 ComfyUI 能讀的格式，放進 `ComfyUI/models/loras/`。

## 三、新增的檔案（不改任何現有檔案）
| 檔案 | 內容 |
|---|---|
| `~/dev/lora_train/prep_rift_mask.py` | 準備 65 張圖和 metadata.csv（仿 prep_anima_style.py） |
| `~/dev/lora_train/train_rift_mask.sh` | 訓練（仿 train_anima_style.sh，只換資料、輸出和卡號） |
| `script/era_rift_mask_lora.py` | 產戰鬥圖，見第四節 |

## 四、產戰鬥圖（訓練完成後）
1. FaceSegment 找臉：只取最大的一塊，切在下巴，擴大到眉毛和兩頰。
2. 頭部放大到 1024。用 Anima＋`mymaid25d`(0.5)＋面具 LoRA，加上他那一級的觸發詞，以 inpaint 只重畫臉的遮罩範圍。這張卡要用 anima 卡，不用 ai-02/0。
3. 縮回原大小，只把遮罩內的像素貼回去。
4. 驗證：
   - 用程式逐像素比對遮罩外的區域，差異必須是 0；
   - 每一級先做 1 位，共 5 位，看 100% 原尺寸，並排給老闆看。

## 五、風險（先說清楚）
- 訓練圖只有「面具本身」，沒有「戴在臉上的面具」。模型可能畫得出面具，但貼合臉形的程度要等測試才知道。
- views 是立體算圖的風格。LoRA 強度太高時，面具可能帶有 3D 質感，所以測試時強度分 0.6、0.8、1.0 三種。
- 如果測試不過：用測試裡畫得好的「戴上面具的人」當第二版訓練資料，再訓練一次。

## 六、只經過 gpu_mgmt（老闆 11-27：ONLY USE GPU MGMT）
- 11-27 查過：gpu_mgmt 目前只有 comfyui、comfyui_anima、comfyui_edit、comfyui_image、comfyui_qimage、comfyui_video，**沒有訓練用的工作類型**。
- gpu_mgmt 歸 0050tech 管，我不改。要訓練，得先請 0050tech 加一個 Anima LoRA 訓練類型（老闆核准後）。

## 七、訓練資料準備程式（新檔 `~/dev/lora_train/prep_rift_mask.py`，等老闆 OK 才建立）
gpu_mgmt 的 `lora_anima_train`（0050tech 11-27，卡 1）只吃「資料夾＋metadata.csv」，所以這支只負責準備資料，不碰 GPU。
```python
"""Rift mask LoRA training data (proposal_rift_mask_lora_v001): the 5 front masks + 60 views, grey background, 1024², captions
= trigger + the mask's own words from levels.json + the view. Only existing pictures, nothing generated."""
import csv, json, sys                                                     # stdlib only
from pathlib import Path                                                  # paths
from PIL import Image                                                     # image I/O

M = Path("/media/cctsai/ai-data-02/cctsai/myrealm/rift/masks")            # the owner's masks (front + views/)
LV = json.loads((Path.home() / "dev/myrealm/backend/data/figures/rift/templates/levels.json").read_text())["levels"]   # mask words per level
dst = Path(sys.argv[1]); dst.mkdir(parents=True, exist_ok=True)           # dataset dir under lora_train (gpu_mgmt input)
VIEW = {"left34": "three-quarter view from the left", "right34": "three-quarter view from the right",
        "side": "side view", "top": "view from above"}                     # view words for the file-name parts
rows = []                                                                 # (file, caption) for metadata.csv
for v in sorted((M / "views").glob("mask_*_*_*_*.png")):                  # e.g. mask_4_fox_left34_L.png
    _, lv, name, view, _size = v.stem.split("_")                          # level, mask name, view, size
    rows.append((v, f"riftmask_{name}, {LV[int(lv) - 1]['en']}, {VIEW[view]}, mask only, plain grey background"))
names = {v.stem.split("_")[1]: v.stem.split("_")[2] for v in (M / "views").glob("mask_*.png")}   # level -> name from the view files
for lv, name in sorted(names.items()):                                    # the 5 front pictures
    rows.append((M / f"mask_level_{lv}.png", f"riftmask_{name}, {LV[int(lv) - 1]['en']}, front view, mask only, plain grey background"))
out = []                                                                  # rows written
for src, cap in rows:
    im = Image.open(src).convert("RGBA")                                  # transparent cut-out
    bg = Image.new("RGBA", im.size, (200, 200, 204, 255)); bg.alpha_composite(im)   # grey, so white masks keep their edge
    fn = f"{src.stem}.png"; bg.convert("RGB").resize((1024, 1024), Image.LANCZOS).save(dst / fn)   # one size for all
    out.append((fn, cap))
with open(dst / "metadata.csv", "w", newline="") as f:                    # the format DiffSynth / gpu_mgmt reads
    w = csv.writer(f); w.writerow(["image", "prompt"]); w.writerows(out)
print(len(out), "張")                                                     # expect 65
```
送工作（老闆在 gpu_mgmt 套用 migration 0015 並重啟之後）：`POST /jobs kind=lora_anima_train input={"dataset": ".../lora_train/data_rift_mask", "name": "riftmask_v1"}`，金鑰用 header 檔，不放在指令列。

## 八、產戰鬥圖程式（新檔 `script/era_rift_mask_lora.py`，等老闆 OK 才建立）
舊的兩支腳本一 import 就會執行，所以函式照抄（找臉的清理、讀設定），不改舊檔。
```python
"""Rift battle picture = his 2.5D normal with ONLY the face repainted by Anima + mymaid25d + riftmask LoRA (proposal v001 §4).
Pixels outside the face mask are copied from the normal picture and checked to be identical."""
import base64, copy, io, json, random, sys                               # standard library
from pathlib import Path                                                 # paths
import numpy as np                                                       # mask maths
from PIL import Image, ImageFilter                                       # images
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "backend"))
from provider import gpu_mgmt                                            # noqa: E402  the only way to the GPUs
import os, httpx                                                         # admin API call
from scipy import ndimage                                                # face blob clean-up
PARTS = ["Skin", "Nose", "Left-eye", "Right-eye", "Left-eyebrow", "Right-eyebrow", "Mouth", "Upper-lip", "Lower-lip"]   # face parts (as era_rift_mask_hd.py)
def b64(im): buf = io.BytesIO(); im.save(buf, "PNG"); return base64.b64encode(buf.getvalue()).decode()   # picture -> base64
def setting(key):                                                        # as era_gen_media.py: a setting through the admin API
    r = httpx.get(f"http://localhost:4800/api/v1/admin/settings/{key}", headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=15)
    r.raise_for_status(); return r.json()["value"]
def clean(mask):                                                         # as clean_faceseg.py: largest blob, holes filled, cut at the jaw
    m = np.asarray(mask.convert("L")) > 127; lab, k = ndimage.label(m)
    if k == 0: raise RuntimeError("no face found")
    face = ndimage.binary_fill_holes(ndimage.binary_closing(lab == 1 + int(np.argmax(ndimage.sum(m, lab, range(1, k + 1)))), iterations=3))
    rows = face.sum(1); ys = np.nonzero(rows)[0]; peak = ys.min() + int(np.argmax(rows[ys.min():ys.max() + 1]))
    face[next((y for y in range(peak, ys.max() + 1) if rows[y] < 0.6 * rows[peak]), ys.max() + 1):] = False
    return Image.fromarray((face * 255).astype("uint8"))
ERA, NORMAL, MASKS, OUT, LORA, STR = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]), sys.argv[5], float(sys.argv[6])
ONLY = set(sys.argv[7].split(",")) if len(sys.argv) > 7 else None        # e.g. "01,03,06,10,25"
OUT.mkdir(parents=True, exist_ok=True)
G = json.loads((ROOT / "backend/data/templates/render/new_maid.json").read_text())["graph"]   # approved Anima graph
LV = {str(l["rank"]): l for l in json.loads((ROOT / "backend/data/figures/rift/templates/levels.json").read_text())["levels"]}
NAME = {p.stem.split("_")[1]: p.stem.split("_")[2] for p in (MASKS / "views").glob("mask_*.png")}   # level -> trigger name
NEG = setting("new_maid_negative")                                       # the same negative words as every maid (admin setting)
for i, r in enumerate(json.loads(Path(ERA).read_text())["universe"]["rift"]["list"]):
    n = f"{i + 1:02d}"; base = f"rift_{n}_{r['site']}_{r['event_no']}"
    if ONLY and n not in ONLY: continue                                  # only the asked rifts
    full = Image.open(NORMAL / f"{base}_normal.png").convert("RGBA"); W, H = full.size
    rgb = Image.alpha_composite(Image.new("RGBA", full.size, "white"), full).convert("RGB")   # white behind for the models
    fs = {"1": {"class_type": "LoadImage", "inputs": {"image": f"fs_{base}.png"}},             # 1. FaceSegment finds the face
          "2": {"class_type": "FaceSegment", "inputs": {"images": ["1", 0], **{p: True for p in PARTS}, "process_res": 1216, "mask_blur": 0,
                "mask_offset": 0, "invert_output": False, "unload_model": False, "background": "Alpha", "background_color": "#222222"}},
          "3": {"class_type": "SaveImage", "inputs": {"images": ["2", 2], "filename_prefix": f"fs_{base}"}}}
    o = gpu_mgmt.run("comfyui_edit", {"workflow": fs, "images": {f"fs_{base}.png": b64(rgb)}}, 1800, gpu_id="ai-02/0")
    fm = clean(Image.open(io.BytesIO(gpu_mgmt.fetch(o["files"][0]["url"]))))
    ys, xs = np.nonzero(np.asarray(fm) > 20); top = full.getchannel("A").getbbox()[1]
    if ys.min() > top + (H - top) * 0.25: print(n, "找不到臉（偵測在頭部以下），跳過"); continue   # no wrong placement this time
    fm = fm.filter(ImageFilter.MaxFilter(31)).filter(ImageFilter.GaussianBlur(4))   # grow to brow, cheeks, under the chin
    ys, xs = np.nonzero(np.asarray(fm) > 20); cx, cy = (xs.min() + xs.max()) // 2, (ys.min() + ys.max()) // 2
    s = int(max(np.ptp(xs), np.ptp(ys)) * 2.0); box = (max(0, cx - s // 2), max(0, cy - s // 2), min(W, cx + s // 2), min(H, cy + s // 2))
    g = copy.deepcopy(G)                                                 # 2. Anima inpaint of the face only, head at 1024
    g["11"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["4", 0], "lora_name": LORA, "strength_model": STR}}
    g["8"]["inputs"]["model"] = ["11", 0]
    g["5"]["inputs"]["text"] = f"mymaid25d, riftmask_{NAME[str(r['level'])]}, wearing a {LV[str(r['level'])]['en']}, the mask covers the whole face, head close-up"
    g["6"]["inputs"]["text"] = NEG; g["8"]["inputs"]["seed"] = random.randint(1, 2**31 - 1); g["10"]["inputs"]["filename_prefix"] = f"rm_{base}"
    g["20"] = {"class_type": "LoadImage", "inputs": {"image": f"h_{base}.png"}}
    g["21"] = {"class_type": "LoadImageMask", "inputs": {"image": f"m_{base}.png", "channel": "red"}}
    g["22"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["20", 0], "vae": ["3", 0]}}
    g["23"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["22", 0], "mask": ["21", 0]}}
    g["8"]["inputs"]["latent_image"] = ["23", 0]; del g["7"]
    head = rgb.crop(box).resize((1024, 1024), Image.LANCZOS); hm = fm.crop(box).resize((1024, 1024), Image.LANCZOS)
    o = gpu_mgmt.run("comfyui_anima", {"workflow": g, "images": {f"h_{base}.png": b64(head), f"m_{base}.png": b64(hm.convert("RGB"))}}, 1800, gpu_id="ai-02/2")
    new = Image.open(io.BytesIO(gpu_mgmt.fetch(o["files"][0]["url"]))).convert("RGBA").resize((box[2] - box[0], box[3] - box[1]), Image.LANCZOS)
    res = full.copy(); new.putalpha(fm.crop(box)); res.alpha_composite(new, box[:2])  # 3. only the mask area goes back
    out = np.asarray(fm) == 0                                            # 4. outside the mask must be byte-identical
    same = (np.asarray(res)[out] == np.asarray(full)[out]).all()
    res.save(OUT / f"{base}_battle_suit.png"); print(n, "ok" if same else "遮罩外有差異！", flush=True)
```
