"""Buildings of a commercial area (owner 12-05, migration 0065): game.estate_building — one row per building, built /
torn down / leased on the server. Fields = templates/estates/building.json. BuildingRepo holds every DB read and write."""
from typing import Any, Optional                                     # JSONB columns, nullable columns

from sqlalchemy import BigInteger, Boolean, Float, ForeignKey, Integer, Text, delete, select   # column types, queries
from sqlalchemy import text as sql_text                               # server default
from sqlalchemy.dialects.postgresql import JSONB                     # Postgres jsonb
from sqlalchemy.orm import Mapped, Session, mapped_column            # typed columns, session

from model.core.base import NOW_MS, Base                             # server-side now in ms
from model.player import SCHEMA                                      # schema "game"

FIELDS = ("id", "commerce", "address", "lat", "lon", "rot_deg", "w_m", "d_m", "floors", "style", "model", "sign", "status", "leasing", "lessee",
          "built_at", "updated_at")                                  # the template's fields, in order


class Building(Base):
    __tablename__ = "estate_building"                                # one row per building
    __table_args__ = {"schema": SCHEMA}                              # game.estate_building
    id: Mapped[str] = mapped_column(Text, primary_key=True)          # 12 letters
    commerce: Mapped[str] = mapped_column(Text, ForeignKey(f"{SCHEMA}.estate_commerce.id", ondelete="CASCADE"), nullable=False)   # its area
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)   # 市府路12_3 (0071); None = not on squares
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    rot_deg: Mapped[float] = mapped_column(Float, nullable=False)    # front faces, 0 = north
    w_m: Mapped[float] = mapped_column(Float, nullable=False)
    d_m: Mapped[float] = mapped_column(Float, nullable=False)        # size, metres
    floors: Mapped[int] = mapped_column(Integer, nullable=False)
    style: Mapped[int] = mapped_column(Integer, nullable=False)      # Metros look.styles index
    model: Mapped[Optional[str]] = mapped_column(Text, nullable=True)   # glb asset id; None = cute kit
    sign: Mapped[Optional[Any]] = mapped_column(JSONB, nullable=True)   # None = 招租中
    status: Mapped[str] = mapped_column(Text, nullable=False)        # vacant / leased / closed
    leasing: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("false"))   # 招租中 (owner 12-05, 0068)
    lessee: Mapped[Optional[Any]] = mapped_column(JSONB, nullable=True)   # {kind, id}; None = none
    built_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)   # unix ms
    updated_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)   # unix ms


def as_dict(b: Building) -> dict:                                    # a row as the template's JSON
    return {f: getattr(b, f) for f in FIELDS}


class BuildingRepo:
    """Every read and write of game.estate_building."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def of(self, commerce: str) -> list[Building]:
        return list(self.db.scalars(select(Building).where(Building.commerce == commerce).order_by(Building.id)))   # an area's buildings

    def get(self, id: str) -> Optional[Building]:
        return self.db.get(Building, id)                             # None = no such building

    def add(self, row: dict) -> Building:                            # one new building
        b = Building(**{f: row[f] for f in FIELDS}); self.db.add(b); self.db.commit(); self.db.refresh(b); return b

    def replace_all(self, commerce: str, rows: list[dict]) -> int:   # import: the area's whole list at once
        self.db.execute(delete(Building).where(Building.commerce == commerce))
        self.db.add_all([Building(**{f: r[f] for f in FIELDS}) for r in rows]); self.db.commit()
        return len(self.of(commerce))                                # read back: how many are there now

    def update(self, b: Building, row: dict) -> Building:            # change fields of one
        for f, v in row.items(): setattr(b, f, v)
        self.db.commit(); self.db.refresh(b); return b

    def delete(self, b: Building) -> None:                           # tear it down
        self.db.delete(b); self.db.commit()
