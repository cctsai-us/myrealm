"""Roll bandits archetype-first (owner 2026-11-26): the place gives a list of typical people; pick one by weight, it fixes
gender, age range, allowed figures, clothes, colour, hairstyle, headwear, item, footwear; then the random traits (face, eyes,
brows, expression, mole, features, height; skin/hair/eye colour within the region, skin_bias from the archetype).
Args: traits out_dir region place seed count."""
import json, random, sys
from pathlib import Path
T = json.loads(Path(sys.argv[1]).read_text()); OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
REGION, PLACE, rng, COUNT = sys.argv[3], sys.argv[4], random.Random(int(sys.argv[5])), int(sys.argv[6])
reg = next(r for r in T["region"]["options"] if r["id"] == REGION)   # race comes from the place
POOL = T["outfit"][PLACE]                                            # the place's clothes vocabulary
def pick(opts, used=(), bias=None):                                  # weighted pick, unique when possible
    pool = [o for o in opts if o["id"] not in used] or opts
    return rng.choices(pool, weights=[o["weight"] * (bias or {}).get(o["id"], 1) for o in pool])[0]
def by_id(opts, ids): return [o for o in opts if o["id"] in ids]     # the archetype's allowed options
taken = {}                                                           # attribute -> ids used in this set
for n in range(1, COUNT + 1):
    a = pick(T["archetypes"][PLACE], taken.get("archetype", set())); taken.setdefault("archetype", set()).add(a["id"])   # who
    sex = rng.choice(a["gender"])                                    # the archetype's genders
    age = rng.randint(*a["age"])                                     # in the archetype's range
    band = next(x for x in T["person"]["age"] if x["years"][0] <= age <= x["years"][1])   # wording for that age
    p = {"gender": dict(next(x for x in T["person"]["gender"] if x["id"] == sex)), "age": {**band, "value": age, "en": band["en"].replace("{age}", str(age))}}
    p["figure"] = dict(pick(by_id(T["person"]["figure"], a["figure"])))   # only figures that fit
    h = dict(pick(T["person"]["height"])); h["value"] = rng.randint(*h["cm"]) - (8 if sex == "female" else 0); p["height"] = h   # women a bit shorter
    for k in ("face", "eye_shape", "eye_color", "brows", "skin", "hair_length", "hair_texture", "hair_color", "mole", "features", "expression"):
        opts = T["person"][k]
        if k in reg["allow"]: opts = [o for o in opts if o["id"] in reg["allow"][k]]   # the region's colours
        uniq = k in T["unique_in_set"]["person"]
        o = dict(pick(opts, taken.get(k, set()) if uniq else (), a.get("skin_bias") if k == "skin" else None))
        if uniq: taken.setdefault(k, set()).add(o["id"])
        p[k] = o
    out = {"clothes": {"id": a["id"], "zh": a["zh"], "en": a["clothes"]}}
    for k in ("color", "hairstyle", "headwear", "carry", "footwear"):
        out[k] = dict(pick([o for o in by_id(POOL[k], a[k]) if o.get("gender", sex) == sex] or by_id(POOL[k], a[k])))
    if out["hairstyle"]["id"] == "shaved": p.pop("hair_length"); p.pop("hair_texture")   # nothing to describe
    lv = dict(pick(T["level"]["options"]))
    b = {"id": f"bandit_{n:02d}", "region": {k: reg[k] for k in ("id", "zh", "en")}, "archetype": {"id": a["id"], "zh": a["zh"]},
         "person": p, "outfit": out, "level": {k: lv[k] for k in ("id", "rank", "zh", "en_name", "en")},
         "stats": {k: rng.randint(*r) for k, r in lv["stats"].items()}}
    (OUT / f"{b['id']}.json").write_text(json.dumps(b, ensure_ascii=False, indent=2))
    print(b["id"], a["zh"], p["gender"]["zh"], age, "歲", h["value"], "cm", p["figure"]["zh"], p["expression"]["zh"], "|", out["color"]["zh"], out["hairstyle"]["zh"], out["headwear"]["zh"], out["carry"]["zh"], out["footwear"]["zh"], "|", lv["zh"])
