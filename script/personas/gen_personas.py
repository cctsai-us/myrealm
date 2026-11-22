"""《我的女僕》候選女僕產生器。

1. roll：從 traits.json 的屬性池抽外觀，配上 personas.json 的四種原型，產生一組四位候選女僕，存成 sets/<set_id>.json。
   同一組裡 traits.json 的 unique_in_set 屬性四人不重複，所以四人一定明顯不同。
2. render：讀一組候選人，組成提示詞，透過 gpu_mgmt 呼叫 ComfyUI（Z-Image-Turbo）產立繪，產完傳到 ms:~/Downloads/。

在 ai-02 上執行（conda env gpu_mgmt）：
    python gen_personas.py roll                          # 抽一組，印出結果並存檔
    python gen_personas.py roll --count 5 --seed 42      # 用固定種子抽 5 組（可重現）
    python gen_personas.py render sets/<set_id>.json --dry-run          # 只印提示詞
    python gen_personas.py render sets/<set_id>.json                    # 4 位 × 4 畫風 × 2 張 + 合照
    python gen_personas.py render sets/<set_id>.json --style novel --variations 4
    python gen_personas.py roll-render --style game      # 抽一組並直接產圖
"""
import argparse, json, random, time, datetime, hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
API = "http://127.0.0.1:8620"
KEY_FILE = Path("~/dev/gpu_mgmt/var/comfyui_client.key").expanduser()
SETS_DIR = ROOT / "sets"
MANIFEST_DIR = ROOT / "manifests"

# 提示詞中外觀屬性的順序；age 與 expression 來自原型，其餘來自 traits.json
ORDER = ["age", "height", "body_type", "face", "eye_shape", "eye_color", "brows", "skin",
         "hair", "mole", "features", "accessories", "expression", "signature_color"]
TRAIT_KEYS = ["height", "body_type", "face", "eye_shape", "eye_color", "brows", "skin",
              "hair_length", "hair_texture", "hair_color", "hair_style",
              "mole", "features", "accessories", "signature_color"]


def load(name: str) -> dict:
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


# ---------- 抽外觀 ----------

class NoOption(Exception):
    """這一項在限制條件下沒有可選的值，需要重抽整位女僕。"""


def weighted_pick(rng: random.Random, options: list, exclude: set) -> dict:
    pool = [o for o in options if o["id"] not in exclude]
    if not pool:
        raise NoOption
    return rng.choices(pool, weights=[o["weight"] for o in pool], k=1)[0]


def roll_look(rng: random.Random, traits: dict, used: dict) -> dict:
    attrs, uniq = traits["attributes"], set(traits["unique_in_set"])
    look = {}
    for key in TRAIT_KEYS:
        options = attrs[key]
        if key == "hair_style":  # 造型要符合頭髮長度
            rank = look["hair_length"]["rank"]
            options = [o for o in options if o.get("min_rank", 1) <= rank <= o.get("max_rank", 99)]
        exclude = used.get(key, set()) if key in uniq else set()
        o = dict(weighted_pick(rng, options, exclude))
        if key == "height":
            o["cm_value"] = rng.randint(*o["cm"])
        look[key] = o
        if key in uniq:
            used.setdefault(key, set()).add(o["id"])
    return look


def rarity(look: dict, rare_max: int) -> list:
    return [f"{k}:{v['zh']}" for k, v in look.items() if v.get("weight", 99) <= rare_max]


def roll_set(seed: int, traits: dict, personas: dict) -> dict:
    rng = random.Random(seed)
    used: dict = {}
    maids = []
    for arc in personas["personas"]:
        for _ in range(200):  # 造型與長度的限制加上四人不重複，偶爾會抽到死路，就重抽這一位
            trial = {k: set(v) for k, v in used.items()}
            try:
                look = roll_look(rng, traits, trial)
                used = trial
                break
            except NoOption:
                continue
        else:
            raise SystemExit("屬性池的選項太少，無法讓四人不重複；請在 traits.json 增加選項")
        reg = int(hashlib.sha256(f"{seed}-{arc['archetype']}".encode()).hexdigest(), 16) % 1_000_000
        maids.append({
            "archetype": arc["archetype"],
            "default_name": arc["default_name"],
            "registry_no": f"No.{reg:06d}",
            "image_seed": rng.randint(1, 2**48),
            "age": arc["age"],
            "expression": arc["expression"],
            "look": look,
            "rare": rarity(look, traits["rare_weight_max"]),
        })
    return {"set_id": f"set_{seed}", "seed": seed, "traits_version": traits["version"],
            "personas_version": personas["version"], "maids": maids}


def describe(maid: dict) -> str:
    L = maid["look"]
    hair = f"{L['hair_length']['zh']}{L['hair_texture']['zh']}，{L['hair_color']['zh']}，{L['hair_style']['zh']}"
    rows = [
        f"{maid['registry_no']}  原型 {maid['archetype']}（預設名 {maid['default_name']}）",
        f"  身高 {L['height']['cm_value']} 公分（{L['height']['zh']}）／體型 {L['body_type']['zh']}／臉 {L['face']['zh']}",
        f"  眼型 {L['eye_shape']['zh']}／瞳色 {L['eye_color']['zh']}／眉 {L['brows']['zh']}／膚色 {L['skin']['zh']}",
        f"  頭髮 {hair}",
        f"  痣 {L['mole']['zh']}／特徵 {L['features']['zh']}／配件 {L['accessories']['zh']}／代表色 {L['signature_color']['zh']} {L['signature_color']['hex']}",
    ]
    if maid["rare"]:
        rows.append(f"  稀有：{'、'.join(maid['rare'])}")
    return "\n".join(rows)


# ---------- 組提示詞 ----------

def hair_phrase(L: dict) -> str:
    return f"{L['hair_length']['en']} {L['hair_texture']['en']} {L['hair_color']['en']} hair {L['hair_style']['en']}"


def look_prompt(maid: dict) -> str:
    L = maid["look"]
    parts = []
    for k in ORDER:
        if k == "age":
            parts.append(maid["age"]["en"])
        elif k == "expression":
            parts.append(maid["expression"]["en"])
        elif k == "hair":
            parts.append(hair_phrase(L))
        elif k == "height":
            parts.append(f"{L['height']['en']} ({L['height']['cm_value']} cm)")
        elif L[k].get("en"):
            parts.append(L[k]["en"])
    return ", ".join(parts)


def maid_prompt(shared: dict, maid: dict, style_en: str) -> str:
    return f"{look_prompt(maid)}, {shared['uniform']['en']}. {style_en}, {shared['pose']['en']}"


def lineup_prompt(shared: dict, maids: list, style_en: str) -> str:
    people = "; ".join(
        f"{m['look']['height']['en']} with {m['look']['body_type']['en']}, {m['look']['skin']['en']}, "
        f"{m['look']['eye_color']['en']}, {hair_phrase(m['look'])}"
        + (f", {m['look']['accessories']['en']}" if m["look"]["accessories"].get("en") else "")
        for m in maids)
    return (f"{len(maids)} adult maids {shared['lineup_scene']['en']}, each with a strikingly different face, skin tone, "
            f"eye color and hair, all wearing the identical maid association uniform. From left: {people}. "
            f"{shared['uniform']['en']}. {style_en}")


# ---------- 送 gpu_mgmt ----------

def workflow(prompt: str, prefix: str, seed: int, w: int, h: int) -> dict:
    """gpu_mgmt howto 第 5 節的 Z-Image-Turbo 流程圖（8 步，可商用）。"""
    return {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "z_image_turbo_int8_convrot.safetensors", "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_4b_fp8_mixed.safetensors", "type": "lumina2", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
        "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.0}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": prompt}},
        "6": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}},
        "7": {"class_type": "EmptySD3LatentImage", "inputs": {"width": w, "height": h, "batch_size": 1}},
        "8": {"class_type": "KSampler", "inputs": {"model": ["4", 0], "positive": ["5", 0], "negative": ["6", 0],
              "latent_image": ["7", 0], "seed": seed, "steps": 8, "cfg": 1.0,
              "sampler_name": "res_multistep", "scheduler": "simple", "denoise": 1.0}},
        "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
        "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": prefix}},
    }


def plan_render(cset: dict, shared: dict, args) -> list:
    styles = shared["styles"]
    keys = [args.style] if args.style else list(styles)
    for k in keys:
        if k not in styles:
            raise SystemExit(f"沒有畫風 {k}；可用：{list(styles)}")
    jobs = []
    for sk in keys:
        for m in cset["maids"]:
            if args.archetype and m["archetype"] != args.archetype:
                continue
            for v in range(args.variations):
                name = f"{cset['set_id']}_{m['archetype']}_{m['registry_no'][3:]}_{sk}_v{v}"
                jobs.append({"label": name, "maid": m["registry_no"], "style": sk, "seed": m["image_seed"] + v,
                             "w": 960, "h": 1280, "prompt": maid_prompt(shared, m, styles[sk]["en"])})
        if not args.no_lineup and not args.archetype:
            for v in range(args.variations):
                jobs.append({"label": f"{cset['set_id']}_lineup_{sk}_v{v}", "maid": "lineup", "style": sk,
                             "seed": cset["seed"] * 10 + v, "w": 1536, "h": 1024,
                             "prompt": lineup_prompt(shared, cset["maids"], styles[sk]["en"])})
    return jobs


def run_jobs(jobs: list, send_to) -> None:
    import httpx  # 只有真的送工作時才需要
    headers = {"X-Api-Key": KEY_FILE.read_text().strip()}
    params = {"send_to": send_to} if send_to else {}
    for j in jobs:
        r = httpx.post(f"{API}/jobs", params=params, headers=headers, timeout=30,
                       json={"kind": "comfyui_image",
                             "input": {"workflow": workflow(j["prompt"], j["label"], j["seed"], j["w"], j["h"])}})
        r.raise_for_status()
        j["job_id"] = r.json()["id"]
    print(f"已送出 {len(jobs)} 個工作")
    t0 = time.time()
    for j in jobs:
        while True:
            res = httpx.get(f"{API}/jobs/{j['job_id']}", params={"wait": 30}, headers=headers, timeout=60).json()
            if res["status"] in ("done", "failed"):
                break
        out = res.get("output") or {}
        j.update(status=res["status"], error=res.get("error"),
                 files=[f["filename"] for f in out.get("files", [])], sent=out.get("sent"))
        print(f"{j['label']:56s} {j['status']:6s} {j['files']} sent_ok={(j['sent'] or {}).get('ok')} {j['error'] or ''}")
    print(f"完成，共 {time.time() - t0:.0f} 秒")


# ---------- 指令 ----------

def cmd_roll(args) -> list:
    traits, personas = load("traits.json"), load("personas.json")
    base = args.seed if args.seed is not None else random.SystemRandom().randint(1, 10**9)
    SETS_DIR.mkdir(exist_ok=True)
    paths = []
    for i in range(args.count):
        cset = roll_set(base + i, traits, personas)
        path = SETS_DIR / f"{cset['set_id']}.json"
        path.write_text(json.dumps(cset, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"=== {cset['set_id']} → {path}")
        for m in cset["maids"]:
            print(describe(m))
        print()
        paths.append(path)
    return paths


def cmd_render(args, set_path: Path) -> None:
    cset = json.loads(set_path.read_text(encoding="utf-8"))
    shared = load("personas.json")["shared"]
    jobs = plan_render(cset, shared, args)
    if args.dry_run:
        for j in jobs:
            print(f"## {j['label']}  ({j['w']}x{j['h']}, seed={j['seed']})\n{j['prompt']}\n")
        print(f"共 {len(jobs)} 張（未送出）")
        return
    run_jobs(jobs, args.send_to or None)
    MANIFEST_DIR.mkdir(exist_ok=True)
    mfile = MANIFEST_DIR / f"{cset['set_id']}_{datetime.datetime.now():%Y%m%d_%H%M%S}.json"
    mfile.write_text(json.dumps({"set": str(set_path), "jobs": jobs}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"manifest：{mfile}")


def main() -> None:
    ap = argparse.ArgumentParser(description="抽候選女僕外觀並產生立繪")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def render_opts(p):
        p.add_argument("--style", help="只用這個畫風，例如 novel")
        p.add_argument("--archetype", help="只產這個原型，例如 cand2")
        p.add_argument("--variations", type=int, default=2, help="每位、每種畫風產幾張（預設 2）")
        p.add_argument("--no-lineup", action="store_true", help="不產四人合照")
        p.add_argument("--send-to", default="ms", help="gpu_mgmt 的 send_targets 名稱；空字串則不傳")
        p.add_argument("--dry-run", action="store_true", help="只印提示詞，不送工作")

    r = sub.add_parser("roll", help="抽候選人組合")
    r.add_argument("--count", type=int, default=1, help="抽幾組（預設 1）")
    r.add_argument("--seed", type=int, help="起始種子；相同種子抽出相同結果")

    rd = sub.add_parser("render", help="為一組候選人產立繪")
    rd.add_argument("set_file", help="sets/<set_id>.json")
    render_opts(rd)

    rr = sub.add_parser("roll-render", help="抽一組並直接產立繪")
    rr.add_argument("--seed", type=int)
    render_opts(rr)

    args = ap.parse_args()
    if args.cmd == "roll":
        cmd_roll(args)
    elif args.cmd == "render":
        cmd_render(args, Path(args.set_file))
    else:
        args.count = 1
        cmd_render(args, cmd_roll(args)[0])


if __name__ == "__main__":
    main()
