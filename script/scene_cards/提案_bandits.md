# 提案：抽竊賊屬性，存到 bandits/ 資料夾

## 檔案
```
~/Downloads/bandits/                 （Mac；ai-02 暫存區同一份）
├── thief_traits.json                屬性表 v4（抽籤來源）
├── bandit_01.json … bandit_04.json  每位一個檔：地區、person 抽中值、mask 抽中值、兩段 prompt
roll_bandits.py                      抽籤程式（暫存區，不進專案）
```

## 每位的 JSON 長這樣
```json
{
  "id": "bandit_01",
  "region": {"id": "japan", "zh": "日本", "en": "Japanese"},
  "person": {"gender": {...}, "age": {"id": "18_25", "value": 19, ...}, "height": {"id": "tall", "value": 178, ...}, ...},
  "mask":   {"mask_shape": {...}, "mask_color": {...}, ...},
  "prompt_person": "mymaid25d, solo, Japanese man, 19-year-old young adult, tall, stocky, ...",
  "prompt_mask":   "Put a black smooth full-face mask with narrow eye slits ... on this person ..."
}
```

## 程式 roll_bandits.py
```python
"""Roll one set of bandits from thief_traits.json. Args: traits out_dir region seed count."""
import json, random, sys                                             # stdlib only
from pathlib import Path                                             # files
T = json.loads(Path(sys.argv[1]).read_text())                        # the traits table
OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)      # bandits/ folder
REGION, rng, COUNT = sys.argv[3], random.Random(int(sys.argv[4])), int(sys.argv[5])   # place, seeded dice, how many
reg = next(r for r in T["region"]["options"] if r["id"] == REGION)   # race comes from the place, not the dice

def pick(opts, used):                                                # weighted pick
    pool = [o for o in opts if o["id"] not in used] or opts          # unique if possible; repeat when the region has too few
    return rng.choices(pool, weights=[o["weight"] for o in pool])[0] # rarer = smaller weight

used = {}                                                            # attribute -> ids taken in this set
for n in range(1, COUNT + 1):                                        # each bandit
    b = {"id": f"bandit_{n:02d}", "region": {k: reg[k] for k in ("id", "zh", "en")}, "person": {}, "mask": {}}   # skeleton
    for part in ("person", "mask"):                                  # person first, then the mask
        for k, opts in T[part].items():                              # every attribute
            if k in reg["allow"]:                                    # skin / hair / eye colour
                opts = [o for o in opts if o["id"] in reg["allow"][k]]   # only what fits the region
            uniq = k in T["unique_in_set"][part]                     # must differ inside the set?
            o = dict(pick(opts, used.get(k, set()) if uniq else set()))  # the draw (a copy)
            if uniq: used.setdefault(k, set()).add(o["id"])          # remember it
            if "years" in o: o["value"] = rng.randint(*o["years"]); o["en"] = o["en"].replace("{age}", str(o["value"]))   # exact age
            if "cm" in o: o["value"] = rng.randint(*o["cm"])         # exact height
            b[part][k] = o                                           # stored
    p, m = b["person"], b["mask"]                                    # short names
    look = ", ".join(x["en"] for k, x in p.items() if x["en"] and k not in ("gender", "age", "signature_color"))   # looks
    b["prompt_person"] = f"mymaid25d, solo, {reg['en']} {p['gender']['en']}, {p['age']['en']}, {look}, {p['signature_color']['en']} accents"   # step 1
    b["prompt_mask"] = (f"Put a {m['mask_color']['en']} {m['mask_shape']['en']} with {m['eye_slits']['en']}"   # step 2: the mask
                        + (f", {m['mask_mark']['en']}" if m["mask_mark"]["en"] else "")                      # mark, if any
                        + f", {m['glow_color']['en']} on this person, covering the whole face; keep the body, hair, clothes and pose. "
                        + f"{m['hands']['en']}, carrying {m['signature_item']['en']}.")                       # hands and item
    (OUT / f"{b['id']}.json").write_text(json.dumps(b, ensure_ascii=False, indent=2))   # one file each
```
