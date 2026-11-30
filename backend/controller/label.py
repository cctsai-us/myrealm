"""Maid labels (owner 11-29): list, add, rename, delete; put on / take off many maids at once. Logic only: every
read and write goes through LabelRepo / MaidRepo."""
import uuid

from helper.errors import AppError
from model.label import Label, LabelRepo
from model.maid import MaidRepo

LANGS = ("zh_tw", "en", "ja", "zh_cn")


def _name(name: dict) -> dict:
    n = {k: str(name.get(k) or "").strip() for k in LANGS}         # 4 languages, others may be empty for now
    if not n["zh_tw"]:
        raise AppError(422, "label.no_name", "請填標籤名稱")
    return n


def view(l: Label, count: int = 0) -> dict:
    return {"id": str(l.id), "name": l.name, "count": count, "created_at": l.created_at}


def all_(db) -> list[dict]:
    return [view(l, n) for l, n in LabelRepo(db).all()]


def add(db, name: dict) -> dict:
    r = LabelRepo(db)
    if any(l.name.get("zh_tw") == _name(name)["zh_tw"] for l, _ in r.all()):
        raise AppError(409, "label.exists", "已經有這個標籤")
    l = Label(name=_name(name)); r.add(l); r.commit()
    return view(l)


def rename(db, label_id: uuid.UUID, name: dict) -> dict:
    r = LabelRepo(db); l = r.get(label_id)
    if l is None:
        raise AppError(404, "label.not_found", "沒有這個標籤")
    l.name = _name(name); r.commit()
    return view(l)


def remove(db, label_id: uuid.UUID) -> dict:
    r = LabelRepo(db); l = r.get(label_id)
    if l is None:
        raise AppError(404, "label.not_found", "沒有這個標籤")
    r.delete(l); r.commit()
    return {"deleted": str(label_id)}


def tag(db, maid_ids: list[uuid.UUID], label_id: uuid.UUID, on: bool) -> dict:
    """Put a label on (on=True) or take it off (on=False) the given maids."""
    r = LabelRepo(db)
    if r.get(label_id) is None:
        raise AppError(404, "label.not_found", "沒有這個標籤")
    if not maid_ids or any(MaidRepo(db).get(m) is None for m in maid_ids):
        raise AppError(422, "label.bad_maids", "請勾選女僕")
    (r.put_on if on else r.take_off)(maid_ids, label_id); r.commit()
    return {"label_id": str(label_id), "on": on, "maids": len(maid_ids)}


def of_maids(db) -> dict[uuid.UUID, list[str]]:
    return {m: [str(x) for x in ls] for m, ls in LabelRepo(db).of_maids().items()}
