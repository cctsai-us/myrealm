"""拉霸機 preview (owner 12-03): a draft's odds equal what odds() gives; bad drafts are refused; nothing written."""
import json                                                          # the repo file
from pathlib import Path                                             # backend/data

import pytest                                                        # raises

from controller import slot                                          # code under test
from helper.errors import AppError                                   # the refusal

C = json.loads((Path(__file__).resolve().parents[1] / "data/global/slot.json").read_text())   # read only


def test_preview_is_odds():
    d = {**C, "symbols": [{**s, "weights": [w * 2 for w in s["weights"]]} if s["id"] == "sword" else s for s in C["symbols"]]}
    assert slot.preview(d) == slot.odds(d)                           # same numbers as after a save
    assert slot.preview(d)["cells"] != slot.odds(C)["cells"]         # the draft's weights are used, not the saved ones


def test_preview_refuses_bad_draft():
    with pytest.raises(AppError):
        slot.preview({**C, "mode": "random"})                        # unknown key: refused like 儲存


def test_combo_chances_add_up():
    o = slot.odds(C)                                                 # every active symbol: 3 + 2 + 1 + none = 100%
    for sid in {c["symbol"] for c in o["combos"]}:
        got = {c["match"]: c["p"] for c in o["combos"] if c["symbol"] == sid}
        q = [1 - x for x in next(c["p"] for c in o["cells"] if c["id"] == sid)]   # not this symbol, each reel
        assert abs(got["three"] + got["two"] + got.get("one", 0) + q[0] * q[1] * q[2] - 1) < 1e-9
        assert abs(got["each"] - (1 - q[0] * q[1] * q[2])) < 1e-9    # at least one = not none


def test_one_two_three_each_pay_their_own_row():
    rows = [{"id": f"coin_{m}", "match": m, "symbol": "coin", "rewards": [{"reward": "coin", "amount": a, "times_bet": True}], "active": True}
            for m, a in (("one", 3000), ("two", 10000), ("three", 50000))]   # test-only amounts
    c = {**C, "paytable": rows}
    other = next(s["id"] for s in C["symbols"] if s["id"] != "coin")
    assert slot.pay(c, ["coin", other, other], 1) == [("coin", 3000, "coin_one")]
    assert slot.pay(c, ["coin", "coin", other], 2) == [("coin", 20000, "coin_two")]   # x bet
    assert slot.pay(c, ["coin"] * 3, 1) == [("coin", 50000, "coin_three")]


def test_each_dropped_when_exact_row_of_symbol_pays():
    rows = [{"id": i, "match": m, "symbol": "coin", "rewards": [{"reward": "coin", "amount": a, "times_bet": True}], "active": True}
            for i, m, a in (("coin_two", "two", 5000), ("coin_each", "each", 1000))]   # test-only amounts
    c = {**C, "paytable": rows}
    other = next(s["id"] for s in C["symbols"] if s["id"] != "coin")
    assert slot.pay(c, ["coin", "coin", other], 1) == [("coin", 5000, "coin_two")]   # not 2 x 1000 on top
    assert slot.pay(c, ["coin", other, other], 1) == [("coin", 1000, "coin_each")]   # no one-row: each pays


ROW2 = {"id": "sword_three", "match": "three", "symbol": "sword", "active": True,   # test-only: one row, two rewards
        "rewards": [{"reward": "sortie", "amount": 1, "times_bet": True}, {"reward": "coin", "amount": 5000, "times_bet": False}]}


def test_row_gives_every_reward():
    c = {**C, "paytable": [ROW2]}
    assert slot.pay(c, ["sword"] * 3, 2) == [("sortie", 2, "sword_three"), ("coin", 5000, "sword_three")]   # coin not x bet


def test_row_chance_counted_once():
    c = {**C, "paytable": [ROW2]}
    p = next(x["p"] for x in slot.odds(c)["cells"] if x["id"] == "sword")
    assert abs(slot.odds(c)["rows"][0]["p"] - p[0] * p[1] * p[2]) < 1e-12   # not twice for two rewards
    slot.preview(c)                                                  # the new format passes the checks
