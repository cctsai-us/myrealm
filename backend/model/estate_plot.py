"""Squares of a commercial area (owner 12-05, migration 0071): game.estate_plot — numbered squares along named streets;
a building takes whole squares. Fields = templates/estates/plot.json. PlotRepo holds every DB read and write."""
from typing import Any, Optional                                     # JSONB column, nullable column

from sqlalchemy import Float, ForeignKey, Integer, Text, delete, select, update   # column types, queries
from sqlalchemy.dialects.postgresql import JSONB                     # Postgres jsonb
from sqlalchemy.orm import Mapped, Session, mapped_column            # typed columns, session

from model.core.base import Base                                     # declarative base
from model.player import SCHEMA                                      # schema "game"

FIELDS = ("id", "commerce", "square_id", "street", "no", "side", "lat", "lon", "rot_deg", "w_m", "building")   # the template's fields, in order


class Plot(Base):
    __tablename__ = "estate_plot"                                    # one row per square
    __table_args__ = {"schema": SCHEMA}                              # game.estate_plot
    id: Mapped[str] = mapped_column(Text, primary_key=True)          # 12 letters
    commerce: Mapped[str] = mapped_column(Text, ForeignKey(f"{SCHEMA}.estate_commerce.id", ondelete="CASCADE"), nullable=False)   # its area
    square_id: Mapped[str] = mapped_column(Text, nullable=False)     # 市府路12
    street: Mapped[Any] = mapped_column(JSONB, nullable=False)       # {en, ja, zh_tw, zh_cn}
    no: Mapped[int] = mapped_column(Integer, nullable=False)         # number along the street
    side: Mapped[int] = mapped_column(Integer, nullable=False)       # −1 / 1
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)        # middle of its street edge
    rot_deg: Mapped[float] = mapped_column(Float, nullable=False)    # faces the street, 0 = north
    w_m: Mapped[float] = mapped_column(Float, nullable=False)        # frontage, metres
    building: Mapped[Optional[str]] = mapped_column(Text, ForeignKey(f"{SCHEMA}.estate_building.id", ondelete="SET NULL"), nullable=True)   # None = free


def as_dict(p: Plot) -> dict:                                        # a row as the template's JSON
    return {f: getattr(p, f) for f in FIELDS}


class PlotRepo:
    """Every read and write of game.estate_plot."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def of(self, commerce: str) -> list[Plot]:                       # an area's squares, by street then number
        return list(self.db.scalars(select(Plot).where(Plot.commerce == commerce).order_by(Plot.street["zh_tw"].astext, Plot.no)))

    def replace_all(self, commerce: str, rows: list[dict]) -> int:   # rebuild the squares
        self.db.execute(delete(Plot).where(Plot.commerce == commerce))
        self.db.add_all([Plot(**{f: r[f] for f in FIELDS}) for r in rows]); self.db.commit()
        return len(self.of(commerce))                                # read back: how many are there now

    def take(self, ids: list[str], building: Optional[str]) -> list[Plot]:   # mark squares as one building's (None = free)
        self.db.execute(update(Plot).where(Plot.id.in_(ids)).values(building=building)); self.db.commit()
        return list(self.db.scalars(select(Plot).where(Plot.id.in_(ids))))   # read back

    def take_many(self, pairs: list[tuple[list[str], str]]) -> None:   # import: many buildings' squares, one commit
        for ids, building in pairs: self.db.execute(update(Plot).where(Plot.id.in_(ids)).values(building=building))
        self.db.commit()
