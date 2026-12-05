"""Owner 12-05: the Attack pop-up's draw is kept for Attack!, once, for this player and maid only. Pure: Redis is a
stand-in dict (monkeypatch); no DB."""
import json
import types
import uuid

import pytest

from controller import battle
from helper.errors import AppError


class FakeRedis(dict):
    def get(self, k): return dict.get(self, k)
    def delete(self, k): return 1 if self.pop(k, None) is not None else 0


def test_preview_taken_once_and_only_by_its_player(monkeypatch):
    r = FakeRedis(); monkeypatch.setattr(battle, "get_redis", lambda: r)
    p, other = types.SimpleNamespace(id=uuid.uuid4()), types.SimpleNamespace(id=uuid.uuid4())
    r[battle.K_PREVIEW + "abc"] = json.dumps({"player": str(p.id), "maid": "m1", "fee": 7})
    with pytest.raises(AppError):
        battle._preview_take(other, "m1", "abc")                     # not hers: refused (and the draw is gone)
    r[battle.K_PREVIEW + "abc"] = json.dumps({"player": str(p.id), "maid": "m1", "fee": 7})
    with pytest.raises(AppError):
        battle._preview_take(p, "m2", "abc")                         # another maid: refused
    r[battle.K_PREVIEW + "abc"] = json.dumps({"player": str(p.id), "maid": "m1", "fee": 7})
    assert battle._preview_take(p, "m1", "abc")["fee"] == 7          # the pop-up's draw
    with pytest.raises(AppError):
        battle._preview_take(p, "m1", "abc")                         # once only
    with pytest.raises(AppError):
        battle._preview_take(p, "m1", "../x")                        # not a token
