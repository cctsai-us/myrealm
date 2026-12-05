"""Owner 12-05: 女僕履歷 — everything that happens to a player's maid is one game.maid_log row, and her totals
(player_maid.data.tally) follow. Throwaway DB only; players / maids made here are deleted afterwards."""
import random
import string
import uuid

from controller import battle, maid_life, maid_log, maid_state
from core.database import SessionLocal
from helper.time import now_ms
from model.battle import Battle
from model.maid import Maid, MaidRepo
from model.maid_log import MaidLogRepo


def _maid(maids) -> str:
    mid = "".join(random.choices(string.ascii_letters, k=12)); maids.append(mid)   # ck_maid_id: 12 letters
    return mid


def test_hire_writes_joined_with_her_stats(players, maids):
    _, me = players("雇主")
    mid = _maid(maids)
    with SessionLocal() as db:
        r = MaidRepo(db)
        maid_life.hire(r, me, Maid(id=mid, kind="persona", data={"level": 2, "stats": {"strength": 120, "stamina": 80}}), now_ms(), "grant", {"era": "x"})
        r.commit()
        rows = MaidLogRepo(db).list(me, mid, None, None, 10)
        assert [x.kind for x in rows] == ["joined"] and rows[0].data == {"how": "grant", "kind": "persona", "era": "x"}
        assert rows[0].stats_after["level"] == 2 and rows[0].stats_after["strength"] == 120
        assert r.mine(me, mid).data["tally"]["n"] == {"joined": 1}


def test_fight_writes_both_sides_and_regen(players, maids, put_setting):
    """My maid: regen since her last write (1 row) + sortie_result (won); the foe player's maid: attacked (lost)."""
    put_setting("stamina_max", 100)
    put_setting("stamina_regen", {"full_minutes": "(M - T) / M * Lv * 60"})   # Lv 1, T 40: full in 36 min
    (_, me), (_, foe) = players("攻方"), players("守方")
    a, f = _maid(maids), _maid(maids)
    with SessionLocal() as db:
        r = MaidRepo(db)
        two_h = now_ms() - 18 * 60_000                               # last written 18 min ago = half of 36 min: +30 back
        for pid, mid in ((me, a), (foe, f)):
            pm, _ = maid_life.hire(r, pid, Maid(id=mid, kind="persona", data={"level": 1, "stats": {"strength": 50, "intelligence": 50, "endurance": 50, "stamina": 40}}), now_ms())
            pm.data = {**pm.data, "stamina_at": two_h}
        r.commit()
        st = {k: {"value": 50} for k in ("strength", "intelligence", "endurance")}
        b = Battle(id=uuid.uuid4(), player_id=me, maid_id=a, era_code="e", event_id="v", fee=1000, kind="sortie", won=True, rounds=1,
                   me={"name": {"zh_tw": "雅"}, "stats": {**st, "stamina": {"value": 60}}},
                   foe={"kind": "maid", "id": f, "player_id": str(foe), "name": {"zh_tw": "對手"}, "stats": {**st, "stamina": {"value": 60}}},
                   me_after={"strength": 52, "intelligence": 50, "endurance": 50, "stamina": 30},
                   foe_after={"strength": 50, "intelligence": 50, "endurance": 49, "stamina": 0}, timeline=[[0, 30, 0]], rewards={})
        battle._apply_stats(db, b)
        mine = MaidLogRepo(db).list(me, a, None, None, 10)
        assert [x.kind for x in mine] == ["sortie_result", "regen", "joined"] or [x.kind for x in mine][:2] in (["sortie_result", "regen"], ["regen", "sortie_result"])
        rg = next(x for x in mine if x.kind == "regen")
        assert rg.data["delta"] == 30 and rg.stats_before["stamina"] == 40 and rg.stats_after["stamina"] == 70
        assert rg.data["lv"] == 1 and rg.data["full_minutes"] == 36
        res = next(x for x in mine if x.kind == "sortie_result")
        assert res.data["won"] is True and res.data["foe"] == "對手" and res.stats_before["strength"] == 50 and res.stats_after["strength"] == 52
        assert res.stats_after["stamina"] == 40 and res.ref == b.id
        hit = MaidLogRepo(db).list(foe, f, ["attacked"], None, 10)
        assert len(hit) == 1 and hit[0].data["won"] is False and hit[0].stats_after["stamina"] == 10   # 70 now, the fight took 60
        t = r.mine(me, a).data["tally"]
        assert t["n"]["sortie_result"] == 1 and t["n"]["sortie_result:won"] == 1 and t["sum"]["regen.delta"] == 30
        assert r.mine(foe, f).data["tally"]["n"]["attacked:lost"] == 1


def test_history_view(players, maids):
    _, me = players("看履歷")
    mid = _maid(maids)
    with SessionLocal() as db:
        r = MaidRepo(db)
        pm, _ = maid_life.hire(r, me, Maid(id=mid, kind="persona", data={"name": {"zh_tw": "茶"}}), now_ms()); r.commit()
        maid_state.set_stamina(db, me, mid, 5)
        maid_log.record_now(db, me, mid, "wage_paid", data={"day": 20261205, "amount": 300})
        h = maid_log.history(db, me, mid, None, None, 50)
        assert h["name"] == {"zh_tw": "茶"} and h["counts"] == {"joined": 1, "wage_paid": 1} and h["tally"]["sum"]["wage_paid.amount"] == 300
        assert [x["kind"] for x in maid_log.history(db, me, mid, ["wage_paid"], None, 50)["rows"]] == ["wage_paid"]
        assert mid in [x["maid_id"] for x in maid_log.maids(db, me)]   # the test player may hold starter maids too
