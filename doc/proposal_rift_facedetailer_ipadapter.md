# 提案：rift 戴面具（FaceDetailer + IP-Adapter，方案一）

2026-11-28 myrealm_07。所有數值只取自 `backend/data/global/facedetailer_ipadapters.json`（= 文件 Q1～Q29 的答案）。尚未建立程式檔，等你 go。

## 檔案

```
script/rift_facedetailer_ipadapter.py   （新檔）
```

## 執行方式

```
python script/env_run.py envs/.env.dev ~/anaconda3/envs/comfyui/bin/python script/rift_facedetailer_ipadapter.py \
  <rift 圖資料夾> <面具圖資料夾> <輸出資料夾> <rift 檔名,逗號分隔> [scp 目的地]
```

例（路徑由你決定）：
```
... /media/cctsai/ai-data-02/cctsai/myrealm/eras/honnoji_1582/media/rifts \
    /media/cctsai/ai-data-02/cctsai/myrealm/rift/masks \
    <輸出資料夾：待你指定> \
    01_azuchi_1_normal.png,01_azuchi_3_normal.png,01_azuchi_5_normal.png,02_sakamoto_1_normal.png,02_sakamoto_2_normal.png \
    ms:~/Downloads/
```

## 程式碼

```python
"""Rift wears the level mask: FaceDetailer + IP-Adapter (Meshy route 1, owner 11-28). Every value comes from
backend/data/global/facedetailer_ipadapters.json; mask file per level from backend/data/global/rift_masks.json.
One gpu_mgmt job per (rift, level): kind comfyui_qimage on ai-02/2 (IPAdapter_plus is installed there only)."""
import base64, io, json, subprocess, sys                                  # stdlib only
from pathlib import Path                                                  # paths
from PIL import Image                                                     # read / save PNG

ROOT = Path(__file__).resolve().parents[1]                                # repo root
sys.path.insert(0, str(ROOT / "backend"))                                 # so provider/ imports
from provider import gpu_mgmt                                             # noqa: E402  the only way to the GPUs

RIFTS, MASKS, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])   # rift dir, mask dir, output dir (owner gives)
NAMES = sys.argv[4].split(",")                                            # rift file names to run (owner gives)
SEND = sys.argv[5] if len(sys.argv) > 5 else None                         # scp target, e.g. ms:~/Downloads/
OUT.mkdir(parents=True, exist_ok=True)                                    # output dir
CFG = json.loads((ROOT / "backend/data/global/facedetailer_ipadapters.json").read_text(encoding="utf-8"))["facedetailer_ipadapters"][0]   # Q1-Q29 answers
MASK = {m["level"]: m["mask_image"] for m in json.loads((ROOT / "backend/data/global/rift_masks.json").read_text(encoding="utf-8"))["rift_masks"]}   # level -> mask_level_N.png
IPA, FD, PRE = CFG["IPAdapterAdvanced"], CFG["FaceDetailer"], CFG["Preprocessing"]   # the three settings groups


def b64(path: Path) -> str:
    """The file as base64 (gpu_mgmt puts it into ComfyUI's input folder under the given name)."""
    return base64.b64encode(path.read_bytes()).decode()                   # bytes as they are on disk


def on_white(path: Path) -> str:
    """Q30 (Meshy 方案 A): the transparent rift picture composited on the canvas colour from the JSON, sent as 3-channel RGB."""
    im = Image.open(path).convert("RGBA")                                 # the rift picture with its alpha
    bg = Image.new("RGBA", im.size, PRE["rift_background_color"])         # #FFFFFF canvas, same size (832x1216)
    buf = io.BytesIO()                                                    # PNG in memory
    Image.alpha_composite(bg, im).convert("RGB").save(buf, "PNG")         # on white, alpha dropped
    return base64.b64encode(buf.getvalue()).decode()                      # base64 for gpu_mgmt


def graph(rift_png: str, mask_png: str, level: int, prefix: str) -> dict:
    """ComfyUI API workflow: checkpoint -> IPAdapterAdvanced (mask on white) -> FaceDetailer on the rift picture."""
    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": CFG["ckpt"]}},                 # Q3 animagine-xl-3.1
        "2": {"class_type": "LoadImage", "inputs": {"image": rift_png}},                                     # the rift picture (832x1216)
        "3": {"class_type": "LoadImage", "inputs": {"image": mask_png}},                                     # Q2 mask_level_N.png
        "4": {"class_type": "RMBG", "inputs": {"image": ["3", 0], "model": PRE["rembg_model"],               # Q23 RMBG-2.0
              "sensitivity": PRE["sensitivity"], "process_res": PRE["process_res"],                           # Q27 1.0 / 1024
              "mask_blur": PRE["mask_blur"], "mask_offset": PRE["mask_offset"],                               # Q27 0 / 0
              "refine_foreground": PRE["refine_foreground"],                                                  # Q27 False
              "background": PRE["background"], "background_color": PRE["background_color"]}},                # Q25 Color #FFFFFF
        "5": {"class_type": "IPAdapterModelLoader", "inputs": {"ipadapter_file": CFG["ipadapter_file"]}},    # ip-adapter-plus_sdxl_vit-h
        "6": {"class_type": "CLIPVisionLoader", "inputs": {"clip_name": CFG["clip_vision"]}},                # CLIP-ViT-H-14
        "7": {"class_type": "IPAdapterAdvanced", "inputs": {"model": ["1", 0], "ipadapter": ["5", 0],       # Q24 checkpoint MODEL in
              "image": ["4", 0], "clip_vision": ["6", 0],                                                     # mask on white
              "weight": IPA["weight"], "weight_type": IPA["weight_type"],                                     # Q8 0.85 / linear
              "combine_embeds": IPA["combine_embeds"], "embeds_scaling": IPA["embeds_scaling"],               # Q8 concat / V only
              "start_at": IPA["start_at"], "end_at": IPA["end_at"]}},                                         # Q8 0.0 / 1.0; attn_mask, image_negative not connected (Q12q/r)
        "8": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 1], "text": CFG["positive_by_level"][str(level)]}},   # Q26 this level's prompt
        "9": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["1", 1], "text": CFG["negative"]}},        # Q19 negative
        "10": {"class_type": "UltralyticsDetectorProvider", "inputs": {"model_name": CFG["bbox_detector"]}},  # face_yolov8m
        "11": {"class_type": "FaceDetailer", "inputs": {"image": ["2", 0], "model": ["7", 0],               # Q24 patched MODEL -> FaceDetailer
               "clip": ["1", 1], "vae": ["1", 2], "positive": ["8", 0], "negative": ["9", 0], "bbox_detector": ["10", 0],
               "guide_size": FD["guide_size"], "guide_size_for": FD["guide_size_for"], "max_size": FD["max_size"],   # 1024 / True / 1024
               "seed": FD["seed"], "steps": FD["steps"], "cfg": FD["cfg"],                                    # Q11 42 / 30 / 6.5
               "sampler_name": FD["sampler_name"], "scheduler": FD["scheduler"],                              # dpmpp_2m / karras
               "denoise": FD["denoise"], "feather": FD["feather"],                                            # Q16 0.62 / Q15 10
               "noise_mask": FD["noise_mask"], "force_inpaint": FD["force_inpaint"],                          # True / True
               "bbox_threshold": FD["bbox_threshold"], "bbox_dilation": FD["bbox_dilation"],                  # 0.5 / 15
               "bbox_crop_factor": FD["bbox_crop_factor"], "drop_size": FD["drop_size"],                      # 1.8 / 10
               "cycle": FD["cycle"], "wildcard": FD["wildcard"],                                              # 1 / ""
               "sam_detection_hint": "center-1", "sam_dilation": 0, "sam_threshold": 0.93,                    # Q12n node defaults (required inputs, unused: no SAM)
               "sam_bbox_expansion": 0, "sam_mask_hint_threshold": 0.7, "sam_mask_hint_use_negative": "False",  # Q12n node defaults
               "noise_mask_feather": FD["noise_mask_feather"], "inpaint_model": FD["inpaint_model"],          # 12 / False
               "tiled_encode": FD["tiled_encode"], "tiled_decode": FD["tiled_decode"]}},                      # False / False
        "12": {"class_type": "SaveImage", "inputs": {"images": ["11", 0], "filename_prefix": prefix}},       # the result
    }


for name in NAMES:                                                        # each rift picture the owner named
    base = Path(name).stem                                                # e.g. 01_azuchi_1_normal
    for level in CFG["levels"]:                                           # Q7 every level 1..5
        rift_png, mask_png = f"fdipa_rift_{base}.png", f"fdipa_mask_{level}.png"   # names inside ComfyUI input/
        prefix = f"fdipa_{base}_lv{level}"                                # output file name start
        o = gpu_mgmt.run("comfyui_qimage", {"workflow": graph(rift_png, mask_png, level, prefix),
                         "images": {rift_png: on_white(RIFTS / name), mask_png: b64(MASKS / MASK[level])}},
                         1800, gpu_id="ai-02/2")                          # Q5 ai-02/2, waits up to 30 min
        out = OUT / f"{prefix}.png"                                       # where it lands here
        out.write_bytes(gpu_mgmt.fetch(o["files"][0]["url"]))             # the PNG from gpu_mgmt
        print(f"{base} Lv.{level} job {o['job_id']} -> {out}", flush=True)   # status line per picture
        if SEND:                                                          # each result to the Mac at once
            subprocess.run(["scp", "-q", "-o", "BatchMode=yes", str(out), SEND], check=False)
```

## 沿用

- `provider/gpu_mgmt.run()` / `fetch()`、`images` 以 base64 帶入、`gpu_id="ai-02/2"`、scp 到 Mac：照 `script/era_rift_mask_insert.py` 的既有做法。

## 程式碼沒辦法自己決定、要問 Meshy 的

- **Q30** 5 張 rift 圖是 RGBA、背景透明（四角 alpha = 0）。ComfyUI 的 LoadImage 會丟掉 alpha，透明處的 RGB 是黑色，所以 FaceDetailer 拿到的是黑底 rift 圖。要不要先墊白底（或其他顏色）再送進 FaceDetailer？
- **Q31** `control_after_generate: fixed` 是網頁介面的選項，API 沒有這個輸入；程式固定送 seed 42，等同 fixed。（事實，非問題）
- **Q32** 輸出資料夾放哪裡？（你決定）
