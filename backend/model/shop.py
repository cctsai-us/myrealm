"""商城 (owner 12-03): items for sale and real-money orders. The only place with their queries and commits."""
import uuid                                                          # ids
from typing import Any, Optional                                     # JSONB, nullable

from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, Integer, Text, func, select   # columns, queries
from sqlalchemy.dialects.postgresql import JSONB, UUID               # Postgres types
from sqlalchemy.orm import Mapped, Session, mapped_column

from model.core.base import AuditMixin, Base, IdMixin               # id (uuid7), created_at / updated_at

SCHEMA = "game"


class ShopItem(IdMixin, AuditMixin, Base):
    """One thing for sale: real money (prices by currency) or a point kind (price_kind + price_amount); gives point kinds."""
    __tablename__ = "shop_item"
    __table_args__ = {"schema": SCHEMA}
    name: Mapped[dict] = mapped_column(JSONB, nullable=False)        # {en, ja, zh_tw, zh_cn}
    description: Mapped[Optional[dict]] = mapped_column(JSONB(none_as_null=True))   # {en, ja, zh_tw, zh_cn}; None = no text
    image: Mapped[Optional[str]] = mapped_column(Text)               # asset id (myrealm_game)
    prices: Mapped[Optional[dict]] = mapped_column(JSONB(none_as_null=True))   # {"TWD": 500, ...}, minor units; None = SQL NULL (ck_shop_item_price)
    price_kind: Mapped[Optional[str]] = mapped_column(Text, ForeignKey("game.point_kind.key"))   # e.g. gem
    price_amount: Mapped[Optional[int]] = mapped_column(Integer)     # how many of price_kind
    gives: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)   # [{"kind", "amount"}]
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")   # on sale
    sort: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")         # list order
    note: Mapped[Optional[str]] = mapped_column(Text)                # admin note


class PayOrder(IdMixin, AuditMixin, Base):
    """One real-money order; item_snapshot keeps what was sold at that moment."""
    __tablename__ = "pay_order"
    __table_args__ = (Index("ix_pay_order_status_created", "status", "created_at"),
                      Index("ix_pay_order_player", "player_id"), {"schema": SCHEMA})
    player_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.player.id"), nullable=False)
    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("game.shop_item.id"), nullable=False)
    item_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)   # name, prices, gives then
    currency: Mapped[str] = mapped_column(Text, nullable=False)      # TWD / JPY / USD
    amount: Mapped[int] = mapped_column(Integer, nullable=False)     # minor units of currency
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="created")   # created/paid/failed/refunded
    trade_no: Mapped[Optional[str]] = mapped_column(Text, unique=True)   # the gateway's trade no.
    paid_at: Mapped[Optional[int]] = mapped_column(BigInteger)       # unix ms
    failed_at: Mapped[Optional[int]] = mapped_column(BigInteger)     # unix ms
    refunded_at: Mapped[Optional[int]] = mapped_column(BigInteger)   # unix ms


class ShopRepo:
    """Shop items and real-money orders: every query and commit."""

    def __init__(self, db: Session):
        self.db = db                                                 # the request's session

    def items(self, active_only: bool = False) -> list[ShopItem]:
        """Every item in list order (sort, then oldest first); active_only = on sale only (the game's shop)."""
        q = select(ShopItem).order_by(ShopItem.sort, ShopItem.created_at)
        if active_only:
            q = q.where(ShopItem.active.is_(True))                   # hidden items never reach players
        return list(self.db.scalars(q))

    def item(self, item_id: uuid.UUID) -> Optional[ShopItem]:
        return self.db.get(ShopItem, item_id)                        # None when missing

    def add(self, row: ShopItem) -> ShopItem:
        self.db.add(row)                                             # new item, written by commit()
        return row

    def orders(self, status: Optional[str], limit: int, offset: int) -> list[PayOrder]:
        """Newest first; status None = every status (帳務 page)."""
        q = select(PayOrder).order_by(PayOrder.created_at.desc()).limit(limit).offset(offset)
        if status:
            q = q.where(PayOrder.status == status)                   # one status (filter)
        return list(self.db.scalars(q))

    def order_counts(self) -> dict[str, int]:
        """{status: how many} for the filter buttons."""
        return dict(self.db.execute(select(PayOrder.status, func.count()).group_by(PayOrder.status)).all())

    def commit(self) -> None:
        self.db.commit()                                             # write this request's changes

    def refresh(self, row) -> None:
        self.db.refresh(row)                                         # read back what the DB holds (updated_at, defaults)
