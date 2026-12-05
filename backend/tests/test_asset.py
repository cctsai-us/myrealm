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


def _candidate(players, mid):                                        # a player + a new non-era maid (one_maid)
    h, pid = players()
    return h, pid, mid


def _file(root, name="a.png", data=None):
    p = root / name
    p.write_bytes(data or uuid.uuid4().bytes * 8)
    return p


def test_register_review_serve(one_maid, players, admin_h, root):
    h, pid, cid = _candidate(players, one_maid)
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


def test_pending_content_frozen_rejected_deletable(one_maid, players, admin_h, root):
    _, _, cid = _candidate(players, one_maid)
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


def test_delete_held_maid_refused(one_maid, players, admin_h):
    h, pid, cid = _candidate(players, one_maid)
    from model.maid import MaidRepo, PlayerMaid
    with SessionLocal() as db:                                       # this player holds her (test setup)
        MaidRepo(db).add(PlayerMaid(player_id=pid, maid_id=cid, data={})); MaidRepo(db).commit()
    assert client.delete(f"/api/v1/admin/maids/{cid}", headers=admin_h).status_code == 409


def test_other_sets_selected(one_maid, players, admin_h, root):     # owner 12-04: set 2-5 pictures go, set 1 stays
    h, pid, cid = _candidate(players, one_maid)
    base = {"kind": "full_body", "maid_id": cid, "model": "z_image_turbo", "seed": 7, "prompt": "p", "style": "novel"}
    ids = {}
    for v in ("s1_era_front", "s2_era_front", "era_front"):          # set 1, set 2, no set (fig-maids)
        r = client.post("/api/v1/admin/assets", json={**base, "path": str(_file(root, f"{v}.png")), "variant": v}, headers=admin_h)
        assert r.status_code == 200 and r.json()["variant"] == v
        ids[v] = uuid.UUID(r.json()["id"])
    with SessionLocal() as db:
        from model.asset import AssetRepo
        got = {a.id for a in AssetRepo(db).of_other_sets(1)}        # read only: nothing is deleted here
    assert ids["s2_era_front"] in got and ids["s1_era_front"] not in got and ids["era_front"] not in got


def _glb() -> bytes:                                                 # a tiny binary glTF: header + one JSON chunk, unique each time
    js = ('{"asset":{"version":"2.0"},"extras":"%s"}' % uuid.uuid4().hex).encode(); js += b" " * (-len(js) % 4)   # 4-byte aligned
    return b"glTF" + (2).to_bytes(4, "little") + (20 + len(js)).to_bytes(4, "little") + len(js).to_bytes(4, "little") + b"JSON" + js


def test_upload_glb_reads_back(root, admin_h):                       # owner 12-05: custom buildings as glb in the media pool
    import base64                                                    # upload body
    raw = _glb()
    r = client.post("/api/v1/admin/assets/upload", headers=admin_h, json={"kind": "media", "filename": "b.glb", "data_b64": base64.b64encode(raw).decode()})
    assert r.status_code == 200 and r.json()["status"] == "approved", r.text   # approved at once
    got = client.get(f"/api/v1/assets/{r.json()['id']}?w=0")       # the file the 3D page downloads
    assert got.status_code == 200 and got.content == raw             # byte for byte, never resized


def test_upload_glb_not_media_is_400(root, admin_h):
    import base64
    r = client.post("/api/v1/admin/assets/upload", headers=admin_h, json={"kind": "scene", "filename": "b.glb", "data_b64": base64.b64encode(_glb()).decode()})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "asset.bad_kind"
    assert not any(root.rglob("*.glb"))                              # nothing written
