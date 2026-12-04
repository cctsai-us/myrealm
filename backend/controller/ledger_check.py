"""對帳 (owner 12-04): the books of the central bank, players and maids must add up. Read only; every query is in
model.pbl.PblRepo. Shown on 遊戲 › 商城 › 帳本 (GET /admin/books/check)."""
from model.pbl import PblRepo                                        # Repo only; no sqlalchemy here


def check(db) -> dict:
    """Per kind: bank / players / maids / sum (0 when in sync); and every book or transfer that does not add up."""
    r, kinds = PblRepo(db), {}
    for kind, holder, total, n in r.book_totals():
        k = kinds.setdefault(kind, {"kind": kind, "bank": 0, "player": 0, "maid": 0, "books": 0})
        k[holder] = int(total or 0); k["books"] += int(n)
    for k in kinds.values():
        k["sum"] = k["bank"] + k["player"] + k["maid"]               # 0 = every coin given out is held by someone
    out = {"kinds": list(kinds.values()),
           "book_vs_entries": [{"holder": h, "holder_id": i, "of_player": str(o) if o else None, "kind": k, "balance": int(b),
                                "entries": int(e)} for h, i, o, k, b, e in r.book_vs_entries()],
           "book_vs_ledger": [{"player_id": str(p), "kind": k, "book": int(b), "ledger": int(v)} for p, k, b, v in r.book_vs_ledger()],
           "broken_transfers": [{"transfer_id": str(t), "entries": int(n), "sum": int(s)} for t, n, s in r.broken_transfers()]}
    out["ok"] = (all(k["sum"] == 0 for k in out["kinds"]) and not out["book_vs_entries"] and not out["book_vs_ledger"]
                 and not out["broken_transfers"])
    return out
