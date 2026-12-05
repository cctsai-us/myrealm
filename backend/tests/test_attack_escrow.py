"""Owner 12-05 (ledger B + A): an Attack's payout comes from the foe's wallet, held in escrow from Go!: to me when I win and
claim in time, back to the foe when I lose or the deadline passes. The central bank never moves. Throwaway DB only;
players / maids made here are deleted afterwards (ledger books are append-only and stay, as in test_pbl)."""
import random
import string
import uuid

import pytest

from controller import battle, pbl
from core.database import SessionLocal
from helper.errors import AppError
from helper.time import now_ms
from model.battle import Battle, BattleRepo
from model.maid import Maid, MaidRepo, PlayerMaid
from model.pbl import PblRepo
from model.player import PlayerRepo

HELD = 5000                                                          # what the foe pays if I win


def _bank(db) -> int:
    return PblRepo(db).account("bank", None, "coin").balance        # the central bank's coin book


def _fight(players, maids, won: bool, claim_ms: int | None):
    """Attacker + foe (foe holds 20000), the foe's HELD coins moved to escrow as battle.start does, one ended fight."""
    (_, me), (_, foe) = players("攻方"), players("對手")
    mid = "".join(random.choices(string.ascii_letters, k=12)); maids.append(mid)   # ck_maid_id: 12 letters
    with SessionLocal() as db:
        db.add(Maid(id=mid, data={})); db.commit()
        MaidRepo(db).add(PlayerMaid(player_id=me, maid_id=mid, data={})); MaidRepo(db).commit()
        pbl.award_many(db, foe, [("coin", 20000, "test_seed", f"t:{uuid.uuid4()}")])   # the foe's wallet (from the bank, setup)
        bank0, bid, now = _bank(db), uuid.uuid4(), now_ms()
        pbl.transfer(db, ("player", foe), ("escrow", str(bid)), "coin", HELD, "attack_escrow", f"battle:{bid}:escrow")   # Go!
        BattleRepo(db).add(Battle(id=bid, player_id=me, maid_id=mid, fee=1000, me={}, foe={"kind": "maid", "player_id": str(foe)},
                                  seed=1, won=won, rounds=1, timeline=[[0, 1, 1]], rewards={"coin": HELD if won else 0, "gem": 0, "egg": 0,
                                  "payer": str(foe), "held": HELD}, started_at=now - 10, full_ms=1, ends_at=now - 5,
                                  credited_at=now - 5, claim_until=(now - 5 + claim_ms) if claim_ms is not None else None))
    return me, foe, bid, bank0


def _coins(db, pid) -> int:
    return pbl.balance(db, pid, "coin")


def test_won_claim_pays_from_the_foe(players, maids):
    me, foe, bid, bank0 = _fight(players, maids, True, 3_600_000)
    with SessionLocal() as db:
        assert _coins(db, foe) == 20000 - HELD and PblRepo(db).account("escrow", str(bid), "coin").balance == HELD   # held at Go!
        battle.claim(db, PlayerRepo(db).get(me), bid)
        assert _coins(db, me) == HELD and _coins(db, foe) == 20000 - HELD       # foe -> me
        assert PblRepo(db).account("escrow", str(bid), "coin").balance == 0 and _bank(db) == bank0   # escrow empty; bank never moved


def test_lost_goes_back_to_the_foe(players, maids):
    me, foe, bid, bank0 = _fight(players, maids, False, 3_600_000)
    with SessionLocal() as db:
        battle.release_due(db)
        assert _coins(db, foe) == 20000 and _coins(db, me) == 0 and _bank(db) == bank0
        assert BattleRepo(db).held_open(now_ms(), 500) == [] or all(b.id != bid for b in BattleRepo(db).held_open(now_ms(), 500))


def test_deadline_passed_goes_back_to_the_foe(players, maids):
    me, foe, bid, bank0 = _fight(players, maids, True, 1)            # the 領取 deadline passed already
    with SessionLocal() as db:
        with pytest.raises(AppError) as e:
            battle.claim(db, PlayerRepo(db).get(me), bid)
        assert e.value.status == 410
        assert _coins(db, foe) == 20000 and _coins(db, me) == 0 and _bank(db) == bank0
