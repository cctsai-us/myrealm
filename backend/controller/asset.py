"""Generated files (maid portraits, outfits, mansion pictures): register, review, serve. All DB access goes through
model.asset.AssetRepo. Reviews: pending -> approved/rejected, approved <-> rejected (asset_guard v3); files must live
under ASSET_ROOT on the 19 TB disk."""
from __future__ import annotations

import base64                                                        # uploaded files arrive as base64
import binascii                                                      # bad base64 error type
import hashlib
import os
import uuid
from pathlib import Path

from uuid_utils.compat import uuid7

from helper.errors import AppError
from helper.time import now_ms
from model.asset import Asset, AssetRepo, Refused                   # Repo only; no sqlalchemy here

DEFAULT_ROOT = "/media/cctsai/ai-data-02/cctsai/myrealm/assets"     # big files never on the home NVMe (CLAUDE.md)
MANSION_KINDS = ("exterior", "floor_plan", "room")
HISTORY_KINDS = ("scene", "figure")                                  # owned through the era tables (0013)
UPLOAD_MAX = 15 * 1024 * 1024                                        # 15 MB per uploaded image
FIELDS = ("kind", "maid_id", "outfit_id", "mansion_id", "model", "seed", "prompt", "style", "variant",
          "width", "height", "gpu_job_id")
REVIEW_MOVES = {("pending", "approved"), ("pending", "rejected"),    # first review
                ("approved", "rejected"), ("rejected", "approved")}   # owner 2026-11-24: review can be changed


def root() -> Path:
    return Path(os.getenv("ASSET_ROOT") or DEFAULT_ROOT).resolve()


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def register(db, data: dict) -> Asset:
    """A new pending asset. The server reads the file and computes sha256 (a given sha256 must match)."""
    path = Path(data["path"]).resolve()                              # no ../ tricks
    if root() not in path.parents:
        raise AppError(400, "asset.outside_root", f"檔案必須在 {root()} 底下")
    if not path.is_file():
        raise AppError(400, "asset.no_file", "找不到檔案")
    digest = sha256_of(path)                                         # the file decides, not the caller
    if data.get("sha256") and data["sha256"].lower() != digest:
        raise AppError(400, "asset.sha256_mismatch", "sha256 與檔案不符")
    a = Asset(id=uuid7(), path=str(path), sha256=digest, origin=origin(db, data), **{k: data.get(k) for k in FIELDS})
    try:
        return AssetRepo(db).add(a)                                  # insert + commit
    except Refused as e:
        raise AppError(409, "asset.rejected_by_db", "無法登錄：資料庫拒絕") from e


def origin(db, data: dict) -> dict:
    """Whose file this is, kept for good: owner links are cut (SET NULL) when an owner is deleted."""
    if data["kind"] in HISTORY_KINDS:                                # no owner column; remember the upload
        return {"upload": {"kind": data["kind"], "filename": data.get("filename") or ""}}
    need = ("mansion_id",) if data["kind"] in MANSION_KINDS else ("maid_id", "outfit_id")
    if not any(data.get(k) for k in need):
        raise AppError(400, "asset.no_owner", "請指定這個素材屬於哪位女僕、哪套服裝或哪座館")
    m, o, h = AssetRepo(db).owners(data.get("maid_id"), data.get("outfit_id"), data.get("mansion_id"))
    out: dict = {}
    if m:
        out["maid"] = {"id": str(m.id), "archetype": m.archetype, "registry_no": m.registry_no}
    if o:
        out["outfit"] = {"id": str(o.id), "code": o.code}
    if h:
        out["mansion"] = {"id": str(h.id), "full_name": h.full_name, "seed": h.seed}
    return out


def get(db, asset_id: uuid.UUID) -> Asset:
    a = AssetRepo(db).get(asset_id)
    if a is None:
        raise AppError(404, "asset.not_found", "沒有這個素材")
    return a


def review(db, asset_id: uuid.UUID, status: str, note: str | None) -> Asset:
    """pending -> approved / rejected, and approved <-> rejected. The DB trigger checks it again."""
    a = get(db, asset_id)
    if (a.status, status) not in REVIEW_MOVES:                       # e.g. approved -> approved, back to pending
        raise AppError(409, "asset.bad_move", f"素材是 {a.status}，不能改成 {status}")
    try:
        return AssetRepo(db).set_review(a, status, note, now_ms())
    except Refused as e:
        raise AppError(409, "asset.immutable", "素材不能再改") from e


def delete(db, asset_id: uuid.UUID) -> None:
    a = get(db, asset_id)
    if a.status == "approved":
        raise AppError(409, "asset.immutable", "已核准的素材不能刪除")
    AssetRepo(db).delete(a)


def search(db, status=None, maid_id=None, mansion_id=None, outfit_id=None, limit: int = 100, kind=None) -> list[Asset]:
    return AssetRepo(db).search(status, maid_id, mansion_id, outfit_id, limit, kind)   # + kind filter


def _image_size(raw: bytes) -> tuple[str, int, int]:
    """(extension, width, height) of a PNG or JPEG from its header; AppError for anything else."""
    if raw[:8] == b"\x89PNG\r\n\x1a\n" and raw[12:16] == b"IHDR":    # PNG: IHDR is the first chunk
        return "png", int.from_bytes(raw[16:20], "big"), int.from_bytes(raw[20:24], "big")   # width, height
    if raw[:2] == b"\xff\xd8":                                       # JPEG: walk the markers to a SOF
        i = 2                                                        # after SOI
        while i + 9 < len(raw):                                      # room for a SOF header
            if raw[i] != 0xFF:                                       # lost sync: not a JPEG we can read
                break
            marker, size = raw[i + 1], int.from_bytes(raw[i + 2:i + 4], "big")   # marker and segment length
            if marker in (0xC0, 0xC1, 0xC2):                         # baseline / extended / progressive frame
                return "jpg", int.from_bytes(raw[i + 7:i + 9], "big"), int.from_bytes(raw[i + 5:i + 7], "big")
            i += 2 + size                                            # next segment
    raise AppError(400, "asset.bad_image", "只收 PNG 或 JPEG 圖檔")


def upload(db, kind: str, filename: str, data_b64: str) -> Asset:
    """An image uploaded from the admin site: saved under ASSET_ROOT/uploads/, registered and approved at once
    (the owner uploads it). Same file twice: the existing asset is returned."""
    if kind not in HISTORY_KINDS:                                    # only history images are uploaded
        raise AppError(400, "asset.bad_kind", "只能上傳場景圖或人物圖")
    try:
        raw = base64.b64decode(data_b64, validate=True)              # the file
    except (binascii.Error, ValueError) as e:
        raise AppError(400, "asset.bad_base64", "檔案內容不是 base64") from e
    if not raw or len(raw) > UPLOAD_MAX:                             # empty / too big
        raise AppError(400, "asset.too_big", "檔案是空的或超過 15 MB")
    ext, w, h = _image_size(raw)                                     # PNG / JPEG only
    digest = hashlib.sha256(raw).hexdigest()                         # content name
    path = root() / "uploads" / f"{digest}.{ext}"                    # one file per content
    same = AssetRepo(db).by_path(str(path))                          # uploaded before?
    if same is not None:                                             # same content: reuse
        return same
    path.parent.mkdir(parents=True, exist_ok=True)                   # first upload
    path.write_bytes(raw)                                            # on the 19 TB disk
    a = register(db, {"kind": kind, "path": str(path), "sha256": digest, "model": "upload", "width": w,
                      "height": h, "filename": filename[:200]})     # pending row
    return review(db, a.id, "approved", "管理員上傳")                 # the owner uploaded it


def approved(db, **owner) -> list[Asset]:
    """Approved assets of one owner, e.g. approved(db, maid_id=...)."""
    (col, v), = owner.items()
    return AssetRepo(db).approved(col, v)


def public(a: Asset) -> dict:
    """What players see: no server path, no prompt."""
    return {"id": str(a.id), "kind": a.kind, "style": a.style, "variant": a.variant, "width": a.width,
            "height": a.height, "url": f"/api/v1/assets/{a.id}"}


def admin_view(a: Asset) -> dict:
    return {**public(a), **{k: (str(getattr(a, k)) if k.endswith("_id") and getattr(a, k) else getattr(a, k))
                            for k in FIELDS}, "path": a.path, "sha256": a.sha256, "status": a.status,
            "review_note": a.review_note, "reviewed_at": a.reviewed_at, "created_at": a.created_at, "origin": a.origin}


def file_for_admin(db, asset_id: uuid.UUID) -> Path:
    """Any status: the admin site reviews pending files before approval."""
    a = AssetRepo(db).get(asset_id)
    if a is None or not Path(a.path).is_file():
        raise AppError(404, "asset.not_found", "沒有這個素材")
    return Path(a.path)


def file_for_player(db, asset_id: uuid.UUID) -> Path:
    """Only approved files are served; same answer for missing and unapproved."""
    a = AssetRepo(db).get(asset_id)
    if a is None or a.status != "approved" or not Path(a.path).is_file():
        raise AppError(404, "asset.not_found", "沒有這個素材")
    return Path(a.path)
