"""Roll bandits from thief_traits.json: region decides race, weighted picks, unique in the set when the region allows,
a level (mask) and its stats. Args: traits out_dir region seed count."""
import json, random, sys
from pathlib import Path
T = json.loads(Path(sys.argv[1]).read_text())                        # the traits table
OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)      # bandits/ folder
REGION, rng, COUNT = sys.argv[3], random.Random(int(sys.argv[4])), int(sys.argv[5]); OUTFIT_SET = sys.argv[6]   # e.g. japan_1582   # place, seeded dice, how many
reg = next(r for r in T["region"]["options"] if r["id"] == REGION)   # race comes from the place, not the dice
def pick(opts, used):                                                # weighted pick
    pool = [o for o in opts if o["id"] not in used] or opts          # unique if possible, repeat when too few
    return rng.choices(pool, weights=[o["weight"] for o in pool])[0]
used = {}                                                            # attribute -> ids taken in this set
for n in range(1, COUNT + 1):                                        # each bandit
    b = {"id": f"bandit_{n:02d}", "region": {k: reg[k] for k in ("id", "zh", "en")}, "person": {}}
    for k, opts in T["person"].items():                              # every looks attribute
        if k in reg["allow"]:
            opts = [o for o in opts if o["id"] in reg["allow"][k]]   # only what fits the region
        uniq = k in T["unique_in_set"]["person"]                     # must differ inside the set?
        o = dict(pick(opts, used.get(k, set()) if uniq else set()))  # the draw (a copy)
        if uniq: used.setdefault(k, set()).add(o["id"])              # remember it
        if "years" in o: o["value"] = rng.randint(*o["years"]); o["en"] = o["en"].replace("{age}", str(o["value"]))   # exact age
        if "cm" in o: o["value"] = rng.randint(*o["cm"])             # exact height
        b["person"][k] = o
    sex = b["person"]["gender"]["id"]; b["outfit"] = {}                  # outfit: random, fits the gender
    for k, opts in T["outfit"][OUTFIT_SET].items():
        o = dict(pick([o for o in opts if o.get("gender", sex) == sex], used.get("o_" + k, set())))   # differ inside the set
        used.setdefault("o_" + k, set()).add(o["id"]); b["outfit"][k] = o
    lv = dict(pick(T["level"]["options"], set()))                    # mask level by its weight
    b["level"] = {k: lv[k] for k in ("id", "rank", "zh", "en_name", "en")}
    b["stats"] = {k: rng.randint(*r) for k, r in lv["stats"].items()}   # strength, wisdom, endurance, stamina
    (OUT / f"{b['id']}.json").write_text(json.dumps(b, ensure_ascii=False, indent=2))
    p = b["person"]
    print(b["id"], p["gender"]["zh"], p["age"]["value"], p["height"]["value"], p["figure"]["zh"], p["face"]["zh"], p["hair_color"]["zh"], p["hair_style"]["zh"], b["level"]["zh"], "|", " ".join(x["zh"] for x in b["outfit"].values()))
