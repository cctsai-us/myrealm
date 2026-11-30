"""Skinnable themes (owner 11-29): one file per theme in backend/data/themes/<code>.json (templates/theme.json) holding the
picks of every screen slot with scope "theme" ({"<screen>.<slot>": asset id}); active.json = the theme in use.
The DB keeps a copy in game.setting (theme.<code>, theme_active); every save writes the file, then the DB."""
import json                                                          # the files
import re                                                            # codes
from pathlib import Path                                             # backend/data/themes

from controller import setting                                      # game.setting through its controller
from helper.errors import AppError                                   # {"code","message"} errors

DIR = Path(__file__).resolve().parents[1] / "data" / "themes"
KEY, ACTIVE = "theme.", "theme_active"
CODE = re.compile(r"^[a-z][a-z0-9_]{0,40}$")


def import_all(db) -> dict:
    done = []
    for f in sorted(DIR.glob("*.json")):
        if f.name == "active.json":
            continue
        v = json.loads(f.read_text(encoding="utf-8"))
        setting.put(db, KEY + f.stem, v, f"主題：{v['name']['zh_tw']}")
        done.append(f.stem)
    setting.put(db, ACTIVE, json.loads((DIR / "active.json").read_text(encoding="utf-8"))["theme"], "使用中的主題")
    return {"imported": done}


def all_themes(db) -> dict:
    rows = setting.all_views(db)
    return {"active": next((r["value"] for r in rows if r["key"] == ACTIVE), None),
            "themes": [{"code": r["key"][len(KEY):], **r["value"]} for r in rows if r["key"].startswith(KEY)]}


def _write(db, code: str, v: dict) -> None:                          # file first, then the DB copy
    (DIR / f"{code}.json").write_text(json.dumps(v, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    setting.put(db, KEY + code, v, f"主題：{v['name']['zh_tw']}")


def pick(db, code: str, slot: str, asset_id: str) -> dict:
    """Set one theme slot ("<screen>.<slot>") to a pool asset ("" clears it)."""
    f = DIR / f"{code}.json"
    if not CODE.match(code) or not f.is_file():
        raise AppError(404, "theme.not_found", "沒有這個主題")
    v = json.loads(f.read_text(encoding="utf-8"))
    if asset_id:
        v["assets"][slot] = asset_id
    else:
        v["assets"].pop(slot, None)
    _write(db, code, v)
    return {"code": code, **v}


def set_active(db, code: str) -> dict:
    if not (DIR / f"{code}.json").is_file():
        raise AppError(404, "theme.not_found", "沒有這個主題")
    (DIR / "active.json").write_text(json.dumps({"theme": code}, indent=1) + "\n", encoding="utf-8")
    setting.put(db, ACTIVE, code, "使用中的主題")
    return {"active": code}
