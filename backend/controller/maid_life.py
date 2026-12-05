"""A player's maids, start to end (owner 12-01), the same for humans and NPC players:
- start: the first time a player enters an era, the system gives her starting_maids (5) of that era's non-era maids
  (era.json universe.starter.list), each player with her own version (player_maid, owner 12-04); the 54 old maids (game.maid of the super player,
  global/maids.json) are never used (owner 12-01);
- offer: after a won event, the event's maid or one of the figure maids on its pages 1-2 (picked by the rule below)
  asks to be hired (owner 12-01: always one, fig vs reg by what is left); the offer ends after offer_rules.hours;
- wage (owner 12-05): every day her wage (setting maid_wage, formula of Lv) and her bonus (maid_bonus, formula of N = her
  fights the day before) leave the wallet; what it cannot pay is debt, paid first from the next coins earned; Y unpaid days
  in a row (setting unpaid_days_to_leave) and she leaves; all debt paid -> 0 days;
- training: pay coins, she is in class for some hours (no sortie, no raid), then she is one level up; gems shorten it.
Every number is a setting (admin). Every DB read / write: MaidRepo, EraRepo, BattleRepo, pbl (no sqlalchemy here).
A maid is one game.maid row (id = maid_id, 12 letters); a player's maid = PlayerMaid (player_id, maid_id) (0055)."""
import json                                                          # the page's typed rules (owner 12-05)
import math                                                          # gems per started hour
import random                                                        # start picks, offers
import uuid                                                          # ids
from datetime import datetime, timedelta                             # wage days
from zoneinfo import ZoneInfo                                        # the wage day is a Taiwan day

from controller import asset, era as era_c, scene, maid_log, maid_state, pbl, setting   # pictures, era.json, picture set k, 女僕履歷, stamina, ledger, settings
from helper import formula                                           # training formulas (owner 12-05)
from helper.errors import AppError                                   # 4xx
from helper.time import now_ms                                       # clocks
from model.battle import Battle, BattleRepo                          # the won fight, maids busy in one
from model.era import Era, EraRepo                                   # era uuid for figure maids
from model.maid import Maid, MaidOffer, MaidRepo, PlayerMaid         # the maid, offers, a player's version of her
from model.pbl import PblRepo                                         # owner 12-04: lock the player for the first-login grant
from model.player import PlayerLog, PlayerRepo                    # 升級紀錄 (maid_level_up)
from uuid_utils.compat import uuid7                                  # new ids

TZ = ZoneInfo("Asia/Taipei")                                         # the wage day
STATS = ("strength", "intelligence", "endurance", "stamina")         # her four


def day(ms: int) -> int:
    """yyyymmdd of this moment in Taiwan."""
    return int(datetime.fromtimestamp(ms / 1000, TZ).strftime("%Y%m%d"))


# ---------- start ----------
def first_grant(db, p) -> int:
    """Owner 12-04: after registering and logging in the first time (any SNS), 5 (setting starting_maids) random
    non-era maids of one random published era (game.era.published); the only grant of maids a player ever gets.
    An era counts only if it has that many non-era maids with an approved picture; none yet: nothing now, the next
    login tries again."""
    r, er = MaidRepo(db), EraRepo(db)                                # every read / write through a Repo
    if r.ever_had_any(p.id):                                         # granted before: never again
        return 0
    PblRepo(db).lock_player(p.id)                                    # two first calls at once: the second waits here
    if r.ever_had_any(p.id):                                         # the other call granted meanwhile
        r.rollback()                                                 # let go of the lock
        return 0
    n = int(setting.get(db, "starting_maids"))                       # how many (setting, admin)
    codes = er.published_codes()                                     # published eras (admin /eras toggle)
    for code in random.sample(codes, len(codes)):                    # in random order
        d = era_c.get_data(db, code) or {}                           # its era.json
        listed = ((d.get("universe") or {}).get("starter") or {}).get("list") or []   # its non-era maids
        pool = [m for m in listed if _era_pic(db, p, code, "persona", m["id"])]   # only those with an approved picture
        if len(pool) < n:                                            # this era cannot give them all: the next era
            continue
        e, now = er.by_code(Era, code), now_ms()                     # her era row; one time for all
        for m in random.sample(pool, n):                             # n at random
            hire(r, p.id, Maid(id=m["id"], kind="persona", status="approved", era_id=e.id,
                                data=maid_data(m)), now, "grant", {"era": code})   # her row once; this player's own copy
        r.commit()                                                   # all of them or none
        return n
    r.rollback()                                                     # no era can give them yet: let go of the lock
    return 0


def starting(db, p, era: str) -> int:
    """Owner 12-01 (B): the first time a player enters an era, the system gives her starting_maids (5) of that era's
    non-era maids (era.json universe.starter.list, prepared by 08), copies with their own stats; once per era (a second
    call finds them and does nothing). Only maids with an approved picture in her set k can be given."""
    r = MaidRepo(db)
    scene.k(db, p, era)                                             # her picture set first (a first entry gives the maids there)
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
                            data=maid_data(m)), now, "start", {"era": era})   # her row once; this player's version of her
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
                                era_event=None if famous else src.get("event_id"), data=maid_data(src)), now, "hire",
                {"era": o.era_code, "offer": str(o.id)})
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
TRAIN_KEYS = {"fee", "hours", "gain", "max_per_level", "gems_per_hour"}   # owner 12-05: training_rules
TRAIN_NAMES = {"Lv"}                                                 # the formulas' one variable: her level


def check_training(value) -> None:
    """400 unless training_rules is {fee, hours, gain: formulas of Lv (gain may use random(a, b), int()),
    max_per_level: {level: whole number >= 0}, gems_per_hour?: number >= 0 or null} (setting PUT, owner 12-05)."""
    if not isinstance(value, dict) or set(value) - TRAIN_KEYS or not {"fee", "hours", "gain", "max_per_level"} <= set(value):
        raise AppError(400, "training.keys", "training_rules 要有 fee、hours、gain、max_per_level、gems_per_hour")
    for k in ("fee", "hours", "gain"):
        formula.check(value[k], TRAIN_NAMES)                         # bad formula: refused, never stored
    mp, g = value["max_per_level"], value.get("gems_per_hour")
    if not isinstance(mp, dict) or not all(isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in mp.values()):
        raise AppError(400, "training.max", "max_per_level 每級要是 0 以上的整數")
    if g is not None and (not isinstance(g, (int, float)) or isinstance(g, bool) or g < 0):   # unset (None): no gem skip
        raise AppError(400, "training.gems", "gems_per_hour 要是 0 以上的數字")


def training_preview(db, rules: str) -> dict:
    """training_table() for the page's typed rules (JSON text; 400 when it is not JSON)."""
    try:
        value = json.loads(rules)
    except ValueError:
        raise AppError(400, "training.json", "training_rules 不是 JSON") from None
    return training_table(db, value)


def training_table(db, value: dict) -> dict:
    """角色屬性 page (owner 12-05): by the formulas being typed (checked first) — per level (level_stat_ranges): one class's
    fee, hours, points for each random value, their average; at the level's max count: fee, hours, points min..max,
    average; totals for one stat and for all three. Nothing stored."""
    check_training(value)
    lvs = sorted(setting.get(db, "level_stat_ranges")["stats"]["strength"], key=int)   # the levels the ranges define
    rr = formula.random_range(value["gain"])                         # random(a, b) of the gain formula
    rs = list(range(rr[0], rr[1] + 1)) if rr else [None]             # each value it can give (none: one row)
    rows, tot = [], {"fee": 0.0, "hours": 0.0, "min": 0.0, "max": 0.0, "avg": 0.0, "n": 0}
    for l in lvs:
        v = {"Lv": float(l)}
        fee, hrs = formula.evaluate(value["fee"], v), formula.evaluate(value["hours"], v)
        gains = [formula.evaluate(value["gain"], v, (lambda a, b, r=r: r)) for r in rs]
        n = int(value["max_per_level"].get(str(l), 0))
        avg = sum(gains) / len(gains)
        row = {"lv": int(l), "fee": fee, "hours": hrs, "gains": gains, "avg": round(avg, 2), "n": n, "fee_n": fee * n,
               "hours_n": hrs * n, "min_n": min(gains) * n, "max_n": max(gains) * n, "avg_n": round(avg * n, 2)}
        rows.append(row)
        for a, b in (("fee", "fee_n"), ("hours", "hours_n"), ("min", "min_n"), ("max", "max_n"), ("avg", "avg_n"), ("n", "n")):
            tot[a] += row[b]
    tot["avg"] = round(tot["avg"], 2)
    return {"random": rs if rr else None, "rows": rows, "total": tot, "stats": 3,
            "all": {"fee": tot["fee"] * 3, "hours": tot["hours"] * 3}}   # the three trainable stats
TRAINABLE = ("strength", "intelligence", "endurance")               # owner 12-05: a class is for one of these three


def class_plan(tr: dict | None, lv: int, done: int) -> tuple[int, float] | None:
    """(fee, hours) of her next class at level lv when she has had `done` classes of that stat at lv; None = no rules,
    or max_per_level[lv] reached. Pure (the SIM uses it too)."""
    if not tr or "gain" not in tr or done >= int((tr.get("max_per_level") or {}).get(str(lv), 0)):
        return None
    v = {"Lv": float(lv)}
    return int(max(0, round(formula.evaluate(tr["fee"], v)))), max(0.0, formula.evaluate(tr["hours"], v))


def class_points(tr: dict, lv: int, pick=None) -> int:
    """Points one class adds: the gain formula at her level (random() drawn here). Pure."""
    return int(max(0, formula.evaluate(tr["gain"], {"Lv": float(lv)}, pick)))


def train(db, p, maid_id: str, stat: str | None) -> dict:
    """Owner 12-05: pay training_rules.fee (formula of Lv) coins; she is in class `hours`; at the end `stat` (one of the
    three) gains `gain` points — no level up. At most max_per_level[Lv] classes per stat per level. Each class is kept in
    data.training[Lv][stat] = [{points, at, until}] and in her history (class_start / class_done)."""
    if stat not in TRAINABLE:
        raise AppError(400, "maid.train_stat", "請選一項屬性：力量、智慧或耐力")
    r = MaidRepo(db)
    pm, m = _mine(db, p, maid_id)                                    # this player's version of her
    pm = _finish(db, pm)
    if pm.training_to:
        raise AppError(409, "maid.in_class", "她正在上課")
    if _busy(db, p, pm):
        raise AppError(409, "maid.busy", "她正在出擊或搜寶")
    tr = setting.get(db, "training_rules", None)
    if not tr or "gain" not in tr:
        raise AppError(409, "maid.no_training", "訓練課還沒開")
    lv = int((pm.data or {}).get("level") or 1)                      # her level in this player's game
    done = len((((pm.data or {}).get("training") or {}).get(str(lv)) or {}).get(stat) or [])
    plan = class_plan(tr, lv, done)
    if plan is None:
        raise AppError(409, "maid.train_limit", "這一級這項屬性的課已經上滿")
    fee, hours = plan
    if fee:
        pbl.award_many(db, p.id, [("coin", -fee, "maid_training", f"train:{m.id}:{pm.hired_at}:{lv}:{stat}:{done + 1}")])   # hired_at: a re-hire starts over
    pm = r.mine(p.id, m.id, lock=True)
    now = now_ms()
    pm.training_to, pm.training_until = lv, now + int(hours * 3_600_000)   # training_to = the class's level (no level up any more)
    d = dict(pm.data or {})
    t = {k: {s: list(v) for s, v in x.items()} for k, x in (d.get("training") or {}).items()}   # copies: a new JSON value
    t.setdefault(str(lv), {}).setdefault(stat, []).append({"points": None, "at": now, "until": pm.training_until})
    pm.data = {**d, "training": t, "class": {"lv": lv, "stat": stat, "n": done + 1}}
    maid_log.record(db, pm, "class_start", {"lv": lv, "stat": stat, "n": done + 1, "fee": fee, "hours": hours, "until": pm.training_until})
    r.commit()
    return {"maid": staff_one(db, p, pm, m)}


def train_skip(db, p, maid_id: str) -> dict:
    """Gems to end the class now: training_rules.gems_per_hour per started hour left (unset: no skip)."""
    r = MaidRepo(db)
    pm, m = _mine(db, p, maid_id)
    if not pm.training_to:
        raise AppError(409, "maid.not_in_class", "她沒有在上課")
    gph = (setting.get(db, "training_rules", None) or {}).get("gems_per_hour")
    if gph is None:
        raise AppError(409, "maid.no_skip", "還不能用寶石跳過")
    left = pm.training_until - now_ms()
    if left > 0:
        gems = math.ceil(left / 3_600_000) * int(gph)
        c = (pm.data or {}).get("class") or {}
        if gems:
            pbl.award_many(db, p.id, [("gem", -gems, "maid_training_skip", f"train:{m.id}:{pm.hired_at}:{c.get('lv')}:{c.get('stat')}:{c.get('n')}:skip")])
        pm = r.mine(p.id, m.id, lock=True)
        pm.training_until = now_ms()
        maid_log.record(db, pm, "class_skip", {"lv": c.get("lv"), "stat": c.get("stat"), "n": c.get("n"), "gems": gems, "left_ms": int(left)})
        r.commit()
    pm = _finish(db, pm)
    return {"maid": staff_one(db, p, pm, m)}


def _finish(db, pm: PlayerMaid) -> PlayerMaid:
    """Class over (owner 12-05): her class's stat + class_points(level), no level up and no cap (level rules: later);
    the points and time go into data.training and her history. Returns her row as it is now."""
    if not pm.training_to or pm.training_until > now_ms():
        return pm
    r = MaidRepo(db)
    pm = r.mine(pm.player_id, pm.maid_id, lock=True)                 # locked: one request finishes it
    if not pm.training_to:                                           # another request finished it
        r.commit(); return pm
    d = dict(pm.data or {})
    c, tr = d.get("class") or {}, setting.get(db, "training_rules", None) or {}
    lv, stat = int(c.get("lv") or pm.training_to), c.get("stat")
    before = maid_log.snap(d)
    if stat in TRAINABLE and "gain" in tr:
        pts = class_points(tr, lv)
        st = dict(d.get("stats") or {}); st[stat] = int(st.get(stat) or 0) + pts
        t = {k: {s: [dict(e) for e in v] for s, v in x.items()} for k, x in (d.get("training") or {}).items()}
        rows = (t.get(str(lv)) or {}).get(stat) or []
        if rows:
            rows[-1].update(points=pts, done_at=now_ms())            # this class: points gained, when
        d = {**d, "stats": st, "training": t}
        d.pop("class", None)
        r.set_data(pm, d)
        maid_log.record(db, pm, "class_done", {"lv": lv, "stat": stat, "n": c.get("n"), "points": pts}, before=before, after=maid_log.snap(pm.data))
    pm.training_to = pm.training_until = None
    r.commit()                                                       # owner 12-05: stored here (was left to the caller; views never committed it)
    return pm


# ---------- wages ----------
WAGE_NAMES, BONUS_NAMES = {"Lv"}, {"Lv", "N"}                       # owner 12-05: maid_wage of her level; maid_bonus of N (+ Lv)
FIGHTS = ["sortie_result", "raid_result"]                            # N: her Attack + Event results and Raid results that day


def check_pay(key: str, value) -> None:
    """400 unless maid_wage / maid_bonus is {"formula": a formula of Lv (bonus: N, Lv)} (setting PUT)."""
    if not isinstance(value, dict) or set(value) != {"formula"}:
        raise AppError(400, "pay.keys", f"{key} 只能有 formula")
    formula.check(value["formula"], WAGE_NAMES if key == "maid_wage" else BONUS_NAMES)


def _day_ms(dd: int) -> int:
    """Start of a Taiwan day yyyymmdd in unix ms."""
    return int(datetime.strptime(str(dd), "%Y%m%d").replace(tzinfo=TZ).timestamp() * 1000)


def _bonus(db, pm: PlayerMaid, dd: int, lv: int) -> tuple[int, int]:
    """(N, coins): her fights on the day before dd (Taiwan), maid_bonus formula; unset: 0 coins."""
    a = _day_ms(int((datetime.strptime(str(dd), "%Y%m%d") - timedelta(days=1)).strftime("%Y%m%d")))
    n = maid_log.count(db, pm.player_id, pm.maid_id, FIGHTS, a, _day_ms(dd))
    f = (setting.get(db, "maid_bonus", None) or {}).get("formula")
    return n, (int(max(0, round(formula.evaluate(f, {"Lv": float(lv), "N": float(n)})))) if f and n else 0)


def _pay(db, player_id: uuid.UUID, pm: PlayerMaid, amount: int, reason: str, idem: str) -> int:
    """Pay her what the wallet has, up to amount (owner 12-05: what is short becomes debt). Returns the coins paid."""
    have = pbl.balance(db, player_id, "coin")
    n = min(have, amount)
    if n > 0:
        pbl.transfer(db, ("player", player_id), ("maid", pm.maid_id, player_id), "coin", n, reason, idem)
    return n


def daily(db, player_id: uuid.UUID) -> dict:
    """Owner 12-05. Every maid of this player, each pay day since paid_day (at most 31): her wage (maid_wage, formula of
    Lv), then her bonus (maid_bonus, formula of N = her Attack + Raid + Event fights the day before). What the wallet cannot
    pay becomes her debt (data.debt, oldest first) and that day counts as unpaid (unpaid_days + 1); all paid and no debt
    -> unpaid_days 0. At unpaid_days_to_leave she leaves. Coins the player earns later pay the debts first (pay_debts).
    Also finishes classes that ended."""
    r, now = MaidRepo(db), now_ms()
    today, leave_at = day(now), setting.get(db, "unpaid_days_to_leave", None)   # unset: nobody leaves yet
    out = {"paid": 0, "unpaid": 0, "left": 0}
    for pm, _m in r.staff(player_id):                                # this player's maids still here
        pm = _finish(db, pm)
        d0 = datetime.strptime(str(pm.paid_day or today), "%Y%m%d")
        days = [int((d0 + timedelta(days=i)).strftime("%Y%m%d")) for i in range(1, 32)]
        for dd in [x for x in days if x <= today]:
            lv = int((pm.data or {}).get("level") or 1)
            wage, (n, bonus) = _wage(db, lv), _bonus(db, pm, dd, lv)
            owed = []
            for kind, amt, why in (("wage", wage, "maid_wage"), ("bonus", bonus, "maid_bonus")):
                if amt:
                    paid = _pay(db, player_id, pm, amt, why, f"{kind}:{pm.maid_id}:{pm.hired_at}:{dd}")   # hired_at: re-hired the same day
                    if paid < amt:
                        owed.append({"day": dd, "kind": kind, "amount": amt - paid})
            pm = r.mine(player_id, pm.maid_id, lock=True)
            debt = [*((pm.data or {}).get("debt") or []), *owed]
            pm.data = {**(pm.data or {}), "debt": debt}
            pm.paid_day = dd
            pm.unpaid_days = pm.unpaid_days + 1 if owed else (0 if not debt else pm.unpaid_days)
            maid_log.record(db, pm, "wage_unpaid" if owed else "wage_paid", {"day": dd, "amount": wage, "bonus": bonus, "N": n,
                            "owed": sum(x["amount"] for x in owed), "debt": sum(x["amount"] for x in debt), "unpaid_days": pm.unpaid_days})
            out["unpaid" if owed else "paid"] += 1
            if leave_at and pm.unpaid_days >= int(leave_at):
                pm.left_at, pm.left_reason = now, "unpaid"
                r.add(PlayerLog(id=uuid7(), player_id=player_id, kind="maid_left", at=now,   # owner 12-04 (via rule): every leave
                                detail={"maid_id": pm.maid_id, "reason": pm.left_reason}))   # staged: same commit as left_at
                maid_log.record(db, pm, "left", {"reason": pm.left_reason, "unpaid_days": pm.unpaid_days}, before=maid_log.snap(pm.data))
                out["left"] += 1
            r.commit()
            if pm.left_at:
                break
    return out


BONUS_NS = (0, 1, 2, 5, 10)                                          # the page's example fight counts (owner 12-05 OK'd)


def pay_table(db, wage: str, bonus: str, days: int | None) -> dict:
    """角色屬性 › 薪水 (owner 12-05): by the formulas being typed (checked first) — per level (level_stat_ranges): the daily
    wage and the debt after `days` unpaid days (wage only); the bonus for N = BONUS_NS fights at each level. Nothing stored."""
    check_pay("maid_wage", {"formula": wage}); check_pay("maid_bonus", {"formula": bonus})
    lvs = sorted(setting.get(db, "level_stat_ranges")["stats"]["strength"], key=int)
    rows = []
    for l in lvs:
        w = int(max(0, round(formula.evaluate(wage, {"Lv": float(l)}))))
        rows.append({"lv": int(l), "wage": w, "debt": w * days if days else None,
                     "bonus": [int(max(0, round(formula.evaluate(bonus, {"Lv": float(l), "N": float(n)})))) for n in BONUS_NS]})
    return {"ns": list(BONUS_NS), "days": days, "rows": rows}


def pay_debts(db, player_id: uuid.UUID, coins: int) -> int:
    """Owner 12-05: coins the player just earned pay her maids' debts first, oldest day first (maids still here). A maid
    whose debt is all paid: unpaid_days 0. Returns the coins used."""
    r, used = MaidRepo(db), 0
    owing = sorted(((pm, x) for pm, _m in r.staff(player_id) for x in ((pm.data or {}).get("debt") or [])), key=lambda t: t[1]["day"])
    for pm, x in owing:
        if used >= coins:
            break
        n = min(coins - used, int(x["amount"]), pbl.balance(db, player_id, "coin"))
        if n <= 0:
            break
        pbl.transfer(db, ("player", player_id), ("maid", pm.maid_id, player_id), "coin", n, "maid_debt_paid",
                     f"debt:{pm.maid_id}:{pm.hired_at}:{x['day']}:{x['kind']}:{x['amount']}")
        used += n
        pm = r.mine(player_id, pm.maid_id, lock=True)
        debt = [dict(y) for y in ((pm.data or {}).get("debt") or [])]
        for y in debt:
            if y["day"] == x["day"] and y["kind"] == x["kind"]:
                y["amount"] = int(y["amount"]) - n
        debt = [y for y in debt if y["amount"] > 0]
        pm.data = {**(pm.data or {}), "debt": debt}
        if not debt:
            pm.unpaid_days = 0                                       # owner 12-05: all paid off -> back to 0
        maid_log.record(db, pm, "debt_paid", {"day": x["day"], "kind": x["kind"], "amount": n, "debt": sum(y["amount"] for y in debt)})
        r.commit()
    return used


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
            "training": {"to": pm.training_to, "until": pm.training_until, "stat": ((pm.data or {}).get("class") or {}).get("stat")} if pm.training_to else None,
            "busy": _busy(db, p, pm),
            "debt": sum(int(x["amount"]) for x in (d.get("debt") or [])),   # owner 12-05: 欠薪 n 天，共 $X
            "classes": _classes(db, pm, lv),
            "intro": ((d.get("persona") or {}).get("personality") or {}).get("traits") or {},   # owner 12-05: her persona line, as offer_view                         # owner 12-05: per stat {fee, hours, left} at her level (None = no classes)
            "stats": {k: {"value": st.get(k), "max": (ranges[k][str(lv)][1] if k in ranges else smax), "level": lv} for k in STATS}}


def _classes(db, pm: PlayerMaid, lv: int) -> dict | None:
    """Her next class per trainable stat at her level: fee, hours (training_rules formulas), left = classes still allowed."""
    tr = setting.get(db, "training_rules", None)
    if not tr or "gain" not in tr:
        return None
    done = ((pm.data or {}).get("training") or {}).get(str(lv)) or {}
    top = int((tr.get("max_per_level") or {}).get(str(lv), 0))
    out = {}
    for s in TRAINABLE:
        n = len(done.get(s) or [])
        plan = class_plan(tr, lv, 0)                                 # the fee / hours at her level (the same for every class there)
        out[s] = {"fee": plan[0] if plan else None, "hours": plan[1] if plan else None, "left": max(0, top - n)}
    return out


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


def hire(r: MaidRepo, player_id: uuid.UUID, m: Maid, now: int, how: str = "hire", extra: dict | None = None) -> tuple[PlayerMaid, Maid]:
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
    maid_log.record(r.db, pm, "joined", {"how": how, "kind": m.kind, **(extra or {})}, after=maid_log.snap(pm.data), at=now)   # owner 12-05: 女僕履歷
    return pm, have


def maid_data(src: dict) -> dict:
    """Her own data from era.json (the fields a maid row keeps)."""
    return {k: src.get(k) for k in ("id", "name", "nickname", "level", "stats", "weapon", "traits", "persona") if k in src}


def _busy(db, p, pm: PlayerMaid) -> bool:
    return any(b.maid_id == pm.maid_id for b in BattleRepo(db).running_all(p.id, now_ms()))   # in a sortie or a raid now


def _wage(db, lv: int) -> int:
    """Her daily wage: setting maid_wage {"formula": of Lv} (owner 12-05); unset: no wage yet."""
    f = (setting.get(db, "maid_wage", None) or {}).get("formula")
    return int(max(0, round(formula.evaluate(f, {"Lv": float(lv)})))) if f else 0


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
    v = slot if kind == "famous" else f"s{scene.k(db, p, era)}_{slot}"
    a = next((a for a in reversed(asset.approved(db, figure_code=sid)) if a.variant == v), None)   # newest approved
    return f"/api/v1/assets/{a.id}" if a else None


def my_page(db, p) -> dict:
    """GET /player/maids: my maids, the offers still open, the class fees / hours (training_rules; None = no classes yet)."""
    tr = setting.get(db, "training_rules", None)                     # unset: no class button
    return {"maids": staff(db, p), "offers": [offer_view(db, p, o) for o in MaidRepo(db).offers_open(p.id, now_ms())],
            "training": {"gems_per_hour": tr.get("gems_per_hour")} if tr and "gain" in tr else None}   # owner 12-05: fees / hours per maid (staff_one.classes)


def pictures(db, p, maid_id: str) -> dict:
    """我的女僕 › 頭像 (owner 12-05): her approved pictures in this player's set (newest per slot), for the carousel —
    only the slots of setting maid_gallery_slots, in its order (unset: none). Era maids: s{k}_<slot>; figure maids: <slot>."""
    pm, m = _mine(db, p, maid_id)                                    # mine and still here (404 otherwise)
    era = _era_of(db, m)
    if not era:
        return {"pictures": []}
    pre = "" if m.kind == "famous" else f"s{scene.k(db, p, era)}_"
    last: dict[str, str] = {}
    for a in asset.approved(db, figure_code=m.id):                   # oldest first: the newest per slot wins
        if a.variant and a.variant.startswith(pre):
            last[a.variant] = f"/api/v1/assets/{a.id}"
    slots = setting.get(db, "maid_gallery_slots", None) or []        # owner 12-05: normal (era) + battle suit, 3 angles each
    return {"pictures": [{"slot": sl, "image": last[pre + sl]} for sl in slots if pre + sl in last]}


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
