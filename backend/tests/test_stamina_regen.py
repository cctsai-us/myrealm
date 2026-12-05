"""Owner 12-05: stamina comes back by level — minutes from her last write until full = setting stamina_regen.full_minutes,
e.g. "(M - T) / M * Lv * 60", at an even pace, never above M. Pure: no DB."""
import pytest

from controller.maid_state import check_regen, full_minutes, regen_value
from helper.errors import AppError

R = {"full_minutes": "(M - T) / M * Lv * 60"}                        # the owner's formula (a test value, as stored on dev)
MIN = 60_000                                                         # one minute in ms


def test_lv1_empty_full_in_60_min():
    assert full_minutes(R, 100, 0, 1) == 60
    assert regen_value(R, 100, 0, 1, 30 * MIN) == 50 and regen_value(R, 100, 0, 1, 60 * MIN) == 100


def test_lv3_half_full_in_90_min():
    assert full_minutes(R, 100, 50, 3) == 90
    assert regen_value(R, 100, 50, 3, 45 * MIN) == 75 and regen_value(R, 100, 50, 3, 90 * MIN) == 100


def test_never_above_max_and_unset_never_back():
    assert regen_value(R, 100, 0, 1, 500 * MIN) == 100 and regen_value(R, 100, 100, 5, MIN) == 100
    assert regen_value(None, 100, 20, 1, 500 * MIN) == 20


def test_bad_formula_refused():
    with pytest.raises(AppError):
        check_regen({"full_minutes": "(M - T) * Q"})                 # Q is not a variable
    with pytest.raises(AppError):
        check_regen({"per_hour": 10})
