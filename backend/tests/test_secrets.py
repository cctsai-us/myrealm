"""Story secrets (backstory, cover, deepened, ch7_secret ...) never leave the server through any player endpoint.
Checks every player-facing endpoint for the secret keys AND for the secret texts themselves. Fake LINE + gpu_mgmt."""
import json                                                          # bodies as text
import uuid                                                          # maid ids

import pytest                                                        # fixtures
from fastapi.testclient import TestClient                            # call the API in-process
from sqlalchemy import delete, select                                # cleanup

from conftest import tkey                                            # unique catalog keys
from core.database import SessionLocal                               # DB session
from main import api                                                 # the app (and its route list)
from model.maid import Maid, Outfit                                  # secrets source, cleanup
from model.pbl import Account, PointKind                             # cleanup; books are never deleted

client = TestClient(api)                                             # one client for the module
SECRET_KEYS = {"backstory", "cover", "deepened", "ch7_secret", "affiliation", "relation_to_former_master"}   # never sent


def _keys(x) -> set:                                                 # every dict key anywhere in a JSON body
    if isinstance(x, dict):                                          # an object
        return set(x) | set().union(*(_keys(v) for v in x.values()))   # its keys + nested
    if isinstance(x, list):                                          # a list
        return set().union(*(_keys(v) for v in x)) if x else set()  # nested
    return set()                                                     # a value: no keys


def _secret_texts(maid_ids) -> list[str]:                            # the secret sentences of these maids
    out = []                                                         # collected texts
    with SessionLocal() as db:                                       # read from the DB
        for mid in maid_ids:                                         # each maid
            m = db.get(Maid, uuid.UUID(mid))                         # her row
            out += [v for v in m.profile["backstory"].values() if isinstance(v, str)]   # backstory texts
            out += [m.personality[k] for k in ("cover", "deepened") if k in m.personality]   # hidden personality
    return out                                                       # must appear in no response


@pytest.fixture
def board(admin_h):                                                  # outfit + point kind + leaderboard for the test
    """A test point kind + leaderboard; listed before `players`, so removed after the players (and their ledger)."""
    k, lb, o = tkey("k"), tkey("lb"), tkey("o")                      # unique keys
    client.put(f"/api/v1/admin/outfits/{o}", json={"name": "測試服裝"}, headers=admin_h)   # outfit
    client.put(f"/api/v1/admin/point-kinds/{k}", json={"name": "測試"}, headers=admin_h)   # point kind
    client.put(f"/api/v1/admin/leaderboards/{lb}", json={"name": "測試榜", "point_kind": k, "periods": ["weekly"],
                                                         "tz": "Asia/Taipei"}, headers=admin_h)   # board
    yield k, lb, o                                                   # the test uses them
    client.delete(f"/api/v1/admin/leaderboards/{lb}", headers=admin_h)   # cleanup board
    with SessionLocal() as db:                                       # cleanup the rest
        db.execute(delete(PointKind).where(PointKind.key == k, PointKind.key.not_in(select(Account.kind))))   # point kind, unless it has a book
        db.execute(delete(Outfit).where(Outfit.code == o))          # its maid_outfit rows went with the player
        db.commit()                                                  # done


def test_no_secret_in_any_player_endpoint(board, players, admin_h, put_setting):   # call every player route
    put_setting("maid_reroll_max", 3)                                # allow a reroll
    k, lb, o = board                                                 # test catalog
    h, pid = players()                                               # one player
    client.post("/api/v1/admin/points", json={"player_id": str(pid), "kind": k, "delta": 3, "reason": "測試"},
                headers=admin_h)                                     # a ledger row so /player/points has content
    seen, bodies = set(), []                                         # urls called, their bodies
    def call(method, url, **kw):                                     # call as the player, keep the body
        r = client.request(method, url, headers=h, **kw)             # request
        assert r.status_code == 200, (url, r.text)                   # must work
        bodies.append((url, r.json()))                               # check later
        return r.json()                                              # for the next step
    c1 = call("GET", "/api/v1/maid/candidates")                      # first set
    c2 = call("POST", "/api/v1/maid/candidates/reroll")              # second set
    call("POST", "/api/v1/maid/choose", json={"candidate_id": c2["candidates"][0]["id"], "name": "測"})   # choose
    pm = call("GET", "/api/v1/maid")                                 # my maid
    client.post(f"/api/v1/admin/maids/{pm['id']}/outfits", json={"outfit_code": o, "player_id": str(pid)}, headers=admin_h)   # grant outfit
    call("PUT", "/api/v1/maid/outfit", json={"outfit_code": o})      # wear it
    call("GET", "/api/v1/maid/candidates")                           # after choosing
    for url in ("/api/v1/player", "/api/v1/mansion", "/api/v1/player/points", "/api/v1/player/badges",
                "/api/v1/leaderboards", f"/api/v1/leaderboards/{lb}"):   # was /me, /member, /me/points, /me/badges
        call("GET", url)                                             # each GET route
    call("PATCH", "/api/v1/player", json={"locale": "zh-TW"})        # was PATCH /member
    call("POST", "/api/v1/player/consents", json={"kind": "terms", "version": "1", "granted": True})   # was /member/consents
    call("POST", "/api/v1/player/events", json={"events": [{"kind": "page_view"}]})   # was /events
    secrets = _secret_texts([c["maid_id"] for c in c1["candidates"] + c2["candidates"]])   # every offered maid
    assert len(secrets) >= 8                                         # enough to be a real check
    for url, body in bodies:                                         # every response
        assert not (_keys(body) & SECRET_KEYS), url                  # no secret key
        text = json.dumps(body, ensure_ascii=False)                  # as text
        for s in secrets:                                            # no secret sentence
            assert s not in text, (url, s)
        seen.add(url)                                                # covered
    player_routes = {r.path for r in api.routes if r.path.startswith("/api/v1/")
                     and not r.path.startswith(("/api/v1/admin", "/api/v1/line", "/api/v1/liff", "/api/v1/assets"))}   # every player route
    covered = {u.split("?")[0].replace(lb, "{key}") for u in seen}   # what we called
    assert player_routes <= covered, player_routes - covered        # every player endpoint was called
