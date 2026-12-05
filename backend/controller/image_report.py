"""Owner 12-04: the image-generation reports on the admin site (系統 › 報表 › 產圖). script/image_round.py writes one
.json a round under setting image_round.report_dir/<era>/; files only, no tables. Settings through controller.setting."""
from __future__ import annotations                                   # type hints as text

import json                                                          # the report files
import re                                                            # era / report names
from pathlib import Path                                             # the report folders

from controller import setting                                       # image_round.report_dir
from helper.errors import AppError                                   # {"code","message"} errors

ERA = re.compile(r"^[a-z0-9_]+$")                                    # an era folder: honnoji_1582
NAME = re.compile(r"^\d{8}_\d{4}$")                                  # a report: 20261204_1530


def _root(db) -> Path:
    """The folder holding one folder per era (setting image_round.report_dir)."""
    return Path(setting.get(db, "image_round")["report_dir"]).resolve()


def _era(db, era: str) -> Path:
    """One era's report folder; only an era code, only under report_dir."""
    if not ERA.match(era):                                           # never a path
        raise AppError(400, "image_report.bad_era", "時代代碼不對")
    d = _root(db) / era
    if not d.is_dir():
        raise AppError(404, "image_report.no_era", "這個時代還沒有報告")
    return d


def eras(db) -> list[str]:
    """Every era that has reports."""
    r = _root(db)
    return sorted(d.name for d in r.iterdir() if d.is_dir() and ERA.match(d.name)) if r.is_dir() else []


def runs(db, era: str) -> list[str]:
    """One era's report names, newest first."""
    return sorted((f.stem for f in _era(db, era).glob("*.json") if NAME.match(f.stem)), reverse=True)


def view(db, era: str, name: str) -> dict:
    """One report; name 'latest' = the newest."""
    if name == "latest":
        names = runs(db, era)
        if not names:
            raise AppError(404, "image_report.none", "這個時代還沒有報告")
        name = names[0]
    if not NAME.match(name):                                         # never a path
        raise AppError(400, "image_report.bad_name", "報告名稱不對")
    f = _era(db, era) / f"{name}.json"
    if not f.is_file():
        raise AppError(404, "image_report.not_found", "沒有這份報告")
    return {"name": name, **json.loads(f.read_text(encoding="utf-8"))}


def reviews(db, era: str) -> list[dict]:
    """Owner 12-04 (本輪): every picture reviewed in the kept reports (up to image_round.keep_hours), newest first;
    each with its review time (older reports without one: the report's time) and its report name."""
    out = []
    for name in runs(db, era):                                       # newest report first
        r = json.loads((_era(db, era) / f"{name}.json").read_text(encoding="utf-8"))
        for v in (r.get("this_round") or {}).get("reviewed") or []:
            out.append({**v, "at": v.get("at") or r["at"], "report": name})
    return sorted(out, key=lambda v: v["at"], reverse=True)
