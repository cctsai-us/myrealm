"""Mansions: rolled once with gen_personas.roll_mansion, initial rooms from a setting, unlock. Fake LINE."""
import threading
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select

from core.database import SessionLocal
from main import api
from model.mansion import Mansion, MansionRoom
from provider import personas

client = TestClient(api)


def test_mansion_rolled_once(players, put_setting):
    put_setting("mansion_initial_rooms", ["hall"])
    h, pid = players()
    r = client.get("/api/v1/mansion", headers=h)
    assert r.status_code == 200
    body = r.json()
    with SessionLocal() as db:                                       # read back + same seed -> same mansion
        m = db.scalars(select(Mansion).where(Mansion.player_id == pid)).one()
        expect = personas.roll_mansion(m.seed)
        assert m.full_name == expect["full_name"] == body["full_name"]
        assert m.floor_plan == expect["floor_plan"] and m.rooms == expect["rooms"]
        assert m.destination_id == expect["destination"]["id"] and m.style_id == expect["style"]["id"]
        assert m.traits_version == personas.mansion_traits_version()
        rooms = {x.room: x for x in db.scalars(select(MansionRoom).where(MansionRoom.mansion_id == m.id))}
        cells = [c for f in expect["floor_plan"] for c in f["cells"]]
        assert set(rooms) == {c["room"] for c in cells} and len(rooms) == len(cells)
        assert [k for k, x in rooms.items() if x.state == "unlocked"] == ["hall"]
    hall = [c for f in body["floor_plan"] for c in f["cells"] if c["room"] == "hall"][0]
    assert hall["state"] == "unlocked" and hall["rect"] == [0.32, 0, 0.36, 1]
    assert set(body["attributes"]) == {"size", "accent_color", "landmark", "garden", "lamp_color", "ambience"}
    assert client.get("/api/v1/mansion", headers=h).json()["id"] == body["id"]


def test_concurrent_first_calls_make_one_mansion(players):
    h, pid = players()
    out = []
    ts = [threading.Thread(target=lambda: out.append(client.get("/api/v1/mansion", headers=h))) for _ in range(4)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert all(r.status_code == 200 for r in out) and len({r.json()["id"] for r in out}) == 1


def test_unlock_room(players, admin_h):
    h, _ = players()
    body = client.get("/api/v1/mansion", headers=h).json()
    room = next(c["room"] for f in body["floor_plan"] for c in f["cells"] if c["state"] == "locked")
    url = f"/api/v1/admin/mansions/{body['id']}/rooms/{room}/unlock"
    assert client.post(url).status_code == 401
    r = client.post(url, headers=admin_h)
    assert r.status_code == 200 and r.json()["state"] == "unlocked"
    first = r.json()["unlocked_at"]
    assert client.post(url, headers=admin_h).json()["unlocked_at"] == first      # idempotent
    with SessionLocal() as db:
        assert db.get(MansionRoom, (uuid.UUID(body["id"]), room)).state == "unlocked"
    r = client.post(f"/api/v1/admin/mansions/{body['id']}/rooms/nope/unlock", headers=admin_h)
    assert r.status_code == 404 and r.json()["detail"]["code"] == "mansion.no_room"
