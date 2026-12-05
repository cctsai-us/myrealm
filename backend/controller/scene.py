"""The scene of a letter (owner 11-29): the event's pages (picture, narrative, figures at their place's angle) and the
rift of page 3. Split out of controller/letter.py (owner 12-05); the letter, the inbox and the random pick stay there."""
import random                                                        # page 3: one of the event's rifts

from controller import asset, era_figure                             # figure / rift pictures; masked picture names
from controller.outfit_render import _g                              # data/global files (rift_masks.json: Lv.1-5 + weight_pct)
from model.player_era import PlayerEraRepo                           # each player's picture set per era (0035)


def view(db, p, code: str, d: dict, s: dict, ev: dict) -> dict:
    """{era_code, event_id, era, site, letter, event, rift, pages: [{kind, image, text, figures}]}; names and texts in all
    four languages. The event's own letter {zh_tw, zh_cn, ja, en}: title, body (≤50 字), ——signer."""
    if p is not None:
        k(db, p, code)                                               # first time in this era: draw the picture set
    return {"rift": rift(db, p, code, d, ev.get("id")),             # page 3: this player's rift in this event
            "era_code": code, "event_id": ev.get("id"), "era": d.get("name") or {}, "site": s.get("name") or {},
            "letter": ev.get("letter") or {}, "event": ev.get("title") or {},
            "pages": [{"kind": x.get("kind"), "image": f"/api/v1/assets/{x['scene']['asset_id']}", "text": x.get("narrative") or {},
                       "figures": _figs(db, x.get("figure_ids") or [], d)}   # owner 12-02: who is in this scene, each at her place's angle
                      for x in ev.get("pages") or [] if (x.get("scene") or {}).get("asset_id")]}


def _figs(db, ids: list[str], d: dict) -> list[dict]:
    """Owner 12-02: the scene's figures left to right, each at the angle of her place: 1 = front; 2 = left 45° + right 45°;
    3+ = left 45°, front..., right 45°. An angle not approved yet: her front picture. No front picture: not shown."""
    n, out = len(ids), []
    for i, fid in enumerate(ids):
        want = "era_front" if n == 1 or 0 < i < n - 1 else ("era_l45" if i == 0 else "era_r45")   # the place's angle
        pics = {x.variant: x for x in asset.approved(db, figure_code=fid) or []}   # her approved pictures by angle
        a = pics.get(want) or pics.get("era_front")                  # the angle, else the front
        if a:
            f = next((y for y in (d.get("universe") or {}).get("figure") or [] if y.get("id") == fid), {})
            out.append({"id": fid, "name": f.get("name") or {}, "image": f"/api/v1/assets/{a.id}"})
    return out


def k(db, p, code: str) -> int:
    """This player's picture set for the era: always 1 (owner 12-04: one pool per role, no sets; the column stays).
    Everything else about the era is the same for every player."""
    r = PlayerEraRepo(db)
    pe = r.get(p.id, code)
    if pe is None:                                                   # first time in this era
        pe = r.add(p.id, code, 1)                                    # owner 12-04: one pool, always set 1 (maids: first login only)
    return pe.k


def rift(db, p, code: str, d: dict, event_id: str | None, rift_id: str | None = None, level: int | None = None) -> dict | None:
    """Owner 12-05: an Event has several rifts and they are its only opponents. Page 3 (no rift_id): a random rift of
    the event, then a random level by rift_masks.json weight_pct. 出擊準備 / the fight: page 3's rift_id + level, None
    if the rift is not the event's or the level is not a mask level. image / pose: the newest approved masked picture
    at that level (game.asset); None until one exists (owner 12-05: B, never another level's)."""
    pool = [y for y in ((d.get("universe") or {}).get("rift") or {}).get("list") or []
            if event_id and y.get("event_id") == event_id]           # the event's rifts
    masks = _g("rift_masks.json")["rift_masks"]                      # Lv.1-5 + weight_pct
    if rift_id:                                                      # 出擊準備 / the fight: page 3's draw
        x = next((y for y in pool if y.get("id") == rift_id), None)
        lv = level if level in [m["level"] for m in masks] else None
    else:                                                            # page 3: a random rift, then a random level
        x = random.choice(pool) if pool else None
        lv = random.choices([m["level"] for m in masks], [m["weight_pct"] for m in masks])[0]
    if x is None or lv is None:
        return None                                                  # not this event's rift / bad level
    n = k(db, p, code) if p is not None else 1                       # this player's set (always 1, owner 12-04)
    mine = asset.approved(db, rift_id=x.get("id")) or []             # his approved pictures, oldest first
    def pic(slot: str) -> str | None:                                # the newest approved masked picture of this slot at the drawn level
        a = [y for y in mine if y.variant == era_figure.mask_variant(n, lv, slot)]   # e.g. s1_lv3_mask_era_front
        return f"/api/v1/assets/{a[-1].id}" if a else None
    return {"id": x.get("id"), "name": x.get("name") or {}, "nickname": x.get("nickname") or {}, "level": lv,
            "image": pic("era_front"),                               # page 3, 出擊準備
            "pose": pic("battle_fight_l")}                           # the fight (owner 12-05: his own masked picture, never another's)
