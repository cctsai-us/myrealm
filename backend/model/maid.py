"""Generated maids: candidate sets (gen_personas.roll_set snapshots), the chosen maid, trust, outfits, name word list."""
import uuid
from typing import Any, Optional

from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, Integer, SmallInteger, Text, UniqueConstraint
from sqlalchemy import text as sql_text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from model.core.base import NOW_MS, AuditMixin, Base, IdMixin

SCHEMA = "game"
PLAYER_FK = "game.player.id"


class WordBlock(IdMixin, AuditMixin, Base):
    """Words a maid name may not contain (stored normalized: NFKC, lower case, no spaces)."""
    __tablename__ = "word_block"
    __table_args__ = {"schema": SCHEMA}
    word: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    note: Mapped[Optional[str]] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("true"))


class MaidCandidateSet(IdMixin, AuditMixin, Base):
    __tablename__ = "maid_candidate_set"
    __table_args__ = (Index("ix_maid_candidate_set_player_id", "player_id"), UniqueConstraint("player_id", "roll_no"),
                      Index("uq_maid_candidate_set_player_id_open", "player_id", unique=True,
                            postgresql_where=sql_text("status = 'open'")),
                      {"schema": SCHEMA})
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), nullable=False)
    seed: Mapped[int] = mapped_column(BigInteger, nullable=False)
    traits_version: Mapped[int] = mapped_column(Integer, nullable=False)
    personas_version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'open'"))   # open/chosen/rerolled
    roll_no: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=sql_text("1"))  # 1 = first roll


class Maid(IdMixin, AuditMixin, Base):
    """A generated maid, shared by the whole game (gen_personas.roll_set). Taken while a player_maid points at her,
    offered while she is in an open candidate set, else available to be offered again."""
    __tablename__ = "maid"
    __table_args__ = (UniqueConstraint("source_seed", "archetype"), Index("ix_maid_archetype", "archetype"),
                      {"schema": SCHEMA})
    archetype: Mapped[str] = mapped_column(Text, nullable=False)
    default_name: Mapped[str] = mapped_column(Text, nullable=False)
    registry_no: Mapped[str] = mapped_column(Text, nullable=False)
    image_seed: Mapped[int] = mapped_column(BigInteger, nullable=False)
    source_seed: Mapped[int] = mapped_column(BigInteger, nullable=False)
    traits_version: Mapped[int] = mapped_column(Integer, nullable=False)
    personas_version: Mapped[int] = mapped_column(Integer, nullable=False)
    height_cm: Mapped[Optional[int]] = mapped_column(SmallInteger)
    signature_hex: Mapped[Optional[str]] = mapped_column(Text)
    rare: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=sql_text("'[]'::jsonb"))
    look: Mapped[Any] = mapped_column(JSONB, nullable=False)
    about: Mapped[Any] = mapped_column(JSONB, nullable=False)
    personality: Mapped[Any] = mapped_column(JSONB, nullable=False)
    profile: Mapped[Any] = mapped_column(JSONB, nullable=False)     # role, age, expression, profile_card, backstory, interview


class MaidCandidate(IdMixin, Base):
    """One maid in one player's candidate set. `open` mirrors the set being open (one open offer per maid)."""
    __tablename__ = "maid_candidate"
    __table_args__ = (UniqueConstraint("set_id", "archetype"), UniqueConstraint("set_id", "slot"),
                      Index("ix_maid_candidate_player_id", "player_id"), Index("ix_maid_candidate_maid_id", "maid_id"),
                      Index("uq_maid_candidate_maid_id_open", "maid_id", unique=True, postgresql_where=sql_text("open")),
                      {"schema": SCHEMA})
    set_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.maid_candidate_set.id", ondelete="CASCADE"), nullable=False)
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), nullable=False)
    maid_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.maid.id"), nullable=False)
    slot: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    archetype: Mapped[str] = mapped_column(Text, nullable=False)
    open: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("false"))
    created_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)


class PlayerMaid(IdMixin, AuditMixin, Base):
    __tablename__ = "player_maid"
    __table_args__ = (Index("ix_player_maid_player_id", "player_id"),
                      Index("uq_player_maid_player_id_active", "player_id", unique=True,
                            postgresql_where=sql_text("is_active")),
                      {"schema": SCHEMA})
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), nullable=False)
    maid_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.maid.id"), nullable=False,
                                               unique=True)              # one player at a time
    name: Mapped[str] = mapped_column(Text, nullable=False)            # {女僕名}
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("true"))
    chosen_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)
    trust: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sql_text("0"))


class MaidTrustEvent(IdMixin, Base):
    __tablename__ = "maid_trust_event"
    __table_args__ = (Index("ix_maid_trust_event_player_maid_id_at", "player_maid_id", "at"), {"schema": SCHEMA})
    player_maid_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.player_maid.id", ondelete="CASCADE"), nullable=False)
    delta: Mapped[int] = mapped_column(Integer, nullable=False)
    trust_after: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)


class Outfit(IdMixin, AuditMixin, Base):
    __tablename__ = "outfit"
    __table_args__ = {"schema": SCHEMA}
    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    archetype: Mapped[Optional[str]] = mapped_column(Text)            # NULL: any maid
    reference_path: Mapped[Optional[str]] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("true"))
    sort: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sql_text("0"))


class MaidOutfit(Base):
    __tablename__ = "maid_outfit"
    __table_args__ = (Index("uq_maid_outfit_player_maid_id_worn", "player_maid_id", unique=True,
                            postgresql_where=sql_text("worn")),
                      {"schema": SCHEMA})
    player_maid_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.player_maid.id", ondelete="CASCADE"), primary_key=True)
    outfit_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.outfit.id"), primary_key=True)
    unlocked_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)
    worn: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("false"))
