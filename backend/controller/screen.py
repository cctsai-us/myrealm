"""Game screens (owner 11-29): one file per screen in backend/data/screens/<code>.json (templates/screen.json), checked in.
The DB keeps a copy in game.setting (screen.<code>), imported from the 遊戲畫面 page; saving on the page writes both."""
import json                                                          # the files
import re                                                            # screen codes
from pathlib import Path                                             # backend/data/screens

from controller import setting                                      # game.setting through its controller (Repo inside)
from helper.errors import AppError                                   # {"code","message"} errors

DIR = Path(__file__).resolve().parents[1] / "data" / "screens"       # <code>.json
KEY = "screen."                                                      # setting key prefix
CODE = re.compile(r"^[a-z][a-z0-9_]{0,40}$")                         # file-safe codes


def _note(v: dict) -> str:                                           # the setting's note
    return f"遊戲畫面：{(v.get('name') or {}).get('zh_tw', '')}"


def import_all(db) -> dict:
    """Import action: every screens/<code>.json -> setting screen.<code>."""
    done = []
    for f in sorted(DIR.glob("*.json")):                             # one file per screen
        v = json.loads(f.read_text(encoding="utf-8"))
        setting.put(db, KEY + f.stem, v, _note(v))                   # stored as is
        done.append(f.stem)
    return {"imported": done}


def all_screens(db) -> list[dict]:
    """Every screen in the DB: {code, ...data}."""
    return [{"code": r["key"][len(KEY):], **r["value"]} for r in setting.all_views(db) if r["key"].startswith(KEY)]


def one(db, code: str) -> dict:
    """One screen from the DB."""
    return {"code": code, **setting.one_view(db, KEY + code)["value"]}


def save(db, code: str, data: dict) -> dict:
    """Save one screen: the repo file first, then the DB copy."""
    if not CODE.match(code):
        raise AppError(400, "screen.bad_code", "畫面代碼只能用小寫英數與底線")
    if not isinstance((data.get("name") or {}).get("zh_tw"), str) or not data["name"]["zh_tw"].strip():
        raise AppError(400, "screen.no_name", "畫面要有中文名稱")
    data = {k: v for k, v in data.items() if k != "code"}            # the code is the file name
    (DIR / f"{code}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    setting.put(db, KEY + code, data, _note(data))
    return {"code": code, **data}


def resolve(db, code: str, lang: str = "zh_tw", era_code: str | None = None) -> dict:
    """What a player's app draws for one screen (web and native alike): the boxes of its layout (% of a 9:16 screen) with
    each picture already resolved (game slot: its own asset; theme slot: the active theme; era slot: the era's era.json
    screens), and its texts in one language (falls back to zh_tw). Picture URLs are the public /api/v1/assets/{id}."""
    s = one(db, code)
    lang = lang if lang in ("en", "ja", "zh_tw", "zh_cn") else "zh_tw"
    active = setting.get(db, "theme_active", None)
    theme_assets = (setting.get(db, f"theme.{active}", {}) or {}).get("assets", {}) if active else {}
    era_assets = {}
    if era_code:
        from controller import era as era_ctl                         # local: era is a sibling controller
        try:
            era_assets = (era_ctl.get_data(db, era_code) or {}).get("screens", {}) or {}
        except AppError:
            era_assets = {}
    slots = {a["slot"]: a for a in s.get("assets", [])}
    names = {e["id"]: e for e in s.get("elements", [])}
    boxes = []
    for b in s.get("layout", []):
        a = slots.get(b["id"])
        aid = ""
        if a:
            key = f"{code}.{a['slot']}"
            aid = a.get("asset_id", "") if a["scope"] == "game" else theme_assets.get(key, "") if a["scope"] == "theme" else era_assets.get(key, "")
        e = names.get(b["id"])
        boxes.append({**{k: b[k] for k in ("id", "x", "y", "w", "h", "z")}, "kind": "asset" if a else (e or {}).get("kind", ""),
                      "image": f"/api/v1/assets/{aid}" if aid else None, "fit": b.get("fit") or ("cover" if b["id"] == "background" else "contain"),   # a box may say "stretch" (owner 11-29: the bet plate)
                      "source": (e or {}).get("source", "")})
    texts = {t["key"]: (t["value"].get(lang) or t["value"].get("zh_tw") or "") for t in s.get("texts", [])}
    return {"code": code, "theme": active, "era": era_code, "lang": lang, "boxes": sorted(boxes, key=lambda x: x["z"]), "texts": texts,
            "styles": s.get("styles") or {},                           # fonts etc. set on the admin site (owner 11-29: brush title)
            "top_bar_hide": s.get("top_bar_hide") or [],               # owner 12-05: top-bar boxes hidden while this screen is open
            "overlay": setting.get(db, "overlay_rules", {})}            # owner 12-05: one darkening for every pop-up over the slot (系統 settings)
