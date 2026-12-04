"""系統 › 資料範本 (owner 12-03): read-only view of backend/data/templates/**/*.json. Never writes (owner: never touch
templates). Data files follow the rule "same name as the template" (data/<same path>; era files sit per era)."""
import json                                                          # the files
from pathlib import Path                                             # backend/data

from helper.errors import AppError                                   # {"code","message"} errors

DATA = Path(__file__).resolve().parents[1] / "data"                  # backend/data
ROOT = DATA / "templates"                                            # the templates


def list_all() -> dict:
    """{"files": ["era.json", "era/event.json", "estates/metros.json", ...]} sorted."""
    return {"files": sorted(str(p.relative_to(ROOT)) for p in ROOT.rglob("*.json"))}


def get(path: str) -> dict:
    """One template: its JSON + the data files that follow it."""
    p = (ROOT / path).resolve()                                      # no ../ tricks
    if ROOT not in p.parents or p.suffix != ".json" or not p.is_file():
        raise AppError(404, "schema.not_found", "找不到這個範本")
    rel = p.relative_to(ROOT)
    if rel.parts[0] in ("era.json", "era"):                          # era.json and its parts (event, site …) live in each era's era.json
        pat = "eras/*/era.json"
    else:
        pat = str(rel)                                               # same path under data/
    used = sorted(str(x.relative_to(DATA)) for x in DATA.glob(pat) if ROOT not in x.parents)   # same-name data files
    return {"path": str(rel), "schema": json.loads(p.read_text(encoding="utf-8")), "data_files": used}
