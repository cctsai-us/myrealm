"""玩家等級 (owner 12-04): one player's counts for every player_level code, from what the game already records.
Read only; the only place with these queries (controller/player_level_page.py calls it)."""
from sqlalchemy import text as sql_text                              # plain SQL: a few sums per table
from sqlalchemy.orm import Session                                   # the request's session

LEDGER = r"""SELECT
  count(*) FILTER (WHERE idem_key LIKE 'spin\:%\:cost')                                            AS spin,
  coalesce(sum(delta) FILTER (WHERE idem_key LIKE 'spin\:%\:pay%' AND kind IN ('spin', 'sortie', 'raid')), 0) AS prize_tokens,
  coalesce(sum(delta) FILTER (WHERE idem_key LIKE 'spin\:%\:pay%' AND kind = 'coin'), 0)           AS coin_slot,
  coalesce(sum(delta) FILTER (WHERE kind = 'coin' AND reason IN ('battle_reward', 'battle_bundle')), 0) AS coin_battle,
  coalesce(sum(delta) FILTER (WHERE kind = 'coin' AND reason IN ('raid', 'stolen') AND delta > 0), 0) AS coin_raid,
  coalesce(-sum(delta) FILTER (WHERE kind = 'coin' AND reason IN ('battle_fee', 'raid_fee')), 0) AS coin_fee,
  coalesce(-sum(delta) FILTER (WHERE kind = 'coin' AND reason = 'maid_training'), 0)             AS coin_training,
  coalesce(-sum(delta) FILTER (WHERE kind = 'coin' AND reason = 'maid_wage'), 0)                 AS coin_wage,
  count(*) FILTER (WHERE reason = 'maid_training' AND delta < 0)                                 AS train,
  count(*) FILTER (WHERE reason = 'maid_training_skip' AND delta < 0)                            AS train_skip,
  count(*) FILTER (WHERE reason = 'maid_wage' AND delta < 0)                                     AS wage,
  count(*) FILTER (WHERE reason = 'gift' AND delta < 0)                                          AS gift,
  coalesce(sum(delta) FILTER (WHERE kind = 'gem' AND delta > 0), 0)                              AS gem_in,
  coalesce(-sum(delta) FILTER (WHERE kind = 'gem' AND delta < 0), 0)                             AS gem_out
FROM game.point_txn WHERE player_id = CAST(:p AS uuid)"""            # the player side of every transfer (A 段: always written)
BATTLES = """SELECT
  count(*) FILTER (WHERE kind = 'attack')                            AS event,
  count(*) FILTER (WHERE kind = 'pvp')                               AS attack,
  count(*) FILTER (WHERE kind = 'raid')                              AS raid,
  count(*) FILTER (WHERE kind = 'attack' AND won)                    AS event_win,
  count(*) FILTER (WHERE kind = 'attack' AND NOT won)                AS event_lose,
  count(*) FILTER (WHERE kind = 'pvp' AND won)                       AS attack_win,
  count(*) FILTER (WHERE claimed_at IS NOT NULL)                     AS claim,
  count(*) FILTER (WHERE skipped)                                    AS battle_skip,
  count(*) FILTER (WHERE kind = 'raid' AND stolen > 0)               AS raid_hit,
  count(DISTINCT (era_code, event_id)) FILTER (WHERE kind = 'attack' AND won) AS first_win
FROM game.battle WHERE player_id = CAST(:p AS uuid)"""               # attack = Event fights; pvp = ⚔ Attack (owner 12-04)
LOGS = """SELECT count(*) FILTER (WHERE kind = 'login') AS visit, count(*) FILTER (WHERE kind = 'maid_level_up') AS level_up
FROM game.player_log WHERE player_id = CAST(:p AS uuid)"""
MAIDS = """SELECT
  (SELECT count(*) FROM game.player_log WHERE player_id = CAST(:p AS uuid) AND kind = 'maid_hired')     AS hire,
  (SELECT count(*) FROM game.player_log WHERE player_id = CAST(:p AS uuid) AND kind = 'maid_left'
                                          AND detail->>'reason' = 'unpaid')                            AS maid_left,
  (SELECT count(*) FROM game.maid_offer WHERE player_id = CAST(:p AS uuid))                             AS offer"""
ORDERS = """SELECT currency, count(*), coalesce(sum(amount), 0) FROM game.pay_order
WHERE player_id = CAST(:p AS uuid) AND status = 'paid' GROUP BY currency"""   # 寶石包 paid with real money


class PlayerLevelRepo:
    """Every count one player's 玩家等級 needs."""

    def __init__(self, db: Session):
        self.db = db

    def counts(self, player_id) -> dict:
        """{code: count or amount}: ledger, fights, logins / level ups, maids / offers, paid orders (pay:<currency>)."""
        p, out = {"p": str(player_id)}, {}
        for q in (LEDGER, BATTLES, LOGS, MAIDS):
            out.update({k: float(v or 0) for k, v in self.db.execute(sql_text(q), p).mappings().one().items()})
        out["skip"] = out.pop("battle_skip") + out.pop("train_skip")   # gems ended a fight, a raid or a class
        for cur, n, amount in self.db.execute(sql_text(ORDERS), p).all():
            out["buy_gems"] = out.get("buy_gems", 0) + n
            out[f"pay:{cur}"] = float(amount)
        return out
