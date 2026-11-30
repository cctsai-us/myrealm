"""Render workflows (owner 11-29): one file per workflow in backend/data/workflows/<code>.json (templates/workflow.json),
plus active.json (step -> code). The files are the source, checked in; the DB keeps a copy in game.setting
(wf.<code>, wf_active), imported from the settings page. Picking a workflow on the page writes both."""
import json                                                          # the files
from pathlib import Path                                             # backend/data/workflows

from controller import setting                                      # game.setting through its controller (Repo inside)
from helper.errors import AppError                                   # {"code","message"} errors

WF_DIR = Path(__file__).resolve().parents[1] / "data" / "workflows"  # <code>.json + active.json
ACTIVE = "wf_active"                                                 # setting key: step -> code


def import_all(db) -> dict:
    """Import action: every workflows/<code>.json -> setting wf.<code>; active.json -> wf_active."""
    done = []                                                        # imported codes
    for f in sorted(WF_DIR.glob("*.json")):                          # one file per workflow
        if f.name == "active.json":                                  # the picks, below
            continue
        v = json.loads(f.read_text(encoding="utf-8"))                # the workflow
        setting.put(db, f"wf.{f.stem}", v, f"出圖 workflow：{v['name']['zh_tw']}（{v['status']}）")   # stored as is
        done.append(f.stem)
    act = json.loads((WF_DIR / "active.json").read_text(encoding="utf-8"))   # step -> code
    setting.put(db, ACTIVE, act, "每個出圖步驟現在用哪個 workflow（設定頁可挑）")
    return {"imported": done, "active": act}


def choose(db, step: str, code: str) -> dict:
    """Pick the workflow of one step: it must exist and belong to that step; written to active.json and wf_active."""
    f = WF_DIR / f"{code}.json"                                      # the picked workflow
    if not f.is_file():
        raise AppError(404, "wf.not_found", "沒有這個 workflow")
    if json.loads(f.read_text(encoding="utf-8")).get("step") != step:   # only a workflow of this step
        raise AppError(400, "wf.wrong_step", "這個 workflow 不是這個步驟的")
    path = WF_DIR / "active.json"                                    # the checked-in picks
    act = json.loads(path.read_text(encoding="utf-8"))
    act[step] = code                                                 # the new pick
    path.write_text(json.dumps(act, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")   # repo file first
    setting.put(db, ACTIVE, act, "每個出圖步驟現在用哪個 workflow（設定頁可挑）")   # then the DB copy
    return act


def active(db, step: str) -> dict:
    """The workflow in use for one step (wf_active -> wf.<code>), config inside (owner 11-29: hi-res is configurable)."""
    code = setting.get(db, ACTIVE)[step]                             # step -> code
    return setting.get(db, f"wf.{code}")                             # the whole workflow


def save_config(db, code: str, config: dict) -> dict:
    """Settings page: replace one workflow's config; repo file first, then the DB copy (as choose)."""
    f = WF_DIR / f"{code}.json"                                      # the repo file is the source
    if not f.is_file():
        raise AppError(404, "wf.not_found", "沒有這個 workflow")
    v = json.loads(f.read_text(encoding="utf-8"))                    # the workflow
    v["config"] = config                                             # replaced as sent
    f.write_text(json.dumps(v, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")   # file first
    setting.put(db, f"wf.{code}", v, f"出圖 workflow：{v['name']['zh_tw']}（{v['status']}）")   # then the DB copy
    return v
