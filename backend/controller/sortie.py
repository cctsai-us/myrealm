"""出擊準備 (owner 11-29): the maids a player can send, for the sortie screen's card and carousel. Each maid: her approved
main picture, name, strength, intelligence, endurance, stamina with each bar's max (owner 11-29: all four). Count = setting sortie_maids. For now the maids of the
super player (owner: "just put any"), since players have none yet."""
from controller import asset, era as era_c, pbl, player, setting
from model.era import EraRepo
from model.maid import MaidRepo
from model.player import PlayerRepo


def maids(db, p, era: str | None = None, event: str | None = None) -> dict:
    """era + event (era.json 12-letter id): the sortie of that event (owner 11-29: from its scene's 3rd page)."""
    n = int(setting.get(db, "sortie_maids", 6))                     # how many the carousel shows
    owner = player.get(db, None)                                     # the super player (setting super_player_id)
    out = []
    ranges = setting.get(db, "level_stat_ranges")["stats"]           # each stat's range by level (0-100)
    smax = setting.get(db, "stamina_max")                            # top of a stamina bar
    for m in MaidRepo(db).of_player(owner.id):
        pic = next((a for a in asset.approved(db, maid_id=m.id) if a.kind == "full_body" and not a.variant), None)   # her main picture
        if pic is None:
            continue                                                 # no approved picture: not shown
        d = m.data or {}
        st, lv = d.get("stats") or {}, str(d.get("level") or 1)
        out.append({"id": str(m.id), "image": f"/api/v1/assets/{pic.id}", "name": d.get("name") or {},
                    "stats": {k: {"value": st.get(k), "max": (ranges[k][lv][1] if k in ranges else smax)}   # owner 11-29: all four
                              for k in ("strength", "intelligence", "endurance", "stamina")}})
        if len(out) >= n:
            break
    import random                                                    # DEMO (owner 11-29 "just make up some numbers, i want to check UI"):
    for x in out:                                                    # made-up stats and fee until real ones exist; remove then
        for k, v in x["stats"].items():
            v["value"] = random.randint(int(v["max"] * 0.25), int(v["max"] * 0.95)); v["demo"] = True
            v["level"] = random.randint(1, 2)                        # owner 11-29: every stat shows its level (all start at 1)
    f = foe(db, p)
    if f is not None and era and event:                              # this event, not a random one
        d = era_c.get_data(db, era) or {}
        for st in d.get("sites") or []:
            for ev in st.get("events") or []:
                if ev.get("id") == event:
                    f.update(era=d.get("name"), site=st.get("name"), event=ev.get("title"), mission_fee=ev.get("mission_fee"),
                             prefer=ev.get("prefer"))                 # owner 12-01: the scene's preferred stat (strength / intelligence / endurance)
    if f is not None and f.get("mission_fee") is None:
        f["mission_fee"] = random.randint(5, 60) * 1000; f["demo_fee"] = True
    bal = {x["kind"]: x["balance"] for x in pbl.balances(db, p.id)["balances"]} if p else {}   # this player's points
    return {"maids": out, "foe": f, "after_spin": setting.get(db, "sortie_after_spin", "sword"),   # all = open after every spin; sword = three swords only
            "cost": f["mission_fee"] if f else None,                 # 出擊經費 = that event's 任務經費 (owner 11-29)
            "balances": {"coin": int(bal.get("coin", 0)), "gem": int(bal.get("gem", 0))}}   # top bar: gold from the slot, gems


def foe(db, p) -> dict | None:
    """The other player of this sortie (owner 11-29): small round headshot, nickname, and the era / site / event.
    For now (owner: "just put any") a random other player and a random Event; no maid is assigned to an Event yet."""
    o = PlayerRepo(db).random_other(p.id if p else None)
    if o is None:
        return None
    place = EraRepo(db).random_event()
    era, site, ev = place if place else (None, None, None)
    return {"nickname": player.nickname(db, o), "picture": o.picture_url,
            "era": era.name if era else None, "site": site.name if site else None, "event": ev.title if ev else None,
            "mission_fee": ev.mission_fee if ev else None}


def alerts(db, p) -> dict:
    """The slot's two-line alerts (owner 11-29): {kind: attacked | ended_player | ended_place, name, era, site, demo}.
    No attacks exist yet, so (owner 11-29: "just fake the msg. i want to see them") demo alerts are made from real
    players' nicknames and real eras / sites; each is marked demo: true. Replace with the attack log when attacks exist."""
    import random
    out = []
    for kind in ("attacked", "ended_player", "ended_place", "attacked", "ended_place", "ended_player"):
        f = foe(db, p)                                               # a random other player + a random era / site
        if f is None:
            break
        nm = lambda x: (x or {}).get("zh_tw") or (x or {}).get("zh") or ""
        out.append({"kind": kind, "name": f["nickname"], "era": nm(f["era"]), "site": nm(f["site"]), "demo": True})
    random.shuffle(out)
    return {"alerts": out}
