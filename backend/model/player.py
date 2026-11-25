"""A player = one LINE user. Only the LINE user id and display name; never ID numbers, address, phone (CLAUDE.md)."""
from typing import Optional                                          # nullable columns

from sqlalchemy import BigInteger, Text                              # column types
from sqlalchemy.orm import Mapped, mapped_column                     # typed columns

from model.core.base import AuditMixin, Base, IdMixin                # uuid7 id + created_at/updated_at (ms)

SCHEMA = "game"                                                      # every table in a schema, as yoii


class Player(IdMixin, AuditMixin, Base):
    __tablename__ = "player"
    __table_args__ = {"schema": SCHEMA}
    line_user_id: Mapped[str] = mapped_column(Text, unique=True, nullable=False)   # LINE "sub", stable per channel
    display_name: Mapped[Optional[str]] = mapped_column(Text)                     # LINE name, refreshed at sign-in
    last_seen_at: Mapped[Optional[int]] = mapped_column(BigInteger)               # unix ms of the last request
