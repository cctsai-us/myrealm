"""Declarative base and mixins (yoii model/core/base.py without the tenant parts)."""
import uuid                                                          # id type

from sqlalchemy import BigInteger, MetaData, func, text              # column types, server defaults
from sqlalchemy.dialects.postgresql import UUID                      # native uuid column
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column    # typed ORM
from uuid_utils.compat import uuid7                                  # time-ordered ids, as yoii

NAMING_CONVENTION = {                                                # stable constraint names for migrations
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

NOW_MS = text("sys.now_ms()")                                        # created by migration 0001


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class IdMixin:
    id: Mapped[uuid.UUID] = mapped_column(                           # uuid7 made by the app
        UUID(as_uuid=True), primary_key=True, default=uuid7, sort_order=-20
    )


class AuditMixin:
    """Timestamps only (no created_by/updated_by yet: players sign themselves in)."""
    created_at: Mapped[int] = mapped_column(                         # unix ms, set by the DB
        BigInteger, server_default=NOW_MS, nullable=False, sort_order=100
    )
    updated_at: Mapped[int] = mapped_column(                         # unix ms, refreshed on every UPDATE
        BigInteger, server_default=NOW_MS, onupdate=func.sys.now_ms(), nullable=False, sort_order=101
    )
