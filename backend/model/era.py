"""Eras -> sites -> events (pages and repair costs live on the event row), figures; EraRepo: every DB read and write
of them (0013)."""
import uuid                                                          # ids
from typing import Any, Optional                                     # JSONB columns, nullable columns

from sqlalchemy import Boolean, ForeignKey, Integer, Text, delete, func, select   # column types, queries
from sqlalchemy import text as sql_text                              # server defaults
from sqlalchemy.dialects.postgresql import JSONB, UUID               # Postgres types
from sqlalchemy.exc import IntegrityError                            # unique / FK clashes
from sqlalchemy.orm import Mapped, Session, mapped_column            # typed columns, session

from model.core.base import AuditMixin, Base, IdMixin                # uuid7 id + created_at/updated_at

SCHEMA = "game"                                                      # every game table lives here
J = lambda d: sql_text(f"'{d}'::jsonb")                              # noqa: E731 - JSONB server default
FALSE = sql_text("false")                                            # boolean server default


class Era(IdMixin, AuditMixin, Base):
    __tablename__ = "era"                                            # 時代 (planning only)
    __table_args__ = {"schema": SCHEMA}                              # game.era
    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)   # honnoji_1582
    sid: Mapped[str] = mapped_column(Text, nullable=False, unique=True, server_default=sql_text("sys.new_sid('game.era')"))   # 8 letters (0018)
    no: Mapped[int] = mapped_column(Integer, nullable=False)         # appendix order
    published: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("false"))   # owner 12-04: era publish toggle (admin /eras)
    region: Mapped[str] = mapped_column(Text, nullable=False)        # japan
    region_zh: Mapped[str] = mapped_column(Text, nullable=False, server_default="")   # 日本
    name: Mapped[Any] = mapped_column(JSONB, nullable=False)         # {zh, en}
    years: Mapped[str] = mapped_column(Text, nullable=False, server_default="")   # as written
    summary: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {zh}
    women: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {zh}
    race: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {region, negative, allow: {maid|rift: {key: [uuid]}}} (0016)
    data: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # one whole era of templates/era.json (0025)


class Site(IdMixin, AuditMixin, Base):
    __tablename__ = "site"                                           # 地點
    __table_args__ = {"schema": SCHEMA}                              # game.site
    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)   # 04_atago
    sid: Mapped[str] = mapped_column(Text, nullable=False, unique=True, server_default=sql_text("sys.new_sid('game.site')"))   # 8 letters (0018)
    era_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.era.id", ondelete="RESTRICT"), nullable=False)   # parent
    no: Mapped[int] = mapped_column(Integer, nullable=False)         # 1..10
    name: Mapped[Any] = mapped_column(JSONB, nullable=False)         # {zh, en}
    date: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {calendar, from, to}
    region: Mapped[str] = mapped_column(Text, nullable=False, server_default="")   # thief ethnicity
    summary: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {zh}
    letter: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {zh}
    clue: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {zh}
    boss: Mapped[Optional[Any]] = mapped_column(JSONB)               # as in site.json
    maids: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # star5 / star3_4 / star1_2
    thieves: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # archetypes / outfit_pool
    scene_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.asset.id", ondelete="SET NULL"))   # 場景插圖
    scene_crop: Mapped[Optional[Any]] = mapped_column(JSONB)         # {x, y, w, h}
    live: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)   # drawable


class Event(IdMixin, AuditMixin, Base):
    __tablename__ = "event"                                          # 史實
    __table_args__ = {"schema": SCHEMA}                              # game.event
    site_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.site.id", ondelete="CASCADE"), nullable=False)   # parent
    no: Mapped[int] = mapped_column(Integer, nullable=False)         # 1..5
    sid: Mapped[str] = mapped_column(Text, nullable=False, unique=True, server_default=sql_text("sys.new_sid('game.event')"))   # 8 letters (0018)
    title: Mapped[Any] = mapped_column(JSONB, nullable=False)        # {zh}
    date: Mapped[Optional[str]] = mapped_column(Text)                # 5/27
    altered: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {zh}
    prefer: Mapped[Optional[str]] = mapped_column(Text)              # strength / intelligence / endurance
    repair_lines: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("[]"))   # 5 x {zh}
    repair_costs: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("[]"))   # coins per level
    pages: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("[]"))   # swipe pages
    mission_fee: Mapped[Optional[int]] = mapped_column(Integer)      # 任務經費 (0014: was mission_cost)
    sources: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("[]"))   # [{title, url}]
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)   # 已查證
    risks: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("[]"))   # [{text, character_ids}] (0014: was victims)
    live: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=FALSE)   # playable


class Figure(IdMixin, AuditMixin, Base):
    __tablename__ = "figure"                                         # 主要人物 (real historical people)
    __table_args__ = {"schema": SCHEMA}                              # game.figure
    name: Mapped[Any] = mapped_column(JSONB, nullable=False)         # {zh, en, ja}; id (uuid7) is the identity
    title: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # 身分 {zh}
    historical: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # facts + sources
    design: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # look + prompt
    reference_images: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("[]"))   # [{desc, url}]
    full_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.asset.id", ondelete="SET NULL"))   # full body
    bust_crop: Mapped[Optional[Any]] = mapped_column(JSONB)          # {x, y, w, h}


class Fig(AuditMixin, Base):
    __tablename__ = "fig"                                            # game.fig (0058): one era figure
    __table_args__ = {"schema": SCHEMA}
    id: Mapped[str] = mapped_column(Text, primary_key=True)          # era.json id (12 letters)
    era_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.era.id", ondelete="RESTRICT"), nullable=False)
    data: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # its era.json entry


class Rift(AuditMixin, Base):
    __tablename__ = "rift"                                           # game.rift (0058): one era rift; same columns
    __table_args__ = {"schema": SCHEMA}
    id: Mapped[str] = mapped_column(Text, primary_key=True)          # era.json id (12 letters)
    era_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.era.id", ondelete="RESTRICT"), nullable=False)
    data: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # its era.json entry


class Clash(Exception):
    """A unique code or foreign key refused the write; .what is "duplicate" or "in_use"."""
    def __init__(self, what: str):
        super().__init__(what)                                       # reason only, never row values
        self.what = what                                             # for the controller's message


class EraRepo:
    """Every read and write of game.era, site, event, figure."""

    def random_event(self):
        """(era, site, event) of one Event at random (owner 11-29: the sortie's place until maids are assigned)."""
        q = (select(Era, Site, Event).join(Site, Site.era_id == Era.id).join(Event, Event.site_id == Site.id)
             .order_by(func.random()).limit(1))
        return self.db.execute(q).first()

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def get(self, cls, row_id: uuid.UUID):
        return self.db.get(cls, row_id)                              # None when missing

    def sync_characters(self, era_id, maids: list[dict], figs: list[dict], rifts: list[dict]) -> list[str]:
        """Owner 12-04: an era's characters into game.maid / fig / rift (insert or update data; no commit, no player).
        Returns ids in the DB for this era that the new data no longer has (kept; listed for the owner)."""
        from sqlalchemy.dialects.postgresql import insert            # upsert
        from model.maid import Maid                                  # here: model.maid imports model.era
        for t, rows in ((Fig, figs), (Rift, rifts)):
            for r in rows:
                self.db.execute(insert(t).values(id=r["id"], era_id=era_id, data=r)
                                .on_conflict_do_update(index_elements=["id"], set_={"data": r, "updated_at": func.sys.now_ms()}))
        for m in maids:                                              # {id, kind, figure_id, era_site, era_event, data}
            self.db.execute(insert(Maid).values(status="approved", era_id=era_id, **m)
                            .on_conflict_do_update(index_elements=["id"], set_={"data": m["data"], "updated_at": func.sys.now_ms()}))
        have = {r["id"] for r in maids + figs + rifts}
        old = [i for t in (Maid, Fig, Rift) for i in self.db.scalars(select(t.id).where(t.era_id == era_id))]
        return sorted(set(old) - have)

    def characters(self, era_id, typ: str) -> list[tuple[str, str, dict]]:
        """(id, column, data) of one era's characters of one type (owner 12-04 team filter); era_id None = non-era maids."""
        from model.maid import Maid                                  # here: model.maid imports model.era
        if era_id is None:
            return [(m.id, "maid_id", m.data) for m in self.db.scalars(select(Maid).where(Maid.era_id.is_(None)))]
        if typ in ("fig", "rift"):
            t = Fig if typ == "fig" else Rift
            q = select(t).where(t.era_id == era_id)
            if typ == "fig":
                q = q.where(t.id.not_in(select(Maid.id)))            # figures that are not fig-maids
            return [(x.id, f"{typ}_id", x.data) for x in self.db.scalars(q)]
        kind = {"fig_maid": "famous", "reg_maid": "commoner", "era_maid": "persona"}[typ]
        return [(m.id, "maid_id", m.data) for m in self.db.scalars(select(Maid).where(Maid.era_id == era_id, Maid.kind == kind))]

    def character_of(self, code: str) -> dict:
        """Which character a picture shows (0058): {"maid_id" | "fig_id" | "rift_id": code}; {} = in no table."""
        from model.maid import Maid                                  # here: model.maid imports model.era
        for col, t in (("maid_id", Maid), ("fig_id", Fig), ("rift_id", Rift)):
            if self.db.get(t, code) is not None:
                return {col: code}
        return {}

    def by_code(self, cls, code: str):
        return self.db.scalars(select(cls).where(cls.code == code)).first()   # None when missing

    def save(self, row) -> Any:
        """Insert or update one row and commit; Clash("duplicate") on a taken code / number."""
        self.db.add(row)                                             # new or changed
        try:
            self.db.commit()                                         # one row per call
        except IntegrityError as e:
            self.db.rollback()                                       # session usable again
            raise Clash("duplicate") from e                          # code / (parent, no) taken
        self.db.refresh(row)                                         # server defaults
        return row                                                   # what the DB holds

    def remove(self, row) -> None:
        """Delete one row (children cascade); Clash("in_use") when a RESTRICT FK refuses."""
        self.db.delete(row)                                          # mark
        try:
            self.db.commit()                                         # gone
        except IntegrityError as e:
            self.db.rollback()                                       # session usable again
            raise Clash("in_use") from e                             # e.g. an era that still has sites

    def eras(self) -> list[Era]:
        return list(self.db.scalars(select(Era).order_by(Era.no)))   # appendix order

    def set_published(self, code: str, on: bool) -> Optional[Era]:
        """Owner 12-04: turn one era's publish toggle on / off; None when there is no such era."""
        e = self.db.scalars(select(Era).where(Era.code == code)).first()   # the era row
        if e is None:                                                # unknown code
            return None
        e.published = on                                             # the toggle
        self.db.commit()                                             # saved
        return e

    def published_codes(self) -> list[str]:
        """Owner 12-04: codes of the published eras (the first-login maid grant draws from these)."""
        return list(self.db.scalars(select(Era.code).where(Era.published).order_by(Era.no)))   # appendix order

    def sites(self, era_id: Optional[uuid.UUID] = None) -> list[Site]:
        q = select(Site).order_by(Site.no)                           # in era order
        if era_id is not None:                                       # one era only
            q = q.where(Site.era_id == era_id)
        return list(self.db.scalars(q))                              # rows

    def events(self, site_id: uuid.UUID) -> list[Event]:
        return list(self.db.scalars(select(Event).where(Event.site_id == site_id).order_by(Event.no)))   # 1..5

    def event_by_no(self, site_id: uuid.UUID, no: int) -> Optional[Event]:
        return self.db.scalars(select(Event).where(Event.site_id == site_id, Event.no == no)).first()   # one event

    def site_by_sid(self, era_id: uuid.UUID, sid: str) -> Optional[Site]:
        """The era's site with this 8-letter sid; None when missing."""
        return self.db.scalars(select(Site).where(Site.sid == sid, Site.era_id == era_id)).first()   # sid is unique; era_id keeps it in this era

    def event_by_sid(self, era_id: uuid.UUID, sid: str) -> Optional[Event]:
        """The era's Event with this 8-letter sid; None when missing."""
        return self.db.scalars(select(Event).join(Site, Site.id == Event.site_id)   # an Event knows its era through its site
                               .where(Event.sid == sid, Site.era_id == era_id)).first()   # only this era's Event

    def site_in_era(self, era_id: uuid.UUID, code: str) -> Optional[Site]:
        """The era's site with this code (era.json maids.list "site"); None when missing."""
        return self.db.scalars(select(Site).where(Site.code == code, Site.era_id == era_id)).first()   # code within this era

    def event_counts(self) -> dict:
        """site_id -> (all, live) event counts, for the site list."""
        rows = self.db.execute(select(Event.site_id, func.count(), func.count().filter(Event.live))
                               .group_by(Event.site_id)).all()       # one row per site
        return {r[0]: (r[1], r[2]) for r in rows}                    # id -> (n, live)

    def figures(self) -> list[Figure]:
        return list(self.db.scalars(select(Figure).order_by(Figure.created_at)))   # oldest first

    def events_with_figure(self, figure_id: uuid.UUID) -> list[tuple[Site, Event]]:
        """(site, event) pairs whose pages show this figure (出場的史實)."""
        q = (select(Site, Event).join(Event, Event.site_id == Site.id)
             .where(Event.pages.contains([{"figure_ids": [str(figure_id)]}])))   # JSONB @> [{"figure_ids": ["<uuid>"]}]
        return list(self.db.execute(q).all())                        # unordered

    def drop_events_after(self, site_id: uuid.UUID, keep: int) -> None:
        """Delete events numbered above `keep` (an import with fewer events)."""
        self.db.execute(delete(Event).where(Event.site_id == site_id, Event.no > keep))   # pages cascade
        self.db.commit()                                             # done
