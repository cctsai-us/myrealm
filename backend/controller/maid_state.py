"""A maid's stamina over time (owner 12-01): every player's maid has her own four stats (game.player_maid.data.stats,
key (player_id, maid_id), 0055). Stamina is spent by fights and raids (the algorithm's result) and comes back by itself:
setting stamina_regen_per_hour, up to setting stamina_max. data.stamina_at = when stats.stamina was last written.
Every read / write: MaidRepo (no sqlalchemy here)."""
import uuid                                                          # ids

from controller import setting                                       # regen rate, the top of the bar
from helper.errors import AppError                                   # 4xx
from helper.time import now_ms                                       # clocks
from model.maid import MaidRepo                                      # game.maid


def stamina(db, player_id: uuid.UUID, maid_id: str) -> int:
    """Her stamina now in this player's game: the stored value + what came back since stamina_at, up to stamina_max."""
    pm = MaidRepo(db).mine(player_id, maid_id)                       # this player's version of her
    if pm is None:
        raise AppError(404, "maid.not_found", "沒有這位女僕")
    return _now_value(db, pm.data or {})


def _now_value(db, d: dict) -> int:
    st = d.get("stats") or {}
    top = int(setting.get(db, "stamina_max"))
    base, at = int(st.get("stamina") or 0), d.get("stamina_at")
    if at is None or base >= top:
        return min(base, top)                                        # never written by a fight: as stored
    back = int((now_ms() - int(at)) / 3_600_000 * float(setting.get(db, "stamina_regen_per_hour", 0) or 0))   # unset: no regen yet
    return min(top, base + back)


def set_stamina(db, player_id: uuid.UUID, maid_id: str, value: int) -> int:
    """After a fight or a raid: her stamina in this player's game becomes `value`, the clock restarts."""
    r = MaidRepo(db)
    pm = r.mine(player_id, maid_id)                                  # this player's version of her
    if pm is None:
        raise AppError(404, "maid.not_found", "沒有這位女僕")
    v = max(0, int(round(value)))
    r.save_stats(pm, {**((pm.data or {}).get("stats") or {}), "stamina": v}, now_ms())   # only stats + stamina_at change
    return v


def apply_change(db, player_id: uuid.UUID, maid_id: str, change: dict) -> uuid.UUID | None:
    """After a game (owner 12-02): her four stats move by `change` ({stat: +/-}, from battle_rules.stat_formula =
    after - before), from what she has NOW (stamina with its regen), each kept within 0..her level's max. A change,
    not the stored after-values, so a class or another fight in between is not overwritten. Returns her player's id
    (for the live push); None: she is gone."""
    r = MaidRepo(db)
    pm = r.mine(player_id, maid_id, lock=True)                       # this player's version of her; no double change
    if pm is None:
        return None
    d = pm.data or {}
    lv = str(int(d.get("level") or 1))
    ranges, top = setting.get(db, "level_stat_ranges")["stats"], int(setting.get(db, "stamina_max"))
    st = {**(d.get("stats") or {}), "stamina": _now_value(db, d)}    # stamina as it is now
    for k, c in change.items():
        hi = ranges[k][lv][1] if k in ranges and lv in ranges[k] else top   # her level's cap (stamina: stamina_max)
        st[k] = max(0, min(int(hi), int(round(float(st.get(k) or 0) + float(c)))))
    r.save_stats(pm, st, now_ms())                                   # committed; the stamina clock restarts
    return pm.player_id
