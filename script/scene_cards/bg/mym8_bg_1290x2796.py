#!/usr/bin/env python3
"""MyM8 背景圖：9:16 → 1290 x 2796
流程：AI 放大 → 縮到 1296 x 2304 → 上下各延伸 248 px（outpainting）→ 原圖貼回中間 → 裁成 1290 x 2796
用法：python3 mym8_bg_1290x2796.py 圖檔.png [--host http://ai-02:8188]
只用 Python 內建套件，在能連到 ai-02 的任何電腦上都能跑。
"""
import argparse, json, os, sys, time, uuid, urllib.request, urllib.parse

W, H_MID, PAD = 1296, 2304, 248          # 1296x2800，皆為 8 的倍數
OUT_W, OUT_H = 1290, 2796
PROMPT = ("anime background art, cel shading, same lighting and colors, "
          "continuation of the scene, sky with clouds at top, cobblestone ground at bottom, "
          "no people, no text, high detail")
NEG = "people, character, text, watermark, frame, border, blurry, low quality, seam"


def req(host, path, data=None, ctype=None):
    r = urllib.request.Request(host + path, data=data)
    if ctype:
        r.add_header("Content-Type", ctype)
    with urllib.request.urlopen(r, timeout=60) as f:
        return f.read()


def upload(host, path):
    b = "----mym8" + uuid.uuid4().hex
    name = os.path.basename(path)
    with open(path, "rb") as f:
        img = f.read()
    body = (f"--{b}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{name}\"\r\n"
            f"Content-Type: image/png\r\n\r\n").encode() + img + \
           f"\r\n--{b}\r\nContent-Disposition: form-data; name=\"overwrite\"\r\n\r\ntrue\r\n--{b}--\r\n".encode()
    return json.loads(req(host, "/upload/image", body, f"multipart/form-data; boundary={b}"))["name"]


def pick(options, prefer):
    for p in prefer:
        for o in options:
            if p.lower() in o.lower():
                return o
    return options[0] if options else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--host", default="http://ai-02:8188")
    ap.add_argument("--seed", type=int, default=12345)
    a = ap.parse_args()
    host = a.host.rstrip("/")

    info = json.loads(req(host, "/object_info"))
    ups = info["UpscaleModelLoader"]["input"]["required"]["model_name"][0]
    ckpts = info["CheckpointLoaderSimple"]["input"]["required"]["ckpt_name"][0]
    up = pick(ups, ["UltraSharp", "RealESRGAN_x4plus_anime", "RealESRGAN", "4x"])
    ck = pick(ckpts, ["inpaint", "xl", "sdxl"])
    if not up or not ck:
        sys.exit(f"ai-02 上找不到需要的模型。放大模型：{ups}；checkpoint：{ckpts}")
    print("放大模型：", up)
    print("Checkpoint：", ck)

    name = upload(host, a.image)
    g = {
        "1": {"class_type": "LoadImage", "inputs": {"image": name}},
        "2": {"class_type": "UpscaleModelLoader", "inputs": {"model_name": up}},
        "3": {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["2", 0], "image": ["1", 0]}},
        "4": {"class_type": "ImageScale", "inputs": {"image": ["3", 0], "upscale_method": "lanczos",
                                                      "width": W, "height": H_MID, "crop": "center"}},
        "5": {"class_type": "ImagePadForOutpaint", "inputs": {"image": ["4", 0], "left": 0, "top": PAD,
                                                              "right": 0, "bottom": PAD, "feathering": 48}},
        "6": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ck}},
        "7": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["6", 1], "text": PROMPT}},
        "8": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["6", 1], "text": NEG}},
        "9": {"class_type": "VAEEncodeForInpaint", "inputs": {"pixels": ["5", 0], "vae": ["6", 2],
                                                              "mask": ["5", 1], "grow_mask_by": 16}},
        "10": {"class_type": "KSampler", "inputs": {"model": ["6", 0], "positive": ["7", 0], "negative": ["8", 0],
                                                    "latent_image": ["9", 0], "seed": a.seed, "steps": 30,
                                                    "cfg": 6.0, "sampler_name": "dpmpp_2m", "scheduler": "karras",
                                                    "denoise": 1.0}},
        "11": {"class_type": "VAEDecode", "inputs": {"samples": ["10", 0], "vae": ["6", 2]}},
        # 原圖放大後的中間部分原封不動貼回，只有上下是新畫的
        "12": {"class_type": "ImageCompositeMasked", "inputs": {"destination": ["11", 0], "source": ["4", 0],
                                                                "x": 0, "y": PAD, "resize_source": False}},
        "13": {"class_type": "ImageCrop", "inputs": {"image": ["12", 0], "width": OUT_W, "height": OUT_H,
                                                     "x": (W - OUT_W) // 2, "y": (H_MID + 2 * PAD - OUT_H) // 2}},
        "14": {"class_type": "SaveImage", "inputs": {"images": ["13", 0], "filename_prefix": "mym8_bg_1290x2796"}},
    }
    pid = json.loads(req(host, "/prompt", json.dumps({"prompt": g}).encode(), "application/json"))["prompt_id"]
    print("已送出，處理中…")

    while True:
        time.sleep(3)
        hist = json.loads(req(host, f"/history/{pid}"))
        if pid in hist:
            st = hist[pid].get("status", {})
            if st.get("status_str") == "error":
                sys.exit("ComfyUI 回報錯誤：" + json.dumps(st, ensure_ascii=False)[:2000])
            for node in hist[pid]["outputs"].values():
                for im in node.get("images", []):
                    q = urllib.parse.urlencode({"filename": im["filename"], "subfolder": im["subfolder"],
                                                "type": im["type"]})
                    data = req(host, f"/view?{q}")
                    out = os.path.splitext(a.image)[0] + "_1290x2796.png"
                    with open(out, "wb") as f:
                        f.write(data)
                    print(f"完成：{out}（{len(data) / 1048576:.1f} MB）")
                    return


if __name__ == "__main__":
    main()
