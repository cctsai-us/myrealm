"""Owner 12-05: an Attack's win / loss by levels, then stamina level, then points; my stamina left by the points diff
(attack_rules.stamina_left, editable). Pure: no DB."""
import pytest

from controller import fees
from controller.battle import attack_fight
from helper.errors import AppError

SL = {"stamina_left": {"diff_min": [-1000, 100, 151, 201, 251], "x": [0, 0.2, 0.4, 0.6, 0.8]}}   # the table as an example (test data)


def side(lv, val, st_lv=1, st=100):
    return {"strength": {"level": lv, "value": val}, "stamina": {"level": st_lv, "value": st}}


def test_level_then_stamina_level_then_points():
    assert attack_fight(SL, side(3, 0), side(2, 99), "strength", 10)["won"] is True        # level first
    assert attack_fight(SL, side(2, 0, 1), side(2, 99, 2), "strength", 10)["won"] is False  # same level: stamina level
    assert attack_fight(SL, side(2, 16), side(2, 15), "strength", 10)["won"] is True        # then points 116 > 115
    assert attack_fight(SL, side(2, 15), side(2, 15), "strength", 10)["won"] is True        # all the same: mine (as simulate)


@pytest.mark.parametrize("diff,left", [(99, 0), (100, 20), (150, 20), (151, 40), (200, 40), (201, 60), (250, 60), (251, 80), (-50, 0)])
def test_stamina_left_by_points_diff(diff, left):
    me, foe = side(5, 0), side(1, 0)                                 # 400 points vs 0
    foe["strength"]["value"] = 400 - diff if diff <= 400 else 0
    foe["strength"]["level"], foe["strength"]["value"] = divmod(400 - diff, 100)[0] + 1, (400 - diff) % 100
    f = attack_fight(SL, me, foe, "strength", 10)
    assert f["diff"] == diff and f["timeline"][-1][1] == left        # int(x * 100)


def test_not_set_keeps_on_win_zero_on_loss_and_foe_ends():
    w = attack_fight({}, side(3, 0), side(2, 0, st=80), "strength", 4)
    l = attack_fight({}, side(2, 0), side(3, 0, st=80), "strength", 4)
    assert w["timeline"][-1][1:] == [100, 0] and l["timeline"][-1][1:] == [0, 80] and w["timeline"][0][1:] == [100, 80]


def test_check_attack_stamina_left():
    base = {"x": 1, "payout": [3], "prob": [1]}
    fees.check_attack({**base, **SL})
    fees.check_attack({**base, "stamina_left": {"diff_min": [], "x": []}})   # empty: allowed (the owner fills it in)
    for bad in ({"diff_min": [0, 1], "x": [0]}, {"diff_min": [5, 1], "x": [0, 0]}, {"diff_min": [0], "x": [-1]}, {"y": []}):
        with pytest.raises(AppError):
            fees.check_attack({**base, "stamina_left": bad})


def test_rewards_all_weights_zero_gives_empty_bags():
    """Owner 12-05: a tier whose weights are all 0 was a 500 after the fee was paid; now an empty bag (amount 0)."""
    import random
    from controller.battle import _rewards
    rw = {"win": {"coin_x": 1, "gem": 0, "egg": 0}, "lose": {"coin_x": 0}, "bundles": {"pick": 3, "tiers": ["big", "mid", "small"],
          "items": {"big": [{"kind": "gem", "amount": 1, "weight": 0}], "mid": [{"kind": "coin_x", "amount": 1, "weight": 0}],
                    "small": [{"kind": "coin_x", "amount": 0.1, "weight": 2}]}}}
    _, bags = _rewards(rw, True, 1000, random.Random(1))
    got = {b["tier"]: b for b in bags}
    assert got["big"] == {"tier": "big", "kind": "gem", "amount": 0} and got["mid"]["amount"] == 0 and got["small"]["amount"] == 100
