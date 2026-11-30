"""Assets: register under ASSET_ROOT (server computes sha256), review, serve; the DB trigger keeps approved rows
immutable and undeletable, only owner links may be cut when an owner is deleted. Uses a temp ASSET_ROOT; the asset
rows themselves stay in the throwaway DB (they can never be deleted)."""
import hashlib
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, text
from sqlalchemy.exc import DBAPIError

from core.database import SessionLocal
from helper import maid_files
from main import api
from model.asset import Asset
from model.player import Player

client = TestClient(api)


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setenv("ASSET_ROOT", str(tmp_path))
    return tmp_path


def _candidate(players):
    h, pid = players()
    c = client.get("/api/v1/maid/candidates", headers=h).json()["candidates"][0]
    return h, pid, c["maid_id"]


def _file(root, name="a.png", data=None):
    p = root / name
    p.write_bytes(data or uuid.uuid4().bytes * 8)
    return p


def test_register_review_serve(players, admin_h, root):
    h, pid, cid = _candidate(players)
    f = _file(root)
    base = {"kind": "full_body", "maid_id": cid, "model": "z_image_turbo", "seed": 7, "prompt": "p", "style": "novel"}
    r = client.post("/api/v1/admin/assets", json={**base, "path": "/etc/hostname"}, headers=admin_h)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "asset.outside_root"
    r = client.post("/api/v1/admin/assets", json={**base, "path": str(f), "sha256": "0" * 64}, headers=admin_h)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "asset.sha256_mismatch"
    r = client.post("/api/v1/admin/assets", json={**base, "kind": "exterior", "path": str(f)}, headers=admin_h)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "asset.no_owner"     # a mansion kind needs a mansion
    r = client.post("/api/v1/admin/assets", json={**base, "path": str(f)}, headers=admin_h)
    assert r.status_code == 200
    a = r.json()
    assert a["status"] == "pending" and a["sha256"] == hashlib.sha256(f.read_bytes()).hexdigest()
    assert client.get(f"/api/v1/assets/{a['id']}").status_code == 404          # pending: not served
    cand = client.get("/api/v1/maid/candidates", headers=h).json()["candidates"][0]
    assert a["id"] not in [i["id"] for i in cand["images"]]         # (pooled maids may have older images)

    r = client.post(f"/api/v1/admin/assets/{a['id']}/approve", json={"note": "好"}, headers=admin_h)
    assert r.status_code == 200 and r.json()["status"] == "approved" and r.json()["reviewed_at"]
    r = client.post(f"/api/v1/admin/assets/{a['id']}/approve", json={}, headers=admin_h)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "asset.bad_move"   # approved -> approved
    r = client.post(f"/api/v1/admin/assets/{a['id']}/reject", json={"note": "改主意"}, headers=admin_h)
    assert r.status_code == 200 and r.json()["status"] == "rejected"  # owner 2026-11-24: approved -> rejected
    assert client.get(f"/api/v1/assets/{a['id']}").status_code == 404          # rejected: not served
    r = client.post(f"/api/v1/admin/assets/{a['id']}/approve", json={"note": "好"}, headers=admin_h)
    assert r.status_code == 200 and r.json()["status"] == "approved"  # and back
    r = client.delete(f"/api/v1/admin/assets/{a['id']}", headers=admin_h)
    assert r.status_code == 409
    r = client.get(f"/api/v1/assets/{a['id']}")
    assert r.status_code == 200 and r.content == f.read_bytes()
    cand = client.get("/api/v1/maid/candidates", headers=h).json()["candidates"][0]
    assert a["id"] in [i["id"] for i in cand["images"]] and all("path" not in i for i in cand["images"])
    assert a["id"] in [x["id"] for x in client.get("/api/v1/admin/assets", params={"maid_id": cid}, headers=admin_h).json()]

    aid = uuid.UUID(a["id"])                                          # the DB itself refuses, not only the API
    for sql in ("UPDATE game.asset SET status = 'pending' WHERE id = :i",       # never back to pending
                "UPDATE game.asset SET prompt = 'x' WHERE id = :i",
                "DELETE FROM game.asset WHERE id = :i"):
        with SessionLocal() as db, pytest.raises(DBAPIError, match="approved|content|rejected"):
            db.execute(text(sql), {"i": aid})
    with SessionLocal() as db, pytest.raises(DBAPIError, match="owner"):
        db.execute(text("UPDATE game.asset SET maid_id = gen_random_uuid() WHERE id = :i"), {"i": aid})
    with SessionLocal() as db:
        a2 = db.get(Asset, aid)
        assert a2.status == "approved" and a2.review_note == "好" and a2.origin["maid"]["id"] == cid


def test_pending_content_frozen_rejected_deletable(players, admin_h, root):
    _, _, cid = _candidate(players)
    f = _file(root, "b.png")
    a = client.post("/api/v1/admin/assets", json={"kind": "face", "maid_id": cid, "model": "m", "path": str(f)},
                    headers=admin_h).json()
    aid = uuid.UUID(a["id"])
    with SessionLocal() as db, pytest.raises(DBAPIError, match="content"):
        db.execute(text("UPDATE game.asset SET prompt = 'changed' WHERE id = :i"), {"i": aid})
    assert client.post(f"/api/v1/admin/assets/{a['id']}/reject", json={"note": "臉歪了"}, headers=admin_h).status_code == 200
    with SessionLocal() as db, pytest.raises(DBAPIError, match="rejected"):
        db.execute(text("UPDATE game.asset SET status = 'pending' WHERE id = :i"), {"i": aid})   # never back to pending
    assert client.delete(f"/api/v1/admin/assets/{a['id']}", headers=admin_h).status_code == 200
    with SessionLocal() as db:
        assert db.get(Asset, aid) is None


def test_truncate_refused():
    with SessionLocal() as db, pytest.raises(DBAPIError, match="truncated"):
        db.execute(text("TRUNCATE game.asset CASCADE"))               # CASCADE: past the era tables' FKs to the guard


def test_mansion_image(players, admin_h, root):
    h, _ = players()
    m = client.get("/api/v1/mansion", headers=h).json()
    f = _file(root, "m.png")
    a = client.post("/api/v1/admin/assets", json={"kind": "floor_plan", "mansion_id": m["id"], "model": "m",
                                                  "variant": "1F", "path": str(f)}, headers=admin_h).json()
    client.post(f"/api/v1/admin/assets/{a['id']}/approve", json={}, headers=admin_h)
    imgs = client.get("/api/v1/mansion", headers=h).json()["images"]
    assert [(i["id"], i["kind"], i["variant"]) for i in imgs] == [(a["id"], "floor_plan", "1F")]


def test_player_deleted_assets_kept(players, admin_h, root):
    """Owner decision: approved files stay forever; deleting the player only cuts the link (origin keeps whose)."""
    h, pid = players()
    m = client.get("/api/v1/mansion", headers=h).json()
    f = _file(root, "keep.png")
    a = client.post("/api/v1/admin/assets", json={"kind": "exterior", "mansion_id": m["id"], "model": "m",
                                                  "path": str(f)}, headers=admin_h).json()
    client.post(f"/api/v1/admin/assets/{a['id']}/approve", json={}, headers=admin_h)
    with SessionLocal() as db:
        db.execute(delete(Player).where(Player.id == pid))           # no longer refused by the trigger
        db.commit()
        kept = db.get(Asset, uuid.UUID(a["id"]))
        assert kept.status == "approved" and kept.mansion_id is None and kept.path == str(f)
        assert kept.origin["mansion"] == {"id": m["id"], "full_name": m["full_name"], "seed": kept.origin["mansion"]["seed"]}
    assert client.get(f"/api/v1/assets/{a['id']}").status_code == 200      # still served


def test_delete_maid_keeps_assets(players, admin_h, root):
    """Owner 11-27: an admin can remove a maid nobody holds; her pictures stay, only the link is cleared."""
    h, pid = players()
    m = client.post("/api/v1/admin/maids/roll", json={"seed": uuid.uuid4().int % 10**9 + 1, "player_id": str(pid)},
                    headers=admin_h).json()[0]                       # a new maid of this player, in nobody's set
    f = _file(root, "del.png")
    a = client.post("/api/v1/admin/assets", json={"kind": "face", "maid_id": m["id"], "model": "m", "path": str(f)},
                    headers=admin_h).json()                          # one picture of her
    assert (maid_files.MAIDS_DIR / m["id"]).is_dir()                 # her folder exists
    assert client.delete(f"/api/v1/admin/maids/{m['id']}", headers=admin_h).json() == {"deleted": m["id"]}
    assert client.delete(f"/api/v1/admin/maids/{m['id']}", headers=admin_h).status_code == 404   # gone
    assert not (maid_files.MAIDS_DIR / m["id"]).exists()             # her folder too
    with SessionLocal() as db:
        kept = db.get(Asset, uuid.UUID(a["id"]))                     # the picture row
        assert kept is not None and kept.maid_id is None and kept.path == str(f)   # kept, link cleared
    assert f.exists()                                                # the file itself untouched


def test_delete_held_maid_refused(players, admin_h):
    h, pid, cid = _candidate(players)                                # offered to a player
    assert client.delete(f"/api/v1/admin/maids/{cid}", headers=admin_h).status_code == 409
