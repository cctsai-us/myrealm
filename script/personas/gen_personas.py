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
    python gen_personas.py mansion --count 3 --seed 1       # 抽館（館名＋樣式＋特徵＋房間）
    python gen_personas.py mansion --render --dry-run        # 抽館並印出外觀插圖的提示詞
    python gen_personas.py mansion --plans --dry-run         # 抽館並印出一樓、二樓平面圖的提示詞
    python gen_personas.py names --count 10              # 從 mansion_names.json 任選兩組、各抽一字組成館名
"""
import argparse, json, os, random, time, datetime, hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent                               # this script's folder: sets/, manifests/, mansions/ stay here
TEMPLATES = Path(os.getenv("TEMPLATES_DIR") or ROOT.parents[1] / "backend" / "data" / "templates")   # maid/, mansion/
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
    """A template file by name, from whichever templates/ subfolder holds it (maid/ or mansion/)."""
    hits = list(TEMPLATES.glob(f"*/{name}"))                         # e.g. templates/maid/personas.json
    if len(hits) != 1:                                               # missing, or the same name in two folders
        raise SystemExit(f"templates/*/{name}: found {len(hits)}, need exactly 1")   # stop: never guess which one
    return json.loads(hits[0].read_text(encoding="utf-8"))           # same as before, new place


# ---------- 抽外觀 ----------

class NoOption(Exception):
    """這一項在限制條件下沒有可選的值，需要重抽整位女僕。"""


def weighted_pick(rng: random.Random, options: list, exclude: set) -> dict:
    pool = [o for o in options if o["id"] not in exclude]
    if not pool:
        raise NoOption
    return rng.choices(pool, weights=[o["weight"] for o in pool], k=1)[0]


def roll_look(rng: random.Random, traits: dict, used: dict) -> dict:
    attrs, uniq = traits["look"], set(traits["unique_in_set"])     # traits.json v4: look options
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


def zh(o: dict) -> str:
    return o["name"]["zh_tw"]                                        # traits.json v4: name {en, ja, zh_tw, zh_cn}


def rarity(look: dict, rare_max: int) -> list:
    return [f"{k}:{zh(v)}" for k, v in look.items() if v.get("weight", 99) <= rare_max]


def roll_about(rng: random.Random, arc: dict, pick: dict, used_birthdays: set) -> dict:
    """從原型的 about 選項池抽出這位女僕的喜好；生日在同一組裡不重複。"""
    while True:
        bd = (rng.randint(1, 12), rng.randint(1, 28))
        if bd not in used_birthdays:
            used_birthdays.add(bd)
            break
    about = {"birthday": f"{bd[0]} 月 {bd[1]} 日", "line": arc["about"]["line"]}
    for key, n in pick.items():
        about[key] = rng.sample(arc["about"][key], n)
    return about


def roll_set(seed: int, traits: dict, personas: dict) -> dict:
    rng = random.Random(seed)
    used: dict = {}
    birthdays: set = set()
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
            "role": arc["role"],
            "age": arc["age"],
            "expression": arc["expression"],
            "personality": arc["personality"],
            "profile_card": arc["profile_card"],
            "backstory": arc["backstory"],
            "about": roll_about(rng, arc, personas["shared"]["about_pick"], birthdays),
            "look": look,
            "rare": rarity(look, traits["rare_weight_max"]),
        })
    return {"set_id": f"set_{seed}", "seed": seed, "traits_version": traits["version"],
            "personas_version": personas["version"], "maids": maids}


def vals(items: list) -> str:
    return "、".join(i["v"] for i in items)


def describe(maid: dict) -> str:
    L = maid["look"]
    hair = f"{L['hair_length']['zh']}{L['hair_texture']['zh']}，{L['hair_color']['zh']}，{L['hair_style']['zh']}"
    rows = [
        f"{maid['registry_no']}  原型 {maid['archetype']}（預設名 {maid['default_name']}，{maid['role']['zh']}）",
        f"  個性 {maid['personality']['traits']}",
        f"  說話 {maid['personality']['speech']}／勸諫 {maid['personality']['remonstrance']}",
        f"  偽裝 {maid['personality']['cover']}／招牌動作 {maid['personality']['signature_move']}／口頭禪 {maid['personality']['catchphrase']}",
        f"  擅長 {'、'.join(maid['profile_card']['skills'])}／裏的身份 {maid['backstory']['affiliation']}",
        f"  關於她 生日 {maid['about']['birthday']}／喜歡 {vals(maid['about']['likes'])}／不喜歡 {vals(maid['about']['dislikes'])}",
        f"         興趣 {vals(maid['about']['hobby'])}／愛吃 {vals(maid['about']['favorite_food'])}／不擅長 {vals(maid['about']['weak_point'])}",
        f"         自我介紹 {maid['about']['line']}",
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


# ---------- 館名 ----------

def pair_ok(names: dict, a: str, ga: str, b: str, gb: str) -> bool:
    if a == b or a + b in set(names.get("blacklist", [])):
        return False
    if names.get("jiazi_rule") and {ga, gb} == {"天干", "地支"}:
        if ga != "天干":  # 干支一律天干在前
            return False
        stems, branches = names["groups"]["天干"], names["groups"]["地支"]
        return stems.index(a) % 2 == branches.index(b) % 2  # 六十甲子：陽干配陽支、陰干配陰支
    return True


def mansion_pool(names: dict) -> list:
    """所有可用組合：任選兩個不同的組（有順序），各取一字。"""
    G = names["groups"]
    return [(a, ga, b, gb) for ga in G for gb in G if ga != gb
            for a in G[ga] for b in G[gb] if pair_ok(names, a, ga, b, gb)]


def roll_mansion_name(rng: random.Random, names: dict) -> dict:
    """先選兩個不同的組，再各抽一字；抽到不成立的組合就重抽。"""
    G = names["groups"]
    while True:
        ga, gb = rng.sample(list(G), 2)
        a, b = rng.choice(G[ga]), rng.choice(G[gb])
        if pair_ok(names, a, ga, b, gb):
            name = f"{a}{b}{names['suffix']}"
            number = f"{rng.randint(0, 999):03d}"
            return {"full_name": f"{name}・{number}", "name": name, "number": number,
                    "first": a, "first_group": ga, "second": b, "second_group": gb}


# ---------- 館的特徵 ----------

MANSION_DIR = ROOT / "mansions"


def pick_weighted(rng: random.Random, options: list) -> dict:
    return dict(rng.choices(options, weights=[o["weight"] for o in options], k=1)[0])


def place_rooms(rng: random.Random, rooms: list, layout: dict) -> list:
    """把抽到的房間放進平面圖範本的格子。先放限定樓層的房間，再放其餘的。"""
    by_id = {r["id"]: r for r in rooms}
    free = {f["id"]: [s for s in f["slots"] if "room" not in s] for f in layout["floors"]}
    floor_key = {1: "1F", 2: "2F"}
    placed = {}
    rest = [r for r in rooms if r["id"] not in ("hall", "east_wing")]
    rest.sort(key=lambda r: r.get("floor", 0) == 0)          # 限定樓層的先放
    for r in rest:
        if r.get("floor"):
            slots = free[floor_key[r["floor"]]]
        else:
            slots = free["1F"] + free["2F"]
        if not slots:
            raise NoOption(f"沒有格子能放 {r['zh']}")
        s = rng.choice(slots)
        for f in free.values():
            if s in f:
                f.remove(s)
        placed[s["id"]] = r
    plan = []
    for f in layout["floors"]:
        cells = []
        for s in f["slots"]:
            if "room" in s and s["room"] in by_id:
                r = by_id[s["room"]]
                cell = {"slot": s["id"], "room": r["id"], "zh": r["zh"], "en": r["en"], "rect": s["rect"]}
            elif "room" in s:
                cell = {"slot": s["id"], "room": s["room"], "zh": s["zh"], "en": s["en"], "rect": s["rect"]}
            else:
                r = placed[s["id"]]
                cell = {"slot": s["id"], "room": r["id"], "zh": r["zh"], "en": r["en"], "rect": s["rect"]}
            if s.get("marks"):
                cell["marks"] = s["marks"]
            cells.append(cell)
        plan.append({"floor": f["id"], "zh": f["zh"], "cells": cells})
    return plan


def floor_layout_en(floor: dict) -> str:
    pos = {"left_top": "upper left", "left_mid": "middle left", "left_bottom": "lower left",
           "right_top": "upper right", "right_mid": "middle right", "right_bottom": "lower right",
           "center": "center", "center_top": "upper center", "center_bottom": "lower center"}
    parts = []
    for c in floor["cells"]:
        where = pos[c["slot"].split("_", 1)[1]]
        if c["room"] == "hall":
            parts.append("a long grand hall down the center running from the front entrance at the bottom "
                         "to an ornate arched sealed door on the top wall")
        else:
            parts.append(f"{c['en']} at the {where}")
    return "floor layout: " + "; ".join(parts)


def floor_plan_prompt(m: dict, floor: dict, style_en: str, template: str) -> str:
    return template.format(size=m["size"]["en"], style=m["style"]["en"], layout=floor_layout_en(floor),
                           lamp=m["lamp_color"]["en"], style_en=style_en)


def roll_mansion(seed: int) -> dict:
    rng = random.Random(seed)
    names, mt = load("mansion_names.json"), load("mansion_traits.json")
    dest = pick_weighted(rng, mt["destinations"])
    style_ids = list(mt["styles"]) if dest["styles"] == ["*"] else dest["styles"]
    style_id = rng.choice(style_ids)
    m = {"seed": seed, **roll_mansion_name(rng, names),
         "destination": {k: dest[k] for k in ("id", "zh", "en", "coastal")},
         "style": {"id": style_id, **mt["styles"][style_id]}}
    for key, options in mt["attributes"].items():
        allowed = [o for o in options if dest["coastal"] or not o.get("requires_coastal")]
        m[key] = pick_weighted(rng, allowed)
    m["rooms"] = mt["rooms"]["fixed"] + rng.sample(mt["rooms"]["pool"], mt["rooms"]["pick"])
    m["floor_plan"] = place_rooms(rng, m["rooms"], mt["layout"])
    rare_max = mt["rare_weight_max"]
    m["rare"] = ([f"destination:{dest['zh']}"] if dest["weight"] <= rare_max else []) + \
                [f"{k}:{m[k]['zh']}" for k in mt["attributes"] if m[k].get("weight", 99) <= rare_max]
    return m


def describe_mansion(m: dict) -> str:
    rows = [
        f"{m['full_name']}（{m['first_group']}＋{m['second_group']}）",
        f"  通往 {m['destination']['zh']}／樣式 {m['style']['zh']}／規模 {m['size']['zh']}／色調 {m['accent_color']['zh']}",
        f"  特徵 {m['landmark']['zh']}：{m['landmark']['effect']}",
        f"  庭園 {m['garden']['zh']}／燈色 {m['lamp_color']['zh']} {m['lamp_color']['hex']}／氣息 {m['ambience']['zh']}",
    ]
    for f in m["floor_plan"]:
        rows.append(f"  {f['zh']} " + "、".join(f"{c['zh']}({c['slot'].split('_', 1)[1]})" for c in f["cells"]))
    if m["rare"]:
        rows.append(f"  稀有：{'、'.join(m['rare'])}")
    return "\n".join(rows)


def mansion_prompt(m: dict, style_en: str) -> str:
    return (f"exterior view of {m['size']['en']}, {m['style']['en']}, {m['accent_color']['en']}, "
            f"featuring {m['landmark']['en']} and {m['garden']['en']}, located in {m['destination']['en']}, "
            f"windows glowing with {m['lamp_color']['en']} light, surrounded by drifting mist at dusk, "
            f"no people, no text, no watermark. {style_en}, detailed background art")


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

    n = sub.add_parser("names", help="抽館名")
    n.add_argument("--count", type=int, default=10, help="抽幾個（預設 10）")
    n.add_argument("--seed", type=int, help="種子；相同種子結果相同")

    ms = sub.add_parser("mansion", help="抽館（館名＋特徵），可加 --render 產外觀圖")
    ms.add_argument("--count", type=int, default=1, help="抽幾座（預設 1）")
    ms.add_argument("--seed", type=int, help="起始種子；相同種子結果相同")
    ms.add_argument("--render", action="store_true", help="同時產外觀插圖（1536x1024）")
    ms.add_argument("--plans", action="store_true", help="同時產一樓、二樓平面圖插圖（1024x1024）")
    ms.add_argument("--style", default="novel", help="外觀插圖的畫風（預設 novel）")
    ms.add_argument("--variations", type=int, default=1, help="每座館產幾張（預設 1）")
    ms.add_argument("--send-to", default="ms", help="gpu_mgmt 的 send_targets 名稱；空字串則不傳")
    ms.add_argument("--dry-run", action="store_true", help="只印提示詞，不送工作")

    st = sub.add_parser("styles", help="試產 21 種館樣式（寫實＋一點動畫感）")
    st.add_argument("--only", help="只跑這幾種樣式，逗號分隔，例如 tudor,riad")
    st.add_argument("--variations", type=int, default=3, help="每種產幾張（預設 3）")
    st.add_argument("--seed", type=int, default=1000, help="起始種子")
    st.add_argument("--send-to", default="ms", help="gpu_mgmt 的 send_targets 名稱；空字串則不傳")
    st.add_argument("--dry-run", action="store_true", help="只印提示詞，不送工作")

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
    if args.cmd == "names":
        rng = random.Random(args.seed)
        names = load("mansion_names.json")
        pool = len(mansion_pool(names))
        print(f"可用館名 {pool} 種 × 編號 000–999 = {pool * 1000:,} 種")
        for _ in range(args.count):
            m = roll_mansion_name(rng, names)
            print(f"{m['full_name']}（{m['first_group']}＋{m['second_group']}）")
    elif args.cmd == "mansion":
        base = args.seed if args.seed is not None else random.SystemRandom().randint(1, 10**9)
        MANSION_DIR.mkdir(exist_ok=True)
        styles = load("personas.json")["shared"]["styles"]
        jobs = []
        for i in range(args.count):
            m = roll_mansion(base + i)
            path = MANSION_DIR / f"mansion_{m['seed']}.json"
            path.write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
            print(describe_mansion(m))
            print(f"  → {path}\n")
            if args.render:
                for v in range(args.variations):
                    jobs.append({"label": f"mansion_{m['seed']}_{args.style}_v{v}", "seed": m["seed"] * 10 + v,
                                 "w": 1536, "h": 1024, "prompt": mansion_prompt(m, styles[args.style]["en"])})
            if args.plans:
                tpl = load("mansion_traits.json")["layout"]["render"]
                for f in m["floor_plan"]:
                    jobs.append({"label": f"mansion_{m['seed']}_plan_{f['floor']}_{args.style}", "seed": m["seed"] * 10 + (1 if f["floor"] == "1F" else 2),
                                 "w": tpl["size"][0], "h": tpl["size"][1],
                                 "prompt": floor_plan_prompt(m, f, styles[args.style]["en"], tpl["en"])})
        if jobs:
            if args.dry_run:
                for j in jobs:
                    print(f"## {j['label']}\n{j['prompt']}\n")
            else:
                run_jobs(jobs, args.send_to or None)
    elif args.cmd == "styles":
        sp = load("style_prompts.json")
        ids = args.only.split(",") if args.only else list(sp["styles"])
        w, h = sp["size"]
        jobs = []
        for i, sid in enumerate(ids):
            prompt = f"{sp['styles'][sid]}, {sp['common']}"
            for v in range(args.variations):
                seed = args.seed + i * 100 + v
                jobs.append({"label": f"style_{sid}_v{v}", "seed": seed, "w": w, "h": h, "prompt": prompt})
        if args.dry_run:
            for j in jobs[::args.variations]:
                print(f"## {j['label']}\n{j['prompt']}\n")
            print(f"共 {len(jobs)} 張（未送出）")
        else:
            run_jobs(jobs, args.send_to or None)
    elif args.cmd == "roll":
        cmd_roll(args)
    elif args.cmd == "render":
        cmd_render(args, Path(args.set_file))
    else:
        args.count = 1
        cmd_render(args, cmd_roll(args)[0])


if __name__ == "__main__":
    main()
