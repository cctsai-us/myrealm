"""Owner 12-05: daily wage (maid_wage, formula of Lv) + bonus (maid_bonus, formula of N = her Attack + Raid + Event
fights the day before); what the wallet cannot pay is debt; coins earned later pay the debts first; all paid -> unpaid
days 0; unpaid_days_to_leave days -> she leaves. Throwaway DB only; players / maids made here are deleted afterwards."""
import random
import string
import uuid
from datetime import datetime, timedelta

from controller import maid_life, maid_log, pbl
from core.database import SessionLocal
from helper.time import now_ms
from model.maid import Maid, MaidRepo, PlayerMaid
from model.maid_log import MaidLogRepo


def _setup(players, maids, put_setting, coins: int):
    put_setting("maid_wage", {"formula": "3000 * Lv"}); put_setting("maid_bonus", {"formula": "1000 * N"})
    put_setting("unpaid_days_to_leave", 3)
    _, pid = players("付薪水")
    mid = "".join(random.choices(string.ascii_letters, k=12)); maids.append(mid)
    today = maid_life.day(now_ms())
    yday = int((datetime.strptime(str(today), "%Y%m%d") - timedelta(days=1)).strftime("%Y%m%d"))
    with SessionLocal() as db:
        db.add(Maid(id=mid, data={"id": mid})); db.flush()
        db.add(PlayerMaid(player_id=pid, maid_id=mid, data={"level": 2, "stats": {}}, hired_at=1, paid_day=yday)); db.commit()
        if coins:
            pbl.award_many(db, pid, [("coin", coins, "test_seed", f"t:{uuid.uuid4()}")])
        pm = MaidRepo(db).mine(pid, mid, lock=True)                  # yesterday: Attack 1 + Raid 2 + Event 3 = 6 fights; the day before: 4 (not counted)
        y0, b0 = maid_life._day_ms(yday), maid_life._day_ms(yday) - 3_600_000
        for k, at in [("sortie_result", y0 + 1)] * 4 + [("raid_result", y0 + 2)] * 2 + [("sortie_result", b0)] * 4:
            maid_log.record(db, pm, k, {"won": True}, at=at)
        MaidRepo(db).commit()
    return pid, mid, today


def test_wage_and_bonus_paid_separately(players, maids, put_setting):
    pid, mid, today = _setup(players, maids, put_setting, 100_000)
    with SessionLocal() as db:
        maid_life.daily(db, pid)
        assert pbl.balance(db, pid, "coin") == 100_000 - 6000 - 6000          # Lv.2: 3000 x 2; bonus 1000 x 6
        reasons = [x["reason"] for x in pbl.ledger(db, pid, "coin", None, 5)["rows"]][:2]
        assert sorted(reasons) == ["maid_bonus", "maid_wage"]
        row = MaidLogRepo(db).list(pid, mid, ["wage_paid"], None, 1)[0]
        assert row.data["N"] == 6 and row.data["bonus"] == 6000 and row.data["amount"] == 6000
        assert MaidRepo(db).mine(pid, mid).unpaid_days == 0


def test_short_becomes_debt_and_earnings_pay_it_first(players, maids, put_setting):
    pid, mid, today = _setup(players, maids, put_setting, 4000)
    with SessionLocal() as db:
        maid_life.daily(db, pid)                                     # 4000 paid of 12000: debt 8000, one unpaid day
        pm = MaidRepo(db).mine(pid, mid)
        assert pbl.balance(db, pid, "coin") == 0 and sum(x["amount"] for x in pm.data["debt"]) == 8000 and pm.unpaid_days == 1
        pbl.award_many(db, pid, [("coin", 10_000, "slot", f"t:{uuid.uuid4()}")])   # earned: the debt first
        pm = MaidRepo(db).mine(pid, mid); db.refresh(pm)
        assert pbl.balance(db, pid, "coin") == 2000 and pm.data["debt"] == [] and pm.unpaid_days == 0
        assert sorted(x.data["amount"] for x in MaidLogRepo(db).list(pid, mid, ["debt_paid"], None, 5)) == [2000, 6000]   # wage rest, then bonus (oldest first)
