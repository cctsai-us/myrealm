"""Archived 2026-11-28 (owner: ARCHIVE IT): the chosen maid and her trust, from backend/controller/maid.py lines 290-356.
Not imported by anything; kept for reference. Tables moved to schema archive by migration 0022."""


# ---------- the chosen maid ----------

def active(db, player_id: uuid.UUID) -> PlayerMaid | None:
    return MaidRepo(db).active(player_id)


def mine(db, p: Player) -> PlayerMaid:
    player.get(db, p.id, active=True)                                # a valid player: exists and active
    pm = active(db, p.id)
    if pm is None:
        raise AppError(404, "maid.not_chosen", "還沒有選女僕")
    return pm


def view(db, pm: PlayerMaid) -> dict:
    m = MaidRepo(db).get(pm.maid_id)
    rows = MaidRepo(db).outfits_of(pm.id)                            # (outfit, unlocked row), by sort
    return {"id": str(pm.id), "name": pm.name, "chosen_at": pm.chosen_at, "trust": pm.trust,
            "maid": maid_view(db, m),
            "outfits": [{"code": o.code, "name": o.name, "description": o.description, "worn": mo.worn,
                         "unlocked_at": mo.unlocked_at} for o, mo in rows]}


def chat_persona(db, player_id: uuid.UUID) -> dict | None:
    """What the LINE chat needs: name, role, personality, about. None until a maid is chosen."""
    pm = active(db, player_id)
    if pm is None:
        return None
    m = MaidRepo(db).get(pm.maid_id)
    return {"name": pm.name, "role": m.profile["role"], "personality": m.personality, "about": m.about,
            "trust": pm.trust}


def get_player_maid(db, player_maid_id: uuid.UUID, player_id: uuid.UUID | None) -> PlayerMaid:   # None: the super player
    p = player.get(db, player_id, active=True)                       # a valid player
    pm = MaidRepo(db).player_maid(player_maid_id)
    if pm is None or pm.player_id != p.id:                           # only this player's maid
        raise AppError(404, "maid.not_found", "沒有這位女僕")
    return pm


def adjust_trust(db, player_maid_id: uuid.UUID, delta: int, reason: str, player_id: uuid.UUID | None = None) -> dict:
    """Change trust (never below 0) and log it; the row is locked so two changes never lose one."""
    if delta == 0 or not 1 <= len(reason or "") <= 200:
        raise AppError(400, "maid.bad_trust", "delta 不可為 0，reason 必須是 1 到 200 字")
    r = MaidRepo(db)                                                 # every read and write through the Repo
    p = player.get(db, player_id, active=True)                       # a valid player (None: the super player)
    pm = r.player_maid(player_maid_id, lock=True)                    # locked: two changes never lose one
    if pm is None or pm.player_id != p.id:                           # only this player's maid
        raise AppError(404, "maid.not_found", "沒有這位女僕")
    pm.trust = max(0, pm.trust + delta)
    r.add(MaidTrustEvent(id=uuid7(), player_maid_id=pm.id, delta=delta, trust_after=pm.trust, reason=reason, at=now_ms()))
    r.commit()
    return {"trust": pm.trust}


def trust_history(db, player_maid_id: uuid.UUID, limit: int = 50) -> list[dict]:
    rows = MaidRepo(db).trust_history(player_maid_id, limit)         # newest first
    return [{"delta": r.delta, "trust_after": r.trust_after, "reason": r.reason, "at": r.at} for r in rows]


# ---------- outfits ----------

OUTFIT_FIELDS = ("name", "description", "archetype", "reference_path", "active", "sort")

