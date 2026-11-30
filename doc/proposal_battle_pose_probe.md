# 提案：戰鬥姿勢試跑（Anima-Control-Pose，凜一位，有控制 / 沒控制各 1 張）（未動）

只用現有程式：送工作用 `backend/provider/gpu_mgmt.run()`（worker 也用它），取圖用 `gpu_mgmt.fetch()`；
凜的提示詞、negative 從 dev 管理 API 讀（不寫在程式裡）；姿勢字、參考圖裁切範圍、卡、強度都放在範本 JSON。
參考圖隨工作以 base64 帶過去（worker 的做法），不動 ComfyUI 的 input/。
結果存到大硬碟 `/media/cctsai/ai-data-02/cctsai/myrealm_probes/battle_pose/`，我先看全尺寸再傳 Mac。

## 1. backend/data/templates/render/battle_pose.json（新增）
```json
{
  "_comment": "Battle pose probe (CC 2026-11-27): new_maid.json + Anima-Control-Pose Preview-2 (Claquasse). Skeleton from a reference picture (AnimaPoseControl), VAE-encoded, applied with AnimaControlApply. script/examples/battle_pose_probe.py fills __PROMPT__, __NEG__, __SEED__, __PREFIX__, __POSE_REF__, __STRENGTH__.",
  "version": 1,
  "kind": "comfyui_anima",
  "gpu_id": "ai-02/2",
  "strengths": [1.0, 0.0],
  "pose_ref": {"src": "/media/cctsai/ai-data-02/cctsai/myrealm_probes/battle_pose/MyM8_battle_reference.png",
               "crop": [0, 380, 480, 1150], "name": "battle_pose_ref.png"},
  "swap": {"from": "standing, front view", "to": "fighting stance, clenched fists raised, half-turned body"},
  "graph": {
    "1":  {"_note": "Anima merge base", "class_type": "UNETLoader",
           "inputs": {"unet_name": "FnMoChIrMrgBl5_int8ConvRot.safetensors", "weight_dtype": "default"}},
    "4":  {"_note": "our 2.5D maid LoRA", "class_type": "LoraLoaderModelOnly",
           "inputs": {"model": ["1", 0], "lora_name": "mymaid25d_anima_c_e3.safetensors", "strength_model": 0.5}},
    "11": {"_note": "pose control LoRA (author: strength 1)", "class_type": "LoraLoaderModelOnly",
           "inputs": {"model": ["4", 0], "lora_name": "anima_pose_preview2.safetensors", "strength_model": 1.0}},
    "2":  {"_note": "Anima text encoder", "class_type": "CLIPLoader",
           "inputs": {"clip_name": "qwen_3_06b_base.safetensors", "type": "stable_diffusion", "device": "default"}},
    "3":  {"_note": "image VAE", "class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
    "12": {"_note": "the reference picture (sent with the job)", "class_type": "LoadImage", "inputs": {"image": "__POSE_REF__"}},
    "13": {"_note": "skeleton from the picture (author default R0_thin)", "class_type": "AnimaPoseControl",
           "inputs": {"image": ["12", 0], "style": "R0_thin", "hands": true, "face": true, "feet": true,
                      "redetect": true, "resolution": 1216, "pose_json": ""}},
    "14": {"_note": "skeleton to the output size", "class_type": "ImageScale",
           "inputs": {"image": ["13", 0], "upscale_method": "nearest-exact", "width": 832, "height": 1216, "crop": "disabled"}},
    "15": {"_note": "skeleton into latent space", "class_type": "VAEEncode", "inputs": {"pixels": ["14", 0], "vae": ["3", 0]}},
    "16": {"_note": "apply the control (0.0 = no control)", "class_type": "AnimaControlApply",
           "inputs": {"model": ["11", 0], "control_latent": ["15", 0],
                      "control_embedder_path": "anima_pose_preview2.safetensors", "strength": "__STRENGTH__"}},
    "17": {"_note": "as the author's demo", "class_type": "CFGZeroStar", "inputs": {"model": ["16", 0]}},
    "5":  {"_note": "positive", "class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": "__PROMPT__"}},
    "6":  {"_note": "negative", "class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": "__NEG__"}},
    "7":  {"_note": "portrait size (as new_maid)", "class_type": "EmptySD3LatentImage", "inputs": {"width": 832, "height": 1216, "batch_size": 1}},
    "8":  {"_note": "30 steps, cfg 4 (as new_maid)", "class_type": "KSampler",
           "inputs": {"model": ["17", 0], "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["7", 0],
                      "seed": "__SEED__", "steps": 30, "cfg": 4.0, "sampler_name": "er_sde", "scheduler": "simple", "denoise": 1.0}},
    "9":  {"_note": "decode", "class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
    "10": {"_note": "save", "class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": "__PREFIX__"}},
    "18": {"_note": "save the skeleton too", "class_type": "SaveImage", "inputs": {"images": ["13", 0], "filename_prefix": "__PREFIX___skeleton"}}
  }
}
```

## 2. script/examples/battle_pose_probe.py（新增）
```python
"""Battle pose probe (CC 2026-11-27): one maid, same seed, pose control on / off (strengths of battle_pose.json).
Run from the repo root (keys loaded by env_run, never printed):
    /usr/bin/python3 script/env_run.py envs/.env.dev ~/anaconda3/envs/myrealm/bin/python script/examples/battle_pose_probe.py <maid_id>
Her prompt = her newest picture's prompt (dev admin API) with the template's swap; negative = setting new_maid_negative.
Pictures go to OUT; nothing is registered, approved or rejected."""
import base64, copy, io, json, os, random, sys                       # job body, template, crop in memory
from pathlib import Path                                             # files

import httpx                                                         # dev admin API
from PIL import Image                                                # crop the reference picture

sys.path.insert(0, "backend")                                        # reuse the project's gpu_mgmt client
from provider import gpu_mgmt                                        # run() / fetch(), as worker/render.py

TPL = json.loads(Path("backend/data/templates/render/battle_pose.json").read_text(encoding="utf-8"))   # all knobs live here
OUT = Path("/media/cctsai/ai-data-02/cctsai/myrealm_probes/battle_pose")   # big disk, never the home NVMe
ADMIN = "https://mymaid-admin-dev1.yoii.ai/api/v1/admin"            # the real dev domain


def admin() -> httpx.Client:                                         # Cloudflare Access service token from env
    h = {"CF-Access-Client-Id": os.environ["CF_ACCESS_E2E_ID"], "CF-Access-Client-Secret": os.environ["CF_ACCESS_E2E_SECRET"]}
    return httpx.Client(base_url=ADMIN, headers=h, timeout=60)


def main(maid_id: str) -> None:
    c = admin()                                                      # read-only calls
    a = sorted(c.get("/assets", params={"maid_id": maid_id}).json(), key=lambda x: x["created_at"])[-1]   # her newest picture
    sw = TPL["swap"]                                                 # framing words -> pose words
    if sw["from"] not in a["prompt"]:                                # never guess where the pose goes
        sys.exit(f"prompt has no '{sw['from']}'")
    prompt = a["prompt"].replace(sw["from"], sw["to"])               # her looks and clothes unchanged
    neg = c.get("/settings/new_maid_negative").json()["value"]       # the same negative as her picture
    pr = TPL["pose_ref"]                                             # the reference picture and its crop box
    buf = io.BytesIO()                                               # crop in memory
    Image.open(pr["src"]).convert("RGB").crop(tuple(pr["crop"])).save(buf, "PNG")   # the left maid only
    images = {pr["name"]: base64.b64encode(buf.getvalue()).decode()}   # sent with the job (any card can read it)
    seed = random.randint(1, 2**31 - 1)                              # one seed for both: only the control differs
    OUT.mkdir(parents=True, exist_ok=True)                           # result folder
    for s in TPL["strengths"]:                                       # 1.0 = control, 0.0 = none
        g = copy.deepcopy(TPL["graph"])                              # fresh graph per job
        tag = f"bp_{maid_id[-6:]}_{seed}_s{s}"                       # traceable file names
        g["5"]["inputs"]["text"], g["6"]["inputs"]["text"] = prompt, neg
        g["8"]["inputs"]["seed"], g["16"]["inputs"]["strength"] = seed, s
        g["12"]["inputs"]["image"] = pr["name"]                      # the sent picture
        g["10"]["inputs"]["filename_prefix"], g["18"]["inputs"]["filename_prefix"] = tag, f"{tag}_skeleton"
        for n in g.values():                                         # ComfyUI rejects unknown keys
            n.pop("_note", None)
        out = gpu_mgmt.run(TPL["kind"], {"workflow": g, "images": images}, 900, gpu_id=TPL["gpu_id"])   # only ai-02/2 has the nodes
        for f in out.get("files") or []:                             # picture + skeleton
            (OUT / f["filename"]).write_bytes(gpu_mgmt.fetch(f["url"]))
            print(OUT / f["filename"], flush=True)                   # path only


if __name__ == "__main__":
    main(sys.argv[1])                                                # e.g. 凜 01a21e54-c87c-7700-bf77-8f05b897e009
```

## 3. 執行前一步
把 ~/Downloads 的 MyM8_battle_reference.png 複製到 OUT（範本的 pose_ref.src）。

## 4. 驗證
兩張圖 + 骨架圖存在 OUT；我先看全尺寸（姿勢、服裝、臉），再傳 Mac；不登錄、不審核、不刪任何圖。
