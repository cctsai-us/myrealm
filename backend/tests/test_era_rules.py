"""Owner 12-05: the 費用 rules by era (templates/era/rules.json -> era.json "rules"); not set for an era = the shared
setting. Pure: era.json and settings are stand-ins (monkeypatch), no DB, no files written."""
import pytest

from controller import era as era_c, era_review, setting
from helper.errors import AppError


def test_rule_keys_come_from_the_template():
    assert era_review.rule_keys() == ["attack_rules", "activity_rules", "battle_rewards", "raid_rules"]   # templates/era/rules.json


def test_for_era_reads_the_era_then_the_shared(monkeypatch):
    shared = {"attack_rules": {"x": 1}, "raid_rules": {"minutes": 10}}
    monkeypatch.setattr(setting, "get", lambda db, k, d=None: shared.get(k, d))
    monkeypatch.setattr(era_c, "get_data", lambda db, c: {"rules": {"attack_rules": {"x": 1000}}} if c == "a" else {})
    assert setting.for_era(None, "attack_rules", "a") == {"x": 1000}    # this era's own
    assert setting.for_era(None, "raid_rules", "a") == {"minutes": 10}  # not set there: shared
    assert setting.for_era(None, "attack_rules", "b") == {"x": 1}       # an era without rules: shared
    assert setting.for_era(None, "attack_rules", None) == {"x": 1}      # no era: shared


def test_rules_view_marks_shared(monkeypatch):
    monkeypatch.setattr(setting, "get", lambda db, k, d=None: {"x": 1} if k == "attack_rules" else d)
    monkeypatch.setattr(era_c, "get_data", lambda db, c: {"rules": {"raid_rules": {"minutes": 5}}})
    v = era_review.rules_view(None, "a")
    assert v["raid_rules"] == {"value": {"minutes": 5}, "shared": False} and v["attack_rules"] == {"value": {"x": 1}, "shared": True}


def test_put_rule_refuses_bad_values_before_any_write(monkeypatch):
    monkeypatch.setattr(era_review, "_load", lambda c: pytest.fail("must not read / write era.json"))
    with pytest.raises(AppError):
        era_review.put_rule(None, "a", "nope", {}, "t")                 # not a rule of the template
    with pytest.raises(AppError):
        era_review.put_rule(None, "a", "attack_rules", {"x": 1, "payout": [3], "prob": [0.5]}, "t")   # odds not summing to 1
    with pytest.raises(AppError):
        era_review.put_rule(None, "a", "activity_rules", {"attack": {"fee": "X * zz("}}, "t")   # bad formula
