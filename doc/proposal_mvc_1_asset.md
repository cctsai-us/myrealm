# MVC 改寫 第 1 組：asset（提案，待核准）

規則：資料庫只在 model 的 Repo 裡碰（select / add / commit / rollback / delete）；controller 只呼叫 Repo；
router 不變（已經只呼叫 controller）。對外 API（路徑、輸入、輸出、錯誤代碼）不變，只多一個改變：
`review()` 允許 已核准 ↔ 已退回（migration 0010 已上）。

## `backend/model/asset.py`（Asset 類別不變，檔尾新增）

```python
class Refused(Exception):
    """The DB said no (constraint or the asset_guard trigger); .kind tells which, for the controller's message."""
    def __init__(self, kind: str):
        super().__init__(kind)                                       # message = kind, never row values
        self.kind = kind                                             # "integrity" or "guard"


class AssetRepo:
    """Every read and write of game.asset (and the owner lookups its origin needs)."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def get(self, asset_id: uuid.UUID) -> Optional[Asset]:
        return self.db.get(Asset, asset_id)                          # None when missing

    def add(self, a: Asset) -> Asset:
        """Insert and commit; Refused("integrity") on duplicate path, bad kind/owner, unknown owner id."""
        self.db.add(a)                                               # new row
        try:
            self.db.commit()                                         # one asset per call
        except IntegrityError as e:
            self.db.rollback()                                       # session usable again
            raise Refused("integrity") from e
        self.db.refresh(a)                                           # server defaults (created_at ...)
        return a

    def set_review(self, a: Asset, status: str, note: Optional[str], at: int) -> Asset:
        """New review on the row; Refused("guard") when the trigger refuses (e.g. changed meanwhile)."""
        a.status, a.review_note, a.reviewed_at = status, note, at    # only the review columns
        try:
            self.db.commit()
        except DBAPIError as e:
            self.db.rollback()
            raise Refused("guard") from e
        self.db.refresh(a)                                           # what the DB holds now
        return a

    def delete(self, a: Asset) -> None:
        self.db.delete(a)                                            # pending / rejected only (trigger)
        self.db.commit()

    def search(self, status=None, maid_id=None, mansion_id=None, outfit_id=None, limit: int = 100) -> list[Asset]:
        q = select(Asset).order_by(Asset.created_at.desc()).limit(min(max(limit, 1), 500))   # newest first, capped
        for col, v in ((Asset.status, status), (Asset.maid_id, maid_id), (Asset.mansion_id, mansion_id),
                       (Asset.outfit_id, outfit_id)):
            if v is not None:                                        # only the filters given
                q = q.where(col == v)
        return list(self.db.scalars(q))

    def approved(self, col: str, value) -> list[Asset]:
        """Approved assets of one owner column, oldest first."""
        return list(self.db.scalars(select(Asset).where(getattr(Asset, col) == value, Asset.status == "approved")
                                    .order_by(Asset.created_at)))

    def owners(self, maid_id=None, outfit_id=None, mansion_id=None) -> tuple:
        """The owner rows for origin (each None when not given or missing)."""
        from model.maid import Maid, Outfit                          # local: avoid import cycles
        from model.mansion import Mansion
        get = lambda cls, i: self.db.get(cls, i) if i else None      # noqa: E731
        return get(Maid, maid_id), get(Outfit, outfit_id), get(Mansion, mansion_id)
```
新增 import：`from sqlalchemy import select`、`from sqlalchemy.exc import DBAPIError, IntegrityError`、
`from sqlalchemy.orm import Session`。

## `backend/controller/asset.py`（只列改動的函式；public / admin_view / root / sha256_of 不變）

```python
from model.asset import Asset, AssetRepo, Refused                   # Repo only; no sqlalchemy import here

REVIEW_MOVES = {("pending", "approved"), ("pending", "rejected"),    # first review
                ("approved", "rejected"), ("rejected", "approved")}   # owner 2026-11-24: review can be changed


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


def search(db, status=None, maid_id=None, mansion_id=None, outfit_id=None, limit: int = 100) -> list[Asset]:
    return AssetRepo(db).search(status, maid_id, mansion_id, outfit_id, limit)


def approved(db, **owner) -> list[Asset]:
    """Approved assets of one owner, e.g. approved(db, maid_id=...)."""
    (col, v), = owner.items()
    return AssetRepo(db).approved(col, v)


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
```
拿掉的 import：`select`、`DBAPIError`、`IntegrityError`、`Session`。

## 驗證（核准後）
1. 拋棄式資料庫跑 `tests/test_asset.py` + 新增 1 個測試：核准 → 退回 → 核准各回 200 並讀回；已核准再核准回 409。
2. `grep` 確認 controller/asset.py 沒有 select / commit / db.get。
3. dev 用實際網址：`GET /admin/assets` 回 4 張；新登記一張測試素材，退回 → 核准 → 讀回，再退回後刪除。
