"""0070 opaque_box (owner 12-05): measured when a picture is registered; the measure itself on clear / solid pictures.
Uses a temp ASSET_ROOT and the throwaway DB; deletes the pending row it made (by id)."""
import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image                                                # test pictures

from controller.asset import opaque_box                              # the measure
from core.database import SessionLocal                               # read back
from main import api                                                 # the app
from model.asset import Asset                                        # the row

client = TestClient(api)


def _png(mode: str, box=None) -> bytes:                              # a 100x200 picture; box: the part painted solid
    im = Image.new(mode, (100, 200), (0, 0, 0, 0) if mode == "RGBA" else (0, 0, 0))
    if box: im.paste((255, 0, 0, 255) if mode == "RGBA" else (255, 0, 0), box)
    b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()


def test_measure():
    assert opaque_box(_png("RGBA", (10, 20, 60, 180))) == [0.1, 0.1, 0.6, 0.9]   # painted part, as shares
    assert opaque_box(_png("RGBA")) is None                         # all clear
    assert opaque_box(_png("RGB")) is None                          # no alpha


def test_register_measures(one_maid, admin_h, tmp_path, monkeypatch):
    monkeypatch.setenv("ASSET_ROOT", str(tmp_path))                 # files under a temp root
    f = tmp_path / "fig.png"; f.write_bytes(_png("RGBA", (25, 0, 75, 200)))
    r = client.post("/api/v1/admin/assets", json={"kind": "full_body", "maid_id": one_maid, "model": "test", "path": str(f)}, headers=admin_h)
    assert r.status_code == 200, r.text
    with SessionLocal() as db:
        a = db.get(Asset, r.json()["id"])                            # read back from the DB
        try:
            assert a.opaque_box == [0.25, 0.0, 0.75, 1.0]
        finally:
            db.delete(a); db.commit()                                # pending: deletable; only the row this test made
