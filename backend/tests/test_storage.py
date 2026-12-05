"""S3 copy of asset files (provider/file_store, 0015): with MEDIA_STORAGE=s3 a registered file (and its same-name
.json) goes to the bucket under its path relative to ASSET_ROOT before the DB row; players and the admin get a
redirect to a signed CloudFront URL; the backfill copies older local rows. The bucket is faked (a dict) and the
CloudFront key is made here: no AWS call, nothing costs money. Rows stay in the throwaway DB."""
import base64
import datetime as dt
import uuid
from urllib.parse import parse_qs, urlparse

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from main import api
from provider import file_store

client = TestClient(api)


class FakeS3:                                                        # stands in for S3Store
    name = "s3"

    def __init__(self):
        self.objects: dict[str, tuple[bytes, str]] = {}              # key -> (bytes, content type)

    def put(self, key, data, content_type):
        self.objects[key] = (data, content_type)

    def get(self, key):
        return self.objects[key][0]

    def delete(self, key):
        self.objects.pop(key, None)


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setenv("ASSET_ROOT", str(tmp_path))
    return tmp_path


@pytest.fixture
def s3(monkeypatch):
    fake = FakeS3()
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)   # a throwaway CloudFront key
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL,
                            serialization.NoEncryption())
    monkeypatch.setenv("MEDIA_STORAGE", "s3")
    monkeypatch.setenv("MEDIA_PUBLIC_URL", "https://media.test")
    monkeypatch.setenv("MEDIA_CF_KEY_PAIR_ID", "KTEST")
    monkeypatch.setenv("MEDIA_CF_PRIVATE_KEY", base64.b64encode(pem).decode())
    monkeypatch.setenv("MEDIA_URL_TTL_S", "600")
    monkeypatch.setattr(file_store, "s3", lambda: fake)
    file_store._signer.cache_clear()                                 # sign with this test's key
    yield fake
    file_store._signer.cache_clear()


def _maid(players):                                                  # kept for the callers' signature; see one_maid
    raise AssertionError("use the one_maid fixture")


def _png(root, rel):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"\x89PNG" + uuid.uuid4().bytes * 8)
    return p


def test_s3_failure_makes_no_row(one_maid, players, admin_h, root, s3, monkeypatch):
    mid = one_maid
    p = _png(root, f"figures/maids/{mid}/{uuid.uuid4()}.png")

    def boom(*a, **k):
        raise ConnectionError("down")
    monkeypatch.setattr(s3, "put", boom)
    r = client.post("/api/v1/admin/assets", headers=admin_h,
                    json={"kind": "full_body", "maid_id": mid, "path": str(p), "model": "m"})
    assert r.status_code == 502 and r.json()["detail"]["code"] == "asset.s3_failed"
    assert "ConnectionError" in r.json()["detail"]["message"]        # the type only
    r = client.get("/api/v1/admin/assets", params={"maid_id": mid}, headers=admin_h)
    assert str(p) not in [x["path"] for x in r.json()]               # no DB row without the S3 copy


def test_local_then_backfill(one_maid, players, admin_h, root, s3, monkeypatch):
    mid = one_maid
    p = _png(root, f"figures/maids/{mid}/{uuid.uuid4()}.png")
    monkeypatch.setenv("MEDIA_STORAGE", "local")                    # before S3 was set up
    a = client.post("/api/v1/admin/assets", headers=admin_h,
                    json={"kind": "full_body", "maid_id": mid, "path": str(p), "model": "m"}).json()
    assert a["storage"] == "local" and a["s3_key"] is None and not s3.objects
    r = client.get(f"/api/v1/admin/assets/{a['id']}/file", headers=admin_h, follow_redirects=False)
    assert r.status_code == 200 and r.content == p.read_bytes()      # served from ai-02
    assert client.post("/api/v1/admin/assets/sync-s3", headers=admin_h).json()["detail"]["code"] == "asset.no_s3"

    monkeypatch.setenv("MEDIA_STORAGE", "s3")                       # S3 is ready now
    r = client.post("/api/v1/admin/assets/sync-s3", params={"limit": 1000}, headers=admin_h)
    assert r.status_code == 200 and a["id"] in r.json()["uploaded"]
    key = p.relative_to(root).as_posix()
    assert s3.objects[key][0] == p.read_bytes()
    b = client.get(f"/api/v1/admin/assets/{a['id']}", headers=admin_h).json()
    assert b["storage"] == "s3" and b["s3_key"] == key and b["s3_at"]   # read back from the DB
