"""The envelope's inbox (owner 12-04): first look sends letter_rules.start_events random event letters; at most
letter_rules.inbox_rows rows; unread = never opened; opening stores the click ts once. Era data is replaced by this
test's own published events (no era.json read); only this test's players and their letters are made and deleted."""
import uuid                                                          # unique event ids

import pytest                                                        # fixtures
from fastapi.testclient import TestClient                            # call the API in-process

from controller import letter                                        # the code under test (its event list is faked)
from core.database import SessionLocal                               # read the rows back
from main import api                                                 # the app
from model.player_letter import PlayerLetterRepo                     # the inbox table

client = TestClient(api)                                             # one client


@pytest.fixture
def events(monkeypatch):                                             # this test's published events (3 of them)
    evs = [{"id": uuid.uuid4().hex[:12], "status": "published", "letter": {"zh_tw": f"主旨{i}\n內文", "en": f"Subject {i}\nBody"}, "pages": []} for i in range(3)]
    picks = [("test_era", {}, {}, ev) for ev in evs]                 # (era code, era.json, site, event)
    monkeypatch.setattr(letter, "_picks", lambda db: picks)         # no real era data
    return evs


def test_first_look_sends_start_events(players, events, put_setting):
    put_setting("letter_rules", {"inbox_rows": 8, "start_events": 2}); put_setting("starting_maids", 0)   # new players: no maids needed here
    h, pid = players()
    rows = client.get("/api/v1/player/letters", headers=h).json()["letters"]
    assert len(rows) == 2 and all(r["unread"] for r in rows)        # two random event letters, both bold
    assert {r["subject"]["zh_tw"] for r in rows} <= {"主旨0", "主旨1", "主旨2"}   # subject = the letter's first line
    assert len(client.get("/api/v1/player/letters", headers=h).json()["letters"]) == 2   # second look: no new letters
    with SessionLocal() as db:
        got = PlayerLetterRepo(db).list(pid, 10)                     # read back from the DB
        assert len(got) == 2 and all(x.sent_at > 0 and x.clicked_at is None and x.kind == "event" for x in got)


def test_rows_capped(players, events, put_setting):
    put_setting("letter_rules", {"inbox_rows": 1, "start_events": 3}); put_setting("starting_maids", 0)   # new players: no maids needed here
    h, _ = players()
    assert len(client.get("/api/v1/player/letters", headers=h).json()["letters"]) == 1   # at most inbox_rows


def test_open_stores_click_once(players, events, put_setting):
    put_setting("letter_rules", {"inbox_rows": 8, "start_events": 2}); put_setting("starting_maids", 0)   # new players: no maids needed here
    h, pid = players()
    first = client.get("/api/v1/player/letters", headers=h).json()["letters"][0]
    r = client.post(f"/api/v1/player/letters/{first['id']}/open", headers=h)
    assert r.status_code == 200 and r.json()["event_id"] in {e["id"] for e in events}
    with SessionLocal() as db:
        t1 = PlayerLetterRepo(db).get(pid, uuid.UUID(first["id"])).clicked_at
    assert t1 and t1 > 0                                             # click ts stored
    client.post(f"/api/v1/player/letters/{first['id']}/open", headers=h)   # open again
    with SessionLocal() as db:
        assert PlayerLetterRepo(db).get(pid, uuid.UUID(first["id"])).clicked_at == t1   # first click kept
    rows = {r["id"]: r for r in client.get("/api/v1/player/letters", headers=h).json()["letters"]}
    assert rows[first["id"]]["unread"] is False                      # no longer bold
    assert client.get("/api/v1/player/letters", headers=h).json()["unread"] == 1   # one left: the red dot stays
    for r in rows.values():
        client.post(f"/api/v1/player/letters/{r['id']}/open", headers=h)
    assert client.get("/api/v1/player/letters", headers=h).json()["unread"] == 0   # owner 12-05: all read = no red dot


def test_other_players_letter_is_not_found(players, events, put_setting):
    put_setting("letter_rules", {"inbox_rows": 8, "start_events": 2}); put_setting("starting_maids", 0)   # new players: no maids needed here
    h1, _ = players()
    h2, _ = players()
    lid = client.get("/api/v1/player/letters", headers=h1).json()["letters"][0]["id"]
    assert client.post(f"/api/v1/player/letters/{lid}/open", headers=h2).status_code == 404   # not theirs
    assert client.post("/api/v1/player/letters/nope/open", headers=h2).status_code == 404     # not an id


def test_pages_and_neighbors(players, events, put_setting):
    put_setting("letter_rules", {"inbox_rows": 2, "start_events": 3}); put_setting("starting_maids", 0)   # 3 letters, 2 per page
    h, _ = players()
    p0 = client.get("/api/v1/player/letters", headers=h).json()
    p1 = client.get("/api/v1/player/letters?page=1", headers=h).json()
    assert (p0["pages"], p0["rows"], len(p0["letters"]), p1["page"], len(p1["letters"])) == (2, 2, 2, 1, 1)   # owner 12-05: << >> pages
    assert client.get("/api/v1/player/letters?page=9", headers=h).json()["page"] == 1   # past the end: the last page
    order = [r["id"] for r in p0["letters"] + p1["letters"]]         # newest first
    mid = client.post(f"/api/v1/player/letters/{order[1]}/open", headers=h).json()
    assert (mid["prev_id"], mid["next_id"]) == (order[0], order[2])  # << newer, >> older
    first = client.post(f"/api/v1/player/letters/{order[0]}/open", headers=h).json()
    last = client.post(f"/api/v1/player/letters/{order[2]}/open", headers=h).json()
    assert first["prev_id"] is None and last["next_id"] is None      # the ends: no button that way
