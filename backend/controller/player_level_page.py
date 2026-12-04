"""遊戲 › 規則 › 玩家等級 (owner 12-04), admin side: the code list for the form and a preview of the level curve.
The rules save through PUT /admin/settings/player_level_rules (setting._check -> player_level.check)."""
from controller import player, player_level, setting                 # the player exists; the codes + checks; shop_currencies
from model.player_level import PlayerLevelRepo                       # the counts (Repo only)


def codes(db) -> dict:
    """The form's rows: actions (counts), results (counts), results (amounts), and pay:<currency> per shop currency."""
    cur = [c["code"] for c in (setting.get(db, "shop_currencies", None) or [])]   # TWD / JPY / USD (商城)
    return {"acts": list(player_level.ACTS), "wins": list(player_level.WINS), "sums": list(player_level.SUMS),
            "pay": [f"pay:{c}" for c in cur]}


def preview(body: dict) -> list[dict]:
    """xp needed for Lv.1..max under these (unsaved) rules; 400 when they are bad, as saving would be."""
    player_level.check(body)
    if not body.get("need") or not body.get("max"):
        return []
    from helper import formula                                       # the same tool level() uses
    return [{"level": n, "xp": formula.evaluate(body["need"], {"N": float(n)})} for n in range(1, int(body["max"]) + 1)]


def of_player(db, player_id) -> dict:
    """owner 12-04: one player's 玩家等級 from the DB: each code's count, its xp, the total and the level (saved rules)."""
    player.get(db, player_id)                                        # 404 when there is no such player
    rules = setting.get(db, "player_level_rules", None)
    counts = PlayerLevelRepo(db).counts(player_id)
    pts = (rules or {}).get("xp") or {}
    rows = [{"code": k, "n": v, "xp": float(pts.get(k) or 0) * v} for k, v in sorted(counts.items())]
    total = player_level.xp(rules, counts)
    return {"rows": rows, "xp": total, "level": player_level.level(rules, total), "rules_set": rules is not None}
