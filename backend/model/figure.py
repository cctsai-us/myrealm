"""Figure generation tables (0016): catalog (trait options, items, archetypes, rift levels), rift members, per-era
weapons with their two pictures, render jobs; FigureRepo: every DB read and write of them."""
import uuid                                                          # ids
from typing import Any, Optional                                     # JSONB / nullable columns

from sqlalchemy import BigInteger, Boolean, Float, ForeignKey, Integer, Text, func, select   # column types, queries
from sqlalchemy import text as sql_text                              # server defaults
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID        # Postgres types
from sqlalchemy.orm import Mapped, Session, mapped_column            # typed columns, session

from model.core.base import AuditMixin, Base, IdMixin                # uuid7 id + created_at/updated_at

SCHEMA = "game"                                                      # every game table lives here
J = lambda d: sql_text(f"'{d}'::jsonb")                              # noqa: E731 - JSONB server default
TRUE = sql_text("true")                                              # boolean server default
PENDING = sql_text("'pending'")                                      # status server default
ASSET_FK = "game.asset.id"                                           # pictures


class TraitOption(IdMixin, AuditMixin, Base):
    __tablename__ = "trait_option"                                   # one option of one trait
    __table_args__ = {"schema": SCHEMA}                              # unique index uq_trait_option_code is in 0016
    scope: Mapped[str] = mapped_column(Text, nullable=False)         # maid / rift
    era_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.era.id", ondelete="RESTRICT"))   # NULL: default
    key: Mapped[str] = mapped_column(Text, nullable=False)           # hair_color
    code: Mapped[str] = mapped_column(Text, nullable=False)          # jet_black
    name: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {zh}
    en: Mapped[str] = mapped_column(Text, nullable=False, server_default="")   # prompt words
    data: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # cm, years, hex ...
    weight: Mapped[float] = mapped_column(Float, nullable=False, server_default=sql_text("1"))   # draw weight
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=TRUE)   # drawable


class Item(IdMixin, AuditMixin, Base):
    __tablename__ = "item"                                           # weapons, battle suits
    __table_args__ = {"schema": SCHEMA}                              # game.item
    kind: Mapped[str] = mapped_column(Text, nullable=False)          # weapon / battle_suit / special_move / normal
    era_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.era.id", ondelete="RESTRICT"))   # NULL: any era
    code: Mapped[str] = mapped_column(Text, nullable=False)          # honnoji_1582.yari
    name: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {zh}
    en: Mapped[str] = mapped_column(Text, nullable=False, server_default="")   # prompt words
    stat: Mapped[Optional[str]] = mapped_column(Text)                # strength ...
    bonus: Mapped[Optional[Any]] = mapped_column(JSONB)              # NULL until designed
    users: Mapped[list] = mapped_column(ARRAY(Text), nullable=False, server_default=sql_text("'{}'"))   # maid / bandit
    weight: Mapped[float] = mapped_column(Float, nullable=False, server_default=sql_text("1"))   # draw weight
    data: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # rest of the entry
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=TRUE)   # drawable


class Archetype(IdMixin, AuditMixin, Base):
    __tablename__ = "archetype"                                      # 典型人物 of an era
    __table_args__ = {"schema": SCHEMA}                              # game.archetype
    era_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.era.id", ondelete="RESTRICT"), nullable=False)
    scope: Mapped[str] = mapped_column(Text, nullable=False)         # rift
    code: Mapped[str] = mapped_column(Text, nullable=False)          # merchant
    name: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {zh}
    weight: Mapped[float] = mapped_column(Float, nullable=False, server_default=sql_text("1"))   # draw weight
    allow: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # key -> [option uuid]
    bias: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # key -> {option uuid: factor}
    data: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # age, clothes ...
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=TRUE)   # drawable


class RiftLevel(IdMixin, AuditMixin, Base):
    __tablename__ = "rift_level"                                     # 5 levels = 5 masks
    __table_args__ = {"schema": SCHEMA}                              # game.rift_level
    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)   # blank
    rank: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)   # 1..5
    name: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {zh, en}
    mask_prompt: Mapped[str] = mapped_column(Text, nullable=False)   # mask words
    mask_image: Mapped[Optional[str]] = mapped_column(Text)          # file under figures/rift/masks/
    mask_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey(ASSET_FK, ondelete="SET NULL"))   # approved mask
    stats: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # stat -> [min, max]
    weight: Mapped[float] = mapped_column(Float, nullable=False, server_default=sql_text("1"))   # chance (%)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=TRUE)   # drawable


class RiftMember(IdMixin, AuditMixin, Base):
    __tablename__ = "rift_member"                                    # 斷紋成員
    __table_args__ = {"schema": SCHEMA}                              # game.rift_member
    era_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.era.id", ondelete="RESTRICT"))   # NULL: default
    level_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.rift_level.id", ondelete="RESTRICT"), nullable=False)
    archetype_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.archetype.id", ondelete="RESTRICT"))
    traits: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # key -> option uuid
    stats: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # stat -> value
    prompt: Mapped[Optional[str]] = mapped_column(Text)              # person prompt
    negative: Mapped[Optional[str]] = mapped_column(Text)            # + dress code negative
    seed: Mapped[Optional[int]] = mapped_column(BigInteger)          # step 1 seed
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=PENDING)   # levels.json statuses
    unmasked_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey(ASSET_FK, ondelete="SET NULL"))   # step 1
    unmasked_url: Mapped[Optional[str]] = mapped_column(Text)        # /api/v1/assets/<id>
    image_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey(ASSET_FK, ondelete="SET NULL"))   # step 2 (mask)
    image_url: Mapped[Optional[str]] = mapped_column(Text)           # /api/v1/assets/<id>


class _EraWeaponArt:
    """The two pictures of one weapon in one era (shared by the player and rift tables)."""
    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.item.id", ondelete="RESTRICT"), nullable=False)
    era_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.era.id", ondelete="RESTRICT"), nullable=False)
    hold_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey(ASSET_FK, ondelete="SET NULL"))   # standing
    hold_url: Mapped[Optional[str]] = mapped_column(Text)            # its URL
    fight_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey(ASSET_FK, ondelete="SET NULL"))   # fighting
    fight_url: Mapped[Optional[str]] = mapped_column(Text)           # its URL
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=PENDING)   # both pictures -> generated


class RiftEraWeapon(IdMixin, AuditMixin, _EraWeaponArt, Base):
    __tablename__ = "rift_era_weapon"                                # a member's weapon in one era
    __table_args__ = {"schema": SCHEMA}                              # unique (rift_member_id, era_id)
    rift_member_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.rift_member.id", ondelete="CASCADE"), nullable=False)


class PlayerEraWeapon(IdMixin, AuditMixin, _EraWeaponArt, Base):
    __tablename__ = "player_era_weapon"                              # a player's maid's weapon in one era
    __table_args__ = {"schema": SCHEMA}                              # unique (player_maid_id, era_id)
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.player.id", ondelete="CASCADE"), nullable=False)
    player_maid_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.player_maid.id", ondelete="CASCADE"), nullable=False)


class RenderJob(IdMixin, AuditMixin, Base):
    __tablename__ = "render_job"                                     # one picture = one job
    __table_args__ = {"schema": SCHEMA}                              # game.render_job
    kind: Mapped[str] = mapped_column(Text, nullable=False)          # new_maid, rift_mask, battle_pose ...
    maid_id: Mapped[Optional[str]] = mapped_column(Text, ForeignKey("game.maid.id", ondelete="CASCADE"))   # owner (one of 4) (0055: text)
    player_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.player.id", ondelete="CASCADE"))   # per-player picture (0055, art 12-04)
    rift_member_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.rift_member.id", ondelete="CASCADE"))
    player_era_weapon_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.player_era_weapon.id", ondelete="CASCADE"))
    rift_era_weapon_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.rift_era_weapon.id", ondelete="CASCADE"))
    inputs: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # every uuid in the picture
    prompt: Mapped[Optional[str]] = mapped_column(Text)              # positive
    negative: Mapped[Optional[str]] = mapped_column(Text)            # negative
    seed: Mapped[Optional[int]] = mapped_column(BigInteger)          # first step's seed
    workflow: Mapped[Optional[Any]] = mapped_column(JSONB)           # graphs sent
    gpu_job_ids: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("[]"))   # per step
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'queued'"))   # queued ...
    error: Mapped[Optional[str]] = mapped_column(Text)               # exception type only
    asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey(ASSET_FK, ondelete="SET NULL"))   # result


class FigureRepo:
    """Every read and write of the 0016 tables. The catalog import writes many rows and commits once."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def option(self, scope: str, era_id: Optional[uuid.UUID], key: str, code: str) -> Optional[TraitOption]:
        q = select(TraitOption).where(TraitOption.scope == scope, TraitOption.key == key, TraitOption.code == code,
                                      TraitOption.era_id.is_(None) if era_id is None else TraitOption.era_id == era_id)
        return self.db.scalars(q).first()                            # None when missing

    def options(self, scope: str, era_id: Optional[uuid.UUID], keys: list[str]) -> list[TraitOption]:
        """Every option of these keys in one group (default template or one era), for not_in_file."""
        q = select(TraitOption).where(TraitOption.scope == scope, TraitOption.key.in_(keys),
                                      TraitOption.era_id.is_(None) if era_id is None else TraitOption.era_id == era_id)
        return list(self.db.scalars(q))                              # rows

    def item(self, kind: str, code: str) -> Optional[Item]:
        return self.db.scalars(select(Item).where(Item.kind == kind, Item.code == code)).first()   # None when missing

    def items(self, era_id: uuid.UUID) -> list[Item]:
        return list(self.db.scalars(select(Item).where(Item.era_id == era_id)))   # one era's items

    def archetype(self, era_id: uuid.UUID, scope: str, code: str) -> Optional[Archetype]:
        return self.db.scalars(select(Archetype).where(Archetype.era_id == era_id, Archetype.scope == scope,
                                                       Archetype.code == code)).first()   # None when missing

    def archetypes(self, era_id: uuid.UUID, scope: str) -> list[Archetype]:
        return list(self.db.scalars(select(Archetype).where(Archetype.era_id == era_id, Archetype.scope == scope)))

    def level(self, code: str) -> Optional[RiftLevel]:
        return self.db.scalars(select(RiftLevel).where(RiftLevel.code == code)).first()   # None when missing

    def levels(self) -> list[RiftLevel]:
        return list(self.db.scalars(select(RiftLevel).order_by(RiftLevel.rank)))   # 1..5

    def counts(self) -> dict:
        """Rows per catalog table (the import's answer)."""
        return {t.__tablename__: self.db.scalar(select(func.count()).select_from(t))   # one count per table
                for t in (TraitOption, Item, Archetype, RiftLevel)}

    def add(self, row) -> None:
        self.db.add(row)                                             # new row, committed with the rest

    def flush(self) -> None:
        self.db.flush()                                              # ids visible to later lookups, no commit

    def commit(self) -> None:
        self.db.commit()                                             # the whole import at once

    def rollback(self) -> None:
        self.db.rollback()                                           # nothing of the import stays
