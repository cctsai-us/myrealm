"""Saved economy simulations (owner 12-01): a name, the parameters (with a copy of the scenarios) and the results.

Revision ID: 0041
Revises: 0040
"""
from alembic import op                                               # DDL

revision, down_revision = "0041", "0040"                             # after the maid place
branch_labels = depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE game.econ_run (
          id         uuid PRIMARY KEY,
          name       text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 100),   -- what the owner calls it
          params     jsonb NOT NULL,                                 -- wages, unpaid days, win rates, days, runs, slot mode, scenarios
          results    jsonb NOT NULL,                                 -- the table + every day's mean / band (the charts)
          created_at bigint NOT NULL DEFAULT (extract(epoch from now()) * 1000)::bigint)""")
    op.execute("CREATE INDEX ix_econ_run_created_at ON game.econ_run (created_at DESC)")   # newest first


def downgrade() -> None:
    op.execute("DROP TABLE game.econ_run")
