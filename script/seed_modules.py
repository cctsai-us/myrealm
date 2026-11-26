"""Seed the game-module data from script/seed/*.json and backend/data/eras/ through the admin API (never in code or
migrations): settings, maid-name word list, point kinds, badges, leaderboards, eras -> sites -> events. Safe to run again (every call is an upsert).
python script/env_run.py envs/.env.dev python script/seed_modules.py [base_url]   (default http://localhost:4800)"""
import json
import os
import sys
from pathlib import Path

import httpx

SEED = Path(__file__).resolve().parent / "seed"
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:4800").rstrip("/") + "/api/v1/admin"
H = {"X-Admin-Key": os.environ["ADMIN_KEY"]}


def load(name: str) -> dict:
    return json.loads((SEED / name).read_text(encoding="utf-8"))


def call(method: str, path: str, body: dict) -> None:
    try:
        r = httpx.request(method, BASE + path, json=body, headers=H, timeout=15)
        print(method, path, r.status_code, "" if r.status_code < 300 else r.text[:200])
    except httpx.HTTPError as e:                                     # type only, never values
        print(method, path, "失敗", type(e).__name__)


for key, s in load("settings.json")["settings"].items():
    call("PUT", f"/settings/{key}", {"value": s["value"], "note": s["note"]})
w = load("words.json")
call("POST", "/words", {"words": w["words"], "note": w["note"]})
pbl = load("pbl.json")
for key, body in pbl["point_kinds"].items():                         # kinds first: leaderboards refer to them
    call("PUT", f"/point-kinds/{key}", body)
for key, body in pbl["badges"].items():
    call("PUT", f"/badges/{key}", body)
for key, body in pbl["leaderboards"].items():
    call("PUT", f"/leaderboards/{key}", body)

ERAS = Path(__file__).resolve().parents[1] / "backend" / "data" / "eras"   # era -> site -> event data


def jload(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))                 # one json file


for e in jload(ERAS / "eras.json")["eras"]:                          # 27 eras, appendix order
    call("PUT", f"/eras/{e['id']}", {k: e[k] for k in ("no", "region", "region_zh", "name", "years", "summary",
                                                         "women")})   # upsert by code
for era_json in sorted(ERAS.glob("*/era.json")):                     # eras that have sites
    for site_json in sorted((era_json.parent / "sites").glob("*/site.json")):   # 01_azuchi ... 10_yamazaki
        s = jload(site_json)                                         # one site with its events
        call("PUT", f"/sites/{s['id']}", {k: v for k, v in s.items() if k not in ("_comment", "id")})   # upsert
