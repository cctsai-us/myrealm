"""Importing this package registers every table on Base.metadata (alembic env.py uses it)."""
from model.core.base import Base                                     # the one metadata
from model import asset, chat, maid, mansion, pbl, player  # noqa: F401,E402  # register game.* tables (member merged into player)

SCHEMAS = ("sys", "game")                                            # schemas alembic manages

__all__ = ["Base", "SCHEMAS"]                                        # what other modules import from here
