"""A maid's stamina over time (owner 12-01): every player's maid has her own four stats (game.player_maid.data.stats,
key (player_id, maid_id), 0055). Stamina is spent by fights and raids (the algorithm's result) and comes back by itself:
setting stamina_regen (owner 12-05: {"full_minutes": formula of M T Lv}, e.g. "(M - T) / M * Lv * 60" = minutes from
her last write until full, at an even pace), up to setting stamina_max. data.stamina_at = when stats.stamina was last written.
Every read / write: MaidRepo (no sqlalchemy here)."""
import uuid                                                          # ids

from controller import maid_log, setting                             # 女僕履歷 (owner 12-05); regen rate, the top of the bar
from helper import formula                                           # the admin formula tool (check / evaluate)
from helper.errors import AppError                                   # 4xx
from helper.time import now_ms                                       # clocks
from model.maid import MaidRepo                                      # game.maid


def stamina(db, player_id: uuid.UUID, maid_id: str) -> int:
    """Her stamina now in this player's game: the stored value + what came back since stamina_at, up to stamina_max."""
    pm = MaidRepo(db).mine(player_id, maid_id)                       # this player's version of her
    if pm is None:
        raise AppError(404, "maid.not_found", "沒有這位女僕")
    return _now_value(db, pm.data or {})


REGEN_NAMES = {"M", "T", "Lv"}                                      # M = stamina_max, T = stamina at the last write, Lv = her level


def check_regen(value) -> None:
    """400 unless stamina_regen is {"full_minutes": a formula of M T Lv} (setting PUT)."""
    if not isinstance(value, dict) or set(value) != {"full_minutes"}:
        raise AppError(400, "stamina_regen.keys", "stamina_regen 只能有 full_minutes")
    formula.check(value["full_minutes"], REGEN_NAMES)                # bad formula: refused, never stored


def full_minutes(rule: dict | None, M: float, T: float, Lv: int) -> float | None:
    """Minutes from the last write until she is full; None = no rule set (no regen)."""
    expr = (rule or {}).get("full_minutes")
    return formula.evaluate(expr, {"M": float(M), "T": float(T), "Lv": float(Lv)}) if expr else None


def regen_value(rule: dict | None, M: float, T: float, Lv: int, elapsed_ms: float) -> float:
    """Her stamina after elapsed_ms: T + (M - T) x the share of full_minutes gone, at most M. Pure (SIM uses it too)."""
    if T >= M:
        return float(M)
    full = full_minutes(rule, M, T, Lv)
    if full is None:
        return float(T)                                              # unset: never back
    if full <= 0:
        return float(M)                                              # the formula says: full at once
    return T + (M - T) * min(1.0, max(0.0, elapsed_ms) / (full * 60_000))


def regen_table(db, expr: str) -> dict:
    """角色屬性 page (owner 12-05): minutes until full for each level (level_stat_ranges) at stamina 0 and M/2, by a
    formula being typed (checked first; 400 when bad) — the same full_minutes() the game uses. Nothing stored."""
    formula.check(expr, REGEN_NAMES)
    M = float(setting.get(db, "stamina_max"))
    lvs = sorted(setting.get(db, "level_stat_ranges")["stats"]["strength"], key=int)   # the levels the ranges define
    ts = [M * k / 10 for k in range(10)]                             # owner 12-05: every 10 % of the bar, 0 .. 90 %
    out = []
    for l in lvs:
        mins = [round(full_minutes({"full_minutes": expr}, M, t, int(l)), 1) for t in ts]
        per_h = round((M - ts[0]) / mins[0] * 60, 2) if mins[0] > 0 else None   # stamina back per hour from an empty bar
        out.append({"lv": int(l), "minutes": mins, "per_hour": per_h})
    return {"M": M, "T": ts, "rows": out}


def _now_value(db, d: dict) -> int:
    st = d.get("stats") or {}
    top = int(setting.get(db, "stamina_max"))
    base, at = int(st.get("stamina") or 0), d.get("stamina_at")
    if at is None or base >= top:
        return min(base, top)                                        # never written by a fight: as stored
    lv = int(d.get("level") or 1)
    return min(top, int(regen_value(setting.get(db, "stamina_regen", None), top, base, lv, now_ms() - int(at))))


def set_stamina(db, player_id: uuid.UUID, maid_id: str, value: int) -> int:
    """After a fight or a raid: her stamina in this player's game becomes `value`, the clock restarts."""
    r = MaidRepo(db)
    pm = r.mine(player_id, maid_id)                                  # this player's version of her
    if pm is None:
        raise AppError(404, "maid.not_found", "沒有這位女僕")
    v = max(0, int(round(value)))
    r.save_stats(pm, {**((pm.data or {}).get("stats") or {}), "stamina": v}, now_ms())   # only stats + stamina_at change
    return v


def apply_change(db, player_id: uuid.UUID, maid_id: str, change: dict, kind: str | None = None, data: dict | None = None,
                 ref: uuid.UUID | None = None) -> uuid.UUID | None:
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
    base = int((d.get("stats") or {}).get("stamina") or 0)
    if st["stamina"] > base:                                         # owner 12-05: what came back since the last write
        lv, top0 = int(d.get("level") or 1), int(setting.get(db, "stamina_max"))
        maid_log.record(db, pm, "regen", {"stat": "stamina", "delta": st["stamina"] - base, "since": d.get("stamina_at"), "lv": lv,
                                          "full_minutes": full_minutes(setting.get(db, "stamina_regen", None), top0, base, lv)},
                        before=maid_log.snap(d), after=maid_log.snap({**d, "stats": st}))
    before = maid_log.snap({**d, "stats": dict(st)})                 # her values now (regen included)
    for k, c in change.items():
        hi = ranges[k][lv][1] if k in ranges and lv in ranges[k] else top   # her level's cap (stamina: stamina_max)
        st[k] = max(0, min(int(hi), int(round(float(st.get(k) or 0) + float(c)))))
    if kind:                                                         # owner 12-05: 女僕履歷 — the change, in the same commit
        maid_log.record(db, pm, kind, {**(data or {}), "change": change}, before=before, after=maid_log.snap({**d, "stats": st}), ref=ref)
    r.save_stats(pm, st, now_ms())                                   # committed; the stamina clock restarts
    return pm.player_id
