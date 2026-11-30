"""Owner 2026-11-26 ("each maid should have a battle suit for that stage... all should have weapons... weapon_pool for maids and
bandits in that stage"; "WHERE ARE THE WEAPONS AND WHERE IS THE POOL"): add battle_suits, weapon_pool and special_move_pool to every
backend/data/stages/<id>/stage.json. Numbers (bonus, cooldown) stay null. Args: repo_root"""
import json, sys
from pathlib import Path
ROOT = Path(sys.argv[1]) / "backend/data/eras/honnoji_1582/sites"
W = {  # id: (zh, en, stat, users) - Japan 1582
 "yari": ("槍", "a Japanese yari spear", "strength", ["maid", "bandit"]), "naginata": ("薙刀", "a naginata polearm with a curved blade", "strength", ["maid", "bandit"]),
 "katana": ("打刀", "a katana in a black lacquered sheath", "strength", ["maid", "bandit"]), "tanto": ("短刀", "a tanto short sword", "strength", ["maid", "bandit"]),
 "tessen": ("鐵扇", "an iron war fan (tessen)", "intelligence", ["maid", "bandit"]), "jitte": ("十手", "a jitte truncheon with a side hook", "endurance", ["maid", "bandit"]),
 "bo": ("棍", "a long wooden bo staff", "endurance", ["maid", "bandit"]), "shakujo": ("錫杖", "a ringed shakujo staff", "endurance", ["maid", "bandit"]),
 "yumi": ("和弓", "a tall Japanese yumi longbow with arrows", "intelligence", ["maid", "bandit"]), "tanegashima": ("火繩槍", "a tanegashima matchlock gun", "intelligence", ["maid", "bandit"]),
 "kusarigama": ("鎖鎌", "a kusarigama sickle and chain", "strength", ["bandit"]), "kanabo": ("金碎棒", "an iron-studded kanabo club", "strength", ["bandit"]),
 "kunai": ("苦無", "a kunai throwing knife", "intelligence", ["maid", "bandit"]), "shuriken": ("手裏劍", "shuriken throwing stars", "intelligence", ["bandit"])}
BASE = ["yari", "naginata", "tessen", "bo", "jitte", "tanto", "kusarigama", "kanabo"]
EXTRA = {"01_azuchi": ["tanegashima", "katana"], "02_sakamoto": ["yumi", "katana"], "03_kameyama": ["tanegashima", "yumi"],
         "04_atago": ["shakujo"], "05_shimogyo": ["katana"], "06_honnoji": ["yumi", "katana"], "07_nijo": ["katana", "yumi"],
         "08_iga": ["kunai", "shuriken"], "09_takamatsu": ["tanegashima", "yumi"], "10_yamazaki": ["tanegashima", "katana"]}
SUIT = {  # one battle suit per stage for maids (zh, en)
 "01_azuchi": ("安土城侍女武裝", "castle lady-in-waiting battle wear: patterned kosode with tied-back sleeves, short haori, hakama, forearm guards"),
 "02_sakamoto": ("湖畔城兵裝", "lakeside castle guard wear: dark blue kosode, tasuki cord, hakama, light lamellar chest guard"),
 "03_kameyama": ("出陣足輕裝", "marching foot-soldier wear: plain kosode, tasuki cord, hakama, jingasa hat on the back, shin guards"),
 "04_atago": ("社家護衛裝", "female shrine guard battle outfit: white kosode with a red tasuki cord, dark indigo hakama, black forearm guards, white hachimaki"),
 "05_shimogyo": ("町奉行捕手裝", "town constable wear: short dark kosode, hakama tied at the knees, leg wraps, hachimaki"),
 "06_honnoji": ("寺院夜戰裝", "temple night-battle wear: dark grey kosode, tasuki cord, hakama, forearm guards, cloth hood"),
 "07_nijo": ("御所守備裝", "palace guard wear: white and crimson kosode, hakama, lamellar chest guard, hachimaki"),
 "08_iga": ("伊賀山行裝", "mountain travel wear: dark green short kosode, tight hakama, leg wraps, hooded cloak"),
 "09_takamatsu": ("水攻陣裝", "siege camp wear: brown kosode, tasuki cord, rolled hakama, straw raincoat"),
 "10_yamazaki": ("決戰陣裝", "decisive battle wear: dark kosode, tasuki cord, hakama, light armor chest plate, hachimaki")}
for d in sorted(ROOT.iterdir()):
    p = d / "site.json"
    if not p.exists(): continue
    st = json.loads(p.read_text()); ids = BASE + EXTRA.get(d.name, [])
    zh, en = SUIT[d.name]
    st["battle_suits"] = [{"id": f"{d.name}_suit", "zh": zh, "en": en, "for": "maid", "weight": 10}]
    st["weapon_pool"] = [{"id": i, "zh": W[i][0], "en": W[i][1], "stat": W[i][2], "users": W[i][3], "weight": 10, "bonus": None} for i in ids]
    st["special_move_pool"] = []                                     # moves are added later; default: none
    p.write_text(json.dumps(st, ensure_ascii=False, indent=2) + "\n"); print(d.name, len(ids), "weapons")
