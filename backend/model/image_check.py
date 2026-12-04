"""建議移除 (owner 12-03): game.image_check and ImageCheckRepo, every DB read/write of it."""
import re                                                            # + folder names in a pattern
import uuid
from typing import Optional

from sqlalchemy import BigInteger, ForeignKey, Text, and_, exists, func, or_, select, update   # + func (jsonb length), update (close rows)
from sqlalchemy import text as sql_text
from sqlalchemy.dialects.postgresql import JSONB, UUID                # + JSONB (redo)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column

from model.asset import Asset, Refused                               # the pictures; same refusal type
from model.core.base import AuditMixin, Base, IdMixin

IMG = r"\.(png|jpe?g|webp)$"                                         # pictures only (not audio / glb)


def _skip(skip: list[str]):                                          # folders under assets/ not scanned (setting image_check_skip)
    return Asset.path.op("~")("/assets/(" + "|".join(map(re.escape, skip)) + ")/") if skip else None


class ImageCheck(IdMixin, AuditMixin, Base):
    __tablename__ = "image_check"
    __table_args__ = {"schema": "game"}
    asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.asset.id", ondelete="SET NULL"), unique=True)   # NULL after 重畫
    result: Mapped[str] = mapped_column(Text, nullable=False)        # ok / flag
    reason: Mapped[Optional[str]] = mapped_column(Text)              # the broken rule (flag)
    state: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'open'"))   # open / kept / redrawn
    decided_at: Mapped[Optional[int]] = mapped_column(BigInteger)    # 保留 / 重畫 time
    redo: Mapped[Optional[dict]] = mapped_column(JSONB)              # owner 12-03 (A): slots removed with this picture, drawn again later


class ImageCheckRepo:
    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def unchecked(self, limit: int, skip: list[str]) -> list[Asset]:
        """Pictures nobody has looked at yet, oldest first (every status); skipped folders never listed."""
        seen = exists(select(ImageCheck.id).where(ImageCheck.asset_id == Asset.id))   # already has a row
        q = select(Asset).where(~seen, Asset.path.op("~*")(IMG))
        if (s := _skip(skip)) is not None:
            q = q.where(~s)                                          # owner 12-03: only our game pictures
        return list(self.db.scalars(q.order_by(Asset.created_at).limit(limit)))

    def add(self, c: ImageCheck) -> ImageCheck:
        """Insert + commit; Refused("integrity") when this picture was looked at already."""
        self.db.add(c)
        try:
            self.db.commit()
        except IntegrityError as e:
            self.db.rollback()                                       # session usable again
            raise Refused("integrity") from e
        self.db.refresh(c)                                           # created_at from the DB
        return c

    def get(self, check_id: uuid.UUID) -> Optional[ImageCheck]:
        return self.db.get(ImageCheck, check_id)                     # None when missing

    def flags(self, state: str, skip: list[str]) -> list[tuple[ImageCheck, Optional[Asset]]]:
        """Flagged rows in one state (or state "ok": passed rows) with their picture (None after 重畫), newest first; skipped folders: rows kept, not shown."""
        w = (ImageCheck.result == "ok") if state == "ok" else and_(ImageCheck.result == "flag", ImageCheck.state == state)   # + 合格 (owner 12-03)
        q = select(ImageCheck, Asset).outerjoin(Asset, Asset.id == ImageCheck.asset_id).where(w)
        if (s := _skip(skip)) is not None:
            q = q.where(or_(Asset.id.is_(None), ~s))                 # pictures already gone (重畫) still shown
        return list(self.db.execute(q.order_by(ImageCheck.created_at.desc())).tuples())

    def counts(self, skip: list[str]) -> dict:
        """The line above the table: looked at / flagged / ok / not looked at yet (skipped folders left out)."""
        s = _skip(skip)                                              # folders not scanned
        q = select(ImageCheck.result, func.count()).outerjoin(Asset, Asset.id == ImageCheck.asset_id).group_by(ImageCheck.result)
        if s is not None:
            q = q.where(or_(Asset.id.is_(None), ~s))                 # same rows as the lists
        r = dict(self.db.execute(q).tuples().all())                  # ok / flag -> count
        seen = exists(select(ImageCheck.id).where(ImageCheck.asset_id == Asset.id))
        left = select(func.count()).select_from(Asset).where(~seen, Asset.path.op("~*")(IMG))   # pictures only
        left = self.db.scalar(left.where(~s) if s is not None else left)
        return {"seen": sum(r.values()), "flag": r.get("flag", 0), "ok": r.get("ok", 0), "left": left}

    def decide(self, c: ImageCheck, state: str, at: int) -> ImageCheck:
        c.state, c.decided_at = state, at                            # kept / redrawn
        self.db.commit()
        return c

    def open_redo(self, figure_code: str) -> list[ImageCheck]:
        """Rows of this character that still have removed slots waiting for their new source."""
        q = select(ImageCheck).where(ImageCheck.redo["figure_code"].astext == figure_code,   # this character
                                     func.jsonb_array_length(ImageCheck.redo["slots"]) > 0)  # something left to draw
        return list(self.db.scalars(q))

    def open_maid_redo(self, maid_id: str) -> list[ImageCheck]:
        """Rows whose removed pose pictures of this maid still wait for her new outfit picture."""
        q = select(ImageCheck).where(ImageCheck.redo["maid_id"].astext == maid_id,
                                     ImageCheck.redo["poses"] != sql_text("'{}'::jsonb"))   # something left
        return list(self.db.scalars(q))

    def set_redo(self, c: ImageCheck, redo: dict) -> ImageCheck:
        c.redo = redo                                                # a new dict, so SQLAlchemy sees the change
        self.db.commit()
        return c

    def close_assets(self, asset_ids: list[uuid.UUID], at: int) -> None:
        """Open suggestions of pictures removed with their source: marked redrawn (before the rows go, asset_id is still set)."""
        if asset_ids:
            self.db.execute(update(ImageCheck).where(ImageCheck.asset_id.in_(asset_ids), ImageCheck.state == "open")
                            .values(state="redrawn", decided_at=at))  # they are gone, nothing left to decide
            self.db.commit()
