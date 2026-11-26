"""Generated maids: a shared pool (game.maid, made with gen_personas.roll_set); each player is offered four available
maids, may reroll (setting maid_reroll_max), chooses one and names her ({女僕名}); maids not chosen go back to the
pool. Also trust value (信賴值) with history, outfits, and the word list that blocks bad names."""
from __future__ import annotations

import unicodedata
import uuid

from sqlalchemy import case, exists, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from uuid_utils.compat import uuid7

from controller import asset, setting
from helper import maid_files
from helper.errors import AppError
from helper.time import now_ms
from model.maid import (Maid, MaidCandidate, MaidCandidateSet, MaidOutfit, MaidTrustEvent, Outfit, PlayerMaid,
                        WordBlock)
from model.player import Player
from provider import personas

NAME_DB_MAX = 20                                                     # the DB check; the game limit is a setting


# ---------- candidates (offered from the shared maid pool) ----------

POOL_SCAN = 30                                                       # available maids looked at per archetype
GEN_TRIES = 10                                                       # fresh rolls before falling back to a whole set
OFFER_TRIES = 3                                                      # a concurrent offer took one of ours: retry
PUBLIC_PERSONALITY = ("traits", "speech", "remonstrance", "signature_move", "catchphrase")   # whitelist: no reveals
PUBLIC_PROFILE_TEXT = ("role", "age", "expression")                 # shown as their zh text


def _latest_set(db: Session, player_id: uuid.UUID) -> MaidCandidateSet | None:
    return db.scalars(select(MaidCandidateSet).where(MaidCandidateSet.player_id == player_id)
                      .order_by(MaidCandidateSet.roll_no.desc())).first()


def _store_roll(db: Session) -> dict[str, Maid]:
    """A fresh gen_personas.roll_set: its four maids join the pool (archetype -> Maid)."""
    for _ in range(20):                                              # seed already used (rare): another one
        seed = personas.new_seed()
        if db.scalars(select(Maid.id).where(Maid.source_seed == seed)).first() is None:
            break
    r = personas.roll_set(seed)
    lines = personas.interviews()
    out = {m["archetype"]: _maid_from_roll(m, r, seed, lines) for m in r["maids"]}   # same fields as add_roll
    db.add_all(out.values())
    db.flush()
    return out


def _maid_from_roll(m: dict, r: dict, seed: int, lines: dict) -> Maid:
    """One rolled maid (gen_personas.roll_set) as a pool row."""
    look = m["look"]                                                 # her traits, each an option dict
    return Maid(
        id=uuid7(), archetype=m["archetype"], default_name=m["default_name"], registry_no=m["registry_no"],
        image_seed=m["image_seed"], source_seed=seed, traits_version=int(r["traits_version"]),
        personas_version=int(r["personas_version"]), height_cm=(look.get("height") or {}).get("cm_value"),
        signature_hex=(look.get("signature_color") or {}).get("hex"), rare=m["rare"], look=look, about=m["about"],
        personality=m["personality"],
        profile={"role": m["role"], "age": m["age"], "expression": m["expression"],
                 "profile_card": m["profile_card"], "backstory": m["backstory"],
                 "interview": lines.get(m["archetype"], {})})          # interview lines by persona


def add_roll(db: Session, seed: int, overrides: dict[str, dict[str, str]] | None = None) -> list[Maid]:
    """Roll one set with this seed and put its four maids into the pool right away: DB rows, then a JSON copy of each
    in data/maids/<id>/maid.json. overrides: archetype -> {trait key: option id of traits.json}."""
    if db.scalars(select(Maid.id).where(Maid.source_seed == seed)).first():   # this seed is already in the pool
        raise AppError(409, "seed_used", "這個種子已經在女僕池裡")
    r = personas.roll_set(seed)                                      # the planning team's generator
    attrs = personas.gen().load("traits.json")["attributes"]         # options by trait key
    lines = personas.interviews()                                    # archetype -> interview lines
    out = []
    for m in r["maids"]:
        for key, oid in ((overrides or {}).get(m["archetype"]) or {}).items():
            opt = next((o for o in attrs.get(key, []) if o["id"] == oid), None)   # must be a real option
            if opt is None:
                raise AppError(422, "bad_override", f"{m['archetype']}.{key}={oid} 不是 traits.json 的選項")
            m["look"][key] = dict(opt)                               # replace the rolled one
        out.append(_maid_from_roll(m, r, seed, lines))
    db.add_all(out)                                                  # four new pool rows
    db.commit()                                                      # one set: all or nothing
    for row in out:
        db.refresh(row)                                              # timestamps from the DB
        maid_files.write_maid(row)                                   # the JSON copy next to her chat and notes
    return out


def _available(db: Session, archetype: str, exclude: list[uuid.UUID]) -> list[Maid]:
    """Maids of an archetype nobody has taken and nobody is being offered; locked, others skip them."""
    q = (select(Maid).where(Maid.archetype == archetype,
                            ~exists().where(PlayerMaid.maid_id == Maid.id),
                            ~exists().where(MaidCandidate.maid_id == Maid.id, MaidCandidate.open))
         .order_by(func.random()).limit(POOL_SCAN).with_for_update(skip_locked=True, of=Maid))
    if exclude:
        q = q.where(Maid.id.not_in(exclude))
    return list(db.scalars(q))


def _pick(db: Session, exclude: list[uuid.UUID]) -> list[Maid]:
    """One maid per archetype (personas.json order), the set's unique_in_set traits all different: from the pool
    first, then from fresh rolls (their other maids stay in the pool), at worst one whole fresh roll."""
    g = personas.gen()
    uniq = g.load("traits.json")["unique_in_set"]
    archetypes = [p["archetype"] for p in g.load("personas.json")["personas"]]
    picks: dict[str, Maid] = {}
    used: dict[str, set] = {k: set() for k in uniq}

    def ids(m: Maid) -> dict:
        return {k: (m.look.get(k) or {}).get("id") for k in uniq}

    def fits(m: Maid) -> bool:
        return all(v is None or v not in used[k] for k, v in ids(m).items())

    def take(m: Maid) -> None:
        picks[m.archetype] = m
        for k, v in ids(m).items():
            used[k].add(v)

    for arc in archetypes:
        m = next((m for m in _available(db, arc, exclude) if fits(m)), None)
        if m:
            take(m)
    for _ in range(GEN_TRIES):
        missing = [a for a in archetypes if a not in picks]
        if not missing:
            break
        fresh = _store_roll(db)
        for arc in missing:
            if arc in fresh and fits(fresh[arc]):
                take(fresh[arc])
    if len(picks) < len(archetypes):                                 # a whole roll is unique_in_set by itself
        picks = _store_roll(db)
    return [picks[a] for a in archetypes]


def _offer(db: Session, player_id: uuid.UUID, roll_no: int, exclude: list[uuid.UUID]) -> bool:
    """Make and commit an open set; False when a concurrent offer won (the caller re-reads or retries)."""
    g = personas.gen()
    s = MaidCandidateSet(id=uuid7(), player_id=player_id, seed=personas.new_seed(), roll_no=roll_no, status="open",
                         traits_version=int(g.load("traits.json")["version"]),
                         personas_version=int(g.load("personas.json")["version"]))
    try:
        db.add(s)
        db.flush()                                                   # the set first (no ORM relationships here)
        for slot, m in enumerate(_pick(db, exclude)):
            db.add(MaidCandidate(id=uuid7(), set_id=s.id, player_id=player_id, maid_id=m.id, slot=slot,
                                 archetype=m.archetype, open=True))
        db.commit()
        return True
    except IntegrityError:                                           # same player twice at once / maid offered twice
        db.rollback()
        return False


def _close(db: Session, s: MaidCandidateSet, status: str) -> None:
    """The set is done: its maids that were not chosen are available again."""
    s.status = status
    for c in db.scalars(select(MaidCandidate).where(MaidCandidate.set_id == s.id, MaidCandidate.open)):
        c.open = False
    db.flush()


def candidates(db: Session, p: Player) -> dict:
    """The player's candidate set; offered on the first call."""
    s = _latest_set(db, p.id)
    for _ in range(OFFER_TRIES):
        if s is not None:
            break
        _offer(db, p.id, 1, [])
        s = _latest_set(db, p.id)
    if s is None:
        raise AppError(503, "maid.offer_failed", "暫時無法安排候選女僕，請稍後再試")
    rows = db.execute(select(MaidCandidate, Maid).join(Maid, Maid.id == MaidCandidate.maid_id)
                      .where(MaidCandidate.set_id == s.id).order_by(MaidCandidate.slot)).all()
    chosen = set(db.scalars(select(PlayerMaid.maid_id).where(PlayerMaid.player_id == p.id)))
    max_rerolls = int(setting.get(db, "maid_reroll_max", 0))
    return {"set_id": str(s.id), "status": s.status, "roll_no": s.roll_no,
            "rerolls_left": max(0, max_rerolls - (s.roll_no - 1)) if s.status == "open" else 0,
            "candidates": [{"id": str(c.id), "slot": c.slot, **maid_view(db, m), "chosen": m.id in chosen}
                           for c, m in rows]}


def reroll(db: Session, p: Player) -> dict:
    """Replace the open set with four other maids; at most setting `maid_reroll_max` rerolls (owner: 3).
    The replaced four go back to the pool (not into this new set)."""
    s = _latest_set(db, p.id)
    if s is None:                                                    # never offered: the first set is free
        return candidates(db, p)
    if s.status != "open":
        raise AppError(409, "maid.set_closed", "已經選好女僕了，不能重抽")
    if s.roll_no - 1 >= int(setting.get(db, "maid_reroll_max", 0)):
        raise AppError(400, "maid.reroll_limit", "重抽次數已經用完了")
    old = list(db.scalars(select(MaidCandidate.maid_id).where(MaidCandidate.set_id == s.id)))
    for _ in range(OFFER_TRIES):
        s = db.get(MaidCandidateSet, s.id)
        if s.status != "open":                                       # a concurrent reroll already did it
            break
        _close(db, s, "rerolled")
        if _offer(db, p.id, s.roll_no + 1, old):
            break
    return candidates(db, p)


def maid_view(db: Session, m: Maid) -> dict:
    """What players may see of a maid: a whitelist, so backstory, cover, deepened, ch7_secret and any later story
    reveal never leave the server."""
    pr = m.profile
    return {
        "maid_id": str(m.id), "archetype": m.archetype, "default_name": m.default_name, "registry_no": m.registry_no,
        **{k: (pr.get(k) or {}).get("zh") for k in PUBLIC_PROFILE_TEXT},
        "profile_card": pr.get("profile_card", {}), "interview": pr.get("interview", {}),
        "personality": {k: m.personality[k] for k in PUBLIC_PERSONALITY if k in m.personality},
        "about": m.about, "height_cm": m.height_cm, "signature_hex": m.signature_hex, "rare": m.rare,
        "look": {k: ({"zh": v.get("zh"), "hex": v["hex"]} if "hex" in v else v.get("zh")) for k, v in m.look.items()},
        "images": [asset.public(a) for a in asset.approved(db, maid_id=m.id)],
    }


def pool(db: Session, state: str | None = None, limit: int = 100) -> list[dict]:
    """Admin: maids with their state (available / offered / taken)."""
    taken = exists().where(PlayerMaid.maid_id == Maid.id)
    offered = exists().where(MaidCandidate.maid_id == Maid.id, MaidCandidate.open)
    st = case((taken, "taken"), (offered, "offered"), else_="available").label("state")
    q = select(Maid, st).order_by(Maid.created_at.desc()).limit(min(max(limit, 1), 1000))
    if state:
        q = q.where(st == state)
    return [{"id": str(m.id), "archetype": m.archetype, "registry_no": m.registry_no, "default_name": m.default_name,
             "image_seed": m.image_seed, "source_seed": m.source_seed, "state": state_, "created_at": m.created_at}
            for m, state_ in db.execute(q)]


# ---------- names ----------

def normalize(text: str) -> str:
    """NFKC, lower case, no white space: ｆｕｃｋ, F u c k and fuck are the same word."""
    return "".join(unicodedata.normalize("NFKC", text).lower().split())


def check_name(db: Session, name: str) -> str:
    name = " ".join((name or "").split())                            # trim, collapse inner spaces
    max_len = min(int(setting.get(db, "maid_name_max_len", NAME_DB_MAX)), NAME_DB_MAX)
    if not 1 <= len(name) <= max_len:
        raise AppError(400, "maid.bad_name_length", f"名字請取 1 到 {max_len} 個字")
    norm = normalize(name)
    hit = db.scalars(select(WordBlock.word).where(WordBlock.active, func.strpos(norm, WordBlock.word) > 0)).first()
    if hit:
        raise AppError(400, "maid.bad_name_word", "這個名字不能使用，請換一個")
    return name


def choose(db: Session, p: Player, candidate_id: uuid.UUID, name: str) -> dict:
    """Choose one candidate of the open set and name her (主從契約)."""
    if active(db, p.id):
        raise AppError(409, "maid.already_chosen", "已經選好女僕了")
    c = db.get(MaidCandidate, candidate_id)
    if c is None or c.player_id != p.id:
        raise AppError(404, "maid.no_candidate", "沒有這位候選女僕")
    s = db.get(MaidCandidateSet, c.set_id)
    if s.status != "open":
        raise AppError(409, "maid.set_closed", "這組候選女僕已經選過了")
    name = check_name(db, name)                                      # length + word list, before any write
    pm = PlayerMaid(id=uuid7(), player_id=p.id, maid_id=c.maid_id, name=name, is_active=True, chosen_at=now_ms())
    db.add(pm)
    _close(db, s, "chosen")                                          # the other three go back to the pool
    try:
        db.commit()
    except IntegrityError as e:                                      # a second choose at the same moment
        db.rollback()
        raise AppError(409, "maid.already_chosen", "已經選好女僕了") from e
    return view(db, pm)


# ---------- the chosen maid ----------

def active(db: Session, player_id: uuid.UUID) -> PlayerMaid | None:
    return db.scalars(select(PlayerMaid).where(PlayerMaid.player_id == player_id, PlayerMaid.is_active)).first()


def mine(db: Session, p: Player) -> PlayerMaid:
    pm = active(db, p.id)
    if pm is None:
        raise AppError(404, "maid.not_chosen", "還沒有選女僕")
    return pm


def view(db: Session, pm: PlayerMaid) -> dict:
    m = db.get(Maid, pm.maid_id)
    rows = db.execute(select(Outfit, MaidOutfit).join(MaidOutfit, MaidOutfit.outfit_id == Outfit.id)
                      .where(MaidOutfit.player_maid_id == pm.id).order_by(Outfit.sort, Outfit.code)).all()
    return {"id": str(pm.id), "name": pm.name, "chosen_at": pm.chosen_at, "trust": pm.trust,
            "maid": maid_view(db, m),
            "outfits": [{"code": o.code, "name": o.name, "description": o.description, "worn": mo.worn,
                         "unlocked_at": mo.unlocked_at} for o, mo in rows]}


def chat_persona(db: Session, player_id: uuid.UUID) -> dict | None:
    """What the LINE chat needs: name, role, personality, about. None until a maid is chosen."""
    pm = active(db, player_id)
    if pm is None:
        return None
    m = db.get(Maid, pm.maid_id)
    return {"name": pm.name, "role": m.profile["role"], "personality": m.personality, "about": m.about,
            "trust": pm.trust}


def get_player_maid(db: Session, player_maid_id: uuid.UUID) -> PlayerMaid:
    pm = db.get(PlayerMaid, player_maid_id)
    if pm is None:
        raise AppError(404, "maid.not_found", "沒有這位女僕")
    return pm


def adjust_trust(db: Session, player_maid_id: uuid.UUID, delta: int, reason: str) -> dict:
    """Change trust (never below 0) and log it; the row is locked so two changes never lose one."""
    if delta == 0 or not 1 <= len(reason or "") <= 200:
        raise AppError(400, "maid.bad_trust", "delta 不可為 0，reason 必須是 1 到 200 字")
    pm = db.scalars(select(PlayerMaid).where(PlayerMaid.id == player_maid_id).with_for_update()).first()
    if pm is None:
        raise AppError(404, "maid.not_found", "沒有這位女僕")
    pm.trust = max(0, pm.trust + delta)
    db.add(MaidTrustEvent(id=uuid7(), player_maid_id=pm.id, delta=delta, trust_after=pm.trust, reason=reason, at=now_ms()))
    db.commit()
    return {"trust": pm.trust}


def trust_history(db: Session, player_maid_id: uuid.UUID, limit: int = 50) -> list[dict]:
    rows = db.scalars(select(MaidTrustEvent).where(MaidTrustEvent.player_maid_id == player_maid_id)
                      .order_by(MaidTrustEvent.at.desc(), MaidTrustEvent.id.desc()).limit(limit))
    return [{"delta": r.delta, "trust_after": r.trust_after, "reason": r.reason, "at": r.at} for r in rows]


# ---------- outfits ----------

OUTFIT_FIELDS = ("name", "description", "archetype", "reference_path", "active", "sort")


def put_outfit(db: Session, code: str, data: dict) -> Outfit:
    vals = {k: data[k] for k in OUTFIT_FIELDS if k in data}
    stmt = insert(Outfit).values(id=uuid7(), code=code, **vals)
    stmt = stmt.on_conflict_do_update(index_elements=[Outfit.code], set_={**vals, "updated_at": now_ms()})
    try:
        db.execute(stmt)
        db.commit()
    except IntegrityError as e:                                      # bad code / missing name
        db.rollback()
        raise AppError(400, "outfit.bad", f"服裝資料錯誤：{type(e.orig).__name__}") from e
    return db.scalars(select(Outfit).where(Outfit.code == code)).one()


def outfit_view(o: Outfit) -> dict:
    return {"code": o.code, "name": o.name, "description": o.description, "archetype": o.archetype,
            "reference_path": o.reference_path, "active": o.active, "sort": o.sort}


def _outfit(db: Session, code: str) -> Outfit:
    o = db.scalars(select(Outfit).where(Outfit.code == code)).first()
    if o is None:
        raise AppError(404, "outfit.not_found", "沒有這套服裝")
    return o


def _wear(db: Session, pm_id: uuid.UUID, outfit_id: uuid.UUID) -> None:
    for mo in db.scalars(select(MaidOutfit).where(MaidOutfit.player_maid_id == pm_id, MaidOutfit.worn)):
        mo.worn = False
    db.flush()                                                       # free the one-worn index first
    db.get(MaidOutfit, (pm_id, outfit_id)).worn = True


def grant_outfit(db: Session, player_maid_id: uuid.UUID, code: str, wear: bool = False) -> dict:
    """Unlock an outfit for a maid (idempotent); optionally put it on."""
    pm = get_player_maid(db, player_maid_id)
    o = _outfit(db, code)
    m = db.get(Maid, pm.maid_id)
    if o.archetype and o.archetype != m.archetype:
        raise AppError(409, "outfit.wrong_archetype", "這套服裝不是給這位女僕的")
    db.execute(insert(MaidOutfit).values(player_maid_id=pm.id, outfit_id=o.id)
               .on_conflict_do_nothing(index_elements=[MaidOutfit.player_maid_id, MaidOutfit.outfit_id]))
    if wear:
        _wear(db, pm.id, o.id)
    db.commit()
    return view(db, pm)


def wear(db: Session, p: Player, code: str) -> dict:
    """The player puts an unlocked outfit on their maid."""
    pm = mine(db, p)
    o = _outfit(db, code)
    if db.get(MaidOutfit, (pm.id, o.id)) is None:
        raise AppError(409, "outfit.locked", "這套服裝還沒解鎖")
    _wear(db, pm.id, o.id)
    db.commit()
    return view(db, pm)


# ---------- word list ----------

def words(db: Session) -> list[dict]:
    return [{"word": w.word, "note": w.note, "active": w.active}
            for w in db.scalars(select(WordBlock).order_by(WordBlock.word))]


def add_words(db: Session, items: list[str], note: str | None) -> int:
    """Upsert normalized words; returns how many distinct words were given."""
    norm = sorted({normalize(w) for w in items if normalize(w)})
    for w in norm:
        if len(w) > 50:
            raise AppError(400, "words.too_long", "每個詞最多 50 字")
    for w in norm:
        db.execute(insert(WordBlock).values(id=uuid7(), word=w, note=note, active=True)
                   .on_conflict_do_update(index_elements=[WordBlock.word],
                                          set_={"note": note, "active": True, "updated_at": now_ms()}))
    db.commit()
    return len(norm)


def delete_word(db: Session, word: str) -> None:
    w = db.scalars(select(WordBlock).where(WordBlock.word == normalize(word))).first()
    if w is None:
        raise AppError(404, "words.not_found", "沒有這個詞")
    db.delete(w)
    db.commit()
