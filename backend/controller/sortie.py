"""出擊準備 (owner 11-29): the maids a player can send, for the sortie screen's card and carousel. Each maid: her approved
main picture, name, strength, intelligence, endurance, stamina with each bar's max (owner 11-29: all four). Count = setting sortie_maids.
Owner 12-01: the player's own maids (maid_life), never the 54 old test maids; no made-up stats."""
from controller import era as era_c, maid_life, pbl, player, scene, setting   # + scene: the event's rift (owner 12-05)
from helper.errors import AppError                                   # no such rift in this event
from model.era import EraRepo
from model.player import PlayerRepo


def maids(db, p, era: str | None = None, event: str | None = None, rift: str | None = None, level: int | None = None) -> dict:
    """era + event (era.json 12-letter id): the sortie of that event (owner 11-29: from its scene's 3rd page)."""
    n = int(setting.get(db, "sortie_maids", 6))                     # how many the carousel shows
    out = [m for m in maid_life.staff(db, p) if m["image"]][:n] if p else []   # owner 12-01: only her own maids, real stats
    f = foe(db, p)                                                   # Attack (no event): another player
    if era and event:                                                # owner 12-05: an Event's only opponents are its rifts
        d = era_c.get_data(db, era) or {}
        rf = scene.rift(db, p, era, d, event, rift, level)           # page 3's rift and level (none given: a new draw)
        if rf is None:
            raise AppError(404, "sortie.no_rift", "這個 Event 沒有這個 Rift")
        f = {"kind": "rift", **rf}                                   # id, name, nickname, level, image (masked front)
        for st in d.get("sites") or []:
            for ev in st.get("events") or []:
                if ev.get("id") == event:
                    f.update(era=d.get("name"), site=st.get("name"), event=ev.get("title"), mission_fee=ev.get("mission_fee"),
                             prefer=ev.get("prefer"))                 # owner 12-01: the scene's preferred stat (strength / intelligence / endurance)
    bal = {x["kind"]: x["balance"] for x in pbl.balances(db, p.id)["balances"]} if p else {}   # this player's points
    return {"maids": out, "foe": f,
            "cost": f["mission_fee"] if f else None,                 # the event's F (owner 12-03: Go! charges fees.fee(), may differ)
            "balances": {"coin": int(bal.get("coin", 0)), "gem": int(bal.get("gem", 0)),   # top bar: gold from the slot, gems
                         "sortie": int(bal.get("sortie", 0))}}       # attacks left (owner 12-02: 0 = Go! grey)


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
    """The slot's alerts (owner 12-01: real ones): my fights that ended (ended_place: era · site) and raids on my wallet
    (robbed: who, how many coins I lost; neutral wording, no guilt). Newest first, at most 6."""
    from controller import era as era_c                              # names
    from controller import friend                                    # friend requests (owner 12-02)
    from model.battle import BattleRepo
    if p is None:
        return {"alerts": []}
    nm = lambda x: (x or {}).get("zh_tw") or (x or {}).get("zh") or ""   # noqa: E731
    def place(era: str | None, event: str | None) -> tuple[str, str]:
        d = era_c.get_data(db, era) if era else None
        for st in (d or {}).get("sites") or []:
            if any(e.get("id") == event for e in st.get("events") or []):
                return nm(d.get("name")), nm(st.get("name"))
        return "", ""
    repo, out = BattleRepo(db), []
    for b in repo.ended_mine(p.id, 6):                               # my fights that ended
        if b.kind == "raid":                                         # owner 12-02: a raid is just an event, one line
            out.append({"at": b.ends_at, "kind": "raided", "name": player.nickname(db, player.get(db, b.victim_id)) if b.victim_id else "",
                        "coins": b.stolen or 0})
            continue
        e, s_ = place(b.era_code, b.event_id)
        out.append({"at": b.ends_at, "kind": "ended_place", "era": e, "site": s_, "battle": str(b.id)})
    for b in repo.raids_on(p.id, 6):                                 # raids that took from my wallet (owner 12-02: no event)
        out.append({"at": b.ends_at, "kind": "robbed", "name": player.nickname(db, player.get(db, b.player_id)), "coins": b.stolen,
                    "player": str(b.player_id)})                     # owner 12-02: ＋好友 on this row
    out += friend.incoming_alerts(db, p, 6)                          # owner 12-02: 某某想加你為好友
    out.sort(key=lambda x: x["at"], reverse=True)
    return {"alerts": out[:6]}
