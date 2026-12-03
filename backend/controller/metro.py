"""我的莊園 › 都市管理 (owner 12-02): metros and their landmarks. Kept like game screens: the repo file
backend/data/estates/metros.json + a DB copy (setting "metros"); every save writes both. Removing a landmark keeps it in the
file with removed=true, so a new proposal never brings it back (owner: "keep track of my edit in json").
Proposals: worker/metro.py (Wikidata -> Gemma) posts its result to merge(). Rules: setting metro_rules (admin)."""
import json                                                          # the file
from pathlib import Path                                             # backend/data/estates

from controller import setting                                      # game.setting through its controller (Repo inside)
from core.redis import get_redis                                     # the proposal queue
from helper.errors import AppError                                   # {"code","message"} errors
from helper.time import now_ms                                       # timestamps

FILE = Path(__file__).resolve().parents[1] / "data" / "estates" / "metros.json"   # path: owner approves
KEY = "metros"                                                       # the DB copy
QUEUE = "metro:propose"                                              # Redis list worker/metro.py pops
STATUS = "metro:status"                                              # Redis: the run in progress (worker/metro.py writes it)
STATUS_TTL_S = 900                                                   # gone 15 min after the worker's last word (a dead worker never blocks 提案)


def data(db) -> dict:
    """Everything: {metros: [...], updated_at}. Empty list before the first proposal."""
    return setting.get(db, KEY, {"metros": [], "updated_at": 0})     # default: nothing yet


def _save(db, d: dict) -> dict:
    """File first, then the DB copy (as controller/screen.save)."""
    d["updated_at"] = now_ms()                                       # last change
    FILE.parent.mkdir(parents=True, exist_ok=True)                   # data/estates on the first save
    FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")   # checked-in record of every edit
    setting.put(db, KEY, d, "我的莊園：都市與地標")                    # DB copy the pages read
    return d


def status() -> dict:
    """提案 state for the page: jobs waiting + the run in progress (None when idle)."""
    r = get_redis()
    run = r.get(STATUS)                                              # JSON or None
    return {"queued": r.llen(QUEUE), "running": json.loads(run) if run else None}


def propose(db) -> dict:
    """提案 button: queue one job with the rules in force now (the worker never reads settings itself)."""
    s = status()
    if s["queued"] or s["running"]:                                  # owner 12-02: one run at a time
        raise AppError(409, "metro.busy", "已有提案在排隊或執行中")
    rules = setting.get(db, "metro_rules", None)                     # filled by the owner on 遊戲設定
    if not rules:
        raise AppError(400, "metro.no_rules", "請先在遊戲設定填 metro_rules")   # nothing to run without rules
    job = {"id": f"metro-{now_ms()}", "rules": rules}                # one job = one full proposal
    get_redis().rpush(QUEUE, json.dumps(job, ensure_ascii=False))    # the worker takes it
    return {"queued": job["id"]}


def merge(db, found: list[dict]) -> dict:
    """The worker's result. New metros/landmarks are added; known ones get fresh Wikidata facts; the owner's edits
    (picked, removed) are never touched; nothing is ever deleted."""
    d = data(db)
    have = {m["id"]: m for m in d["metros"]}                         # by Q-id
    for f in found:                                                  # one found metro with its landmarks
        m = have.get(f["id"])
        if m is None:                                                # new metro
            m = {**{k: v for k, v in f.items() if k != "landmarks"}, "picked": False, "landmarks": []}
            d["metros"].append(m); have[m["id"]] = m
        else:                                                        # known: refresh facts only
            m.update({k: v for k, v in f.items() if k not in ("landmarks", "picked")})
        lm = {x["id"]: x for x in m["landmarks"]}                    # its landmarks by Q-id
        for x in f["landmarks"]:
            if x["id"] in lm:                                        # known: facts only; removed stays as it is
                lm[x["id"]].update({k: v for k, v in x.items() if k not in ("removed", "gen", "gen_at", "pin")})   # the owner's edits stay
            else:
                m["landmarks"].append({**x, "removed": False})       # new one
    return _save(db, d)


def pick_metro(db, metro_id: str, picked: bool) -> dict:
    """選用 tick on a metro row."""
    d = data(db)
    m = next((m for m in d["metros"] if m["id"] == metro_id), None)  # the row
    if m is None:
        raise AppError(404, "metro.not_found", "找不到這個都市")
    m["picked"] = bool(picked)                                       # the owner's choice
    return _save(db, d)


def set_pin(db, metro_id: str, landmark_id: str, on: bool) -> dict:
    """圖釘 button: pin = the landmark's own Wikidata lat/lon (exact, never moved by code); off removes it."""
    d = data(db)
    m = next((m for m in d["metros"] if m["id"] == metro_id), None)
    x = next((x for x in (m or {}).get("landmarks", []) if x["id"] == landmark_id), None)   # the landmark
    if x is None:
        raise AppError(404, "metro.landmark_not_found", "找不到這個地標")
    if on and (x.get("lat") is None or x.get("lon") is None):        # Wikidata has no coordinates for it
        raise AppError(400, "metro.no_coords", "這個地標在 Wikidata 沒有經緯度")
    x["pin"] = {"lat": x["lat"], "lon": x["lon"], "at": now_ms()} if on else None   # recorded in metros.json
    return _save(db, d)


def set_gen(db, metro_id: str, landmark_id: str, gen: bool) -> dict:
    """Drag into / out of the 2.5D column: kept in metros.json as gen=true/false (owner 12-02)."""
    d = data(db)
    m = next((m for m in d["metros"] if m["id"] == metro_id), None)
    x = next((x for x in (m or {}).get("landmarks", []) if x["id"] == landmark_id), None)   # the label
    if x is None:
        raise AppError(404, "metro.landmark_not_found", "找不到這個地標")
    x["gen"], x["gen_at"] = bool(gen), now_ms() if gen else None     # the owner's pick, with when
    return _save(db, d)


def remove_landmark(db, metro_id: str, landmark_id: str, removed: bool = True) -> dict:
    """✕ on a landmark label: kept in the file as removed (removed=False puts it back)."""
    d = data(db)
    m = next((m for m in d["metros"] if m["id"] == metro_id), None)
    x = next((x for x in (m or {}).get("landmarks", []) if x["id"] == landmark_id), None)   # the label
    if x is None:
        raise AppError(404, "metro.landmark_not_found", "找不到這個地標")
    x["removed"], x["removed_at"] = bool(removed), now_ms() if removed else None   # the edit, with when
    return _save(db, d)
