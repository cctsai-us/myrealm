"""女僕履歷 (owner 12-05): everything that happens to a player's maid is written here, one row each, in the same commit
as the change itself. The running totals (player_maid.data.tally) are kept in step so the game can read them at once
to decide recovery and advancement (rules: later, by the owner). Every read / write: MaidLogRepo / MaidRepo."""
import uuid                                                          # ids

from uuid_utils.compat import uuid7                                  # row ids (time ordered)

from helper.time import now_ms                                       # when
from model.maid import MaidRepo                                      # her player_maid row
from model.maid_log import MaidLog, MaidLogRepo                      # the history

STATS = ("strength", "intelligence", "endurance", "stamina")         # her four stats
KINDS = ("joined", "sortie", "sortie_result", "raid", "raid_result", "attacked", "class_start", "class_skip", "class_done", "level_up",
         "wage_paid", "wage_unpaid", "debt_paid", "left", "regen")                # every kind written (the admin filter shows these)
SUMS = {"sortie": ("fee",), "raid": ("fee",), "raid_result": ("stolen",), "class_start": ("fee", "hours"),
        "class_skip": ("gems",), "class_done": ("points",), "wage_paid": ("amount", "bonus"), "wage_unpaid": ("owed",), "debt_paid": ("amount",), "regen": ("delta",)}   # numbers added up per kind (tally.sum)


def snap(data: dict | None) -> dict:
    """Her level + four stats as stored (a stats_before / stats_after)."""
    st = (data or {}).get("stats") or {}
    return {"level": int((data or {}).get("level") or 1), **{k: st.get(k) for k in STATS}}


def record(db, pm, kind: str, data: dict | None = None, before: dict | None = None, after: dict | None = None,
           ref: uuid.UUID | None = None, at: int | None = None) -> None:
    """One row of her history + her totals (pm.data.tally), staged: the caller commits with its own change.
    tally: n = rows per kind (sortie_result / raid_result / attacked also per won / lost), sum = SUMS, last = last time per kind."""
    at, data = at or now_ms(), dict(data or {})
    MaidLogRepo(db).add(MaidLog(id=uuid7(), player_id=pm.player_id, maid_id=pm.maid_id, kind=kind, data=data,
                                stats_before=before, stats_after=after, ref=ref, at=at))
    d = dict(pm.data or {})
    t = {k: dict(v) for k, v in (d.get("tally") or {}).items()}      # copies: SQLAlchemy sees a new JSON value
    n, s, last = t.setdefault("n", {}), t.setdefault("sum", {}), t.setdefault("last", {})
    n[kind] = n.get(kind, 0) + 1
    if "won" in data:
        key = f"{kind}:{'won' if data['won'] else 'lost'}"           # e.g. sortie_result:won
        n[key] = n.get(key, 0) + 1
    for f in SUMS.get(kind, ()):
        if isinstance(data.get(f), (int, float)):
            s[f"{kind}.{f}"] = round(s.get(f"{kind}.{f}", 0) + data[f], 4)
    last[kind] = at
    pm.data = {**d, "tally": t}


def record_now(db, player_id: uuid.UUID, maid_id: str, kind: str, **kw) -> None:
    """record() for a change already committed elsewhere (e.g. a fight stored): her row, the row, one commit."""
    r = MaidRepo(db)
    pm = r.mine(player_id, maid_id, lock=True)
    if pm is None:
        return                                                       # she left meanwhile: nothing to write on
    record(db, pm, kind, **kw)
    r.commit()


def count(db, player_id: uuid.UUID, maid_id: str, kinds: list[str], start: int, end: int) -> int:
    """How many of her rows of these kinds in [start, end) (the bonus's N)."""
    return MaidLogRepo(db).count(player_id, maid_id, kinds, start, end)


def history(db, player_id: uuid.UUID, maid_id: str, kinds: list[str] | None, before: int | None, n: int) -> dict:
    """Admin 女僕履歷: her rows newest first (next page: before = the last row's at), counts per kind, her totals now."""
    r = MaidRepo(db)
    pm = r.mine(player_id, maid_id)
    rows = MaidLogRepo(db).list(player_id, maid_id, kinds, before, n)
    return {"maid_id": maid_id, "name": ((pm.data or {}).get("name") if pm else None) or {}, "now": snap(pm.data) if pm else None,
            "tally": ((pm.data or {}).get("tally") if pm else None) or {}, "counts": MaidLogRepo(db).counts(player_id, maid_id),
            "kinds": list(KINDS),
            "rows": [{"id": str(x.id), "kind": x.kind, "data": x.data, "before": x.stats_before, "after": x.stats_after,
                      "ref": str(x.ref) if x.ref else None, "at": x.at} for x in rows]}


def maids(db, player_id: uuid.UUID) -> list[dict]:
    """Admin: every maid this player ever had (here or left): name, level, four stats, totals."""
    return [{"maid_id": pm.maid_id, "name": (pm.data or {}).get("name") or {}, "now": snap(pm.data), "left_at": pm.left_at,
             "hired_at": pm.hired_at, "tally": (pm.data or {}).get("tally") or {}} for pm in MaidRepo(db).ever(player_id)]
