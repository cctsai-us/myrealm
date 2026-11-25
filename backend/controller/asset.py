"""Generated files (maid portraits, outfits, mansion pictures): register, review, serve.
Approved rows are immutable (DB trigger game.asset_guard); files must live under ASSET_ROOT on the 19 TB disk."""
from __future__ import annotations

import hashlib
import os
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session
from uuid_utils.compat import uuid7

from helper.errors import AppError
from helper.time import now_ms
from model.asset import Asset

DEFAULT_ROOT = "/media/cctsai/ai-data-02/cctsai/myrealm/assets"     # big files never on the home NVMe (CLAUDE.md)
MANSION_KINDS = ("exterior", "floor_plan", "room")
FIELDS = ("kind", "maid_id", "outfit_id", "mansion_id", "model", "seed", "prompt", "style", "variant",
          "width", "height", "gpu_job_id")


def root() -> Path:
    return Path(os.getenv("ASSET_ROOT") or DEFAULT_ROOT).resolve()


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def register(db: Session, data: dict) -> Asset:
    """A new pending asset. The server reads the file and computes sha256 (a given sha256 must match)."""
    path = Path(data["path"]).resolve()
    if root() not in path.parents:
        raise AppError(400, "asset.outside_root", f"檔案必須在 {root()} 底下")
    if not path.is_file():
        raise AppError(400, "asset.no_file", "找不到檔案")
    digest = sha256_of(path)
    if data.get("sha256") and data["sha256"].lower() != digest:
        raise AppError(400, "asset.sha256_mismatch", "sha256 與檔案不符")
    a = Asset(id=uuid7(), path=str(path), sha256=digest, origin=origin(db, data), **{k: data.get(k) for k in FIELDS})
    db.add(a)
    try:
        db.commit()
    except IntegrityError as e:                                      # duplicate path, bad kind/owner, unknown owner id
        db.rollback()
        raise AppError(409, "asset.rejected_by_db", f"無法登錄：{type(e.orig).__name__}") from e
    db.refresh(a)
    return a


def origin(db: Session, data: dict) -> dict:
    """Whose file this is, kept for good: owner links are cut (SET NULL) when an owner is deleted."""
    from model.maid import Maid, Outfit                              # local: avoid import cycles
    from model.mansion import Mansion
    need = "mansion_id" if data["kind"] in MANSION_KINDS else ("maid_id", "outfit_id")
    if not any(data.get(k) for k in ((need,) if isinstance(need, str) else need)):
        raise AppError(400, "asset.no_owner", "請指定這個素材屬於哪位女僕、哪套服裝或哪座館")
    out: dict = {}
    if data.get("maid_id") and (m := db.get(Maid, data["maid_id"])):
        out["maid"] = {"id": str(m.id), "archetype": m.archetype, "registry_no": m.registry_no}
    if data.get("outfit_id") and (o := db.get(Outfit, data["outfit_id"])):
        out["outfit"] = {"id": str(o.id), "code": o.code}
    if data.get("mansion_id") and (h := db.get(Mansion, data["mansion_id"])):
        out["mansion"] = {"id": str(h.id), "full_name": h.full_name, "seed": h.seed}
    return out


def get(db: Session, asset_id: uuid.UUID) -> Asset:
    a = db.get(Asset, asset_id)
    if a is None:
        raise AppError(404, "asset.not_found", "沒有這個素材")
    return a


def review(db: Session, asset_id: uuid.UUID, status: str, note: str | None) -> Asset:
    """pending -> approved / rejected. Anything else is refused here and, again, by the DB trigger."""
    a = get(db, asset_id)
    if a.status != "pending":
        raise AppError(409, "asset.not_pending", f"素材已經是 {a.status}，不能再改")
    a.status, a.review_note, a.reviewed_at = status, note, now_ms()
    try:
        db.commit()
    except DBAPIError as e:                                          # trigger said no (status changed meanwhile)
        db.rollback()
        raise AppError(409, "asset.immutable", "素材不能再改") from e
    db.refresh(a)
    return a


def delete(db: Session, asset_id: uuid.UUID) -> None:
    a = get(db, asset_id)
    if a.status == "approved":
        raise AppError(409, "asset.immutable", "已核准的素材不能刪除")
    db.delete(a)
    db.commit()


def search(db: Session, status: str | None = None, maid_id: uuid.UUID | None = None,
           mansion_id: uuid.UUID | None = None, outfit_id: uuid.UUID | None = None, limit: int = 100) -> list[Asset]:
    q = select(Asset).order_by(Asset.created_at.desc()).limit(min(max(limit, 1), 500))
    for col, v in ((Asset.status, status), (Asset.maid_id, maid_id), (Asset.mansion_id, mansion_id),
                   (Asset.outfit_id, outfit_id)):
        if v is not None:
            q = q.where(col == v)
    return list(db.scalars(q))


def approved(db: Session, **owner) -> list[Asset]:
    """Approved assets of one owner, e.g. approved(db, maid_id=...)."""
    (col, v), = owner.items()
    return list(db.scalars(select(Asset).where(getattr(Asset, col) == v, Asset.status == "approved")
                           .order_by(Asset.created_at)))


def public(a: Asset) -> dict:
    """What players see: no server path, no prompt."""
    return {"id": str(a.id), "kind": a.kind, "style": a.style, "variant": a.variant, "width": a.width,
            "height": a.height, "url": f"/api/v1/assets/{a.id}"}


def admin_view(a: Asset) -> dict:
    return {**public(a), **{k: (str(getattr(a, k)) if k.endswith("_id") and getattr(a, k) else getattr(a, k))
                            for k in FIELDS}, "path": a.path, "sha256": a.sha256, "status": a.status,
            "review_note": a.review_note, "reviewed_at": a.reviewed_at, "created_at": a.created_at, "origin": a.origin}


def file_for_admin(db: Session, asset_id: uuid.UUID) -> Path:
    """Any status: the admin site reviews pending files before approval."""
    a = db.get(Asset, asset_id)
    if a is None or not Path(a.path).is_file():
        raise AppError(404, "asset.not_found", "沒有這個素材")
    return Path(a.path)


def file_for_player(db: Session, asset_id: uuid.UUID) -> Path:
    """Only approved files are served; same answer for missing and unapproved."""
    a = db.get(Asset, asset_id)
    if a is None or a.status != "approved" or not Path(a.path).is_file():
        raise AppError(404, "asset.not_found", "沒有這個素材")
    return Path(a.path)
