"""商城 (owner 12-03): game.shop_item = what is sold; game.pay_order = one real-money order (綠界).

Revision ID: 0051
Revises: 0050
"""
from alembic import op                                               # DDL

revision, down_revision = "0051", "0050"                             # after 0050_image_check_deleted
branch_labels = depends_on = None                                    # no branches


def upgrade() -> None:
    op.execute("""
        CREATE TABLE game.shop_item (
          id uuid NOT NULL,                                          -- uuid7 from the app
          name jsonb NOT NULL,                                       -- {en, ja, zh_tw, zh_cn}
          image text,                                                -- asset id from myrealm_game; empty until then
          prices jsonb,                                              -- real money: {"TWD": 500, "USD": 499}; minor units (setting shop_currencies)
          price_kind text,                                           -- or paid with a point kind in the game (gem) ...
          price_amount integer,                                      -- ... this many
          gives jsonb NOT NULL,                                      -- [{"kind": "gem", "amount": 100}]
          active boolean NOT NULL DEFAULT true,                      -- on sale
          sort integer NOT NULL DEFAULT 0,                           -- list order
          note text,                                                 -- admin note (e.g. 假設)
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_shop_item PRIMARY KEY (id),
          CONSTRAINT fk_shop_item_price_kind_point_kind FOREIGN KEY (price_kind) REFERENCES game.point_kind (key),
          CONSTRAINT ck_shop_item_price CHECK ((prices IS NOT NULL) <> (price_kind IS NOT NULL)),   -- one way to pay
          CONSTRAINT ck_shop_item_amount CHECK ((price_kind IS NULL) = (price_amount IS NULL)
                                                AND (price_amount IS NULL OR price_amount > 0))
        )""")
    op.execute("""
        CREATE TABLE game.pay_order (
          id uuid NOT NULL,                                          -- uuid7 from the app; the gateway's order no. comes from it
          player_id uuid NOT NULL,                                   -- the buyer (a person; NPCs never buy)
          item_id uuid NOT NULL,                                     -- what was bought
          item_snapshot jsonb NOT NULL,                              -- name, prices, gives at order time (later edits never change it)
          currency text NOT NULL,                                    -- TWD / JPY / USD (setting shop_currencies)
          amount integer NOT NULL,                                   -- what the player pays, minor units of `currency`
          status text NOT NULL DEFAULT 'created',                    -- created -> paid / failed; paid -> refunded
          trade_no text,                                             -- the gateway's trade no., from its notice
          paid_at bigint, failed_at bigint, refunded_at bigint,      -- when each step happened (unix ms)
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_pay_order PRIMARY KEY (id),
          CONSTRAINT fk_pay_order_player_id_player FOREIGN KEY (player_id) REFERENCES game.player (id),   -- no cascade: money records stay
          CONSTRAINT fk_pay_order_item_id_shop_item FOREIGN KEY (item_id) REFERENCES game.shop_item (id),
          CONSTRAINT ck_pay_order_status CHECK (status IN ('created', 'paid', 'failed', 'refunded')),
          CONSTRAINT ck_pay_order_currency CHECK (currency ~ '^[A-Z]{3}$'),   -- ISO 4217 code
          CONSTRAINT ck_pay_order_amount CHECK (amount > 0),
          CONSTRAINT uq_pay_order_trade_no UNIQUE (trade_no)         -- one gateway payment, one order
        )""")
    op.execute("CREATE INDEX ix_pay_order_status_created ON game.pay_order (status, created_at DESC)")   # 帳務 list + filter
    op.execute("CREATE INDEX ix_pay_order_player ON game.pay_order (player_id)")   # one player's orders


def downgrade() -> None:
    op.execute("DROP TABLE game.pay_order")                          # first: it points at shop_item
    op.execute("DROP TABLE game.shop_item")
