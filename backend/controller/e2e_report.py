"""Owner 12-03: the e2e / sim test reports on the admin site (對戰 › 測試 › 測試報告): list every run, view one, its
screenshots, delete one. Runs are folders under setting `e2e_dir` written by script/e2e (report.json = the report);
files only, no tables. Settings through controller.setting."""
from __future__ import annotations                                   # type hints as text

import json                                                          # report.json
import re                                                            # run / screenshot names
import shutil                                                        # delete a run folder
from pathlib import Path                                             # the run folders

from controller import setting                                       # e2e_dir
from helper.errors import AppError                                   # {"code","message"} errors
from helper.time import now_ms                                       # reply time

RUN = re.compile(r"^\d{8}-\d{6}-[a-z_]+$")                           # a run folder: 20261203-114604-sortie
REPLIES = "replies.jsonl"                                            # owner 12-03: the run's discussion, one reply a line
WHO = ("owner", "claude")                                            # who may reply (only owner replies mark it reviewed)
SHOT = re.compile(r"^(?:[A-Za-z0-9_-]+/)?[^/\\]+\.png$")             # a screenshot: file.png or <player>/file.png (step names have spaces, ?, =, :)


def _root(db) -> Path:
    """The folder holding the runs (setting e2e_dir)."""
    return Path(setting.get(db, "e2e_dir")).resolve()


def _run(db, run: str) -> Path:
    """The run's folder; only a run name, only under e2e_dir."""
    if not RUN.match(run):                                           # never a path
        raise AppError(400, "e2e.bad_run", "測試名稱不對")
    d = _root(db) / run
    if not d.is_dir():
        raise AppError(404, "e2e.no_run", "沒有這次測試")
    return d


def _report(d: Path) -> dict | None:
    """The run's report.json; None = no report (made by script/e2e/run.sh rebuild)."""
    f = d / "report.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def _rid(run: str) -> str:
    """The report id (owner 12-03): the run's timestamp, 20261203-114604."""
    return run[:15]                                                  # RUN = 8 digits - 6 digits - flow


def _key(i: dict) -> str:
    """An issue's key in its report: the issues.json rule id, else kind | detail (unclassified)."""
    return i.get("id") or f'{i["kind"]}|{i["detail"][:120]}'


def _replies(d: Path) -> list[dict]:
    """The run's replies, oldest first."""
    f = d / REPLIES
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()] if f.exists() else []


def _reviewed(rs: list[dict]) -> bool:
    """Reviewed = the owner replied at least once (owner 12-03)."""
    return any(x["who"] == "owner" for x in rs)


def runs(db) -> list[dict]:
    """Every run, newest first: name, kind (flow or sim), ok, problem kinds, errors, players, minutes."""
    out = []
    for d in sorted((x for x in _root(db).iterdir() if x.is_dir() and RUN.match(x.name)), key=lambda x: x.name, reverse=True):
        r = _report(d)
        out.append({"id": _rid(d.name), "reviewed": _reviewed(_replies(d)), "run": d.name, "flow": r["flow"] if r else d.name.split("-", 2)[2], "has_report": r is not None,
                    "ok": r["ok"] if r else None, "issues": len(r["issues"]) if r else None,
                    "errors": r["errors"] if r else None, "players": len(r["players"]) if r else None,
                    "minutes": r.get("minutes") if r else None})
    return out


def view(db, run: str) -> dict:
    """One run's report (report.json as written by script/e2e)."""
    d = _run(db, run)                                                # checked name
    r = _report(d)
    if r is None:
        raise AppError(404, "e2e.no_report", "這次測試沒有報告")
    rs = _replies(d)                                                 # the discussion
    for i in r["issues"]:
        i["key"] = _key(i)                                           # what a reply points at
        i["replies"] = [x for x in rs if x["issue"] == i["key"]]     # this issue's thread
    return r | {"run": run, "id": _rid(run), "reviewed": _reviewed(rs)}


def reply(db, run: str, issue: str, who: str, text: str) -> dict:
    """Add a reply under one issue of the run (owner 12-03: 回覆 + OK); the owner's reply marks it reviewed."""
    d = _run(db, run)                                                # checked name
    r = _report(d)
    if r is None or issue not in {_key(i) for i in r["issues"]}:    # only this report's issues
        raise AppError(404, "e2e.no_issue", "這份報告沒有這個問題")
    if who not in WHO:
        raise AppError(400, "e2e.bad_who", "回覆者不對")
    text = text.strip()                                              # no empty replies
    if not text:
        raise AppError(400, "e2e.empty", "回覆是空的")
    x = {"issue": issue, "who": who, "at": now_ms(), "text": text}   # one line
    with (d / REPLIES).open("a", encoding="utf-8") as f:             # append only: replies are never edited
        f.write(json.dumps(x, ensure_ascii=False) + "\n")
    return x


def set_minutes(db, run: str, minutes: float) -> dict:
    """Owner 12-04: type a run's minutes on its page (old runs have none); stored in its report.json."""
    d = _run(db, run)                                                # checked name
    r = _report(d)
    if r is None:
        raise AppError(404, "e2e.no_report", "這次測試沒有報告")
    r["minutes"] = minutes                                           # only this field changes
    tmp = d / "report.json.tmp"
    tmp.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    tmp.replace(d / "report.json")                                   # whole file or nothing
    return {"minutes": minutes}

def shot(db, run: str, name: str) -> Path:
    """A screenshot file of the run (png only, inside the run folder)."""
    d = _run(db, run)
    f = (d / name).resolve()
    if not SHOT.match(name) or d not in f.parents or not f.is_file():   # never outside the run
        raise AppError(404, "e2e.no_shot", "沒有這張截圖")
    return f


def delete(db, run: str) -> dict:
    """Delete the whole run folder (screenshots, report, logs)."""
    d = _run(db, run)
    shutil.rmtree(d)
    return {"deleted": run}
