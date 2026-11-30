"""Admin sign-in for the admin site: a Cloudflare Access token (Cf-Access-Jwt-Assertion) signed by the team's key, with
this application's aud and the team issuer; scripts keep X-Admin-Key. Cloudflare is faked: a test RSA key pair, the
public key served through a stubbed PyJWKClient (no network). Also: the admin file route serves pending files."""
import time
import uuid

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from dependency import admin as admin_dep
from main import api

client = TestClient(api)
TEAM, AUD = "test-team.cloudflareaccess.com", "test-aud-" + uuid.uuid4().hex


@pytest.fixture
def access(monkeypatch):
    """Access configured for a test team; returns a function that signs tokens like Cloudflare would."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)   # a key that is not the team's

    class FakeJWKS:                                                   # stands in for the team's /cdn-cgi/access/certs
        def __init__(self, url):
            assert url == f"https://{TEAM}/cdn-cgi/access/certs"

        def get_signing_key_from_jwt(self, token):
            return type("K", (), {"key": key.public_key()})()

    monkeypatch.setenv("CF_ACCESS_TEAM_DOMAIN", TEAM)
    monkeypatch.setenv("CF_ACCESS_AUD", AUD)
    monkeypatch.setenv("ADMIN_KEY", "test-admin-" + uuid.uuid4().hex)
    monkeypatch.setattr(admin_dep.jwt, "PyJWKClient", FakeJWKS)
    monkeypatch.setattr(admin_dep, "_jwks", {})

    def sign(aud=AUD, iss=f"https://{TEAM}", exp=60, signer=key, email="owner@example.com", common_name=None):
        claims = {"aud": [aud], "iss": iss, "exp": int(time.time()) + exp}   # what every Access token carries
        if email: claims["email"] = email                             # a person's login
        if common_name: claims["common_name"] = common_name           # a service token's login: its client id
        return jwt.encode(claims, signer, algorithm="RS256")
    sign.other = other
    return sign


def _get(token=None, key=None):
    h = {}
    if token: h["Cf-Access-Jwt-Assertion"] = token
    if key: h["X-Admin-Key"] = key
    return client.get("/api/v1/admin/settings", headers=h)


def test_access_token_signs_in(access):
    assert _get(access()).status_code == 200


def test_bad_tokens_and_no_sign_in_are_refused(access):
    assert _get().status_code == 401                                  # nothing
    assert _get(access(aud="another-app")).status_code == 401        # another Access application
    assert _get(access(iss="https://evil.cloudflareaccess.com")).status_code == 401
    assert _get(access(exp=-10)).status_code == 401                  # expired
    assert _get(access(signer=access.other)).status_code == 401      # not signed by the team key
    assert _get("not-a-jwt").status_code == 401
    r = _get()
    assert r.json()["detail"]["code"] == "admin.unauthorized"


def test_admin_key_still_works_for_scripts(access, monkeypatch):
    import os
    assert _get(key=os.environ["ADMIN_KEY"]).status_code == 200
    assert _get(key="wrong").status_code == 401


def test_e2e_service_token_signs_in(access, monkeypatch):            # the allowed service token (no email)
    monkeypatch.setenv("CF_ACCESS_E2E_ID", "e2e-" + uuid.uuid4().hex)
    import os
    assert _get(access(email=None, common_name=os.environ["CF_ACCESS_E2E_ID"])).status_code == 200


def test_other_service_tokens_are_refused(access, monkeypatch):      # any other service token, or none configured
    monkeypatch.setenv("CF_ACCESS_E2E_ID", "e2e-" + uuid.uuid4().hex)
    assert _get(access(email=None, common_name="someone-else")).status_code == 401
    assert _get(access(email=None)).status_code == 401                # neither email nor common_name
    monkeypatch.delenv("CF_ACCESS_E2E_ID")
    assert _get(access(email=None, common_name="")).status_code == 401   # not configured: empty never matches


def test_access_off_when_not_configured(access, monkeypatch):
    monkeypatch.delenv("CF_ACCESS_AUD")
    assert _get(access()).status_code == 401                          # a token alone is not enough without config


def test_admin_file_serves_pending_but_players_do_not(players, admin_h, tmp_path, monkeypatch):
    monkeypatch.setenv("ASSET_ROOT", str(tmp_path))
    h, _ = players()
    cid = client.get("/api/v1/maid/candidates", headers=h).json()["candidates"][0]["maid_id"]
    f = tmp_path / "p.png"
    f.write_bytes(uuid.uuid4().bytes * 8)
    a = client.post("/api/v1/admin/assets", json={"kind": "full_body", "maid_id": cid, "model": "m", "seed": 1,
                                                  "prompt": "p", "style": "s", "path": str(f)}, headers=admin_h).json()
    assert a["status"] == "pending"
    assert client.get(f"/api/v1/assets/{a['id']}").status_code == 404                     # players: approved only
    r = client.get(f"/api/v1/admin/assets/{a['id']}/file", headers=admin_h)
    assert r.status_code == 200 and r.content == f.read_bytes()
    assert client.get(f"/api/v1/admin/assets/{a['id']}/file").status_code == 401         # no sign-in
    assert client.get(f"/api/v1/admin/assets/{uuid.uuid4()}/file", headers=admin_h).status_code == 404
