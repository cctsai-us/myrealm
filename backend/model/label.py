"""Maid labels (owner 11-29): labels the admin makes on the 女僕素材 page and puts on maids; the 自訂素材 pick list
filters by them. Name in 4 languages (zh_tw first, others later). The only place with label queries and commits."""
import uuid
from typing import Optional

from sqlalchemy import ForeignKey, delete, func, select
from sqlalchemy.dialects.postgresql import JSONB, UUID, insert
from sqlalchemy.orm import Mapped, Session, mapped_column

from model.core.base import AuditMixin, Base, IdMixin

SCHEMA = "game"


class Label(IdMixin, AuditMixin, Base):
    __tablename__ = "label"
    __table_args__ = {"schema": SCHEMA}
    name: Mapped[dict] = mapped_column(JSONB, nullable=False)        # {zh_tw, en, ja, zh_cn}


class MaidLabel(Base):
    __tablename__ = "maid_label"
    __table_args__ = {"schema": SCHEMA}
    maid_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.maid.id", ondelete="CASCADE"), primary_key=True)
    label_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.label.id", ondelete="CASCADE"), primary_key=True)


class LabelRepo:
    def __init__(self, db: Session):
        self.db = db

    def all(self) -> list[tuple[Label, int]]:
        """Every label with how many maids carry it, oldest first."""
        n = select(MaidLabel.label_id, func.count().label("n")).group_by(MaidLabel.label_id).subquery()
        q = select(Label, func.coalesce(n.c.n, 0)).outerjoin(n, n.c.label_id == Label.id).order_by(Label.created_at)
        return [(l, c) for l, c in self.db.execute(q)]

    def get(self, label_id: uuid.UUID) -> Optional[Label]:
        return self.db.get(Label, label_id)

    def add(self, label: Label) -> None:
        self.db.add(label)

    def delete(self, label: Label) -> None:
        self.db.delete(label)                                        # its maid_label rows go by CASCADE

    def put_on(self, maid_ids: list[uuid.UUID], label_id: uuid.UUID) -> None:
        """Put one label on many maids (already there = left as is)."""
        if maid_ids:
            self.db.execute(insert(MaidLabel).values([{"maid_id": m, "label_id": label_id} for m in maid_ids]).on_conflict_do_nothing())

    def take_off(self, maid_ids: list[uuid.UUID], label_id: uuid.UUID) -> None:
        self.db.execute(delete(MaidLabel).where(MaidLabel.label_id == label_id, MaidLabel.maid_id.in_(maid_ids)))

    def of_maids(self) -> dict[uuid.UUID, list[uuid.UUID]]:
        """maid id -> her label ids."""
        out: dict[uuid.UUID, list[uuid.UUID]] = {}
        for m, l in self.db.execute(select(MaidLabel.maid_id, MaidLabel.label_id)):
            out.setdefault(m, []).append(l)
        return out

    def commit(self) -> None:
        self.db.commit()
