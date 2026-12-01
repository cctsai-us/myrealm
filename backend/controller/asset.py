"""Generated files (maid portraits, outfits, mansion pictures): register, review, serve. All DB access goes through
model.asset.AssetRepo. Reviews: pending -> approved/rejected, approved <-> rejected (asset_guard v3); files must live
under ASSET_ROOT on the 19 TB disk."""
from __future__ import annotations

import base64                                                        # uploaded files arrive as base64
import binascii                                                      # bad base64 error type
import hashlib
import json                                                          # Meshy records
import mimetypes                                                     # content type for S3
import os
import threading                                                     # Meshy sync runs in the background
import uuid
from pathlib import Path

from uuid_utils.compat import uuid7

from helper.errors import AppError
from helper.time import now_ms
from model.asset import Asset, AssetRepo, Refused                   # Repo only; no sqlalchemy here
from provider import file_store                                     # S3 copy + CloudFront signed URLs
from provider import meshy                                           # Meshy task lists + files (read only)

DEFAULT_ROOT = "/media/cctsai/ai-data-02/cctsai/myrealm/assets"     # big files never on the home NVMe (CLAUDE.md)
MANSION_KINDS = ("exterior", "floor_plan", "room")
HISTORY_KINDS = ("scene", "figure")                                  # owned through the era tables (0013)
POOL_KINDS = ("media", "model3d")                                    # the media pool (0028): no owner, origin.pool
UPLOAD_MAX = 15 * 1024 * 1024                                        # 15 MB per uploaded image
FIELDS = ("kind", "maid_id", "outfit_id", "mansion_id", "model", "seed", "prompt", "style", "variant",
          "width", "height", "gpu_job_id", "outfit_kind", "outfit_code", "figure_code")   # + outfit_kind (0032), outfit_code (0033), figure_code (0034)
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


def to_s3(path: Path) -> str | None:
    """Copy a file on ai-02 to the bucket under its path relative to ASSET_ROOT, with its same-name .json (the picture's
    record) when there is one. None when MEDIA_STORAGE is not s3 (the file stays on ai-02 only)."""
    if file_store.storage() != "s3":                                 # S3 not set up here
        return None
    key = path.relative_to(root()).as_posix()                        # e.g. figures/maids/<id>/<asset>.png
    try:
        store = file_store.s3()                                      # the bucket
        side = path.with_suffix(".json")                             # the record next to the picture
        if side.is_file():                                           # sent first: a picture never lacks its record
            store.put(side.relative_to(root()).as_posix(), side.read_bytes(), "application/json")
        store.put(key, path.read_bytes(), mimetypes.guess_type(path.name)[0] or "application/octet-stream")
    except Exception as e:  # noqa: BLE001 - boto raises many types; the type name only, never values
        raise AppError(502, "asset.s3_failed", f"上傳 S3 失敗：{type(e).__name__}") from e
    return key


def drop_files(path: str, s3_key: str | None) -> dict:
    """After its row is gone: the picture and its .json on ai-02, and both in S3. Counts what was removed."""
    n = {"files": 0, "s3": 0}                                        # what was removed
    for f in (Path(path), Path(path).with_suffix(".json")):          # picture + record
        if f.is_file():
            f.unlink(); n["files"] += 1                              # gone from ai-02
    if s3_key and file_store.storage() == "s3":                      # it was copied to the bucket
        try:
            for k in (s3_key, s3_key.rsplit(".", 1)[0] + ".json"):   # picture + record
                file_store.s3().delete(k); n["s3"] += 1              # gone from S3
        except Exception as e:  # noqa: BLE001 - boto raises many types; the type name only
            raise AppError(502, "asset.s3_delete_failed", f"刪除 S3 失敗：{type(e).__name__}") from e
    return n


def register(db, data: dict) -> Asset:
    """A new pending asset. The server reads the file and computes sha256 (a given sha256 must match).
    Order (owner 2026-11-26): the file is on ai-02 -> copied to S3 -> the DB row."""
    path = Path(data["path"]).resolve()                              # no ../ tricks
    if root() not in path.parents:
        raise AppError(400, "asset.outside_root", f"檔案必須在 {root()} 底下")
    if not path.is_file():
        raise AppError(400, "asset.no_file", "找不到檔案")
    digest = sha256_of(path)                                         # the file decides, not the caller
    if data.get("sha256") and data["sha256"].lower() != digest:
        raise AppError(400, "asset.sha256_mismatch", "sha256 與檔案不符")
    key = to_s3(path)                                                # S3 before the DB row
    s3 = {"storage": "s3", "s3_key": key, "s3_at": now_ms()} if key else {}   # where it is kept
    a = Asset(id=uuid7(), path=str(path), sha256=digest, origin=origin(db, data), **s3,
              **{k: data.get(k) for k in FIELDS})
    try:
        return AssetRepo(db).add(a)                                  # insert + commit
    except Refused as e:
        raise AppError(409, "asset.rejected_by_db", "無法登錄：資料庫拒絕") from e


def origin(db, data: dict) -> dict:
    """Whose file this is, kept for good: owner links are cut (SET NULL) when an owner is deleted."""
    if data["kind"] in POOL_KINDS:                                   # media pool: folder + source (0028)
        return {"pool": data.get("pool") or {}}
    if data["kind"] in HISTORY_KINDS:                                # no owner column; remember the upload
        return {"upload": {"kind": data["kind"], "filename": data.get("filename") or ""}}
    if data["kind"] == "team":                                       # 4 maids: no owner column (0026)
        t = data.get("team") or {}                                   # {maid_ids, layout}
        return {"team": {"maid_ids": [str(m) for m in t.get("maid_ids", [])], "layout": t.get("layout")}}
    need = ("mansion_id",) if data["kind"] in MANSION_KINDS else ("maid_id", "outfit_id")
    if not any(data.get(k) for k in need):
        raise AppError(400, "asset.no_owner", "請指定這個素材屬於哪位女僕、哪套服裝或哪座館")
    m, o, h = AssetRepo(db).owners(data.get("maid_id"), data.get("outfit_id"), data.get("mansion_id"))
    out: dict = {}
    if m:
        d = m.data or {}                                             # the whole maid (0020)
        out["maid"] = {"id": str(m.id), "data_id": d.get("id"), "persona": (d.get("persona") or {}).get("id")}
    if o:
        out["outfit"] = {"id": str(o.id), "code": o.code}
    if h:
        out["mansion"] = {"id": str(h.id), "full_name": h.full_name, "seed": h.seed}
    return out


def approved_poses_in(db, outfit_code: str) -> list[Asset]:
    """Approved pose pictures of every maid wearing this outfit."""
    return AssetRepo(db).approved_poses_in(outfit_code)


def set_outfit_code(db, asset_id: uuid.UUID, code) -> Asset:
    """Tag the outfit she wears on one picture (old pictures; owner fixes)."""
    return AssetRepo(db).set_outfit_code(get(db, asset_id), code)


def set_outfit_kind(db, asset_id: uuid.UUID, kind) -> Asset:
    """Tag one picture casual / uniform / battle_suit, or None = not known (owner 11-29: maids list columns)."""
    return AssetRepo(db).set_outfit_kind(get(db, asset_id), kind)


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
    if kind not in HISTORY_KINDS + ("media",):                       # history images, or a picture for the media pool
        raise AppError(400, "asset.bad_kind", "只能上傳場景圖、人物圖或素材庫圖片")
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
                      "height": h, "filename": filename[:200],
                      "pool": {"folder": "uploads", "source": "upload", "filename": filename[:200]}})   # pending row
    return review(db, a.id, "approved", "管理員上傳")                 # the owner uploaded it


def sync_s3(db, limit: int = 100) -> dict:
    """Backfill: copy files that are only on ai-02 to S3 (rows made before S3 was set up)."""
    if file_store.storage() != "s3":                                 # nothing to copy to
        raise AppError(400, "asset.no_s3", "這裡沒有設定 S3（MEDIA_STORAGE 不是 s3）")
    done, missing = [], []                                           # copied ids, rows whose file is gone
    repo = AssetRepo(db)
    for a in repo.local_only(limit):                                 # oldest first
        p = Path(a.path)
        if root() not in p.resolve().parents or not p.is_file():     # gone, or not under ASSET_ROOT: reported
            missing.append(str(a.id))
            continue
        repo.set_s3(a, to_s3(p), now_ms())                           # in the bucket, then the DB
        done.append(str(a.id))
    return {"uploaded": done, "missing": missing}


def where(a: Asset) -> str | Path:
    """A signed CloudFront URL when the file is in S3, else its path on ai-02."""
    if a.storage == "s3" and a.s3_key and file_store.env("MEDIA_CF_PRIVATE_KEY"):   # can be signed here
        return file_store.signed_url(a.s3_key)                       # valid MEDIA_URL_TTL_S seconds
    if not Path(a.path).is_file():                                   # neither
        raise AppError(404, "asset.not_found", "沒有這個素材")
    return Path(a.path)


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
            "review_note": a.review_note, "reviewed_at": a.reviewed_at, "created_at": a.created_at, "origin": a.origin,
            "storage": a.storage, "s3_key": a.s3_key, "s3_at": a.s3_at}


def file_for_admin(db, asset_id: uuid.UUID) -> str | Path:
    """Any status: the admin site reviews pending files before approval. A signed URL or the path on ai-02."""
    a = AssetRepo(db).get(asset_id)
    if a is None:
        raise AppError(404, "asset.not_found", "沒有這個素材")
    return where(a)


def file_for_player(db, asset_id: uuid.UUID) -> str | Path:
    """Only approved files are served; same answer for missing and unapproved. A signed URL or the path on ai-02."""
    a = AssetRepo(db).get(asset_id)
    if a is None or a.status != "approved":
        raise AppError(404, "asset.not_found", "沒有這個素材")
    return where(a)


# ---------- media pool (owner 11-29): pictures and 3D models to pick for game screens, backgrounds, … ----------
MESHY = "meshy"                                                      # ASSET_ROOT/meshy: images/<task>.png, models/<task>/


def pool_view(a: Asset) -> dict:
    """One pool item for the admin site: file URL, size, folder, source, and (3D) its thumbnail."""
    p = (a.origin or {}).get("pool") or {}
    return {"id": str(a.id), "kind": a.kind, "url": f"/api/v1/admin/assets/{a.id}/file", "width": a.width,
            "height": a.height, "prompt": a.prompt, "model": a.model, "folder": p.get("folder", ""), "source": p,
            "status": a.status, "created_at": a.created_at,
            "thumb": f"/api/v1/admin/assets/{p['thumbnail']}/file" if p.get("thumbnail") else None}


def pool_folders(db) -> list[dict]:
    return [{"folder": f, "count": n} for f, n in AssetRepo(db).pool_folders()]


def pool_list(db, folder=None, kind=None, text=None, limit: int = 200, offset: int = 0) -> list[dict]:
    return [pool_view(a) for a in AssetRepo(db).pool(folder, kind, text, limit, offset)]


def _pool_add(db, path: Path, kind: str, pool: dict, prompt=None, model="meshy", w=None, h=None) -> tuple[Asset, bool]:
    """Register one file into the pool (approved: the owner's own files); the same path twice returns the first."""
    same = AssetRepo(db).by_path(str(path))
    if same is not None:
        return same, False
    a = register(db, {"kind": kind, "path": str(path), "model": model, "prompt": prompt, "width": w, "height": h,
                      "pool": pool})                                 # S3 first, then the row
    return review(db, a.id, "approved", "素材庫匯入"), True


def pool_import_meshy(db) -> dict:
    """Import ASSET_ROOT/meshy (downloaded from the Meshy API, 11-29) into the pool, folder "meshy": every image
    with its .json record; every 3D task's model.glb, its thumbnail as a pool image (folder meshy/thumbnails)."""
    base, added, kept = root() / MESHY, 0, 0
    for f in sorted([*(base / "images").glob("*.png"), *(base / "images").glob("*.jpg")]):   # Meshy pictures (+ *_web.jpg light copies)
        rec = json.loads(f.with_suffix(".json").read_text(encoding="utf-8")) if f.with_suffix(".json").is_file() else {}
        _, w, h = _image_size(f.read_bytes()[:65536])
        _, new = _pool_add(db, f, "media", {"folder": MESHY, "source": "meshy", "task_id": rec.get("id"),
                                           "type": rec.get("type")}, rec.get("prompt"), rec.get("ai_model") or "meshy", w, h)
        added, kept = added + new, kept + (not new)
    for d in sorted(p for p in (base / "models").iterdir() if p.is_dir()):   # one folder per 3D task
        rec = json.loads((d / "task.json").read_text(encoding="utf-8")) if (d / "task.json").is_file() else {}
        thumb = next(iter(sorted(d.glob("thumbnail.*"))), None)
        tid = None
        if thumb is not None:                                        # the thumbnail first, as a pool picture
            _, tw, th = _image_size(thumb.read_bytes()[:65536])
            t, _ = _pool_add(db, thumb, "media", {"folder": f"{MESHY}/thumbnails", "source": "meshy", "task_id": rec.get("id")},
                             rec.get("name"), "meshy", tw, th)
            tid = str(t.id)
        glb = d / "model.glb"
        if glb.is_file():
            _, new = _pool_add(db, glb, "model3d", {"folder": MESHY, "source": "meshy", "task_id": rec.get("id"),
                                                   "type": rec.get("type"), "name": rec.get("name"), "thumbnail": tid,
                                                   "files": rec.get("files")}, rec.get("name"), "meshy")
            added, kept = added + new, kept + (not new)
    return {"added": added, "already": kept}


# ---------- Meshy sync (owner 11-29: opening the meshy folder pulls the latest Meshy inventory) ----------

_sync = {"running": False, "new": 0, "failed": 0, "kinds": {}, "error": None, "at": None}   # one sync at a time (this process)
_lock = threading.Lock()


def _ext(raw: bytes) -> str | None:
    return ".png" if raw[:8] == b"\x89PNG\r\n\x1a\n" else ".jpg" if raw[:2] == b"\xff\xd8" else None   # what the pool reads


def _sync_kind(kind: str) -> int:
    """Download one kind's tasks not yet on ai-02 (every page, newest first). Files only."""
    base, new = root() / MESHY, 0
    for page in range(1, 256):                                       # page_num max 255 (docs)
        ts = meshy.tasks(kind, page)
        fresh = 0
        for t in ts:
            if t.get("status") != "SUCCEEDED":
                continue
            if kind == "image":                                      # images/<id>.png (+ _1, _2 for more pictures)
                for i, url in enumerate(t.get("image_urls") or []):
                    stem = base / "images" / (t["id"] if i == 0 else f"{t['id']}_{i}")
                    if stem.with_suffix(".png").exists() or stem.with_suffix(".jpg").exists():
                        continue
                    try:
                        raw = meshy.download(url)
                    except meshy.MeshyError:                         # an old task's file URL expired (HTTP 403): skip it
                        _sync["failed"] += 1
                        continue
                    ext = _ext(raw)
                    if ext is None:
                        continue                                     # not png / jpg: the pool cannot show it
                    stem.parent.mkdir(parents=True, exist_ok=True)
                    stem.with_suffix(ext).write_bytes(raw)
                    stem.with_suffix(".json").write_text(json.dumps({k: t.get(k) for k in (
                        "id", "type", "ai_model", "prompt", "created_at", "finished_at", "consumed_credits")}, ensure_ascii=False), encoding="utf-8")
                    new, fresh = new + 1, fresh + 1
                continue
            d = base / "models" / t["id"]                            # models/<id>/model.glb + thumbnail + task.json
            if (d / "model.glb").exists():
                continue
            res = t.get("result") or {}
            glb = (t.get("model_urls") or {}).get("glb") or res.get("rigged_character_glb_url") or res.get("animation_glb_url")
            if not glb:
                continue
            try:
                model = meshy.download(glb)
                thumb = meshy.download(t["thumbnail_url"]) if t.get("thumbnail_url") else b""
            except meshy.MeshyError:                                 # an old task's file URL expired: skip it
                _sync["failed"] += 1
                continue
            d.mkdir(parents=True, exist_ok=True)
            files = ["model.glb"]
            if _ext(thumb):
                (d / f"thumbnail{_ext(thumb)}").write_bytes(thumb); files.append(f"thumbnail{_ext(thumb)}")
            (d / "model.glb").write_bytes(model)                     # last: a folder with model.glb is complete
            (d / "task.json").write_text(json.dumps({**t, "type": t.get("type") or kind, "files": files}, ensure_ascii=False), encoding="utf-8")
            new, fresh = new + 1, fresh + 1
        if len(ts) < meshy.PAGE:                                     # last page (every page is checked: older tasks too)
            break
    return new


def _sync_run() -> None:
    try:
        for kind in meshy.LISTS:
            n = _sync_kind(kind)
            _sync["kinds"][kind] = n
            _sync["new"] += n
    except meshy.MeshyError as e:
        _sync["error"] = str(e)                                      # type / HTTP status only
    except OSError as e:
        _sync["error"] = type(e).__name__
    finally:
        _sync["running"], _sync["at"] = False, now_ms()


def meshy_sync_start() -> dict:
    """Start a background sync (files only); the page polls meshy_sync_status, then registers with pool_import_meshy."""
    with _lock:
        if not _sync["running"]:
            _sync.update(running=True, new=0, failed=0, kinds={}, error=None)
            threading.Thread(target=_sync_run, daemon=True).start()
    return meshy_sync_status()


def meshy_sync_status() -> dict:
    return {k: (dict(v) if isinstance(v, dict) else v) for k, v in _sync.items()}
