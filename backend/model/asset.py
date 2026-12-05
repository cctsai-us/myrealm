"""Generated files of maids, outfits and mansions, and AssetRepo: every DB read/write of game.asset. Approved rows are
never deleted; a review may switch approved <-> rejected; owner links may be cut by ON DELETE SET NULL
(DB trigger game.asset_guard, 0006 + 0009 + 0010)."""
import uuid
from typing import Any, Optional

from sqlalchemy import BigInteger, ForeignKey, Index, Integer, Text, or_, select
from sqlalchemy import func as sql_func                               # counts (media pool)
from sqlalchemy import text as sql_text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column

from model.core.base import AuditMixin, Base, IdMixin

SCHEMA = "game"


class Asset(IdMixin, AuditMixin, Base):
    __tablename__ = "asset"
    __table_args__ = (Index("ix_asset_maid_id", "maid_id"), Index("ix_asset_outfit_id", "outfit_id"),
                      Index("ix_asset_mansion_id", "mansion_id"), Index("ix_asset_status_created_at", "status", "created_at"),
                      {"schema": SCHEMA})
    kind: Mapped[str] = mapped_column(Text, nullable=False)        # full_body, face, outfit, exterior, floor_plan, room
    # owners: links are cut (SET NULL), never the row, when an owner is deleted; origin remembers whose it was
    maid_id: Mapped[Optional[str]] = mapped_column(Text, ForeignKey("game.maid.id", ondelete="SET NULL"))
    fig_id: Mapped[Optional[str]] = mapped_column(Text, ForeignKey("game.fig.id", ondelete="SET NULL"))     # 0058: a figure's picture
    rift_id: Mapped[Optional[str]] = mapped_column(Text, ForeignKey("game.rift.id", ondelete="SET NULL"))   # 0058: a rift's picture
    outfit_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.outfit.id", ondelete="SET NULL"))
    mansion_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.mansion.id", ondelete="SET NULL"))
    origin: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=sql_text("'{}'::jsonb"))
    path: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    sha256: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str] = mapped_column(Text, nullable=False)
    seed: Mapped[Optional[int]] = mapped_column(BigInteger)
    prompt: Mapped[Optional[str]] = mapped_column(Text)
    style: Mapped[Optional[str]] = mapped_column(Text)
    variant: Mapped[Optional[str]] = mapped_column(Text)
    outfit_kind: Mapped[Optional[str]] = mapped_column(Text)       # casual / uniform / battle_suit, NULL = not known (0032)
    outfit_code: Mapped[Optional[str]] = mapped_column(Text)       # the outfit she wears ('casual' = her own), NULL = not known (0033)
    figure_code: Mapped[Optional[str]] = mapped_column(Text)       # era.json universe.figure id on this picture, NULL = not a figure (0034)
    width: Mapped[Optional[int]] = mapped_column(Integer)
    height: Mapped[Optional[int]] = mapped_column(Integer)
    opaque_box: Mapped[Optional[Any]] = mapped_column(JSONB)       # [x0, y0, x1, y1] 0..1 where not transparent (0070); NULL = not measured
    gpu_job_id: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'pending'"))
    review_note: Mapped[Optional[str]] = mapped_column(Text)
    reviewed_at: Mapped[Optional[int]] = mapped_column(BigInteger)
    storage: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'local'"))   # local / s3 (0015)
    s3_key: Mapped[Optional[str]] = mapped_column(Text)            # key in the bucket = path under ASSET_ROOT
    s3_at: Mapped[Optional[int]] = mapped_column(BigInteger)       # when it was uploaded
    render_job_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.render_job.id", ondelete="SET NULL"))   # made by (0016)
    rift_member_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.rift_member.id", ondelete="SET NULL"))   # owner (0016)
    player_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.player.id", ondelete="SET NULL"))   # only this player (0016)
    ids: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=sql_text("'{}'::jsonb"))   # every uuid in the picture (0016)
    sizes: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=sql_text("'[]'::jsonb"))   # small WebP widths in S3 (0042)


class Refused(Exception):
    """The DB said no (constraint or the asset_guard trigger); .kind tells which, for the controller's message."""
    def __init__(self, kind: str):
        super().__init__(kind)                                       # message = kind, never row values
        self.kind = kind                                             # "integrity" or "guard"


class AssetRepo:
    """Every read and write of game.asset (and the owner lookups its origin needs)."""

    def media_of(self, folder: str, variant: str) -> list["Asset"]:
        """Media-pool pictures of one folder + variant, newest first (owner 12-03: every 2.5D landmark picture is kept)."""
        q = select(Asset).where(Asset.kind == "media",                              # the media pool (0028): no migration needed
                                Asset.origin["pool"]["folder"].astext == folder,     # landmarks/<metro id>
                                Asset.variant == variant)                            # the landmark's Wikidata id
        return list(self.db.scalars(q.order_by(Asset.created_at.desc())))           # newest first

    def approved_ids_ending(self, suffix: str) -> list[uuid.UUID]:
        """Approved pictures whose variant ends with suffix (owner 12-02: the stand-in fight picture pool)."""
        return list(self.db.scalars(select(Asset.id).where(Asset.status == "approved", Asset.variant.like(f"%{suffix}"))))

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

    def angle_pics(self, col: str, ids: list[str]) -> list[Asset]:
        """Approved angle pictures of these characters (col = maid_id / fig_id / rift_id), newest first (owner 12-04 team)."""
        return list(self.db.scalars(select(Asset).where(getattr(Asset, col).in_(ids), Asset.status == "approved",
                    Asset.variant.op("~")(r"^(s\d+_)?(nomask_)?era_(front|l45|r45)$|^stand_(-45|0|45)$"))   # owner 12-04: only front + 2x45
                    .order_by(Asset.created_at.desc())))

    def approved_poses_in(self, outfit_code: str) -> list[Asset]:
        """Approved pose pictures (variant set) of maids wearing this outfit, oldest first (team shot by outfit)."""
        return list(self.db.scalars(select(Asset).where(Asset.outfit_code == outfit_code, Asset.status == "approved",
                                                        Asset.variant.is_not(None), Asset.maid_id.is_not(None))
                                    .order_by(Asset.created_at)))

    def set_outfit_code(self, a: Asset, code) -> Asset:
        """The outfit she wears on this picture (0033); not a locked column."""
        a.outfit_code = code
        self.db.commit()
        self.db.refresh(a)
        return a

    def set_outfit_kind(self, a: Asset, kind) -> Asset:
        """Her clothing class on this picture (0032); not a locked column, so approved pictures can be tagged too."""
        a.outfit_kind = kind
        self.db.commit()
        self.db.refresh(a)
        return a

    def set_s3(self, a: Asset, key: str, at: int) -> Asset:
        """The file is now also in the bucket (the guard does not lock these columns)."""
        a.storage, a.s3_key, a.s3_at = "s3", key, at                 # only the storage columns
        self.db.commit()
        self.db.refresh(a)                                           # what the DB holds now
        return a

    def set_sizes(self, a: Asset, widths: list[int]) -> Asset:
        """The small copies are now in the bucket (not a locked column)."""
        a.sizes = widths                                             # e.g. [512, 1024]
        self.db.commit()                                             # saved
        self.db.refresh(a)                                           # what the DB holds now
        return a

    def without_sizes(self, widths: list[int], limit: int) -> list[Asset]:
        """Approved pictures in S3 missing any of these small-copy widths, oldest first (backfill)."""
        return list(self.db.scalars(select(Asset)
            .where(Asset.status == "approved", Asset.storage == "s3",          # approved, in S3
                   ~Asset.sizes.contains(widths),                              # a width not made yet
                   Asset.s3_key.op("~*")(r"\.(png|jpe?g|webp)$"))                   # pictures only, not glb / json
            .order_by(Asset.created_at).limit(min(max(limit, 1), 1000))))

    def set_opaque_box(self, a: Asset, box: list[float] | None) -> Asset:
        """Where the picture is not transparent (0070; not a locked column)."""
        a.opaque_box = box                                           # e.g. [0.1836, 0.1436, 0.8154, 0.97]
        self.db.commit()                                             # saved
        self.db.refresh(a)                                           # what the DB holds now
        return a

    def without_opaque_box(self, limit: int) -> list[Asset]:
        """Approved figure pictures not measured yet, oldest first (backfill)."""
        return list(self.db.scalars(select(Asset)
            .where(Asset.status == "approved", Asset.kind == "figure",           # approved figure pictures
                   Asset.opaque_box.is_(None))                                   # not measured yet
            .order_by(Asset.created_at).limit(min(max(limit, 1), 1000))))

    def local_only(self, limit: int) -> list[Asset]:
        """Rows whose file is only on ai-02, oldest first (for the S3 backfill)."""
        return list(self.db.scalars(select(Asset).where(Asset.storage == "local").order_by(Asset.created_at)
                                    .limit(min(max(limit, 1), 1000))))

    def delete(self, a: Asset) -> None:
        self.db.delete(a)                                            # pending / rejected only (trigger)
        self.db.commit()

    def of_figures(self, codes: list[str]) -> list[Asset]:
        """Every picture (any status) of these era figures (figure_code, 0034), newest first (era character page, owner 12-01)."""
        q = select(Asset).where(Asset.figure_code.in_(codes)).order_by(Asset.created_at.desc())   # one query for the whole list
        return list(self.db.scalars(q))                              # pending, approved, rejected

    def recent_figures(self, codes: list[str], limit: int) -> list[Asset]:
        """The newest pictures of these era characters, any status (owner 12-01 recent page)."""
        q = select(Asset).where(Asset.figure_code.in_(codes)).order_by(Asset.created_at.desc()).limit(limit)
        return list(self.db.scalars(q))

    def of_maid(self, maid_id: str) -> list[Asset]:                  # 0055: her 12-letter id
        """Every asset of one maid, any status (to delete her): maid_id, or figure_code = her id (0055: the same 12 letters;
        figure pictures carry no maid_id, ck_asset_owner)."""
        return list(self.db.scalars(select(Asset).where(or_(Asset.maid_id == maid_id, Asset.figure_code == maid_id))))

    def of_global_maids(self) -> list[Asset]:                        # owner 12-04: 編輯 tab, no 500 cap
        """Every picture of every non-era maid (game.maid.era_id null), newest first."""
        from model.maid import Maid                                  # here: model.maid imports model.era
        return list(self.db.scalars(select(Asset).join(Maid, Maid.id == Asset.maid_id)
                    .where(Maid.era_id.is_(None)).order_by(Asset.created_at.desc())))

    def purge(self, rows: list[Asset]) -> None:
        """Delete these rows even when approved; only the maid delete API (0027). Staged: the caller commits."""
        self.db.execute(sql_text("SET LOCAL myrealm.purge = 'on'"))  # this transaction only
        for a in rows:
            self.db.delete(a)                                        # each row
        self.db.flush()                                              # before her maid row goes

    def of_other_sets(self, keep: int) -> list[Asset]:
        """Every picture of a set other than `keep` (variant s{k}_..., any status; owner 12-04: one pool, set 1 only)."""
        return list(self.db.scalars(select(Asset).where(Asset.variant.op("~")(r"^s\d+_"),
                                                        ~Asset.variant.startswith(f"s{keep}_"))))

    def purge_commit(self, rows: list[Asset]) -> None:
        """Delete these rows even when approved and commit (owner 12-01: an era character's old pictures)."""
        self.purge(rows)                                             # SET LOCAL myrealm.purge + delete each
        self.db.commit()                                             # one transaction

    def search(self, status=None, maid_id=None, mansion_id=None, outfit_id=None, limit: int = 100,
               kind=None) -> list[Asset]:
        q = select(Asset).order_by(Asset.created_at.desc()).limit(min(max(limit, 1), 500))   # newest first, capped
        for col, v in ((Asset.status, status), (Asset.maid_id, maid_id), (Asset.mansion_id, mansion_id),
                       (Asset.outfit_id, outfit_id), (Asset.kind, kind)):   # + kind
            if v is not None:                                        # only the filters given
                q = q.where(col == v)
        return list(self.db.scalars(q))

    def by_path(self, path: str) -> Optional[Asset]:
        return self.db.scalars(select(Asset).where(Asset.path == path)).first()   # path is unique

    def approved(self, col: str, value) -> list[Asset]:
        """Approved assets of one owner column, oldest first."""
        return list(self.db.scalars(select(Asset).where(getattr(Asset, col) == value, Asset.status == "approved")
                                    .order_by(Asset.created_at)))

    def pool_folders(self) -> list[tuple[str, int]]:
        """Media pool folders with their item counts (kinds media / model3d, 0028)."""
        f = Asset.origin["pool"]["folder"].astext                    # origin.pool.folder
        q = select(f, sql_func.count()).where(Asset.kind.in_(("media", "model3d"))).group_by(f).order_by(f)
        return [(a or "", n) for a, n in self.db.execute(q)]

    def pool(self, folder=None, kind=None, text=None, limit: int = 200, offset: int = 0) -> list[Asset]:
        """Media pool items, newest first; filters: folder, kind (media / model3d), words in the prompt."""
        q = select(Asset).where(Asset.kind.in_(("media", "model3d")))
        if folder:
            q = q.where(Asset.origin["pool"]["folder"].astext == folder)
        if kind:
            q = q.where(Asset.kind == kind)
        if text:
            q = q.where(Asset.prompt.ilike(f"%{text}%"))
        q = q.order_by(Asset.created_at.desc()).limit(min(max(limit, 1), 500)).offset(max(offset, 0))
        return list(self.db.scalars(q))

    def owners(self, maid_id=None, outfit_id=None, mansion_id=None) -> tuple:
        """The owner rows for origin (each None when not given or missing)."""
        from model.maid import Maid, Outfit                          # local: avoid import cycles
        from model.mansion import Mansion
        get = lambda cls, i: self.db.get(cls, i) if i else None      # noqa: E731
        return get(Maid, maid_id), get(Outfit, outfit_id), get(Mansion, mansion_id)
