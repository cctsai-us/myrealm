"""The slot's envelope (owner 11-29): open a letter, then go to its scene. A random scene (owner 11-29: "pick a random
scene"): one event of a site that has a letter, with approved pages that have a picture. Letter, names and pages
come from each era's era.json (sites[].letter, events[].pages[]) read through the era controller; nothing stored."""
import random                                                        # the random scene

from controller import era, setting                                  # era.json of every era; settings
from helper.errors import AppError                                   # nothing to show
from model.player_era import PlayerEraRepo                           # each player's picture set per era (0035)


def letter(db, p) -> dict:
    """{era_code, event_id, era, site, letter, event, pages: [{kind, image, text}]}; names and texts in all four languages.
    Only events with status "published" (08, owner 11-30: it has its own letter and every page and picture is approved);
    the event's own letter {zh_tw, zh_cn, ja, en}: title, body (≤50 字), ——signer. Events the player finished: later
    (owner 11-30: with the battles)."""
    picks = []                                                       # (era code, era.json, site, event)
    for e in era.eras(db):
        d = era.get_data(db, e["code"]) or {}
        for s in d.get("sites") or []:
            for ev in s.get("events") or []:
                if ev.get("status") == "published":
                    picks.append((e["code"], d, s, ev))
    if not picks:
        raise AppError(404, "letter.none", "還沒有信")
    code, d, s, ev = random.choice(picks)
    if p is not None:
        k(db, p, code)                                               # first time in this era: draw the picture set
    return {"rift": rift(db, p, code, d, ev.get("id")),             # page 3: this player's rift in this event
            "era_code": code, "event_id": ev.get("id"), "era": d.get("name") or {}, "site": s.get("name") or {},
            "letter": ev.get("letter") or {}, "event": ev.get("title") or {},
            "pages": [{"kind": x.get("kind"), "image": f"/api/v1/assets/{x['scene']['asset_id']}", "text": x.get("narrative") or {}}
                      for x in ev.get("pages") or [] if (x.get("scene") or {}).get("asset_id")]}


def k(db, p, code: str) -> int:
    """This player's picture set for the era (owner 11-30): drawn once from 1..X (setting era_image_sets, by era code
    or "default"), then kept. Everything else about the era is the same for every player."""
    r = PlayerEraRepo(db)
    pe = r.get(p.id, code)
    if pe is None:                                                   # first time in this era
        sets = setting.get(db, "era_image_sets")                     # {"default": 5, <era code>: n}
        pe = r.add(p.id, code, random.randint(1, int(sets.get(code, sets["default"]))))
    return pe.k


def rift(db, p, code: str, d: dict, event_id: str | None) -> dict | None:
    """{id, name, nickname, level, image} of the rift era.json assigns to the event (universe.rift.list[].event_id;
    same for every player); None when none is assigned. image: the k-th approved picture (by order) of that level's
    mask set for this player; None until it exists."""
    x = next((y for y in ((d.get("universe") or {}).get("rift") or {}).get("list") or []
              if event_id and y.get("event_id") == event_id), None)  # the event's rift
    if x is None:
        return None                                                  # not assigned yet (08)
    lv = x.get("level")                                              # his mask
    pics = sorted((i for i in (((x.get("media") or {}).get("battle_suit") or {}).get(str(lv)) or {}).get("images") or []
                   if i.get("status") == "approved" and i.get("asset_id")), key=lambda i: i.get("order") or 0)   # that mask's approved pictures
    n = k(db, p, code) if p is not None else 1                       # this player's set (no player: the first)
    img = pics[n - 1] if len(pics) >= n else None                    # not there yet: no picture
    return {"id": x.get("id"), "name": x.get("name") or {}, "nickname": x.get("nickname") or {}, "level": lv,
            "image": f"/api/v1/assets/{img['asset_id']}" if img else None}
