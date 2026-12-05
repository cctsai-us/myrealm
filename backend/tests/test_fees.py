"""經費 (owner 12-03): a fee formula gives the right coins from my maid, the foe, the estate level and F; never below 0;
no formula = None; bad formulas and bad keys are refused. No DB: fees.py is pure."""
import pytest                                                        # raises

from controller import fees                                          # the code under test
from helper.errors import AppError                                   # the refusal

ME, FOE = {"strength": 50, "intelligence": 10, "endurance": 5, "stamina": 80}, {"strength": 20}   # test-only stats


def test_formula_uses_every_input():
    r = {"event": {"fee": "F * L + S - fS"}}                         # test-only formula
    assert fees.fee(r, "event", ME, FOE, 1000, 2) == 1000 * 2 + 50 - 20


def test_never_below_zero():
    assert fees.fee({"raid": {"fee": "S - 1000"}}, "raid", ME, {}, 0) == 0


def test_no_formula_is_none():
    assert fees.fee({}, "attack", ME, FOE, 500) is None and fees.fee(None, "event", ME, FOE, 500) is None


def test_bad_values_refused():
    with pytest.raises(AppError):
        fees.check({"event": {"fee": "S + gold"}})                   # unknown variable
    with pytest.raises(AppError):
        fees.check({"event": {"fee": "F", "win": 1}})                # unknown key
    with pytest.raises(AppError):
        fees.check({"shop": {"fee": "F"}})                           # unknown activity


def test_matrix_rows_estates_cols_levels():
    ranges = {"stats": {s: {"1": [0, 10], "2": [10, 30]} for s in ("strength", "intelligence", "endurance")}}   # test-only
    g = fees.matrix({"event": {"fee": "L * 100 + fS"}}, "event", ranges, 100, "1", 0, [1, 3])
    assert g == [[105, 120], [305, 320]]                             # fS = middle of the foe level's range


def test_econ_fee_overrides_check():
    """owner 12-03: SIM-only fees {era: {event id: int >= 0}}; anything else refused before it is stored."""
    from controller import setting
    setting._check(None, "econ_fee_overrides", {"honnoji_1582": {"ClWcWQepMwyh": 12345, "x": 0}})
    for bad in ([], {"e": []}, {"e": {"a": -1}}, {"e": {"a": 1.5}}, {"e": {"a": "9"}}, {"e": {"a": True}}):
        with pytest.raises(AppError):
            setting._check(None, "econ_fee_overrides", bad)


def test_player_level_page(admin_h, put_setting):                    # owner 12-04: 玩家等級 form codes + curve preview
    from fastapi.testclient import TestClient
    from main import api
    c = TestClient(api)
    put_setting("shop_currencies", [{"code": "TWD"}, {"code": "JPY"}])   # test-only currencies
    k = c.get("/api/v1/admin/player-level/codes", headers=admin_h).json()
    assert "spin" in k["acts"] and "event_win" in k["wins"] and "coin_slot" in k["sums"] and k["pay"] == ["pay:TWD", "pay:JPY"]
    r = c.post("/api/v1/admin/player-level/preview", json={"xp": {"spin": 1}, "need": "100 * N * N", "max": 3}, headers=admin_h)
    assert r.json() == [{"level": 1, "xp": 100}, {"level": 2, "xp": 400}, {"level": 3, "xp": 900}]
    assert c.post("/api/v1/admin/player-level/preview", json={"need": "N ^ 2", "max": 3}, headers=admin_h).status_code == 400
    assert c.post("/api/v1/admin/player-level/preview", json={"xp": {"nope": 1}}, headers=admin_h).status_code == 400


def test_player_level_of_player(admin_h, players, put_setting):       # owner 12-04: one player's level from the DB
    """3 spins (cost + coin payout), a battle fee, 2 logins -> counts, xp and level by the saved rules."""
    import uuid
    from fastapi.testclient import TestClient
    from controller import pbl
    from core.database import SessionLocal
    from main import api
    from model.player import PlayerLog, PlayerRepo
    from uuid_utils.compat import uuid7
    c = TestClient(api)
    for k in ("coin", "spin"):                                       # the game's kinds (kept: books are never deleted)
        assert c.put(f"/api/v1/admin/point-kinds/{k}", json={"name": k}, headers=admin_h).status_code == 200
    _, pid = players()
    put_setting("player_level_rules", {"xp": {"spin": 10, "coin_slot": 0.5, "visit": 1, "coin_fee": -0.1}, "need": "100 * N", "max": 9})
    with SessionLocal() as db:
        pbl.award_many(db, pid, [("spin", 3, "test", f"t:{uuid.uuid4()}"), ("coin", 100, "test", f"t:{uuid.uuid4()}")])   # a start
        for i in range(3):                                           # 3 spins: cost + a coin payout, keys as slot.py writes them
            s = uuid.uuid4()
            pbl.award_many(db, pid, [("spin", -1, "draw:a,b,c", f"spin:{s}:cost"), ("coin", 20, "slot pay", f"spin:{s}:pay0")])
        pbl.award_many(db, pid, [("coin", -30, "battle_fee", f"t:{uuid.uuid4()}")])
        PlayerRepo(db).add_logs([PlayerLog(id=uuid7(), player_id=pid, kind="login", detail={}) for _ in range(2)])
    r = c.get(f"/api/v1/admin/player-level/player/{pid}", headers=admin_h).json()
    n = {x["code"]: x["n"] for x in r["rows"]}
    assert (n["spin"], n["coin_slot"], n["coin_fee"], n["visit"], n["event"]) == (3, 60, 30, 3, 0)   # visit: her sign-in + 2
    assert r["xp"] == 3 * 10 + 60 * 0.5 + 3 * 1 - 30 * 0.1 and r["level"] == 1   # 60 xp < 100 * 2: Lv.1
    assert c.get(f"/api/v1/admin/player-level/player/{uuid.uuid4()}", headers=admin_h).status_code == 404


# ---------- Attack (owner 12-05): fee = X x max(levels), payout drawn by prob ----------

def test_attack_formula_x_times_max_level():
    from controller import fees
    r = {"attack": {"fee": "X * max(Lv, fLv)"}}                      # owner 12-05: editable, on 費用 › 經費公式
    fees.check(r)                                                    # X Lv fLv are allowed names
    assert fees.fee(r, "attack", {}, {}, 0, X=1000, Lv=2, fLv=5) == 5000 and fees.fee(r, "attack", {}, {}, 0, X=1000, Lv=4, fLv=1) == 4000
    assert fees.fee(r, "attack", {}, {}, 0, X=None, Lv=2, fLv=5) is None   # X not set: no fee yet (old rules)


def test_attack_payout_follows_prob():
    import random
    from collections import Counter
    from controller import fees
    r = {"x": 1, "payout": [3, 5, 10, 15, 20], "prob": [0.5, 0.3, 0.1, 0.08, 0.02]}
    rnd, n = random.Random(7), 20000
    c = Counter(fees.attack_payout(r, rnd) for _ in range(n))
    for v, p in zip(r["payout"], r["prob"]):
        assert abs(c[float(v)] / n - p) < 0.01                       # each multiplier near its odds


def test_attack_rules_refused_when_bad():
    import pytest
    from controller import fees
    from helper.errors import AppError
    fees.check_attack({"x": 1000, "payout": [3, 5], "prob": [0.5, 0.5]})   # fine
    for bad in ({"x": -1, "payout": [3], "prob": [1]}, {"x": 1, "payout": [3, 5], "prob": [1]},
                {"x": 1, "payout": [3, 5], "prob": [0.5, 0.4]}, {"x": 1, "payout": [3], "prob": [1], "y": 2}):
        with pytest.raises(AppError):
            fees.check_attack(bad)
