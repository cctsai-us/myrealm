"""Mansions (gen_personas.roll_mansion snapshots), each floor-plan cell's lock state, and MansionRepo: every DB read
and write of them."""
import uuid                                                          # ids
from typing import Any, Optional                                     # JSONB columns, nullable columns

from sqlalchemy import BigInteger, Boolean, ForeignKey, Integer, Text, UniqueConstraint, select   # column types, queries
from sqlalchemy import text as sql_text                              # server defaults
from sqlalchemy.dialects.postgresql import JSONB, UUID               # Postgres types
from sqlalchemy.exc import IntegrityError                            # unique clash on insert
from sqlalchemy.orm import Mapped, Session, mapped_column            # typed columns, session

from model.core.base import AuditMixin, Base, IdMixin                # uuid7 id + created_at/updated_at

SCHEMA = "game"                                                      # every game table lives here


class Mansion(IdMixin, AuditMixin, Base):
    __tablename__ = "mansion"                                        # one per player
    __table_args__ = {"schema": SCHEMA}                              # game.mansion
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.player.id", ondelete="CASCADE"),
                                                 nullable=False, unique=True)   # owner; deleted with the player
    seed: Mapped[int] = mapped_column(BigInteger, nullable=False)    # roll_mansion seed
    full_name: Mapped[str] = mapped_column(Text, nullable=False, unique=True)   # 名稱・編號
    name: Mapped[str] = mapped_column(Text, nullable=False)          # 兩字＋館
    number: Mapped[str] = mapped_column(Text, nullable=False)        # 000-999
    destination_id: Mapped[str] = mapped_column(Text, nullable=False)   # mansion_traits destinations[].id
    style_id: Mapped[str] = mapped_column(Text, nullable=False)      # mansion_traits styles key
    coastal: Mapped[bool] = mapped_column(Boolean, nullable=False)   # by the sea
    traits_version: Mapped[int] = mapped_column(Integer, nullable=False)   # mansion_traits.json version used
    detail: Mapped[Any] = mapped_column(JSONB, nullable=False)       # the rolled traits
    rooms: Mapped[Any] = mapped_column(JSONB, nullable=False)        # room list
    floor_plan: Mapped[Any] = mapped_column(JSONB, nullable=False)   # floors and cells


class MansionRoom(Base):
    __tablename__ = "mansion_room"                                   # one per floor-plan cell
    __table_args__ = (UniqueConstraint("mansion_id", "slot"), {"schema": SCHEMA})   # one room per slot
    mansion_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.mansion.id", ondelete="CASCADE"), primary_key=True)   # whose
    room: Mapped[str] = mapped_column(Text, primary_key=True)        # room id
    floor: Mapped[str] = mapped_column(Text, nullable=False)         # 1F, 2F
    slot: Mapped[str] = mapped_column(Text, nullable=False)          # cell in the plan
    zh: Mapped[str] = mapped_column(Text, nullable=False)            # room name shown
    state: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'locked'"))   # locked / unlocked
    unlocked_at: Mapped[Optional[int]] = mapped_column(BigInteger)   # unix ms


class MansionRepo:
    """Every read and write of game.mansion and game.mansion_room."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def of_player(self, player_id: uuid.UUID) -> Optional[Mansion]:
        return self.db.scalars(select(Mansion).where(Mansion.player_id == player_id)).first()   # None: not rolled yet

    def name_taken(self, full_name: str) -> bool:
        return self.db.scalars(select(Mansion.id).where(Mansion.full_name == full_name)).first() is not None   # unique name

    def add_with_rooms(self, m: Mansion, rooms: list[MansionRoom]) -> bool:
        """Mansion, then its rooms, one commit. False on a unique clash (same player at once / name just taken)."""
        self.db.add(m)                                               # the mansion row
        try:
            self.db.flush()                                          # before its rooms (FK)
            self.db.add_all(rooms)                                   # every cell
            self.db.commit()                                         # all or nothing
            return True                                              # stored
        except IntegrityError:                                       # clash
            self.db.rollback()                                       # session usable again
            return False                                             # caller looks again or rolls a new name

    def rooms(self, mansion_id: uuid.UUID) -> list[MansionRoom]:
        return list(self.db.scalars(select(MansionRoom).where(MansionRoom.mansion_id == mansion_id)))   # all cells

    def room(self, mansion_id: uuid.UUID, room: str) -> Optional[MansionRoom]:
        return self.db.get(MansionRoom, (mansion_id, room))         # composite key; None when missing

    def unlock(self, r: MansionRoom, at: int) -> MansionRoom:
        r.state, r.unlocked_at = "unlocked", at                      # open it now
        self.db.commit()                                             # saved
        return r                                                     # the updated row

    def full_names(self, player_ids: list) -> dict:
        return dict(self.db.execute(select(Mansion.player_id, Mansion.full_name)
                                    .where(Mansion.player_id.in_(player_ids))).all())   # player_id -> full name
