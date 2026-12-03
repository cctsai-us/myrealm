"""A maid's stamina over time (owner 12-01): every maid has her own four stats (game.maid.data.stats, one row per
player's maid). Stamina is spent by fights and raids (the algorithm's result) and comes back by itself:
setting stamina_regen_per_hour, up to setting stamina_max. data.stamina_at = when stats.stamina was last written.
Every read / write: MaidRepo (no sqlalchemy here)."""
import uuid                                                          # ids

from controller import setting                                       # regen rate, the top of the bar
from helper.errors import AppError                                   # 4xx
from helper.time import now_ms                                       # clocks
from model.maid import MaidRepo                                      # game.maid


def stamina(db, maid_id: uuid.UUID) -> int:
    """Her stamina now: the stored value + what came back since stamina_at, up to stamina_max."""
    m = MaidRepo(db).get(maid_id)
    if m is None:
        raise AppError(404, "maid.not_found", "沒有這位女僕")
    return _now_value(db, m.data or {})


def _now_value(db, d: dict) -> int:
    st = d.get("stats") or {}
    top = int(setting.get(db, "stamina_max"))
    base, at = int(st.get("stamina") or 0), d.get("stamina_at")
    if at is None or base >= top:
        return min(base, top)                                        # never written by a fight: as stored
    back = int((now_ms() - int(at)) / 3_600_000 * float(setting.get(db, "stamina_regen_per_hour", 0) or 0))   # unset: no regen yet
    return min(top, base + back)


def set_stamina(db, maid_id: uuid.UUID, value: int) -> int:
    """After a fight or a raid: her stamina becomes `value` (the algorithm's result), the clock restarts."""
    r = MaidRepo(db)
    m = r.get(maid_id)
    if m is None:
        raise AppError(404, "maid.not_found", "沒有這位女僕")
    v = max(0, int(round(value)))
    r.save_stats(m, {**(m.data.get("stats") or {}), "stamina": v}, now_ms())   # only stats + stamina_at change
    return v


def apply_change(db, maid_id: uuid.UUID, change: dict) -> uuid.UUID | None:
    """After a game (owner 12-02): her four stats move by `change` ({stat: +/-}, from battle_rules.stat_formula =
    after - before), from what she has NOW (stamina with its regen), each kept within 0..her level's max. A change,
    not the stored after-values, so a class or another fight in between is not overwritten. Returns her player's id
    (for the live push); None: she is gone."""
    r = MaidRepo(db)
    m = r.lock(maid_id)                                              # no double change
    if m is None:
        return None
    d = m.data or {}
    lv = str(int(d.get("level") or 1))
    ranges, top = setting.get(db, "level_stat_ranges")["stats"], int(setting.get(db, "stamina_max"))
    st = {**(d.get("stats") or {}), "stamina": _now_value(db, d)}    # stamina as it is now
    for k, c in change.items():
        hi = ranges[k][lv][1] if k in ranges and lv in ranges[k] else top   # her level's cap (stamina: stamina_max)
        st[k] = max(0, min(int(hi), int(round(float(st.get(k) or 0) + float(c)))))
    r.save_stats(m, st, now_ms())                                    # committed; the stamina clock restarts
    return m.player_id
