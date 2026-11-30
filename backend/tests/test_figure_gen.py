"""Catalog import: uuid7 per row, re-import keeps ids, codes -> uuids, unknown code fails everything, race and
dress code on the era. Test data only (unique keys / codes / ranks), deleted by id afterwards; throwaway DB only."""
import json                                                          # read the real era.json
from pathlib import Path                                             # repo paths

import pytest                                                        # fixtures
from fastapi.testclient import TestClient                            # call the API in-process
from sqlalchemy import delete                                        # cleanup

from conftest import tkey                                            # unique codes
from core.database import SessionLocal                               # cleanup / read-back session
from main import api                                                 # the app
from model.era import Era                                            # test era rows
from model.figure import Archetype, Item, RiftLevel, TraitOption     # rows to check and clean

client = TestClient(api)                                             # one client
A = "/api/v1/admin"                                                  # admin prefix
DATA = Path(__file__).resolve().parents[1] / "data"                  # the real data folder
HONNOJI = json.loads((DATA / "eras/honnoji_1582/era.json").read_text(encoding="utf-8"))   # real era.json


@pytest.fixture
def made(admin_h):                                                   # what this test created
    m = {"era": tkey("e"), "keys": [], "levels": []}                 # unique era code, trait keys, level codes
    r = client.put(f"{A}/eras/{m['era']}", json={"no": 998, "region": "japan", "name": {"zh": "測試時代"}},
                   headers=admin_h)                                  # a test era
    assert r.status_code == 200, r.text                              # stored
    yield m                                                          # run the test
    with SessionLocal() as db:                                       # cleanup, only ours
        era = db.query(Era).filter(Era.code == m["era"]).one()       # our era
        db.execute(delete(Archetype).where(Archetype.era_id == era.id))   # its archetypes
        db.execute(delete(Item).where(Item.era_id == era.id))        # its items
        db.execute(delete(TraitOption).where(TraitOption.era_id == era.id))   # its words
        db.execute(delete(TraitOption).where(TraitOption.key.in_(m["keys"])))   # our default-template keys
        db.execute(delete(RiftLevel).where(RiftLevel.code.in_(m["levels"])))   # our levels
        db.delete(era)                                               # the era last (RESTRICT)
        db.commit()                                                  # done


def body(m: dict) -> dict:
    """The real honnoji era.json under the test era; its weapons / suits get test codes; 2 test default keys."""
    k_skin, k_fig = tkey("k"), tkey("k")                             # unique default-template keys
    m["keys"] += [k_skin, k_fig]                                     # cleanup
    lv = tkey("lv")                                                  # unique level code
    m["levels"].append(lv)                                           # cleanup
    era = json.loads(json.dumps(HONNOJI))                            # deep copy
    era["id"] = m["era"]                                             # our test era
    for w in era["weapon_pool"] + era["outfit"]["battle_suits"]:               # item codes are global: make them ours
        w["id"] = f"{m['era']}.{w['id']}"                            # unique per test
    era["thieves"]["archetypes"] = [{**era["thieves"]["archetypes"][0], "gender": [], "figure": [],
                                     "skin_bias": {}}]               # one archetype: era words only (no shared keys)
    era["race"] = {"region": "japan", "negative": "blonde hair", "allow": {k_skin: ["s1"]}}   # our skin key
    rift = {"person": {k_skin: [{"id": "s1", "zh": "測膚", "en": "test skin", "weight": 2}],
                       k_fig: [{"id": "f1", "zh": "測體型", "en": "test figure", "weight": 1, "x": 5}]}}
    m["k_skin"], m["k_fig"] = k_skin, k_fig                          # for the checks
    return {"rift_traits": rift, "eras": [era],                      # default template + era
            "levels": {"levels": [{"id": lv, "rank": 900 + len(m["levels"]), "zh": "測面", "en_name": "Test",
                                   "en": "test mask", "stats": {"strength": [1, 2]}, "weight": 1, "mask_image": None}]}}


def test_import_and_reimport_keep_ids(admin_h, made):
    b = body(made)                                                   # test files
    r = client.post(f"{A}/catalog/import", json=b, headers=admin_h)  # first import
    assert r.status_code == 200, r.text                              # accepted
    with SessionLocal() as db:                                       # read back from the DB
        era = db.query(Era).filter(Era.code == made["era"]).one()    # our era
        s1 = db.query(TraitOption).filter_by(key=made["k_skin"], code="s1").one()   # default option
        f1 = db.query(TraitOption).filter_by(key=made["k_fig"], code="f1").one()    # default option
        assert (s1.scope, s1.era_id, s1.name, s1.en, s1.weight) == ("rift", None, {"zh": "測膚"}, "test skin", 2.0)
        assert f1.data == {"x": 5}                                   # extra fields kept
        words = db.query(TraitOption).filter_by(era_id=era.id).count()   # era words
        assert words == sum(len(v) for v in HONNOJI["thieves"]["outfit_pool"].values())   # every word in
        items = db.query(Item).filter_by(era_id=era.id).all()        # weapons + suits
        assert len(items) == len(HONNOJI["weapon_pool"]) + len(HONNOJI["outfit"]["battle_suits"]) + len(HONNOJI["outfit"]["normal"])   # + everyday clothes
        yari = next(i for i in items if i.code == f"{made['era']}.honnoji_1582.yari")   # one weapon
        src_yari = next(w for w in HONNOJI["weapon_pool"] if w["id"] == "honnoji_1582.yari")   # what the file says
        assert (yari.kind, yari.name, yari.stat, sorted(yari.users)) == (
            "weapon", {"zh": src_yari["zh"]}, src_yari["stat"], sorted(src_yari["users"]))
        suit = next(i for i in items if i.kind == "battle_suit")     # a battle suit
        assert suit.users == ["maid"]                                # from "for"
        a = db.query(Archetype).filter_by(era_id=era.id).one()       # the one archetype
        src = HONNOJI["thieves"]["archetypes"][0]                    # what the file says
        for k in ("color", "hairstyle", "headwear", "carry", "footwear"):   # era words
            want = [str(db.query(TraitOption).filter_by(era_id=era.id, key=k, code=c).one().id) for c in src[k]]
            assert a.allow[k] == want, k                             # codes -> uuids, same order
        assert a.allow["figure"] == [] and a.data["age"] == src["age"] and a.data["clothes"] == src["clothes"]
        assert a.bias == {"skin": {}}                                # no bias in the test archetype
        assert era.race["allow"]["rift"][made["k_skin"]] == [str(s1.id)] and era.race["negative"] == "blonde hair"
        assert era.dress_code["rule"] == HONNOJI["outfit"]["dress_code"]["rule"]   # as is
        lv = db.query(RiftLevel).filter_by(code=made["levels"][0]).one()   # our level
        assert (lv.mask_prompt, lv.stats, lv.name["en"]) == ("test mask", {"strength": [1, 2]}, "Test")
        first = {str(x.id) for x in (s1, f1, yari, a, lv)}           # ids after import 1
    r = client.post(f"{A}/catalog/import", json=b, headers=admin_h)  # same files again
    assert r.status_code == 200 and r.json()["new"] == 0, r.text     # nothing new
    with SessionLocal() as db:                                       # same ids
        again = {str(db.query(TraitOption).filter_by(key=made["k_skin"], code="s1").one().id),
                 str(db.query(TraitOption).filter_by(key=made["k_fig"], code="f1").one().id),
                 str(db.query(Item).filter_by(code=f"{made['era']}.honnoji_1582.yari").one().id),
                 str(db.query(Archetype).filter_by(code=HONNOJI["thieves"]["archetypes"][0]["id"],
                                                    era_id=yari.era_id).one().id),
                 str(db.query(RiftLevel).filter_by(code=made["levels"][0]).one().id)}
    assert again == first                                            # never a new id


def test_unknown_code_fails_everything(admin_h, made):
    b = body(made)                                                   # test files
    b["eras"][0]["thieves"]["archetypes"][0]["color"] = ["nope"]     # points nowhere
    r = client.post(f"{A}/catalog/import", json=b, headers=admin_h)  # import
    assert r.status_code == 400 and r.json()["detail"]["code"] == "catalog.unknown_code", r.text   # refused
    assert "color:nope" in r.json()["detail"]["message"]             # says which
    with SessionLocal() as db:                                       # nothing stayed
        assert db.query(TraitOption).filter(TraitOption.key.in_(made["keys"])).count() == 0
        assert db.query(Item).filter(Item.code.like(f"{made['era']}.%")).count() == 0


def test_dropped_rows_are_listed_not_switched_off(admin_h, made):
    b = body(made)                                                   # test files
    assert client.post(f"{A}/catalog/import", json=b, headers=admin_h).status_code == 200   # first import
    b["eras"][0]["weapon_pool"] = b["eras"][0]["weapon_pool"][1:]    # drop the first weapon
    r = client.post(f"{A}/catalog/import", json=b, headers=admin_h)  # import again
    gone = f"{made['era']}.weapon.{made['era']}.honnoji_1582.yari"   # how it is listed
    assert r.status_code == 200 and gone in r.json()["not_in_file"], r.text   # listed
    with SessionLocal() as db:                                       # still active
        assert db.query(Item).filter_by(code=f"{made['era']}.honnoji_1582.yari").one().active is True


def test_import_needs_admin():
    assert client.post(f"{A}/catalog/import", json={}).status_code in (401, 403)   # no key, no import
