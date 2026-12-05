"""Maids (data = templates/era/maid.json, 0020), the chosen maid, trust, outfits, name word list."""
import uuid
from typing import Any, Optional

from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, Integer, SmallInteger, Text
from sqlalchemy import text as sql_text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy import exists, func, select, update                    # queries (Repo only): pool state, free maids, random, word match
from sqlalchemy.dialects.postgresql import insert                    # upserts
from sqlalchemy.exc import IntegrityError                            # unique clashes -> Clash
from sqlalchemy.orm import Mapped, Session, mapped_column            # typed columns, the request's session

from uuid_utils.compat import uuid7                                  # ids for upserts

from model.core.base import NOW_MS, AuditMixin, Base, IdMixin
from model.era import Clash                                          # the one clash error the controllers already catch

SCHEMA = "game"
PLAYER_FK = "game.player.id"


class WordBlock(IdMixin, AuditMixin, Base):
    """Words a maid name may not contain (stored normalized: NFKC, lower case, no spaces)."""
    __tablename__ = "word_block"
    __table_args__ = {"schema": SCHEMA}
    word: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    note: Mapped[Optional[str]] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("true"))

class Maid(AuditMixin, Base):
    """One maid (owner 12-04): id = maid_id, her only unique id (12 letters: era.json id, or given when she is made).
    data = her own data (templates/era/maid.json); each player's version of her is a PlayerMaid row."""
    __tablename__ = "maid"
    __table_args__ = ({"schema": SCHEMA},)                           # keys live in migrations 0018 / 0020 / 0055
    id: Mapped[str] = mapped_column(Text, primary_key=True)          # maid_id (0055: was a uuid per copy)
    kind: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'persona'"))   # ck_maid_kind values
    era_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.era.id", ondelete="RESTRICT"))   # her era
    figure_id: Mapped[Optional[str]] = mapped_column(Text)            # her figure's id (0020: was famous_code)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'pending'"))   # ck_maid_status values
    data: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=sql_text("'{}'::jsonb"))   # her own data (0020)
    era_site: Mapped[Optional[str]] = mapped_column(Text)             # reg-maid: era.json site id (0040)
    era_event: Mapped[Optional[str]] = mapped_column(Text)            # reg-maid: era.json event id (0040)


class PlayerMaid(AuditMixin, Base):
    """One player's version of one maid (owner 12-04): key (player_id, maid_id); what happens to her in this player's
    game stays here (level, stats, wage, class, leaving); other players never see it (0055)."""
    __tablename__ = "player_maid"
    __table_args__ = ({"schema": SCHEMA},)                           # pk / checks / FKs in 0055
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), primary_key=True)
    maid_id: Mapped[str] = mapped_column(Text, ForeignKey("game.maid.id"), primary_key=True)   # the maid
    data: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=sql_text("'{}'::jsonb"))   # this player's version of her data
    site_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.site.id", ondelete="RESTRICT"))   # reg-maid: her site here
    event_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.event.id", ondelete="RESTRICT"))   # reg-maid: her Event here
    hired_at: Mapped[Optional[int]] = mapped_column(BigInteger)       # joined this player
    paid_day: Mapped[Optional[int]] = mapped_column(Integer)          # yyyymmdd (Taiwan) of the last wage day settled
    unpaid_days: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=sql_text("0"))   # days in a row unpaid
    training_to: Mapped[Optional[int]] = mapped_column(SmallInteger)  # level in class for; NULL = free
    training_until: Mapped[Optional[int]] = mapped_column(BigInteger) # the class ends
    left_at: Mapped[Optional[int]] = mapped_column(BigInteger)        # she left; NULL = still here
    left_reason: Mapped[Optional[str]] = mapped_column(Text)          # unpaid / recruited


class MaidOffer(IdMixin, Base):
    """A maid asking to be hired after a won event (0039, owner 12-01)."""
    __tablename__ = "maid_offer"
    __table_args__ = {"schema": SCHEMA}
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"), nullable=False)
    battle_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.battle.id", ondelete="CASCADE"), nullable=False)
    era_code: Mapped[str] = mapped_column(Text, nullable=False)       # her era
    kind: Mapped[str] = mapped_column(Text, nullable=False)           # commoner (event maid) / famous (figure maid)
    source_id: Mapped[str] = mapped_column(Text, nullable=False)      # her era.json id
    expires_at: Mapped[int] = mapped_column(BigInteger, nullable=False)   # the offer ends
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'open'"))   # open/hired/declined/expired
    maid_id: Mapped[Optional[str]] = mapped_column(Text, ForeignKey("game.maid.id", ondelete="SET NULL"))   # made when hired (0055: text)
    created_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)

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
    kind: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'uniform'"))   # uniform / battle_suit / casual (0031)
    names: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=sql_text("'{}'::jsonb"))   # {en, ja, zh_tw, zh_cn} (0031)


class MaidOutfit(Base):
    __tablename__ = "maid_outfit"
    __table_args__ = (Index("uq_maid_outfit_player_maid_id_worn", "player_maid_id", unique=True,
                            postgresql_where=sql_text("worn")),
                      {"schema": SCHEMA})
    player_maid_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("archive.player_maid.id", ondelete="CASCADE"), primary_key=True)   # archived 0022; game.player_maid is new (0055)
    outfit_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.outfit.id"), primary_key=True)
    unlocked_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)
    worn: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("false"))


class MaidRepo:
    """Every read and write of game.maid and the tables around her (as EraRepo / PlayerRepo)."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def get(self, maid_id: str) -> Optional[Maid]:                   # was uuid
        return self.db.get(Maid, maid_id)                            # None when missing

    def by_ids(self, ids: list[str]) -> list[Maid]:                  # was uuid
        return list(self.db.scalars(select(Maid).where(Maid.id.in_(ids)))) if ids else []

    # by_data_id(cid): removed — data.id == id now; callers use get(cid)

    def mine(self, player_id: uuid.UUID, maid_id: str, lock: bool = False) -> Optional[PlayerMaid]:
        """This player's version of her (new; replaces get(copy id) and lock(copy id))."""
        q = select(PlayerMaid).where(PlayerMaid.player_id == player_id, PlayerMaid.maid_id == maid_id)   # the composite key
        if lock:                                                     # wage day, class, stamina: no double change
            q = q.with_for_update().execution_options(populate_existing=True)
        return self.db.scalars(q).first()

    def of_player(self, player_id: uuid.UUID) -> list[tuple[PlayerMaid, Maid]]:
        """Maids of one player, oldest first (was: list[Maid])."""
        return list(self.db.execute(select(PlayerMaid, Maid).join(Maid, Maid.id == PlayerMaid.maid_id)
                                    .where(PlayerMaid.player_id == player_id).order_by(PlayerMaid.created_at)).all())

    def has_event_maid(self, player_id: uuid.UUID, event_id: uuid.UUID) -> bool:
        return self.db.scalars(select(PlayerMaid.maid_id).where(PlayerMaid.player_id == player_id,
                                                                PlayerMaid.event_id == event_id)).first() is not None   # one per player + Event

    def has_figure_maid(self, player_id: uuid.UUID, era_id: uuid.UUID, figure_id: str) -> bool:
        return self.db.scalars(select(PlayerMaid.maid_id).join(Maid, Maid.id == PlayerMaid.maid_id)
                               .where(PlayerMaid.player_id == player_id, Maid.era_id == era_id,
                                      Maid.figure_id == figure_id)).first() is not None   # one per player + era + figure

    def ever(self, player_id: uuid.UUID) -> list[PlayerMaid]:
        """Every maid this player has or had (left ones too), oldest hire first (owner 12-05: 女僕履歷)."""
        return list(self.db.scalars(select(PlayerMaid).where(PlayerMaid.player_id == player_id)
                                    .order_by(PlayerMaid.hired_at, PlayerMaid.created_at)))

    def staff(self, player_id: uuid.UUID) -> list[tuple[PlayerMaid, Maid]]:
        """This player's maids still with her, oldest hire first (was: list[Maid])."""
        return list(self.db.execute(select(PlayerMaid, Maid).join(Maid, Maid.id == PlayerMaid.maid_id)
                                    .where(PlayerMaid.player_id == player_id, PlayerMaid.left_at.is_(None))
                                    .order_by(PlayerMaid.hired_at, PlayerMaid.created_at)).all())

    def offered_ids(self, player_id: uuid.UUID) -> set[str]:
        """Every maid ever offered to this player (any status): the picks so far (owner 12-01)."""
        return set(self.db.scalars(select(MaidOffer.source_id).where(MaidOffer.player_id == player_id)))

    def maid_ids(self, player_id: uuid.UUID) -> set[str]:
        """The maids this player has now (was source_ids)."""
        return set(self.db.scalars(select(PlayerMaid.maid_id).where(PlayerMaid.player_id == player_id,
                                                                    PlayerMaid.left_at.is_(None))))

    def personas(self, player_id: uuid.UUID) -> list[tuple[PlayerMaid, Maid]]:
        """This player's non-era maids now held (kind persona, not left), every era (was: list[Maid])."""
        return list(self.db.execute(select(PlayerMaid, Maid).join(Maid, Maid.id == PlayerMaid.maid_id)
                                    .where(PlayerMaid.player_id == player_id, Maid.kind == "persona",
                                           PlayerMaid.left_at.is_(None))).all())

    def used(self, player_id: uuid.UUID, maid_id: str) -> bool:
        """Sent out at least once by this player (was: by copy id)."""
        from model.battle import Battle                              # local: battle imports maid
        return self.db.scalars(select(Battle.id).where(Battle.player_id == player_id, Battle.maid_id == maid_id)
                               .limit(1)).first() is not None

    def ever_had(self, player_id: uuid.UUID, maid_ids: list[str]) -> bool:
        """This player has or had one of these maids (a row stays after she left)."""
        return self.db.scalars(select(PlayerMaid.maid_id).where(PlayerMaid.player_id == player_id,
                                                                PlayerMaid.maid_id.in_(maid_ids))).first() is not None

    def ever_had_any(self, player_id: uuid.UUID) -> bool:
        """Owner 12-04: this player has or had any maid at all (rows stay after she left): the first-login grant is once."""
        return self.db.scalars(select(PlayerMaid.maid_id).where(PlayerMaid.player_id == player_id).limit(1)).first() is not None

    def players_of(self, maid_id: str) -> list[PlayerMaid]:
        """Every player's version of her (admin: who has her; a maid with players is never deleted)."""
        return list(self.db.scalars(select(PlayerMaid).where(PlayerMaid.maid_id == maid_id).order_by(PlayerMaid.created_at)))

    # lock(copy id): removed — mine(player_id, maid_id, lock=True)

    def save_stats(self, pm: PlayerMaid, stats: dict, now: int) -> None:
        """Her stats in this player's game and the stamina clock. Committed (was on Maid)."""
        pm.data = {**(pm.data or {}), "stats": stats, "stamina_at": now}   # a new dict: SQLAlchemy sees the JSONB change
        self.db.commit()

    def set_data(self, pm: PlayerMaid, data: dict) -> None:
        """Replace this player's version of her data (level up); committed with the caller's other rows (was on Maid)."""
        pm.data = data

    def rollback(self) -> None:
        self.db.rollback()                                           # drop locks and staged rows

    def offer_add(self, o: MaidOffer) -> Optional[MaidOffer]:
        """Store an offer; None when this fight already has one (uq_maid_offer_battle_id)."""
        self.db.add(o)
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            return None
        return o

    def offer(self, offer_id: uuid.UUID, player_id: uuid.UUID) -> Optional[MaidOffer]:
        """One of this player's offers, locked (accept / decline once)."""
        return self.db.scalars(select(MaidOffer).where(MaidOffer.id == offer_id, MaidOffer.player_id == player_id)
                               .with_for_update()).first()

    def offer_of_battle(self, battle_id: uuid.UUID) -> Optional[MaidOffer]:
        return self.db.scalars(select(MaidOffer).where(MaidOffer.battle_id == battle_id)).first()

    def offers_open(self, player_id: uuid.UUID, now: int) -> list[MaidOffer]:
        """Open offers not expired, newest first (result screen, 我的女僕)."""
        return list(self.db.scalars(select(MaidOffer).where(MaidOffer.player_id == player_id, MaidOffer.status == "open",
                                                            MaidOffer.expires_at > now).order_by(MaidOffer.created_at.desc())))

    def offers_expire(self, now: int) -> int:
        """Open offers past their time -> expired (the daily run); how many."""
        n = self.db.execute(update(MaidOffer).where(MaidOffer.status == "open", MaidOffer.expires_at <= now)
                            .values(status="expired")).rowcount
        self.db.commit()
        return n

    # ---------- writes inside one transaction (the controller decides when it ends) ----------
    def add(self, *rows) -> None:
        self.db.add_all(rows)                                        # staged, not committed

    def flush(self) -> None:
        """Send staged rows now; Clash("duplicate") after a rollback when a unique index refuses."""
        try:
            self.db.flush()                                          # ids / indexes checked here
        except IntegrityError as e:
            self.db.rollback()                                       # session usable again
            raise Clash("duplicate") from e                          # same player twice / maid offered twice

    def commit(self) -> None:
        """End the transaction; Clash(<DB error type>) after a rollback when the DB refuses."""
        try:
            self.db.commit()                                         # all or nothing
        except IntegrityError as e:
            self.db.rollback()                                       # session usable again
            raise Clash(type(e.orig).__name__) from e                # put_outfit shows this type (as before)

    def refresh(self, row) -> None:
        self.db.refresh(row)                                         # timestamps from the DB

    def delete(self, m: Maid) -> None:
        """Remove her row, staged; assets keep their files (maid_id SET NULL), render jobs go (CASCADE)."""
        self.db.delete(m)                                            # committed by commit()

    def remove(self, row) -> None:
        self.db.delete(row)                                          # e.g. a word
        self.db.commit()                                             # gone

    # ---------- the pool ----------
    def pool(self, limit: int) -> list[Maid]:
        """Admin: every maid, newest first (owner 12-04: the 4-maid candidate sets are removed)."""
        return list(self.db.scalars(select(Maid).order_by(Maid.created_at.desc()).limit(limit)))

    # ---------- outfits ----------
    def outfit(self, code: str) -> Optional[Outfit]:
        return self.db.scalars(select(Outfit).where(Outfit.code == code)).first()   # None when missing

    def outfits(self, kind: str) -> list[Outfit]:                    # owner 12-04: active outfits of one kind (Outfits tab), e.g. battle_suit
        return list(self.db.scalars(select(Outfit).where(Outfit.kind == kind, Outfit.active).order_by(Outfit.sort, Outfit.code)))

    def outfit_in_use(self, outfit_id) -> bool:                      # some maid already owns it (maid_outfit)
        return self.db.scalar(select(exists().where(MaidOutfit.outfit_id == outfit_id))) or False

    def delete_outfit(self, o: Outfit) -> None:                      # remove one outfit row (owner 11-29: delete button)
        self.db.delete(o)
        self.commit()

    def upsert_outfit(self, code: str, vals: dict, now: int) -> Outfit:
        """Create or edit an outfit by code; Clash(<DB error type>) on bad data."""
        stmt = insert(Outfit).values(id=uuid7(), code=code, **vals)  # new
        try:
            self.db.execute(stmt.on_conflict_do_update(index_elements=[Outfit.code], set_={**vals, "updated_at": now}))   # or edit
        except IntegrityError as e:                                  # NOT NULL / check refused at execute
            self.db.rollback()                                       # session usable again
            raise Clash(type(e.orig).__name__) from e                # shown as before
        self.commit()                                                # Clash on a refused commit
        return self.outfit(code)                                     # what the DB holds

    # ---------- word list ----------
    def words(self) -> list[WordBlock]:
        return list(self.db.scalars(select(WordBlock).order_by(WordBlock.word)))   # a-z

    def word(self, word: str) -> Optional[WordBlock]:
        return self.db.scalars(select(WordBlock).where(WordBlock.word == word)).first()   # normalized word

    def blocked_word(self, norm: str) -> Optional[str]:
        return self.db.scalars(select(WordBlock.word).where(WordBlock.active,
                                                            func.strpos(norm, WordBlock.word) > 0)).first()   # a blocked word inside the name

    def upsert_words(self, words: list[str], note: Optional[str], now: int) -> None:
        for w in words:                                              # normalized, unique
            self.db.execute(insert(WordBlock).values(id=uuid7(), word=w, note=note, active=True)
                            .on_conflict_do_update(index_elements=[WordBlock.word],
                                                   set_={"note": note, "active": True, "updated_at": now}))
        self.db.commit()                                             # all at once
