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
