"""Story secrets (backstory, cover, deepened, ch7_secret ...) never leave the server through any player endpoint.
Checks every player-facing endpoint for the secret keys AND for the secret texts themselves. Fake LINE + gpu_mgmt."""
import json
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from conftest import tkey
from core.database import SessionLocal
from main import api
from model.maid import Maid, Outfit
from model.pbl import PointKind

client = TestClient(api)
SECRET_KEYS = {"backstory", "cover", "deepened", "ch7_secret", "affiliation", "relation_to_former_master"}


def _keys(x) -> set:
    if isinstance(x, dict):
        return set(x) | set().union(*(_keys(v) for v in x.values()))
    if isinstance(x, list):
        return set().union(*(_keys(v) for v in x)) if x else set()
    return set()


def _secret_texts(maid_ids) -> list[str]:
    out = []
    with SessionLocal() as db:
        for mid in maid_ids:
            m = db.get(Maid, uuid.UUID(mid))
            out += [v for v in m.profile["backstory"].values() if isinstance(v, str)]
            out += [m.personality[k] for k in ("cover", "deepened") if k in m.personality]
    return out


@pytest.fixture
def board(admin_h):
    """A test point kind + leaderboard; listed before `players`, so removed after the players (and their ledger)."""
    k, lb, o = tkey("k"), tkey("lb"), tkey("o")
    client.put(f"/api/v1/admin/outfits/{o}", json={"name": "測試服裝"}, headers=admin_h)
    client.put(f"/api/v1/admin/point-kinds/{k}", json={"name": "測試"}, headers=admin_h)
    client.put(f"/api/v1/admin/leaderboards/{lb}", json={"name": "測試榜", "point_kind": k, "periods": ["weekly"],
                                                         "tz": "Asia/Taipei"}, headers=admin_h)
    yield k, lb, o
    client.delete(f"/api/v1/admin/leaderboards/{lb}", headers=admin_h)
    with SessionLocal() as db:
        db.execute(delete(PointKind).where(PointKind.key == k))
        db.execute(delete(Outfit).where(Outfit.code == o))          # its maid_outfit rows went with the player
        db.commit()


def test_no_secret_in_any_player_endpoint(board, players, admin_h, put_setting):
    put_setting("maid_reroll_max", 3)
    k, lb, o = board
    h, pid = players()
    client.post("/api/v1/admin/points", json={"player_id": str(pid), "kind": k, "delta": 3, "reason": "測試"},
                headers=admin_h)                                     # a ledger row so /me/points has content
    seen, bodies = set(), []
    def call(method, url, **kw):
        r = client.request(method, url, headers=h, **kw)
        assert r.status_code == 200, (url, r.text)
        bodies.append((url, r.json()))
        return r.json()
    c1 = call("GET", "/api/v1/maid/candidates")
    c2 = call("POST", "/api/v1/maid/candidates/reroll")
    call("POST", "/api/v1/maid/choose", json={"candidate_id": c2["candidates"][0]["id"], "name": "測"})
    pm = call("GET", "/api/v1/maid")
    client.post(f"/api/v1/admin/maids/{pm['id']}/outfits", json={"outfit_code": o}, headers=admin_h)
    call("PUT", "/api/v1/maid/outfit", json={"outfit_code": o})
    call("GET", "/api/v1/maid/candidates")
    for url in ("/api/v1/me", "/api/v1/mansion", "/api/v1/member", "/api/v1/me/points", "/api/v1/me/badges",
                "/api/v1/leaderboards", f"/api/v1/leaderboards/{lb}"):
        call("GET", url)
    call("PATCH", "/api/v1/member", json={"locale": "zh-TW"})
    call("POST", "/api/v1/member/consents", json={"kind": "terms", "version": "1", "granted": True})
    call("POST", "/api/v1/events", json={"events": [{"kind": "page_view"}]})
    secrets = _secret_texts([c["maid_id"] for c in c1["candidates"] + c2["candidates"]])
    assert len(secrets) >= 8
    for url, body in bodies:
        assert not (_keys(body) & SECRET_KEYS), url
        text = json.dumps(body, ensure_ascii=False)
        for s in secrets:
            assert s not in text, (url, s)
        seen.add(url)
    player_routes = {r.path for r in api.routes if r.path.startswith("/api/v1/")
                     and not r.path.startswith(("/api/v1/admin", "/api/v1/line", "/api/v1/liff", "/api/v1/assets"))}
    covered = {u.split("?")[0].replace(lb, "{key}") for u in seen}
    assert player_routes <= covered, player_routes - covered        # every player endpoint was called
