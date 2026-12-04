"""A player's maids, start to end (owner 12-01), the same for humans and NPC players:
- start: the first time a player enters an era, the system gives her starting_maids (5) of that era's non-era maids
  (era.json universe.starter.list), each player with her own version (player_maid, owner 12-04); the 54 old maids (game.maid of the super player,
  global/maids.json) are never used (owner 12-01);
- offer: after a won event, the event's maid or one of the figure maids on its pages 1-2 (picked by the rule below)
  asks to be hired (owner 12-01: always one, fig vs reg by what is left); the offer ends after offer_rules.hours;
- wage: every day her level's wage (setting maid_wage_by_level) leaves the wallet; Y days in a row unpaid
  (setting unpaid_days_to_leave) and she leaves;
- training: pay coins, she is in class for some hours (no sortie, no raid), then she is one level up; gems shorten it.
Every number is a setting (admin). Every DB read / write: MaidRepo, EraRepo, BattleRepo, pbl (no sqlalchemy here).
A maid is one game.maid row (id = maid_id, 12 letters); a player's maid = PlayerMaid (player_id, maid_id) (0055)."""
import math                                                          # gems per started hour
import random                                                        # start picks, offers
import uuid                                                          # ids
from datetime import datetime, timedelta                             # wage days
from zoneinfo import ZoneInfo                                        # the wage day is a Taiwan day

from controller import asset, era as era_c, letter, maid_state, pbl, setting   # pictures, era.json, picture set k, stamina, ledger, settings
from helper.errors import AppError                                   # 4xx
from helper.time import now_ms                                       # clocks
from model.battle import Battle, BattleRepo                          # the won fight, maids busy in one
from model.era import Era, EraRepo                                   # era uuid for figure maids
from model.maid import Maid, MaidOffer, MaidRepo, PlayerMaid         # the maid, offers, a player's version of her
from model.player import PlayerLog, PlayerRepo                    # 升級紀錄 (maid_level_up)
from uuid_utils.compat import uuid7                                  # new ids

TZ = ZoneInfo("Asia/Taipei")                                         # the wage day
STATS = ("strength", "intelligence", "endurance", "stamina")         # her four


def day(ms: int) -> int:
    """yyyymmdd of this moment in Taiwan."""
    return int(datetime.fromtimestamp(ms / 1000, TZ).strftime("%Y%m%d"))


# ---------- start ----------
def starting(db, p, era: str) -> int:
    """Owner 12-01 (B): the first time a player enters an era, the system gives her starting_maids (5) of that era's
    non-era maids (era.json universe.starter.list, prepared by 08), copies with their own stats; once per era (a second
    call finds them and does nothing). Only maids with an approved picture in her set k can be given."""
    r = MaidRepo(db)
    letter.k(db, p, era)                                             # her picture set first (a first entry gives the maids there)
    d = era_c.get_data(db, era) or {}
    listed = ((d.get("universe") or {}).get("starter") or {}).get("list") or []
    if not listed or r.ever_had(p.id, [m["id"] for m in listed]):
        return 0                                                     # no starters in this era / already given here
    pool = [m for m in listed if _era_pic(db, p, era, "persona", m["id"])]
    e = EraRepo(db).by_code(Era, era)                                # her era row
    have = r.maid_ids(p.id)                                          # maids she has now
    pool = [m for m in pool if m["id"] not in have]
    now, n = now_ms(), int(setting.get(db, "starting_maids"))
    picks = random.sample(pool, min(n, len(pool)))                   # owner 12-01: fully random
    for m in picks:
        hire(r, p.id, Maid(id=m["id"], kind="persona", status="approved", era_id=e.id,   # non-era maid: no site / event
                            data=maid_data(m)), now)                     # her row once; this player's version of her
    r.commit()                                                       # all or none
    return len(picks)


# ---------- offers ----------
def offer_after_win(db, p, b: Battle) -> MaidOffer | None:
    """Owner 12-01: only a first win of an event counts. Every X-th event won (X = int(figs / (figs + regs) * events),
    all maids of the era) is a draw: P = remaining figs / (remaining figs + remaining regs) -> a random remaining
    approved fig-maid of the era. Otherwise this event's reg-maid (approved). Remaining = never offered and not held.
    Approved = her front picture is approved (every maid is approved before an era goes live). Waits offer_rules.hours."""
    if not b.won or not (b.era_code and b.event_id) or b.kind != "attack":   # attacks in an event only
        return None
    hours = (setting.get(db, "offer_rules", None) or {}).get("hours")   # 12 (owner)
    if not hours or BattleRepo(db).won_before(p.id, b.era_code, b.event_id, b.id):
        return None                                                  # not set / this event was won before
    d = era_c.get_data(db, b.era_code) or {}                         # era.json
    u, r = d.get("universe") or {}, MaidRepo(db)
    picked = r.offered_ids(p.id) | r.maid_ids(p.id)                  # past picks + maids held now
    figs = [f for f in u.get("figure") or [] if f.get("maid")]       # all fig-maids of the era
    regs = (u.get("maid") or {}).get("list") or []                   # all reg-maids of the era
    events = sum(len(s.get("events") or []) for s in d.get("sites") or [])   # total events
    x = int(len(figs) / max(1, len(figs) + len(regs)) * events)       # the owner's X
    n = BattleRepo(db).won_events(p.id, b.era_code)                  # different events won in this era (this one included)
    rnd = random.Random(b.seed + 2)                                  # the same fight -> the same answer
    if x and n % x == 0:                                             # every X-th event: a draw
        rem_f = [f for f in figs if f["id"] not in picked]
        rem_r = [m for m in regs if m["id"] not in picked]
        if rem_f and rnd.random() < len(rem_f) / (len(rem_f) + len(rem_r)):
            ok = [f for f in rem_f if _era_pic(db, p, b.era_code, "famous", f["id"])]   # approved only
            if ok:
                return _offer(db, p, b, "famous", rnd.choice(ok)["id"], hours)   # a remaining fig-maid
    reg = next((m for m in regs if m.get("event_id") == b.event_id and m["id"] not in picked
                and _era_pic(db, p, b.era_code, "commoner", m["id"])), None)   # this event's reg-maid (approved)
    return _offer(db, p, b, "commoner", reg["id"], hours) if reg else None


def _offer(db, p, b: Battle, kind: str, source_id: str, hours: float) -> MaidOffer | None:
    """Store one offer (None if this fight already has one); 我的女僕 hears it (owner 12-02)."""
    o = MaidRepo(db).offer_add(MaidOffer(id=uuid7(), player_id=p.id, battle_id=b.id, era_code=b.era_code, kind=kind,
                                         source_id=source_id, expires_at=now_ms() + int(hours * 3_600_000)))
    if o:
        from controller import live                                  # hints
        live.to_player(p.id, "maids")
    return o


def offer_view(db, p, o: MaidOffer) -> dict:
    """The card on the result screen (owner 12-01): her picture, name, level, four stats with bar tops, her persona line, wage, time left."""
    d = era_c.get_data(db, o.era_code) or {}
    c = _source(d, o.kind, o.source_id)
    lv = int(c.get("level") or 1)
    ranges, smax = setting.get(db, "level_stat_ranges")["stats"], setting.get(db, "stamina_max")
    st = c.get("stats") or {}
    return {"id": str(o.id), "kind": o.kind, "name": c.get("name") or {}, "level": lv,
            "stats": {k: {"value": st.get(k), "max": (ranges[k][str(lv)][1] if k in ranges else smax), "level": lv} for k in STATS},   # as the battle panels
            "intro": ((c.get("persona") or {}).get("personality") or {}).get("traits") or {},   # her character line (persona), 4 languages
            "wage": _wage(db, lv), "image": _era_pic(db, p, o.era_code, o.kind, o.source_id), "expires_at": o.expires_at}


def accept(db, p, offer_id: uuid.UUID) -> dict:
    """Hire her: a maid of this player made from her era.json data (her own stats, level, weapon, traits). Once."""
    r = MaidRepo(db)
    o = r.offer(offer_id, p.id)
    if o is None:
        raise AppError(404, "offer.not_found", "沒有這個邀約")
    if o.status != "open" or o.expires_at <= now_ms():
        r.rollback(); raise AppError(409, "offer.closed", "這個邀約已經結束")
    if o.source_id in r.maid_ids(p.id):                              # source_id = her maid_id
        r.rollback(); raise AppError(409, "offer.have", "她已經在你身邊")
    d = era_c.get_data(db, o.era_code) or {}
    src = _source(d, o.kind, o.source_id)
    era = EraRepo(db).by_code(Era, o.era_code)
    now = now_ms()
    famous = o.kind == "famous"                                      # fig-maid: era + figure; reg-maid: era + era.json site + event (0040)
    pm, m = hire(r, p.id, Maid(id=o.source_id, kind=o.kind, status="approved", era_id=era.id if era else None,
                                figure_id=o.source_id if famous else None, era_site=None if famous else src.get("site_id"),
                                era_event=None if famous else src.get("event_id"), data=maid_data(src)), now)
    o.status, o.maid_id = "hired", m.id                              # the offer names her maid_id
    r.commit()                                                       # maid + offer together; a clash -> Clash -> 409
    return {"maid": staff_one(db, p, pm, m)}


def decline(db, p, offer_id: uuid.UUID) -> dict:
    r = MaidRepo(db)
    o = r.offer(offer_id, p.id)
    if o is None:
        raise AppError(404, "offer.not_found", "沒有這個邀約")
    if o.status == "open":
        o.status = "declined"
    r.commit()
    return {"ok": True}


# ---------- training ----------
def train(db, p, maid_id: str) -> dict:
    """Pay training_rules.levels[her level].fee coins; she is in class training_rules.levels[lv].hours, then one level up."""
    r = MaidRepo(db)
    pm, m = _mine(db, p, maid_id)                                    # this player's version of her
    pm = _finish(db, pm)
    if pm.training_to:
        raise AppError(409, "maid.in_class", "她正在上課")
    if _busy(db, p, pm):
        raise AppError(409, "maid.busy", "她正在出擊或搜寶")
    lv = int((pm.data or {}).get("level") or 1)                      # her level in this player's game
    tr = setting.get(db, "training_rules", None)
    if not tr:
        raise AppError(409, "maid.no_training", "訓練課還沒開")
    step = tr["levels"].get(str(lv))
    if not step:
        raise AppError(409, "maid.top_level", "她已經是最高等級")
    pbl.award_many(db, p.id, [("coin", -int(step["fee"]), "maid_training", f"train:{m.id}:{pm.hired_at}:{lv}")])   # hired_at: a re-hire may train the same level again
    pm = r.mine(p.id, m.id, lock=True)
    pm.training_to, pm.training_until = lv + 1, now_ms() + int(step["hours"] * 3_600_000)
    r.commit()
    return {"maid": staff_one(db, p, pm, m)}


def train_skip(db, p, maid_id: str) -> dict:
    """Gems to end the class now: training_rules.gems_per_hour per started hour left."""
    r = MaidRepo(db)
    pm, m = _mine(db, p, maid_id)
    if not pm.training_to:
        raise AppError(409, "maid.not_in_class", "她沒有在上課")
    left = pm.training_until - now_ms()
    if left > 0:
        gems = math.ceil(left / 3_600_000) * int((setting.get(db, "training_rules", None) or {}).get("gems_per_hour") or 0)
        if gems:
            pbl.award_many(db, p.id, [("gem", -gems, "maid_training_skip", f"train:{m.id}:{pm.hired_at}:{pm.training_to}:skip")])
        pm = r.mine(p.id, m.id, lock=True)
        pm.training_until = now_ms()
        r.commit()
    pm = _finish(db, pm)
    return {"maid": staff_one(db, p, pm, m)}


def _finish(db, pm: PlayerMaid) -> PlayerMaid:
    """Class over: level = training_to; each stat + training_rules.levels[old level].gain[stat], at most the new level's
    top (level_stat_ranges); stamina unchanged. Returns her row as it is now."""
    if not pm.training_to or pm.training_until > now_ms():
        return pm
    r = MaidRepo(db)
    pm = r.mine(pm.player_id, pm.maid_id, lock=True)                 # locked: one request finishes it
    if not pm.training_to:                                           # another request finished it
        r.commit(); return pm
    lv, d = pm.training_to, dict(pm.data or {})
    gain = (((setting.get(db, "training_rules", None) or {}).get("levels") or {}).get(str(lv - 1)) or {}).get("gain") or {}   # the class lv-1 -> lv
    ranges = setting.get(db, "level_stat_ranges")["stats"]
    st = dict(d.get("stats") or {})
    for k, g in gain.items():
        if k in ranges:
            st[k] = min(ranges[k][str(lv)][1], int(st.get(k) or 0) + int(g))
    r.set_data(pm, {**d, "level": lv, "stats": st})
    pm.training_to = pm.training_until = None
    PlayerRepo(db).add_logs([PlayerLog(id=uuid7(), player_id=pm.player_id, kind="maid_level_up",   # owner 12-04: 玩家等級 counts it
                                       detail={"maid_id": pm.maid_id, "from": lv - 1, "to": lv})])   # one commit with her new level
    return pm


# ---------- wages ----------
def daily(db, player_id: uuid.UUID) -> dict:
    """Every maid of this player: each wage day since paid_day (at most 31) — her level's wage from the wallet
    (idempotent key wage:<maid_id>:<hired_at>:<day>); paid -> unpaid_days 0; short -> unpaid_days + 1, and at unpaid_days_to_leave she
    leaves (left_reason unpaid). Also finishes classes that ended."""
    r, now = MaidRepo(db), now_ms()
    today, leave_at = day(now), setting.get(db, "unpaid_days_to_leave", None)   # unset: nobody leaves yet
    out = {"paid": 0, "unpaid": 0, "left": 0}
    for pm, _m in r.staff(player_id):                                # this player's maids still here
        pm = _finish(db, pm)
        d0 = datetime.strptime(str(pm.paid_day or today), "%Y%m%d")
        days = [int((d0 + timedelta(days=i)).strftime("%Y%m%d")) for i in range(1, 32)]
        for dd in [x for x in days if x <= today]:
            wage = _wage(db, int((pm.data or {}).get("level") or 1))
            ok = True
            if wage:
                try:
                    pbl.transfer(db, ("player", player_id), ("maid", pm.maid_id, player_id), "coin", wage, "maid_wage",
                                 f"wage:{pm.maid_id}:{pm.hired_at}:{dd}")   # owner 12-04: her book in this player's game; hired_at: re-hired the same day
                except AppError as e:
                    if e.code != "points.insufficient":
                        raise
                    ok = False
            pm = r.mine(player_id, pm.maid_id, lock=True)
            pm.paid_day, pm.unpaid_days = dd, (0 if ok else pm.unpaid_days + 1)
            out["paid" if ok else "unpaid"] += 1
            if leave_at and pm.unpaid_days >= int(leave_at):
                pm.left_at, pm.left_reason = now, "unpaid"
                r.add(PlayerLog(id=uuid7(), player_id=player_id, kind="maid_left", at=now,   # owner 12-04 (via rule): every leave
                                detail={"maid_id": pm.maid_id, "reason": pm.left_reason}))   # staged: same commit as left_at
                out["left"] += 1
            r.commit()
            if pm.left_at:
                break
    return out


# ---------- views ----------
def staff(db, p) -> list[dict]:
    """My maids now (我的女僕, 出擊準備): picture, name, level, wage, four stats (stamina now), class, unpaid days, busy."""
    out = []
    for pm, m in MaidRepo(db).staff(p.id):
        out.append(staff_one(db, p, _finish(db, pm), m))
    return out


def staff_one(db, p, pm: PlayerMaid, m: Maid) -> dict:
    """One of my maids: id = her maid_id; level, stats, wage, class = this player's version of her."""
    d = pm.data or {}
    lv = int(d.get("level") or 1)
    ranges, smax = setting.get(db, "level_stat_ranges")["stats"], setting.get(db, "stamina_max")
    st = {**(d.get("stats") or {}), "stamina": maid_state.stamina(db, p.id, m.id)}
    return {"id": m.id, "kind": m.kind, "name": d.get("name") or {}, "level": lv, "wage": _wage(db, lv),
            "image": _main_pic(db, m, p), "unpaid_days": pm.unpaid_days,
            "training": {"to": pm.training_to, "until": pm.training_until} if pm.training_to else None,
            "busy": _busy(db, p, pm),
            "stats": {k: {"value": st.get(k), "max": (ranges[k][str(lv)][1] if k in ranges else smax), "level": lv} for k in STATS}}


def usable(db, p, maid_id: str) -> dict:
    """One of my maids that may go now (sortie / raid): mine, here, not in class, not busy. 404 / 409 otherwise."""
    pm, m = _mine(db, p, maid_id)
    pm = _finish(db, pm)
    if pm.training_to:
        raise AppError(409, "maid.in_class", "她正在上課")
    return staff_one(db, p, pm, m)


# ---------- helpers ----------
def _mine(db, p, maid_id: str) -> tuple[PlayerMaid, Maid]:
    """This player's version of her and her own row; 404 when she is not this player's (or left)."""
    r = MaidRepo(db)
    pm = r.mine(p.id, maid_id) if p is not None else None            # (player_id, maid_id)
    if pm is None or pm.left_at:
        raise AppError(404, "maid.not_found", "沒有這位女僕")
    return pm, r.get(maid_id)


def hire(r: MaidRepo, player_id: uuid.UUID, m: Maid, now: int) -> tuple[PlayerMaid, Maid]:
    """Her row (made once, the first time any player gets her) + this player's version of her, staged. A maid who
    left this player comes back on the same row, fresh (owner 12-04: one row per player per maid)."""
    have = r.get(m.id)                                               # another player may have her already
    if have is None:
        r.add(m); have = m                                           # first time anywhere
    pm = r.mine(player_id, m.id, lock=True)                          # had her before?
    if pm is None:
        pm = PlayerMaid(player_id=player_id, maid_id=m.id); r.add(pm)
    pm.data, pm.hired_at, pm.paid_day = dict(m.data or have.data or {}), now, day(now)   # her start values; first wage tomorrow
    pm.unpaid_days, pm.training_to, pm.training_until, pm.left_at, pm.left_reason = 0, None, None, None, None
    r.add(PlayerLog(id=uuid7(), player_id=player_id, kind="maid_hired", at=now,   # owner 12-04 (via rule): every hire, start maids too
                    detail={"maid_id": m.id}))                      # staged: one commit with her player_maid row
    return pm, have


def maid_data(src: dict) -> dict:
    """Her own data from era.json (the fields a maid row keeps)."""
    return {k: src.get(k) for k in ("id", "name", "nickname", "level", "stats", "weapon", "traits", "persona") if k in src}


def _busy(db, p, pm: PlayerMaid) -> bool:
    return any(b.maid_id == pm.maid_id for b in BattleRepo(db).running_all(p.id, now_ms()))   # in a sortie or a raid now


def _wage(db, lv: int) -> int:
    return int((setting.get(db, "maid_wage_by_level", None) or {}).get(str(lv)) or 0)   # unset: no wage yet


def _source(d: dict, kind: str, sid: str) -> dict:
    u = d.get("universe") or {}
    if kind in ("commoner", "persona"):
        key = "maid" if kind == "commoner" else "starter"
        return next((m for m in (u.get(key) or {}).get("list") or [] if m.get("id") == sid), {})
    f = next((x for x in u.get("figure") or [] if x.get("id") == sid), {})
    return {"id": sid, "name": f.get("name") or {}, "nickname": f.get("nickname") or {}, **(f.get("maid") or {})}


def _main_pic(db, m: Maid, p=None) -> str | None:
    """Her main picture: era_front of her set (start maids and era maids: s{k}_era_front; figure maids: era_front)."""
    era = _era_of(db, m)
    return _era_pic(db, p, era, m.kind, m.id) if era and p else None   # her pictures are named by her maid_id


def pic_of(db, player_id: uuid.UUID, maid_id: str, slot: str) -> str | None:
    """Any picture slot of one player's maid (battle_fight_l / _r on the battle screen), in that player's set k."""
    from controller import player
    m = MaidRepo(db).get(maid_id)
    era = _era_of(db, m) if m else None
    return _era_pic(db, player.get(db, player_id), era, m.kind, m.id, slot) if era else None


def _era_of(db, m: Maid) -> str | None:
    """Her era code (era_id, 0040: every player's maid has one)."""
    return EraRepo(db).get(Era, m.era_id).code if m.era_id else None


def _era_pic(db, p, era: str, kind: str, sid: str, slot: str = "era_front") -> str | None:
    """07's names (12-01): figure maids <slot>; era maids s{k}_<slot>, k = this player's picture set for the era."""
    v = slot if kind == "famous" else f"s{letter.k(db, p, era)}_{slot}"
    a = next((a for a in reversed(asset.approved(db, figure_code=sid)) if a.variant == v), None)   # newest approved
    return f"/api/v1/assets/{a.id}" if a else None


def my_page(db, p) -> dict:
    """GET /player/maids: my maids, the offers still open, the class fees / hours (training_rules; None = no classes yet)."""
    tr = setting.get(db, "training_rules", None)                     # unset: no class button
    return {"maids": staff(db, p), "offers": [offer_view(db, p, o) for o in MaidRepo(db).offers_open(p.id, now_ms())],
            "training": {"levels": tr["levels"], "gems_per_hour": tr["gems_per_hour"]} if tr else None}


def daily_all(db) -> dict:
    """POST /admin/maids/daily (worker/daily.py): every active player's wage day, then expired offers."""
    from model.player import PlayerRepo
    tot = {"players": 0, "paid": 0, "unpaid": 0, "left": 0}
    for pid in PlayerRepo(db).active_ids():
        r = daily(db, pid)
        tot["players"] += 1
        for k in ("paid", "unpaid", "left"):
            tot[k] += r[k]
    tot["offers_expired"] = MaidRepo(db).offers_expire(now_ms())
    return tot
