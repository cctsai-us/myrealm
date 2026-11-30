"""Owner 2026-11-26 "stages - ok" + "stages should store the narratives for each scene": write backend/data/stages/<id>/stage.json
for the 10 places of era 1 (1582), from the plan doc only (unknown = null), with the place's thief archetypes moved out of
rift/templates/thief_traits.json. Args: thief_traits.json (scratch, v10) repo_root."""
import json, sys
from pathlib import Path
T = json.loads(Path(sys.argv[1]).read_text()); ROOT = Path(sys.argv[2]) / "backend/data"
ERA = {"id": "honnoji_1582", "zh": "本能寺之變", "year": 1582}
PLACES = [  # no, id, zh, en, from, to, summary (plan doc table)
    (1, "azuchi", "安土城", "Azuchi Castle", "5/15", "5/17", "光秀款待家康，中途被撤換"),
    (2, "sakamoto", "坂本城", "Sakamoto Castle", "5/17", "5/17", "光秀回到自己的城，準備出兵"),
    (3, "kameyama", "丹波亀山城", "Tamba Kameyama Castle", "5/26", "5/26", "光秀集結兵力"),
    (4, "atago", "愛宕山", "Mount Atago", "5/27", "5/28", "抽籤、百句連歌"),
    (5, "shimogyo", "京都下京", "Shimogyo, Kyoto", "5/29", "5/29", "信長帶少數隨從入京"),
    (6, "honnoji", "本能寺", "Honno-ji", "6/1", "6/2", "茶會、公家拜見，清晨遭襲"),
    (7, "nijo", "二條御所", "Nijo Palace", "6/2", "6/2", "信忠戰死"),
    (8, "iga", "伊賀山道", "Iga mountain road", "6/2", "6/4", "家康翻越伊賀逃回領地"),
    (9, "takamatsu", "備中高松", "Bitchu Takamatsu", "6/4", "6/6", "秀吉和毛利講和，開始回師"),
    (10, "yamazaki", "山崎", "Yamazaki", "6/13", "6/13", "秀吉打敗光秀")]
def text(zh=None): return {"zh": zh}                                 # narrative text, more languages later
def pages(scenes=(None, None, None), chars=None):                    # the swipe pages of one event (plan doc)
    return [{"no": 1, "kind": "time_place", "scene": scenes[0], "narrative": text()},
            {"no": 2, "kind": "history", "characters": chars or [], "scene": scenes[1], "narrative": text()},
            {"no": 3, "kind": "thief", "scene": scenes[2], "narrative": text()}]
def event(no, title=None, altered=None, prefer=None, date=None, **kw):
    return {"no": no, "title": text(title), "date": date, "altered": text(altered), "prefer": prefer,
            "pages": kw.get("pages") or pages(), "repair_lines": [text() for _ in range(5)]}   # one line per repair level
EVENTS = {
    "azuchi": [event(1, "家康一行抵達安土", "家康在半路被攔下", "endurance", "5/15"),
               event(2, "光秀準備豪華的饗應膳", "宴席被破壞，家康和信長反目", "intelligence"),
               event(3, "秀吉的求援信送到", "求援信被忍者截走", "endurance", "5/17"),
               event(4, "信長改派光秀出兵中國", "光秀留在安土，和家康結盟", "strength"),
               event(5, "摠見寺的幸若舞和能劇", "舞台被燒掉", "intelligence", "5/19")],
    "atago": [event(1, "愛宕山連歌會", "時間竊賊混進賓客，抄下光秀的發句，準備連夜送去安土城向信長告密", None, "5/27",
                    pages=pages(("01a.jpg", "02a.jpg", "03.jpg"), ["akechi_mitsuhide", "satomura_joha", "itokuin_gyoyu", "time_thief_atago"]))]}
EVENTS["azuchi"][4]["repair_lines"][1] = text("主人，舞台的柱子立起來了。今晚幸若大夫要在這裡演出，家康大人也會來看。")   # flow PDF example
POOL = T["outfit"]["japan_1582"]; ARCH = T["archetypes"]["japan_1582"]
for no, sid, zh, en, a, b, summ in PLACES:
    ev = EVENTS.get(sid, [])
    ev = ev + [event(n) for n in range(len(ev) + 1, 6)]              # always 5 events
    st = {"_comment": "地點（stage）。內容只取自企劃書；未定的值是 null。欄位說明見 ../README.md。",
          "id": f"{no:02d}_{sid}", "no": no, "name": {"zh": zh, "en": en}, "era": ERA,
          "date": {"calendar": "lunar", "from": a, "to": b}, "region": "japan", "summary": text(summ),
          "letter": text(), "events": ev,
          "boss": {"name": text("伊賀忍者頭目"), "hp": 10, "appears_at_level": 3} if sid == "azuchi" else None,
          "maids": {"star5": "akechi_mitsuhide" if sid == "azuchi" else None, "star3_4": [], "star1_2": []},
          "thieves": {"outfit_pool": POOL, "archetypes": ARCH}}
    d = ROOT / "stages" / st["id"]; d.mkdir(parents=True, exist_ok=True)
    (d / "stage.json").write_text(json.dumps(st, ensure_ascii=False, indent=2) + "\n")
t = {k: v for k, v in T.items() if k not in ("outfit", "archetypes")}   # thief table: shared parts only
t["_comment"] = t["_comment"].split("服裝")[0] + "服裝、典型人物依地點，放在 stages/<id>/stage.json 的 thieves。"
t["version"] = 11
(ROOT / "rift/templates/thief_traits.json").write_text(json.dumps(t, ensure_ascii=False, indent=2) + "\n")
print("ok", sorted(p.name for p in (ROOT / "stages").iterdir()))
