"""Owner 2026-11-26 "show how you can quickly and massively gen weapons, fighting scenes": one burst, every job sent at once
through gpu_mgmt so it spreads them over all free cards.
- 12 weapon item pictures (Japan 1582): Z-Image-Turbo, 8 steps, 1024x1024 (commercial-use model), RMBG-2.0 alpha.
- 4 fight scenes: Qwen-Image-Edit-2511 with image 1 = the maid's fight pose, image 2 = bandit_02's fight pose, a different
  Atago setting each. Times every job; contact sheets at the end. Args: fight_dir bandits_dir out_dir"""
import base64, copy, io, json, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
sys.path.insert(0, "/home/cctsai/dev/myrealm/backend")
from provider import gpu_mgmt                                        # the only way to the GPUs
FIGHT, BANDITS, OUT = map(Path, sys.argv[1:4]); T0 = time.time()
STYLE = ("2.5D semi-realistic anime game item illustration, single object, centered, full object visible, plain white background, "
         "soft studio lighting, detailed, no text, no hands, no person")
WEAPONS = [("naginata", "a Japanese naginata polearm with a curved blade and black lacquered shaft"),
           ("tessen", "a Japanese iron war fan (tessen), half open, black iron ribs with gold edges"),
           ("shakujo", "a Buddhist ringed shakujo staff with six metal rings on the top"),
           ("kusarigama", "a kusarigama: a sickle with a long chain and iron weight"),
           ("bo", "a long wooden bo staff with metal bands"),
           ("jitte", "a Japanese jitte truncheon with a side hook and red tassel"),
           ("yumi", "a tall Japanese yumi longbow with a quiver of arrows"),
           ("tanegashima", "a Japanese tanegashima matchlock gun with a wooden stock"),
           ("tanto", "a Japanese tanto short sword in a black lacquered sheath"),
           ("kanabo", "a Japanese kanabo iron-studded war club"),
           ("tekko", "a pair of Japanese tekko knuckle dusters"),
           ("kunai", "three Japanese kunai throwing knives with ring handles")]
SCENES = [("steps", "on mossy stone shrine steps in a misty cedar forest on Mount Atago, dawn"),
          ("hall", "inside a candle-lit wooden shrine hall at night, paper screens"),
          ("rain", "in a shrine courtyard in heavy rain at night, stone lanterns glowing"),
          ("path", "on a narrow mountain path in fog, red torii gate behind")]
def zturbo(text, seed, prefix):
    return {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": "z_image_turbo_int8_convrot.safetensors", "weight_dtype": "default"}},
            "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b_fp8_mixed.safetensors", "type": "lumina2", "device": "default"}},
            "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
            "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.0}},
            "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": text}},
            "6": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}},
            "7": {"class_type": "EmptySD3LatentImage", "inputs": {"width": 1024, "height": 1024, "batch_size": 1}},
            "8": {"class_type": "KSampler", "inputs": {"model": ["4", 0], "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["7", 0],
                  "seed": seed, "steps": 8, "cfg": 1.0, "sampler_name": "res_multistep", "scheduler": "simple", "denoise": 1.0}},
            "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
            "30": {"class_type": "RMBG", "inputs": {"image": ["9", 0], "model": "RMBG-2.0", "sensitivity": 1.0, "process_res": 1024, "mask_blur": 0,
                   "mask_offset": 0, "invert_output": False, "refine_foreground": True, "unload_model": False, "background": "Alpha", "background_color": "#222222"}},
            "10": {"class_type": "SaveImage", "inputs": {"images": ["30", 0], "filename_prefix": prefix}}}
def flat(p):                                                         # RGBA -> RGB on white, as PNG bytes in base64
    im = Image.open(p).convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im)
    buf = io.BytesIO(); bg.convert("RGB").save(buf, "PNG"); return base64.b64encode(buf.getvalue()).decode()
MAID, BANDIT = flat(FIGHT / "maid_fight.png"), flat(FIGHT / "bandit_fight.png")
def scene(where, seed, prefix):
    g = copy.deepcopy(json.loads(Path("/home/cctsai/dev/myrealm/backend/data/templates/render/outfit_edit.json").read_text())["graph"])
    for n in g.values(): n.pop("_note", None)
    g["21"]["inputs"]["image"] = "demo_maid.png"; g["22"]["inputs"]["image"] = "demo_bandit.png"
    g["5"]["inputs"]["prompt"] = (f"A dynamic battle scene {where}: the maid from image 1 on the left fights the masked bandit from image 2 on the right, "
        "both mid-action facing each other, motion lines, dust, dramatic lighting. Keep both characters' faces, mask, hair, clothes and colours "
        "exactly as in their pictures. 2.5D semi-realistic anime game illustration. No blood, no injury.")
    g["7"]["inputs"]["width"], g["7"]["inputs"]["height"] = 1344, 768
    g["8"]["inputs"]["seed"] = seed; g["10"]["inputs"]["filename_prefix"] = prefix
    return g
JOBS = [(f"weapon_{n}", "comfyui_image", zturbo(f"{d}, {STYLE}", 1582500 + i, f"demo_w_{n}"), None) for i, (n, d) in enumerate(WEAPONS)]
JOBS += [(f"scene_{n}", "comfyui_edit", scene(w, 1582600 + i, f"demo_s_{n}"), {"demo_maid.png": MAID, "demo_bandit.png": BANDIT}) for i, (n, w) in enumerate(SCENES)]
JOBS = [j for pair in zip(JOBS[12:], JOBS[:4]) for j in pair] + JOBS[4:12]   # scenes and weapons mixed
def run(job):
    name, kind, g, imgs = job; t = time.time()   # kind: comfyui_edit runs on GPU0/1, comfyui_image on GPU3 + ai-01 (0050tech)
    try:
        for attempt in range(8):                                     # gpu_mgmt is being redeployed: retry while it is unreachable
            try:
                out = gpu_mgmt.run(kind, {"workflow": g, **({"images": imgs} if imgs else {})}, 3600); break
            except gpu_mgmt.GpuUnavailable as e:
                if e.reason != "unreachable" or attempt == 7: raise
                time.sleep(20)
        (OUT / f"{name}.png").write_bytes(base64.b64decode(out["files"][0]["b64"]))
        print(f"{name} ok {time.time() - t:.0f}s (t+{time.time() - T0:.0f}s)", flush=True)
    except Exception as e:  # noqa: BLE001
        print(name, "failed", type(e).__name__, getattr(e, "reason", ""), flush=True)
with ThreadPoolExecutor(4) as ex:                                    # at most 4 at a time (API has one DB connection)
    list(ex.map(run, JOBS))
ws = [Image.open(p).convert("RGBA") for p in sorted(OUT.glob("weapon_*.png"))]
sheet = Image.new("RGBA", (256 * 6, 256 * 2), (245, 240, 232, 255))
for i, w in enumerate(ws[:12]): sheet.alpha_composite(w.resize((256, 256)), (256 * (i % 6), 256 * (i // 6)))
sheet.convert("RGB").save(OUT / "sheet_weapons.jpg", quality=90)
ss = [Image.open(p).convert("RGB").resize((672, 384)) for p in sorted(OUT.glob("scene_*.png"))]
sheet = Image.new("RGB", (672 * 2, 384 * 2), "white")
for i, s in enumerate(ss[:4]): sheet.paste(s, (672 * (i % 2), 384 * (i // 2)))
sheet.save(OUT / "sheet_scenes.jpg", quality=90); print(f"DONE total {time.time() - T0:.0f}s", flush=True)
