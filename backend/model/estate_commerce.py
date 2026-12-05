"""A metro's commercial area (owner 12-05, migration 0065): game.estate_commerce — boundary polygon, real OSM streets,
landmarks drawn first. Fields = templates/estates/commerce.json. CommerceRepo holds every DB read and write of it."""
from typing import Any, Optional                                     # JSONB columns, nullable results

from sqlalchemy import BigInteger, Float, Text, select               # column types, queries
from sqlalchemy.dialects.postgresql import JSONB                     # Postgres jsonb
from sqlalchemy.orm import Mapped, Session, mapped_column            # typed columns, session

from model.core.base import NOW_MS, Base                             # server-side now in ms
from model.player import SCHEMA                                      # schema "game"

FIELDS = ("id", "metro", "name", "boundary", "streets", "kind_w_m", "plot_w_m", "gap_m", "landmarks", "updated_at")   # the template's fields, in order


class Commerce(Base):
    __tablename__ = "estate_commerce"                                # one row per commercial area
    __table_args__ = {"schema": SCHEMA}                              # game.estate_commerce
    id: Mapped[str] = mapped_column(Text, primary_key=True)          # 12 letters
    metro: Mapped[str] = mapped_column(Text, nullable=False)         # Wikidata id
    name: Mapped[Any] = mapped_column(JSONB, nullable=False)         # {en, ja, zh_tw, zh_cn}
    boundary: Mapped[Any] = mapped_column(JSONB, nullable=False)     # [[lat, lon], ...]
    streets: Mapped[Any] = mapped_column(JSONB, nullable=False)      # real OSM streets [{osm, kind, w_m, pts}] (0066)
    kind_w_m: Mapped[Any] = mapped_column(JSONB, nullable=False)     # {kind: default width, metres}
    plot_w_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)   # one square's street frontage, metres (0071)
    gap_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)      # gap between neighbouring buildings, metres (0071)
    landmarks: Mapped[Any] = mapped_column(JSONB, nullable=False)    # Wikidata ids
    updated_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)   # unix ms


def as_dict(c: Commerce) -> dict:                                    # a row as the template's JSON
    return {f: getattr(c, f) for f in FIELDS}


class CommerceRepo:
    """Every read and write of game.estate_commerce."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def get(self, id: str) -> Optional[Commerce]:
        return self.db.get(Commerce, id)                             # None = no such area

    def of_metro(self, metro: str) -> list[Commerce]:
        return list(self.db.scalars(select(Commerce).where(Commerce.metro == metro).order_by(Commerce.id)))   # a metro's areas

    def put(self, row: dict) -> Commerce:                            # insert or replace every field
        c = self.db.get(Commerce, row["id"]) or Commerce(id=row["id"])
        for f in FIELDS[1:]: setattr(c, f, row[f])
        self.db.add(c); self.db.commit(); self.db.refresh(c); return c   # read back from the DB
