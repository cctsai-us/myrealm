"""Players: created on first sign-in (MINI App or LINE chat), name and last_seen refreshed afterwards."""
from sqlalchemy.dialects.postgresql import insert                    # INSERT ... ON CONFLICT
from sqlalchemy.orm import Session                                   # DB session
from uuid_utils.compat import uuid7                                  # time-ordered ids, as yoii

from helper.time import now_ms                                       # unix ms, as yoii
from model.player import Player


def sign_in(db: Session, line_user_id: str, name: str | None) -> Player:
    """Create or refresh the player in one statement, so two first requests at once never collide (was a 500)."""
    now = now_ms()                                                   # one timestamp for both paths
    stmt = insert(Player).values(id=uuid7(), line_user_id=line_user_id, display_name=name, last_seen_at=now)
    stmt = stmt.on_conflict_do_update(                               # already there: refresh name + last_seen
        index_elements=[Player.line_user_id],
        set_={"last_seen_at": now, "updated_at": now, **({"display_name": name} if name else {})})
    pid = db.execute(stmt.returning(Player.id)).scalar_one()         # race-free
    db.commit()                                                      # controller commits, as yoii
    p = db.get(Player, pid)
    db.refresh(p)                                                    # read back DB values (created_at)
    return p


def view(p: Player) -> dict:
    return {"id": str(p.id), "display_name": p.display_name, "created_at": p.created_at}   # what the page shows
