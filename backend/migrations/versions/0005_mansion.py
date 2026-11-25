"""Mansions: one per player, rolled with script/personas/gen_personas.py roll_mansion (name + number, destination and
era, style, attributes, rooms, floor plan with rects), and the lock state of every floor-plan cell per mansion.

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-22
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE game.mansion (
          id uuid NOT NULL,
          player_id uuid NOT NULL,
          seed bigint NOT NULL,                                      -- roll_mansion seed
          full_name text NOT NULL,                                   -- 名稱・編號, unique in the whole game
          name text NOT NULL,
          number text NOT NULL,                                      -- 000-999
          destination_id text NOT NULL,                              -- mansion_traits.json destinations[].id
          style_id text NOT NULL,                                    -- mansion_traits.json styles key
          coastal boolean NOT NULL,
          traits_version integer NOT NULL,                           -- mansion_traits.json version used
          detail jsonb NOT NULL,                                     -- the whole roll except rooms / floor plan
          rooms jsonb NOT NULL,                                      -- the 12 rooms with effects
          floor_plan jsonb NOT NULL,                                 -- floors -> cells with slot, room, rect
          created_at bigint NOT NULL DEFAULT sys.now_ms(),
          updated_at bigint NOT NULL DEFAULT sys.now_ms(),
          CONSTRAINT pk_mansion PRIMARY KEY (id),
          CONSTRAINT fk_mansion_player_id_player FOREIGN KEY (player_id) REFERENCES game.player (id) ON DELETE CASCADE,
          CONSTRAINT uq_mansion_player_id UNIQUE (player_id),
          CONSTRAINT uq_mansion_full_name UNIQUE (full_name),
          CONSTRAINT ck_mansion_number CHECK (number ~ '^[0-9]{3}$')
        )
        """
    )
    op.execute(
        """
        CREATE TABLE game.mansion_room (
          mansion_id uuid NOT NULL,
          room text NOT NULL,                                        -- room id (hall, kitchen, stairs ...)
          floor text NOT NULL,                                       -- 1F, 2F
          slot text NOT NULL,                                        -- layout slot id, e.g. 1F_left_top
          zh text NOT NULL,                                          -- room name shown in the app
          state text NOT NULL DEFAULT 'locked',                      -- locked, unlocked
          unlocked_at bigint,
          CONSTRAINT pk_mansion_room PRIMARY KEY (mansion_id, room),
          CONSTRAINT fk_mansion_room_mansion_id_mansion FOREIGN KEY (mansion_id) REFERENCES game.mansion (id) ON DELETE CASCADE,
          CONSTRAINT uq_mansion_room_mansion_id_slot UNIQUE (mansion_id, slot),
          CONSTRAINT ck_mansion_room_state CHECK (state IN ('locked', 'unlocked'))
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE game.mansion_room")
    op.execute("DROP TABLE game.mansion")
