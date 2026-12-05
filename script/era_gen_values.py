"""Step 2 of doc/era_flow.md: fill the generated values of one era.json (templates/era.json): regular maids, figure maids,
figures, rifts. Rules: doc/era_model_owner.md; numbers: admin settings (read through the API); options: the era's own
traits_pool and weapon list; personas: backend/data/global/personas/{maid,rift}.json; names: <era folder>/names.json. Values already present are kept.
python script/env_run.py envs/.env.dev python script/era_gen_values.py <era.json> [base_url] [seed|-] [target]
target (owner 12-04, script/image_round.py): regular maids, non-event maids and rifts up to this many each; more than the
Events share them in turn (owner 12-04 B: one Event may have several).
Reads: the settings / eras API, the era.json, global/personas/*.json, <era folder>/names.json. Writes: only that era.json."""
import json                                                          # the files
import os                                                            # ADMIN_KEY
import random                                                        # draws
import secrets                                                       # new ids
import string                                                        # A-Za-z
import sys                                                           # args, stop with a message
from pathlib import Path                                             # paths

import httpx                                                         # settings API

LANGS = ("en", "ja", "zh_tw", "zh_cn")                               # every name in 4 languages (11-27 #14)

DATA = Path(__file__).resolve().parents[1] / "backend" / "data"      # backend/data
ERA = Path(sys.argv[1])                                              # the era.json to fill (read, then written back)
BASE = (sys.argv[2] if len(sys.argv) > 2 else "http://localhost:4800").rstrip("/") + "/api/v1/admin"
RNG = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3] != "-" else None)   # a seed makes a run repeatable; "-" = none
TARGET = int(sys.argv[4]) if len(sys.argv) > 4 else None             # owner 12-04: people per kind; None = Event count / setting
H = {"X-Admin-Key": os.environ["ADMIN_KEY"]}                         # admin API auth (env only)
E4 = {"en": "", "ja": "", "zh_tw": "", "zh_cn": ""}                  # no source: empty in 4 languages
MEDIA = {"images": [], "videos": []}                                 # filled by the pool later


def setting(key: str):
    """One admin setting; stop when it cannot be read (never guess a number)."""
    try:
        r = httpx.get(f"{BASE}/settings/{key}", headers=H, timeout=15)   # GET /settings/{key}
    except httpx.HTTPError as e:                                     # type only, never values
        sys.exit(f"設定 {key} 讀取失敗：{type(e).__name__}")
    if r.status_code != 200:                                         # missing
        sys.exit(f"設定 {key} 不存在（{r.status_code}）")
    return r.json()["value"]                                         # its value


def new_id(taken: set) -> str:
    """12 letters A-Za-z, upper and lower mixed (owner 11-28), unique in this file."""
    while True:
        s = "".join(secrets.choice(string.ascii_letters) for _ in range(12))   # 12 random letters
        if s not in taken and s.lower() != s and s.upper() != s:     # new and mixed case
            taken.add(s)                                             # reserve it
            return s


def look(pool: dict, allow: dict, have: dict) -> dict:
    """Her look: keep her values; race.allow replaces only values it does not allow (11-27 #21); draw missing keys."""
    out = dict(have)                                                 # her own values first
    for key, opts in pool.items():                                   # every look key of the pool
        ok = [o["id"] for o in opts if key not in allow or o["id"] in allow[key]]   # allowed option ids
        if out.get(key) not in ok:                                   # missing or not allowed
            out[key] = RNG.choice(ok)                                # one allowed option at random
    return out


def outfit(pool: list) -> dict:
    """11-27 #13 + owner 11-28: suit=true first, one at random -> {suit, id}; else the suit=false item -> {suit, inner}."""
    suits = [x for x in pool if x.get("suit")]                       # whole suits
    if suits:
        return {"suit": True, "id": RNG.choice(suits)["id"]}         # just pick one of the suits
    parts = [x for x in pool if not x.get("suit")]                   # the per-slot item
    return {"suit": False, "inner": parts[0]["inner"]} if parts else {}   # nothing in the pool: {} (rift battle_suit)


def stats(have: dict, lo_hi: list, stamina: int) -> dict:
    """3 attributes kept or drawn in new_stat_range; stamina kept or stamina_initial."""
    lo, hi = lo_hi                                                   # e.g. [0, 20]
    out = {k: have.get(k, RNG.randint(lo, hi)) for k in ("strength", "intelligence", "endurance")}   # kept or drawn
    out["stamina"] = have.get("stamina", stamina)                    # 60 by default
    return out


def names(gender: str, count: int, taken: set[str]) -> list[dict]:
    """count names of this gender drawn at random from <era folder>/names.json (templates/era/names.json);
    unused names (not used in this era, not part of a figure's name) first, then repeats (owner 12-04)."""
    if count <= 0:                                                   # nothing to draw
        return []
    pool = json.loads((ERA.parent / "names.json").read_text(encoding="utf-8"))[gender]   # 100 names of this era
    free = [n for n in pool if not any(n[k] in taken for k in LANGS)           # not used in this era
            and not any(n[k] in f for k in LANGS for f in FIG_NAMES)]          # not part of a figure's name
    out = RNG.sample(free, min(count, len(free)))                    # unused names first, random
    again = [n for n in pool if not any(n[k] in f for k in LANGS for f in FIG_NAMES)]   # repeats: still never a figure's name
    out += [RNG.choice(again) for _ in range(count - len(out))]      # owner 12-04: repeats are fine when they run out
    taken.update(n[k] for n in out for k in LANGS)                   # used from now on
    return out


era = json.loads(ERA.read_text(encoding="utf-8"))                    # the era (step 1 output)
U = era["universe"]                                                  # race, maid, rift, figure, weapon
level, rng_stat, stamina = setting("new_maid_level"), setting("new_stat_range"), setting("stamina_initial")
personas = json.loads((DATA / "global" / "personas" / "maid.json").read_text(encoding="utf-8"))["personas"]   # maids
rift_personas = json.loads((DATA / "global" / "personas" / "rift.json").read_text(encoding="utf-8"))["personas"]   # 11-28 #41
try:                                                                 # game.era.region (the race template has none)
    eras = httpx.get(f"{BASE}/eras", headers=H, timeout=15).json()   # GET /eras
except httpx.HTTPError as e:                                         # type only
    sys.exit(f"時代清單讀取失敗：{type(e).__name__}")
REGION = next((x["region"] for x in eras if x["code"] == ERA.parent.name), None)   # folder name = game.era.code
if REGION is None:
    sys.exit(f"DB 沒有時代 {ERA.parent.name}")
FIG_NAMES = [f["name"][k] for f in U["figure"] for k in LANGS if f["name"].get(k)]   # every figure's full name
U.setdefault("starter", {}).setdefault("list", [])                  # owner 12-01: non-event maids (new players draw 5)
used = {n[k] for c in U["maid"]["list"] + U["figure"] + U["rift"]["list"] + U["starter"]["list"] for n in (c.get("name") or {},)
        for k in LANGS if n.get(k)}                                  # every name already in this era
weapons = [w["id"] for w in U["weapon"]]                             # this era's weapons
if not weapons:
    sys.exit("universe.weapon 是空的")                               # never invent a weapon
allow = U["race"]["allow"]                                           # skin / hair / eyes of this era
taken = set(json.dumps(era).split('"'))                              # every string already in the file (ids included)
events = sum(len(s["events"]) for s in era["sites"])                 # one maid and one rift per Event

mp = U["maid"]["traits_pool"]["female"]                              # maids are women
want_maid = TARGET or events                                         # owner 12-04: the target, else one per Event (11-27 #2)
if len(U["maid"]["list"]) > want_maid:                               # never more than wanted
    sys.exit(f"一般女僕 {len(U['maid']['list'])} 位，多於 {want_maid}")
while len(U["maid"]["list"]) < want_maid:                            # new maids up to the target
    U["maid"]["list"].append({"id": new_id(taken), "name": dict(E4), "nickname": dict(E4), "site_id": None,
                              "event_id": None, "level": level["reg_maid"], "stats": {}, "weapon": [],
                              "traits": {"look": {}}, "media": {"normal": dict(MEDIA), "battle_suit": dict(MEDIA)}})
nameless = [m for m in U["maid"]["list"] if not all(m["name"].get(k) for k in LANGS)]   # still without a name
for m, n in zip(nameless, names("female", len(nameless), used)):     # names of that time and place (11-28 #42)
    m["name"] = n
for m in U["maid"]["list"]:                                          # regular maids
    m.setdefault("persona", RNG.choice(personas))                    # 11-27 #22: one persona at random
    m["level"] = m.get("level") or level["reg_maid"]                 # kept, else the setting (1)
    m["stats"] = stats(m.get("stats", {}), rng_stat, stamina)
    m["weapon"] = m.get("weapon") or [RNG.choice(weapons)]           # one weapon at random
    t = m.setdefault("traits", {})                                   # look + clothes
    t["look"] = look(mp["look"], allow, t.get("look", {}))           # race override + missing keys
    t.setdefault("normal", outfit(mp["normal"]))                     # everyday clothes
    t.setdefault("battle_suit", outfit(mp["battle_suit"]))           # battle suit

sets = setting("era_starter_maids")                                  # owner 12-01: {"default": 20, <era code>: n}
want = TARGET or int(sets.get(ERA.parent.name, sets["default"]))     # owner 12-04: the target, else the setting
if len(U["starter"]["list"]) > want:                                 # never more than the setting
    sys.exit(f"非時代女僕 {len(U['starter']['list'])} 位，多於設定 {want}")
while len(U["starter"]["list"]) < want:                              # new ones up to the setting; same shape as a regular maid, no site / event
    U["starter"]["list"].append({"id": new_id(taken), "name": dict(E4), "nickname": dict(E4), "level": level["reg_maid"],
                                 "stats": {}, "weapon": [], "traits": {"look": {}}, "media": {"normal": dict(MEDIA), "battle_suit": dict(MEDIA)}})
nameless = [m for m in U["starter"]["list"] if not all(m["name"].get(k) for k in LANGS)]   # still without a name
for m, n in zip(nameless, names("female", len(nameless), used)):     # names of that time and place
    m["name"] = n
for m in U["starter"]["list"]:                                       # the same draws as a regular maid
    m.setdefault("persona", RNG.choice(personas))
    m["level"] = m.get("level") or level["reg_maid"]
    m["stats"] = stats(m.get("stats", {}), rng_stat, stamina)
    m["weapon"] = m.get("weapon") or [RNG.choice(weapons)]
    t = m.setdefault("traits", {})
    t["look"] = look(mp["look"], allow, t.get("look", {}))
    t.setdefault("normal", outfit(mp["normal"]))
    t.setdefault("battle_suit", outfit(mp["battle_suit"]))

for f in U["figure"]:                                                # figures (fixed for every player, 11-28 #30)
    f.setdefault("persona", RNG.choice(personas))                    # 11-27 #22
    if "maid" not in f:                                              # only 8 figures become maids
        continue
    fm = f["maid"]                                                   # her maid part
    fm["level"] = level["figure_maid"]                               # 11-27 #10: 4 (not 5)
    fm["stats"] = stats(fm.get("stats", {}), rng_stat, stamina)
    fm["weapon"] = fm.get("weapon") or [RNG.choice(weapons)]         # one weapon at random
    fm["traits"].setdefault("battle_suit", outfit(mp["battle_suit"]))   # her normal is her own outfit (step 1)

want_rift = TARGET or events                                         # owner 12-04: the target, else one per Event (11-27 #5)
if len(U["rift"]["list"]) > want_rift:                               # never more than wanted
    sys.exit(f"Rift {len(U['rift']['list'])} 位，多於 {want_rift}")
while len(U["rift"]["list"]) < want_rift:                            # new rifts up to the target
    U["rift"]["list"].append({"id": new_id(taken), "name": dict(E4), "nickname": dict(E4), "site_id": None,
                              "event_id": None, "gender": "", "level": None,   # level: when assigned (11-28 #33)
                              "stats": {}, "weapon": [], "traits": {"look": {"female": {}, "male": {}}},
                              "media": {"normal": dict(MEDIA)}})
rp = U["rift"]["traits_pool"]                                        # the era's rift pools (female / male)
for r in U["rift"]["list"]:                                          # every rift, new or kept
    r["gender"] = r.get("gender") or RNG.choice(["female", "male"])  # 11-28 #39: random
    g = r["gender"]                                                  # his / her gender
    mine = [p for p in rift_personas if p["id"].startswith(f"rift_{g[0]}_")]   # rift_m_* / rift_f_*
    r.setdefault("persona", RNG.choice(mine))                        # 11-28 #41: from global/personas/rift.json
    r["stats"] = stats(r.get("stats", {}), rng_stat, stamina)        # kept or drawn
    r["weapon"] = r.get("weapon") or [RNG.choice(weapons)]           # 11-28 #38: any weapon
    lk = r["traits"].setdefault("look", {"female": {}, "male": {}})  # {female: {}, male: {}}
    lk[g] = look(rp[g]["look"], allow, lk.get(g, {}))                # his / her look, race override
    r["traits"]["normal"] = r["traits"].get("normal") or outfit(rp[g]["normal"])   # disguise clothes
    r["traits"]["battle_suit"] = r["traits"].get("battle_suit") or {}   # owner 12-01: by role (pool suits), kept; empty until assigned
for r in U["rift"]["list"]:                                          # owner 12-01 "依角色類型": one suit per type (doc/era_content_flow.md 5)
    if not r["traits"]["battle_suit"]:                               # not assigned yet: the suit other rifts of this type wear
        pid = r["persona"].get("id") if isinstance(r["persona"], dict) else r["persona"]
        same = [x["traits"]["battle_suit"] for x in U["rift"]["list"] if x["traits"].get("battle_suit")
                and (x["persona"].get("id") if isinstance(x["persona"], dict) else x["persona"]) == pid]
        if same:                                                     # no rift of this type has one: left empty (never invented)
            r["traits"]["battle_suit"] = dict(same[0])
    bs = r["media"].get("battle_suit")                               # one picture set per mask level (11-28)
    if not isinstance(bs, dict) or set(bs) != {"1", "2", "3", "4", "5"}:
        r["media"]["battle_suit"] = {str(n): dict(MEDIA) for n in range(1, 6)}   # level known only when assigned
for g in ("female", "male"):                                         # names from names.json, per gender
    nameless = [r for r in U["rift"]["list"] if r["gender"] == g and not all(r["name"].get(k) for k in LANGS)]
    for r, n in zip(nameless, names(g, len(nameless), used)):        # names of that time and place (11-28 #42)
        r["name"] = n

# owner 12-01: every regular maid and every rift goes to one Event at random, so nobody assigns by hand; kept when set
ev_site = {e["id"]: s["id"] for s in era["sites"] for e in s["events"]}   # Event -> its site
for kind in ("maid", "rift"):
    people = U[kind]["list"]
    free = [e for e in ev_site if e not in {x.get("event_id") for x in people}]   # Events without one yet
    RNG.shuffle(free)                                                # random order
    for x in people:
        if not x.get("event_id") and free:                           # not assigned yet
            x["event_id"] = free.pop(); x["site_id"] = ev_site[x["event_id"]]
    for x in people:                                                 # owner 12-04 B: more people than Events
        if not x.get("event_id"):                                    # still none: the Event with the fewest of this kind
            n = {e: sum(1 for y in people if y.get("event_id") == e) for e in ev_site}   # people per Event
            x["event_id"] = min(ev_site, key=lambda e: (n[e], RNG.random()))   # fewest first, ties at random
            x["site_id"] = ev_site[x["event_id"]]
dist = setting("rift_level_dist")                                    # 11-27: {"default": {"1": 25, ...}, <era code>: ...}
counts = {int(k): v for k, v in dist.get(ERA.parent.name, dist["default"]).items()}   # how many rifts per level
for r in U["rift"]["list"]:
    if r.get("level") in counts:
        counts[r["level"]] -= 1                                      # levels already given are kept
left = [lv for lv, n in sorted(counts.items()) for _ in range(max(n, 0))]   # the levels still to give
RNG.shuffle(left)
for r in U["rift"]["list"]:
    if not r.get("level") and left:                                  # 11-28 #33: level when assigned
        r["level"] = left.pop()

ERA.write_text(json.dumps(era, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")   # back into the same file
print(f"一般女僕 {len(U['maid']['list'])}、非時代女僕 {len(U['starter']['list'])}、人物 {len(U['figure'])}（人物女僕 {sum('maid' in f for f in U['figure'])}）、"
      f"Rift {len(U['rift']['list'])} → {ERA}")
