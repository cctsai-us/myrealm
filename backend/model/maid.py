"""Maids (data = templates/era/maid.json, 0020), the chosen maid, trust, outfits, name word list."""
import uuid
from typing import Any, Optional

from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, Integer, SmallInteger, Text, UniqueConstraint
from sqlalchemy import text as sql_text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy import case, exists, func, select, update                    # queries (Repo only): pool state, free maids, random, word match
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
    """One maid: data holds a full maid of templates/era/maid.json (0020). Regular maids are made ahead without a
    player, site or Event; those three are filled when she is assigned. Figure maids carry figure_id."""
    __tablename__ = "maid"
    __table_args__ = ({"schema": SCHEMA},)                           # keys live in migrations 0018 / 0020
    kind: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'persona'"))   # ck_maid_kind values
    era_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.era.id", ondelete="RESTRICT"))   # her era
    figure_id: Mapped[Optional[str]] = mapped_column(Text)            # her figure's id (0020: was famous_code)
    event_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.event.id", ondelete="RESTRICT"))   # set when assigned
    player_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey(PLAYER_FK, ondelete="CASCADE"))   # set when assigned
    site_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.site.id", ondelete="RESTRICT"))   # set when assigned
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'pending'"))   # ck_maid_status values
    data: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=sql_text("'{}'::jsonb"))   # the whole maid (0020)
    source_id: Mapped[Optional[str]] = mapped_column(Text)            # era.json id she was copied from (0039)
    era_site: Mapped[Optional[str]] = mapped_column(Text)             # reg-maid: era.json site id (0040)
    era_event: Mapped[Optional[str]] = mapped_column(Text)            # reg-maid: era.json event id (0040)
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
    maid_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.maid.id", ondelete="SET NULL"))   # made when hired
    created_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)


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
    kind: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'uniform'"))   # uniform / battle_suit / casual (0031)
    names: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=sql_text("'{}'::jsonb"))   # {en, ja, zh_tw, zh_cn} (0031)


class MaidOutfit(Base):
    __tablename__ = "maid_outfit"
    __table_args__ = (Index("uq_maid_outfit_player_maid_id_worn", "player_maid_id", unique=True,
                            postgresql_where=sql_text("worn")),
                      {"schema": SCHEMA})
    player_maid_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.player_maid.id", ondelete="CASCADE"), primary_key=True)
    outfit_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.outfit.id"), primary_key=True)
    unlocked_at: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=NOW_MS)
    worn: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("false"))


class MaidRepo:
    """Every read and write of game.maid and the tables around her (as EraRepo / PlayerRepo)."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def get(self, maid_id: uuid.UUID) -> Optional[Maid]:
        return self.db.get(Maid, maid_id)                            # None when missing

    def by_ids(self, ids: list[uuid.UUID]) -> list[Maid]:
        """These maids in one query (renders page: who is on each picture)."""
        return list(self.db.scalars(select(Maid).where(Maid.id.in_(ids)))) if ids else []

    def by_data_id(self, cid: str) -> Optional[Maid]:
        """The maid whose data.id (her 12-letter id) is cid."""
        return self.db.scalars(select(Maid).where(Maid.data["id"].astext == cid)).first()

    def of_player(self, player_id: uuid.UUID) -> list[Maid]:
        """Maids of one player, oldest first."""
        return list(self.db.scalars(select(Maid).where(Maid.player_id == player_id).order_by(Maid.created_at)))

    def has_event_maid(self, player_id: uuid.UUID, event_id: uuid.UUID) -> bool:
        """This player already has her maid of this Event (uq_maid_player_id_event_id)."""
        return self.db.scalars(select(Maid.id).where(Maid.player_id == player_id,
                                                     Maid.event_id == event_id)).first() is not None   # one per player + Event

    def has_figure_maid(self, player_id: uuid.UUID, era_id: uuid.UUID, figure_id: str) -> bool:
        """This player already has this figure's maid in this era (uq_maid_player_id_era_id_figure_id)."""
        return self.db.scalars(select(Maid.id).where(Maid.player_id == player_id, Maid.era_id == era_id,
                                                     Maid.figure_id == figure_id)).first() is not None   # one per player + era + figure

    def staff(self, player_id: uuid.UUID) -> list[Maid]:
        """This player's maids still with her (left_at NULL), oldest hire first (0039)."""
        return list(self.db.scalars(select(Maid).where(Maid.player_id == player_id, Maid.left_at.is_(None))
                                    .order_by(Maid.hired_at, Maid.created_at)))

    def offered_ids(self, player_id: uuid.UUID) -> set[str]:
        """Every maid ever offered to this player (any status): the picks so far (owner 12-01)."""
        return set(self.db.scalars(select(MaidOffer.source_id).where(MaidOffer.player_id == player_id)))

    def source_ids(self, player_id: uuid.UUID) -> set[str]:
        """The era.json ids this player has now (no second copy of the same maid)."""
        return set(self.db.scalars(select(Maid.source_id).where(Maid.player_id == player_id, Maid.left_at.is_(None),
                                                                Maid.source_id.is_not(None))))

    def personas(self, player_id: uuid.UUID) -> list[Maid]:
        """This player's non-era maids now held (kind persona, not left), every era."""
        return list(self.db.scalars(select(Maid).where(Maid.player_id == player_id, Maid.kind == "persona", Maid.left_at.is_(None))))

    def used(self, maid_id: uuid.UUID) -> bool:
        """Owner 12-02: 'used in the game' = sent out (any battle: sortie or raid), or in a class / trained (training_to
        set or level above her start level, checked by the caller). The main maid (player_maid) was archived in 0022."""
        from model.battle import Battle                              # local: battle imports maid
        return self.db.scalars(select(Battle.id).where(Battle.maid_id == maid_id).limit(1)).first() is not None   # sent out at least once

    def ever_had(self, player_id: uuid.UUID, source_ids: list[str]) -> bool:
        """This player has or had one of these maids (start maids are given once per era, even after they left)."""
        return self.db.scalars(select(Maid.id).where(Maid.player_id == player_id, Maid.source_id.in_(source_ids))).first() is not None

    def lock(self, maid_id: uuid.UUID) -> Optional[Maid]:
        """Her row, locked until the commit (wage day, class, stamina: no double change)."""
        return self.db.scalars(select(Maid).where(Maid.id == maid_id).with_for_update().execution_options(populate_existing=True)).first()

    def save_stats(self, m: Maid, stats: dict, now: int) -> None:
        """Her stats and the stamina clock; nothing else in data changes. Committed."""
        m.data = {**(m.data or {}), "stats": stats, "stamina_at": now}   # a new dict: SQLAlchemy sees the JSONB change
        self.db.commit()

    def set_data(self, m: Maid, data: dict) -> None:
        """Replace her data (level up); committed with the caller's other staged rows."""
        m.data = data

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

    def is_taken(self, maid_id: uuid.UUID) -> bool:
        """She is in someone's candidate set or was chosen by a player: never removed."""
        return self.db.scalars(select(exists().where(MaidCandidate.maid_id == maid_id))).one()   # player_maid archived (0022)

    def delete(self, m: Maid) -> None:
        """Remove her row, staged; assets keep their files (maid_id SET NULL), render jobs go (CASCADE)."""
        self.db.delete(m)                                            # committed by commit()

    def remove(self, row) -> None:
        self.db.delete(row)                                          # e.g. a word
        self.db.commit()                                             # gone

    # ---------- the pool ----------
    def pool(self, state: Optional[str], limit: int) -> list[tuple[Maid, str]]:
        """Admin: maids with available / offered / taken, newest first."""
        offered = exists().where(MaidCandidate.maid_id == Maid.id, MaidCandidate.open)   # in an open set
        st = case((offered, "offered"), else_="available").label("state")   # player_maid archived (0022)
        q = select(Maid, st).order_by(Maid.created_at.desc()).limit(limit)   # newest first
        return [(m, s) for m, s in self.db.execute(q.where(st == state) if state else q)]

    # ---------- candidate sets ----------
    def candidate(self, candidate_id: uuid.UUID) -> Optional[MaidCandidate]:
        return self.db.get(MaidCandidate, candidate_id)              # None when missing

    def candidate_set(self, set_id: uuid.UUID) -> Optional[MaidCandidateSet]:
        return self.db.get(MaidCandidateSet, set_id)                 # None when missing

    def latest_set(self, player_id: uuid.UUID) -> Optional[MaidCandidateSet]:
        return self.db.scalars(select(MaidCandidateSet).where(MaidCandidateSet.player_id == player_id)
                               .order_by(MaidCandidateSet.roll_no.desc())).first()   # highest roll_no

    def set_rows(self, set_id: uuid.UUID) -> list[tuple[MaidCandidate, Maid]]:
        return list(self.db.execute(select(MaidCandidate, Maid).join(Maid, Maid.id == MaidCandidate.maid_id)
                                    .where(MaidCandidate.set_id == set_id).order_by(MaidCandidate.slot)).all())   # slot order

    def set_maid_ids(self, set_id: uuid.UUID) -> list[uuid.UUID]:
        return list(self.db.scalars(select(MaidCandidate.maid_id).where(MaidCandidate.set_id == set_id)))   # the set's 4

    def open_candidates(self, set_id: uuid.UUID) -> list[MaidCandidate]:
        return list(self.db.scalars(select(MaidCandidate).where(MaidCandidate.set_id == set_id, MaidCandidate.open)))

    # ---------- the chosen maid ----------
    def player_maid(self, player_maid_id: uuid.UUID, lock: bool = False) -> Optional[PlayerMaid]:
        q = select(PlayerMaid).where(PlayerMaid.id == player_maid_id)   # one chosen maid
        return self.db.scalars(q.with_for_update() if lock else q).first()   # lock: trust changes never lose one

    def active(self, player_id: uuid.UUID) -> Optional[PlayerMaid]:
        return self.db.scalars(select(PlayerMaid).where(PlayerMaid.player_id == player_id, PlayerMaid.is_active)).first()

    def chosen_ids(self, player_id: uuid.UUID) -> set[uuid.UUID]:
        return set(self.db.scalars(select(PlayerMaid.maid_id).where(PlayerMaid.player_id == player_id)))   # ever chosen

    def trust_history(self, player_maid_id: uuid.UUID, limit: int) -> list[MaidTrustEvent]:
        return list(self.db.scalars(select(MaidTrustEvent).where(MaidTrustEvent.player_maid_id == player_maid_id)
                                    .order_by(MaidTrustEvent.at.desc(), MaidTrustEvent.id.desc()).limit(limit)))   # newest first

    # ---------- outfits ----------
    def outfit(self, code: str) -> Optional[Outfit]:
        return self.db.scalars(select(Outfit).where(Outfit.code == code)).first()   # None when missing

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

    def outfits_of(self, player_maid_id: uuid.UUID) -> list[tuple[Outfit, MaidOutfit]]:
        return list(self.db.execute(select(Outfit, MaidOutfit).join(MaidOutfit, MaidOutfit.outfit_id == Outfit.id)
                                    .where(MaidOutfit.player_maid_id == player_maid_id)
                                    .order_by(Outfit.sort, Outfit.code)).all())   # her unlocked outfits

    def owned(self, player_maid_id: uuid.UUID, outfit_id: uuid.UUID) -> Optional[MaidOutfit]:
        return self.db.get(MaidOutfit, (player_maid_id, outfit_id))  # None: still locked

    def grant(self, player_maid_id: uuid.UUID, outfit_id: uuid.UUID) -> None:
        self.db.execute(insert(MaidOutfit).values(player_maid_id=player_maid_id, outfit_id=outfit_id)
                        .on_conflict_do_nothing(index_elements=[MaidOutfit.player_maid_id, MaidOutfit.outfit_id]))   # idempotent

    def wear(self, player_maid_id: uuid.UUID, outfit_id: uuid.UUID) -> None:
        """Only this outfit worn: take the others off first (one-worn index), then put it on; not committed."""
        for mo in self.db.scalars(select(MaidOutfit).where(MaidOutfit.player_maid_id == player_maid_id, MaidOutfit.worn)):
            mo.worn = False                                          # off
        self.db.flush()                                              # free the one-worn index first
        self.owned(player_maid_id, outfit_id).worn = True            # on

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
