"""Eras / sites / events / figures: seed upsert from a site.json-shaped body, go-live checks, live protection,
image upload. Rows use unique test codes and are deleted afterwards; uploads go to a temp ASSET_ROOT (approved asset
rows stay, as the asset guard requires; throwaway DB only)."""
import base64                                                        # upload body
import json                                                          # read the real seed data
import struct                                                        # build a tiny PNG
import zlib                                                          # PNG data / checksums
from pathlib import Path                                             # repo paths

import pytest                                                        # fixtures
from fastapi.testclient import TestClient                            # call the API in-process
from sqlalchemy import delete                                        # cleanup

from conftest import tkey                                            # unique codes
from core.database import SessionLocal                               # cleanup session
from main import api                                                 # the app
from model.era import Era, Figure, Site                              # rows to clean

client = TestClient(api)                                             # one client
A = "/api/v1/admin"                                                  # admin prefix
DATA = Path(__file__).resolve().parents[1] / "data" / "eras"         # the real data folder


def png(w: int = 4, h: int = 6) -> str:
    """A real w×h PNG as base64 (no Pillow needed)."""
    def chunk(t, d):                                                 # length + type + data + crc
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    raw = b"".join(b"\x00" + b"\x80" * (w * 3) for _ in range(h))    # filter byte + grey rows
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")     # whole file
    return base64.b64encode(data).decode()                           # body field


@pytest.fixture
def made(admin_h, tmp_path, monkeypatch):                            # codes this test made
    monkeypatch.setenv("ASSET_ROOT", str(tmp_path))                  # uploads land in a temp dir
    m = {"eras": [], "sites": [], "figures": []}                     # filled by the test
    yield m                                                          # run the test
    with SessionLocal() as db:                                       # cleanup, only ours
        db.execute(delete(Site).where(Site.code.in_(m["sites"])))    # events / pages cascade
        db.execute(delete(Era).where(Era.code.in_(m["eras"])))       # then eras (RESTRICT)
        db.execute(delete(Figure).where(Figure.id.in_(m["figures"])))   # figures, by the ids we made
        db.commit()                                                  # done


def scene(admin_h) -> str:
    r = client.post(f"{A}/assets/upload", json={"kind": "scene", "filename": "t.png", "data_b64": png()},
                    headers=admin_h)                                 # upload
    assert r.status_code == 200 and r.json()["status"] == "approved", r.text   # approved at once
    return r.json()["id"]                                            # asset id


def seed_site(admin_h, made) -> tuple[str, dict]:
    """The real 04_atago/site.json under a test era and test code; returns (site code, editor view)."""
    ec, sc = tkey("e"), tkey("s")                                    # unique codes
    made["eras"].append(ec)                                          # cleanup
    made["sites"].append(sc)                                         # cleanup
    r = client.put(f"{A}/eras/{ec}", json={"no": 999, "region": "japan", "name": {"zh": "測試時代"}}, headers=admin_h)
    assert r.status_code == 200, r.text                              # era stored
    body = json.loads((DATA / "honnoji_1582/sites/04_atago/site.json").read_text(encoding="utf-8"))   # real data
    body = {k: v for k, v in body.items() if k not in ("_comment", "id")}   # as the seed sends it
    body["era"] = {**body["era"], "id": ec}                          # under the test era
    r = client.put(f"{A}/sites/{sc}", json=body, headers=admin_h)    # seed it
    assert r.status_code == 200, r.text                              # stored
    return sc, r.json()                                              # code, view


def test_seed_matches_site_json(admin_h, made):
    sc, v = seed_site(admin_h, made)                                 # real atago data
    src = json.loads((DATA / "honnoji_1582/sites/04_atago/site.json").read_text(encoding="utf-8"))
    assert v["name"] == src["name"] and v["date"] == src["date"]     # copied as is
    assert len(v["events"]) == len(src["events"])                    # every event
    e0, s0 = v["events"][0], src["events"][0]                        # 愛宕山連歌會
    assert e0["title"] == s0["title"] and e0["altered"] == s0["altered"]   # text kept
    assert [p["kind"] for p in e0["pages"]] == [p["kind"] for p in s0["pages"]]   # page order
    assert e0["pages"][1]["figure_ids"] == []                       # placeholder names are not figure ids
    assert set(s0["pages"][1]["characters"]) <= set(v["unlinked"])  # ... and are reported back
    assert e0["pages"][0]["scene"] == s0["pages"][0]["scene"]        # scene object kept
    assert e0["mission_fee"] == s0["mission_fee"] and e0["sources"] == s0["sources"]   # new fields copied
    assert [r["text"] for r in e0["risks"]] == [r["text"] for r in s0["risks"]]   # risk texts kept
    assert all(r["character_ids"] == [] for r in e0["risks"])        # placeholder names are not figure ids
    r = client.put(f"{A}/sites/{sc}", json={**{k: v2 for k, v2 in src.items() if k not in ("_comment", "id")},
                                            "era": {**src["era"], "id": v["era"]["code"]}}, headers=admin_h)
    assert r.status_code == 200 and len(r.json()["events"]) == len(src["events"])   # again: upsert, no dupes


def test_event_and_site_live(admin_h, made):
    sc, v = seed_site(admin_h, made)                                 # real atago data
    sid, e = v["id"], v["events"][0]                                 # site, first event
    r = client.post(f"{A}/events/{e['id']}/live", json={"live": True}, headers=admin_h)   # nothing filled
    assert r.status_code == 409 and "已查證" in r.json()["detail"]["message"]   # lists what is missing
    img = scene(admin_h)                                             # approved scene
    ok = lambda t: {**(t or {}), "status": "approved"}               # noqa: E731 - CC approved this text
    pages = [{**p, "scene_asset_id": img, "narrative": ok(p["narrative"])} for p in e["pages"]]   # pictures + approved text
    pages = [{k: p[k] for k in ("kind", "scene", "scene_asset_id", "figure_ids", "narrative")} for p in pages]
    assert client.put(f"{A}/events/{e['id']}/pages", json={"pages": pages}, headers=admin_h).status_code == 200
    r = client.patch(f"{A}/events/{e['id']}", json={"sources": [{"title": "某書"}], "verified": True,
                                                    "prefer": "intelligence", "mission_fee": 50,
                                                    "repair_costs": [100] * 5}, headers=admin_h)   # 5 levels
    assert r.status_code == 200                                      # filled
    r = client.post(f"{A}/events/{e['id']}/live", json={"live": True}, headers=admin_h)   # texts still draft
    assert r.status_code == 409 and "CC 核准的文字" in r.json()["detail"]["message"]   # drafts block going live
    r = client.patch(f"{A}/events/{e['id']}", json={"title": ok(e["title"]), "altered": ok(e["altered"]),
                                                    "repair_lines": [ok(t) for t in e["repair_lines"]]}, headers=admin_h)
    assert r.status_code == 200                                      # filled
    r = client.post(f"{A}/events/{e['id']}/live", json={"live": True}, headers=admin_h)
    assert r.status_code == 200 and r.json()["live"] is True         # live
    r = client.put(f"{A}/events/{e['id']}/pages", json={"pages": [pages[0], pages[-1]]}, headers=admin_h)
    assert r.status_code == 409                                      # no history page: refused
    assert len(client.get(f"{A}/events/{e['id']}", headers=admin_h).json()["pages"]) == 3   # unchanged in DB
    r = client.patch(f"{A}/sites/by-id/{sid}", json={"letter": {"zh": "信"}, "scene_asset_id": img}, headers=admin_h)
    assert r.status_code == 200                                      # letter + scene
    r = client.post(f"{A}/sites/by-id/{sid}/live", json={"live": True}, headers=admin_h)
    assert r.status_code == 200 and r.json()["live"] is True         # site live
    r = client.post(f"{A}/events/{e['id']}/live", json={"live": False}, headers=admin_h)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "era.last_live"   # last live event
    r = client.put(f"{A}/sites/{sc}", json={"era": {"id": v["era"]["code"]}, "no": 4, "name": {"zh": "x"}},
                   headers=admin_h)                                  # seed over a live site
    assert r.status_code == 409 and r.json()["detail"]["code"] == "era.live"   # refused
    assert client.get(f"{A}/sites/by-id/{sid}", headers=admin_h).json()["name"] == v["name"]   # unchanged
    assert client.delete(f"{A}/sites/by-id/{sid}", headers=admin_h).status_code == 409   # live: no delete
    client.post(f"{A}/sites/by-id/{sid}/live", json={"live": False}, headers=admin_h)   # offline for cleanup


def test_figure_on_page_cannot_be_deleted(admin_h, made):
    sc, v = seed_site(admin_h, made)                                 # real atago data
    r = client.post(f"{A}/figures", json={"name": {"zh": "測試人物", "en": "Test", "ja": "テスト"}}, headers=admin_h)
    assert r.status_code == 200                                      # created; id made by the server
    f = r.json()                                                     # editor view
    made["figures"].append(f["id"])                                  # cleanup
    e = v["events"][0]                                               # first event
    pages = [{k: p[k] for k in ("kind", "scene", "figure_ids", "narrative")} for p in e["pages"]]   # as stored
    pages[1]["figure_ids"] = [f["id"]]                               # the test figure on page 2
    assert client.put(f"{A}/events/{e['id']}/pages", json={"pages": pages}, headers=admin_h).status_code == 200
    bad = [dict(pages[0], figure_ids=["01a21118-e876-74e0-ad66-000000000000"])] + pages[1:]   # an id that is no figure
    assert client.put(f"{A}/events/{e['id']}/pages", json={"pages": bad}, headers=admin_h).status_code == 400
    f = client.get(f"{A}/figures/{f['id']}", headers=admin_h).json()   # read back
    assert f["name"]["ja"] == "テスト" and [x["site"] for x in f["events"]] == [sc]   # 出場的史實 from the pages
    r = client.delete(f"{A}/figures/{f['id']}", headers=admin_h)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "era.figure_in_use"   # still on a page


def test_upload_rejects_non_images(admin_h, made):
    bad = base64.b64encode(b"GIF89a....").decode()                   # not PNG / JPEG
    r = client.post(f"{A}/assets/upload", json={"kind": "scene", "data_b64": bad}, headers=admin_h)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "asset.bad_image"   # refused
    r = client.post(f"{A}/assets/upload", json={"kind": "face", "data_b64": png()}, headers=admin_h)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "asset.bad_kind"   # maid kinds not uploadable
