"""Owner 2026-11-26: "when maid and bandit are assigned weapons, their json should be updated with that weapon added".
Pick one weapon at random (by weight) from the era's weapon_pool that the role may use, and append it to the person's json
under "weapons" (a list: a person can hold several). Args: era_json person_json role(maid|bandit) site_id seed"""
import json, random, sys, time
from pathlib import Path
ERA, PERSON, ROLE, SITE, SEED = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4], int(sys.argv[5])
era = json.loads(ERA.read_text()); person = json.loads(PERSON.read_text())
pool = [w for w in era["weapon_pool"] if ROLE in w["users"]]
w = random.Random(SEED).choices(pool, weights=[x["weight"] for x in pool])[0]
person.pop("weapon", None)                                            # old single-weapon field (first draft) -> list
person.setdefault("weapons", []).append({"weapon_id": w["id"], "zh": w["zh"], "era": era["id"], "site": SITE, "level": 1,
    "equipped": True, "obtained_at": int(time.time() * 1000), "obtained_reason": "site_assigned"})
for x in person["weapons"][:-1]: x["equipped"] = False                 # the newest one is in hand
person.setdefault("special_moves", [])                                 # default: none
PERSON.write_text(json.dumps(person, ensure_ascii=False, indent=2) + "\n"); print(PERSON.parent.name, PERSON.name, "->", w["id"], w["zh"])
