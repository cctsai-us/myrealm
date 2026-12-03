"""Generated maids: a shared pool (game.maid, made with gen_personas.roll_set); each player is offered four available
maids, may reroll (setting maid_reroll_max), chooses one and names her ({女僕名}); maids not chosen go back to the
pool. Also trust value (信賴值) with history, outfits, and the word list that blocks bad names."""
from __future__ import annotations

import json                                                          # global/maids.json
import unicodedata
import uuid
from pathlib import Path                                             # data files

from uuid_utils.compat import uuid7

from controller import asset, player, setting                        # player: every maid call checks a valid player
from helper import maid_files
from helper.errors import AppError
from helper.time import now_ms
from model.asset import AssetRepo                                    # her pictures (delete)
from model.era import Clash                                          # a refused write (Repo rolled back)
from model.maid import Maid, MaidCandidate, MaidCandidateSet, MaidRepo, MaidTrustEvent, Outfit, PlayerMaid   # rows made here; reads and writes through MaidRepo
from model.player import Player
from provider import file_store, personas                         # S3 signed URLs (outfit photos), persona seeds

NAME_DB_MAX = 20                                                     # the DB check; the game limit is a setting


# ---------- candidates (offered from the shared maid pool) ----------

POOL_SCAN = 30                                                       # available maids looked at per archetype
GEN_TRIES = 10                                                       # fresh rolls before falling back to a whole set
OFFER_TRIES = 3                                                      # a concurrent offer took one of ours: retry
PUBLIC_PERSONALITY = ("traits", "speech", "remonstrance", "signature_move", "catchphrase")   # whitelist: no reveals
PUBLIC_PROFILE_TEXT = ("role", "age", "expression")                 # shown as their zh text


def _latest_set(db, player_id: uuid.UUID) -> MaidCandidateSet | None:
    return MaidRepo(db).latest_set(player_id)                        # highest roll_no


def _store_roll(db) -> dict[str, Maid]:
    """A fresh gen_personas.roll_set: its four maids join the pool (archetype -> Maid)."""
    for _ in range(20):                                              # seed already used (rare): another one
        seed = personas.new_seed()
        if not MaidRepo(db).seed_used(seed):                         # a seed not in the pool yet
            break
    r = personas.roll_set(seed)
    lines = personas.interviews()
    out = {m["archetype"]: _maid_from_roll(m, r, seed, lines) for m in r["maids"]}   # same fields as add_roll
    MaidRepo(db).add(*out.values())                                  # into the pool
    MaidRepo(db).flush()                                             # ids now (the caller commits)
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


def add_roll(db, seed: int, overrides: dict[str, dict[str, str]] | None = None, keep: str | None = None,
             era_id: uuid.UUID | None = None, event_id: uuid.UUID | None = None,
             famous_code: str | None = None, height_cm: int | None = None,
             player_id: uuid.UUID | None = None, site_id: uuid.UUID | None = None) -> list[Maid]:   # height_cm: era.json's cm
    """Roll one set with this seed and put its four maids into the pool right away: DB rows, then a JSON copy of each
    in data/figures/maids/<id>/maid.json. overrides: archetype -> {trait key: option id of traits.json}.
    keep: store only the maid of this archetype (an era maid, CC 11-26); era_id / event_id: a regular era maid of one
    Event; famous_code: a figure's maid (kind famous); player_id / site_id: her player and site (0018)."""
    if MaidRepo(db).seed_used(seed):                                 # this seed is already in the pool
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
            cm = m["look"][key].get("cm_value")                      # the rolled cm, before the override
            m["look"][key] = dict(opt)                               # replace the rolled one
            if key == "height":                                      # look_prompt prints "(156 cm)"
                m["look"][key]["cm_value"] = height_cm or cm         # era.json cm, else the rolled cm
        out.append(_maid_from_roll(m, r, seed, lines))
    if keep:                                                         # an era maid: only this one is stored
        out = [x for x in out if x.archetype == keep]
    for x in out:
        x.era_id, x.event_id = era_id, event_id                      # her era and Event (None: a regular pool maid)
        x.player_id, x.site_id = player_id, site_id                  # her player and site (0018)
        if famous_code:                                              # a figure's maid
            x.kind, x.famous_code = "famous", famous_code
    r = MaidRepo(db)                                                 # every write through the Repo
    r.add(*out)                                                      # four new pool rows (one when keep)
    r.commit()                                                       # one set: all or nothing
    for row in out:
        r.refresh(row)                                               # timestamps from the DB
        maid_files.write_maid(row)                                   # the JSON copy next to her chat and notes
    return out


def _available(db, archetype: str, exclude: list[uuid.UUID]) -> list[Maid]:
    """Maids of an archetype nobody has taken and nobody is being offered; locked, others skip them."""
    return MaidRepo(db).available(archetype, exclude, POOL_SCAN)    # random, locked, not the excluded


def _pick(db, exclude: list[uuid.UUID]) -> list[Maid]:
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


def _offer(db, player_id: uuid.UUID, roll_no: int, exclude: list[uuid.UUID]) -> bool:
    """Make and commit an open set; False when a concurrent offer won (the caller re-reads or retries)."""
    g = personas.gen()
    s = MaidCandidateSet(id=uuid7(), player_id=player_id, seed=personas.new_seed(), roll_no=roll_no, status="open",
                         traits_version=int(g.load("traits.json")["version"]),
                         personas_version=int(g.load("personas.json")["version"]))
    r = MaidRepo(db)                                                 # every write through the Repo
    try:
        r.add(s)
        r.flush()                                                    # the set first (no ORM relationships here)
        for slot, m in enumerate(_pick(db, exclude)):
            r.add(MaidCandidate(id=uuid7(), set_id=s.id, player_id=player_id, maid_id=m.id, slot=slot,
                                archetype=m.archetype, open=True))
        r.commit()
        return True
    except Clash:                                                    # same player twice at once / maid offered twice (rolled back)
        return False


def _close(db, s: MaidCandidateSet, status: str) -> None:
    """The set is done: its maids that were not chosen are available again."""
    s.status = status
    for c in MaidRepo(db).open_candidates(s.id):
        c.open = False
    MaidRepo(db).flush()


def candidates(db, p: Player) -> dict:
    """The player's candidate set; offered on the first call."""
    player.get(db, p.id, active=True)                                # a valid player: exists and active
    s = _latest_set(db, p.id)
    for _ in range(OFFER_TRIES):
        if s is not None:
            break
        _offer(db, p.id, 1, [])
        s = _latest_set(db, p.id)
    if s is None:
        raise AppError(503, "maid.offer_failed", "暫時無法安排候選女僕，請稍後再試")
    rows = MaidRepo(db).set_rows(s.id)                               # (candidate, maid) by slot
    chosen = MaidRepo(db).chosen_ids(p.id)                           # maids this player ever chose
    max_rerolls = int(setting.get(db, "maid_reroll_max", 0))
    return {"set_id": str(s.id), "status": s.status, "roll_no": s.roll_no,
            "rerolls_left": max(0, max_rerolls - (s.roll_no - 1)) if s.status == "open" else 0,
            "candidates": [{"id": str(c.id), "slot": c.slot, **maid_view(db, m), "chosen": m.id in chosen}
                           for c, m in rows]}


def reroll(db, p: Player) -> dict:
    """Replace the open set with four other maids; at most setting `maid_reroll_max` rerolls (owner: 3).
    The replaced four go back to the pool (not into this new set)."""
    player.get(db, p.id, active=True)                                # a valid player: exists and active
    s = _latest_set(db, p.id)
    if s is None:                                                    # never offered: the first set is free
        return candidates(db, p)
    if s.status != "open":
        raise AppError(409, "maid.set_closed", "已經選好女僕了，不能重抽")
    if s.roll_no - 1 >= int(setting.get(db, "maid_reroll_max", 0)):
        raise AppError(400, "maid.reroll_limit", "重抽次數已經用完了")
    old = MaidRepo(db).set_maid_ids(s.id)                            # the four being replaced
    for _ in range(OFFER_TRIES):
        s = MaidRepo(db).candidate_set(s.id)
        if s.status != "open":                                       # a concurrent reroll already did it
            break
        _close(db, s, "rerolled")
        if _offer(db, p.id, s.roll_no + 1, old):
            break
    return candidates(db, p)


def maid_view(db, m: Maid) -> dict:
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


def pool(db, state: str | None = None, limit: int = 100) -> list[dict]:
    """Admin: maids with their state (available / offered / taken) and their labels."""
    from controller import label as _label
    labs = _label.of_maids(db)                                       # maid id -> label ids
    return [{"id": str(m.id), "registry_no": (m.data or {}).get("id"),                     # her 12-letter id
             "archetype": ((m.data or {}).get("persona") or {}).get("id"),               # her persona
             "default_name": ((m.data or {}).get("name") or {}).get("zh_tw") or None,    # empty until named
             "labels": labs.get(m.id, []),                                                # label ids (owner 11-29)
             "image_seed": None, "source_seed": None, "state": state_, "created_at": m.created_at}
            for m, state_ in MaidRepo(db).pool(state, min(max(limit, 1), 1000))]


GLOBAL_MAIDS = Path(__file__).resolve().parents[1] / "data" / "global" / "maids.json"   # maids not in an era


def _drop_global(cid: str | None) -> bool:
    """Take her out of global/maids.json's list (by her 12-letter id); False when she is not there."""
    g = json.loads(GLOBAL_MAIDS.read_text(encoding="utf-8"))         # the source file
    keep = [c for c in g["list"] if c.get("id") != cid]              # everyone else
    if len(keep) == len(g["list"]):                                  # not in the file
        return False
    g["list"] = keep                                                 # without her
    GLOBAL_MAIDS.write_text(json.dumps(g, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")   # written back
    return True


def delete(db, maid_id: uuid.UUID) -> dict:
    """An admin removes one maid with everything of hers (owner 11-29): her assets of any status (rows, files on
    ai-02, S3), her row, her folder, and her global/maids.json entry when she is not in an era (era.json is shared)."""
    r = MaidRepo(db)                                                 # reads and writes through the Repos
    m = r.get(maid_id)                                               # her row, or None
    if m is None:
        raise AppError(404, "maid.not_found", "沒有這位女僕")
    if r.is_taken(maid_id):                                          # in a player's open candidate set
        raise AppError(409, "maid.taken", "這位女僕在玩家的候選裡，不能刪")
    rows = AssetRepo(db).of_maid(maid_id)                            # every picture of hers
    files = [(a.path, a.s3_key, list(a.sizes or [])) for a in rows]                       # kept before the rows go
    cid, in_era = (m.data or {}).get("id"), m.era_id is not None     # her 12-letter id; era maid or not
    AssetRepo(db).purge(rows)                                        # asset rows (approved too, 0027)
    r.delete(m); r.commit()                                          # her row; one transaction with the assets
    n = {"files": 0, "s3": 0}                                        # files removed
    for p, k, z in files:                                               # only after the DB said yes
        for x, v in asset.drop_files(p, k, z).items():
            n[x] += v
    maid_files.remove(maid_id)                                       # her folder
    for d in {Path(p).parent for p, _ in files}:                     # her picture folders on ai-02
        if d.is_dir() and not any(d.iterdir()):                      # only when nothing else is left
            d.rmdir()                                                # the empty folder
    return {"deleted": str(maid_id), "assets": len(rows), **n, "json": False if in_era else _drop_global(cid)}


# ---------- names ----------

def normalize(text: str) -> str:
    """NFKC, lower case, no white space: ｆｕｃｋ, F u c k and fuck are the same word."""
    return "".join(unicodedata.normalize("NFKC", text).lower().split())


def check_name(db, name: str) -> str:
    name = " ".join((name or "").split())                            # trim, collapse inner spaces
    max_len = min(int(setting.get(db, "maid_name_max_len", NAME_DB_MAX)), NAME_DB_MAX)
    if not 1 <= len(name) <= max_len:
        raise AppError(400, "maid.bad_name_length", f"名字請取 1 到 {max_len} 個字")
    norm = normalize(name)
    hit = MaidRepo(db).blocked_word(norm)                            # a blocked word inside the name
    if hit:
        raise AppError(400, "maid.bad_name_word", "這個名字不能使用，請換一個")
    return name


def choose(db, p: Player, candidate_id: uuid.UUID, name: str) -> dict:
    """Choose one candidate of the open set and name her (主從契約)."""
    player.get(db, p.id, active=True)                                # a valid player: exists and active
    if active(db, p.id):
        raise AppError(409, "maid.already_chosen", "已經選好女僕了")
    r = MaidRepo(db)                                                 # every read and write through the Repo
    c = r.candidate(candidate_id)
    if c is None or c.player_id != p.id:
        raise AppError(404, "maid.no_candidate", "沒有這位候選女僕")
    s = r.candidate_set(c.set_id)
    if s.status != "open":
        raise AppError(409, "maid.set_closed", "這組候選女僕已經選過了")
    name = check_name(db, name)                                      # length + word list, before any write
    pm = PlayerMaid(id=uuid7(), player_id=p.id, maid_id=c.maid_id, name=name, is_active=True, chosen_at=now_ms())
    r.add(pm)
    _close(db, s, "chosen")                                          # the other three go back to the pool
    try:
        r.commit()
    except Clash as e:                                               # a second choose at the same moment (rolled back)
        raise AppError(409, "maid.already_chosen", "已經選好女僕了") from e
    return view(db, pm)


# ---------- the chosen maid ----------

def active(db, player_id: uuid.UUID) -> PlayerMaid | None:
    return MaidRepo(db).active(player_id)


def mine(db, p: Player) -> PlayerMaid:
    player.get(db, p.id, active=True)                                # a valid player: exists and active
    pm = active(db, p.id)
    if pm is None:
        raise AppError(404, "maid.not_chosen", "還沒有選女僕")
    return pm


def view(db, pm: PlayerMaid) -> dict:
    m = MaidRepo(db).get(pm.maid_id)
    rows = MaidRepo(db).outfits_of(pm.id)                            # (outfit, unlocked row), by sort
    return {"id": str(pm.id), "name": pm.name, "chosen_at": pm.chosen_at, "trust": pm.trust,
            "maid": maid_view(db, m),
            "outfits": [{"code": o.code, "name": o.name, "description": o.description, "worn": mo.worn,
                         "unlocked_at": mo.unlocked_at} for o, mo in rows]}


def chat_persona(db, player_id: uuid.UUID) -> dict | None:
    """What the LINE chat needs: name, role, personality, about. None until a maid is chosen."""
    pm = active(db, player_id)
    if pm is None:
        return None
    m = MaidRepo(db).get(pm.maid_id)
    return {"name": pm.name, "role": m.profile["role"], "personality": m.personality, "about": m.about,
            "trust": pm.trust}


def get_player_maid(db, player_maid_id: uuid.UUID, player_id: uuid.UUID | None) -> PlayerMaid:   # None: the super player
    p = player.get(db, player_id, active=True)                       # a valid player
    pm = MaidRepo(db).player_maid(player_maid_id)
    if pm is None or pm.player_id != p.id:                           # only this player's maid
        raise AppError(404, "maid.not_found", "沒有這位女僕")
    return pm


def adjust_trust(db, player_maid_id: uuid.UUID, delta: int, reason: str, player_id: uuid.UUID | None = None) -> dict:
    """Change trust (never below 0) and log it; the row is locked so two changes never lose one."""
    if delta == 0 or not 1 <= len(reason or "") <= 200:
        raise AppError(400, "maid.bad_trust", "delta 不可為 0，reason 必須是 1 到 200 字")
    r = MaidRepo(db)                                                 # every read and write through the Repo
    p = player.get(db, player_id, active=True)                       # a valid player (None: the super player)
    pm = r.player_maid(player_maid_id, lock=True)                    # locked: two changes never lose one
    if pm is None or pm.player_id != p.id:                           # only this player's maid
        raise AppError(404, "maid.not_found", "沒有這位女僕")
    pm.trust = max(0, pm.trust + delta)
    r.add(MaidTrustEvent(id=uuid7(), player_maid_id=pm.id, delta=delta, trust_after=pm.trust, reason=reason, at=now_ms()))
    r.commit()
    return {"trust": pm.trust}


def trust_history(db, player_maid_id: uuid.UUID, limit: int = 50) -> list[dict]:
    rows = MaidRepo(db).trust_history(player_maid_id, limit)         # newest first
    return [{"delta": r.delta, "trust_after": r.trust_after, "reason": r.reason, "at": r.at} for r in rows]


# ---------- outfits ----------

OUTFIT_FIELDS = ("name", "description", "archetype", "reference_path", "active", "sort", "kind", "names")   # + kind, names (0031)
OUTFIT_KINDS = ("uniform", "battle_suit", "casual")                  # the clothing classes (owner 11-29)


def put_outfit(db, code: str, data: dict) -> Outfit:
    vals = {k: data[k] for k in OUTFIT_FIELDS if k in data}
    if "kind" in vals and vals["kind"] not in OUTFIT_KINDS:          # the DB checks it too (ck_outfit_kind)
        raise AppError(400, "outfit.bad_kind", "服裝類別只能是制服、戰鬥服或便服")
    try:
        return MaidRepo(db).upsert_outfit(code, vals, now_ms())      # create or edit, read back
    except Clash as e:                                               # bad code / missing name (rolled back)
        raise AppError(400, "outfit.bad", f"服裝資料錯誤：{e.what}") from e


def outfit_view(o: Outfit) -> dict:
    return {"code": o.code, "name": o.name, "description": o.description, "archetype": o.archetype,
            "reference_path": o.reference_path, "active": o.active, "sort": o.sort, "kind": o.kind, "names": o.names}


def outfit_photo(db, code: str) -> str | Path:
    """The outfit's reference photo for the admin thumbnail: a signed S3 URL when it can be signed, else the file."""
    o = _outfit(db, code)
    if not o.reference_path:
        raise AppError(404, "outfit.no_photo", "這套服裝沒有參考照片")
    p = Path(o.reference_path)
    if file_store.storage() == "s3" and file_store.env("MEDIA_CF_PRIVATE_KEY"):   # uploads are in S3 too (key = path under ASSET_ROOT)
        return file_store.signed_url(p.relative_to(asset.root()).as_posix())
    if not p.is_file():
        raise AppError(404, "outfit.no_photo", "找不到參考照片")
    return p


def delete_outfit(db, code: str) -> dict:
    """Delete one outfit (owner 11-29). Refused while a maid owns it; the reference photo file is kept (every image is kept)."""
    o = _outfit(db, code)
    repo = MaidRepo(db)
    if repo.outfit_in_use(o.id):
        raise AppError(409, "outfit.in_use", "已經有女僕擁有這套服裝，不能刪除；可以改成不啟用")
    repo.delete_outfit(o)
    return {"deleted": code}


def _outfit(db, code: str) -> Outfit:
    o = MaidRepo(db).outfit(code)
    if o is None:
        raise AppError(404, "outfit.not_found", "沒有這套服裝")
    return o


def _wear(db, pm_id: uuid.UUID, outfit_id: uuid.UUID) -> None:
    MaidRepo(db).wear(pm_id, outfit_id)                              # others off first, then this one on


def grant_outfit(db, player_maid_id: uuid.UUID, code: str, wear: bool = False, player_id: uuid.UUID | None = None) -> dict:
    """Unlock an outfit for a maid (idempotent); optionally put it on."""
    pm = get_player_maid(db, player_maid_id, player_id)              # this valid player's maid
    o = _outfit(db, code)
    m = MaidRepo(db).get(pm.maid_id)
    if o.archetype and o.archetype != m.archetype:
        raise AppError(409, "outfit.wrong_archetype", "這套服裝不是給這位女僕的")
    MaidRepo(db).grant(pm.id, o.id)                                  # idempotent
    if wear:
        _wear(db, pm.id, o.id)
    MaidRepo(db).commit()
    return view(db, pm)


def wear(db, p: Player, code: str) -> dict:
    """The player puts an unlocked outfit on their maid."""
    pm = mine(db, p)
    o = _outfit(db, code)
    if MaidRepo(db).owned(pm.id, o.id) is None:
        raise AppError(409, "outfit.locked", "這套服裝還沒解鎖")
    _wear(db, pm.id, o.id)
    MaidRepo(db).commit()
    return view(db, pm)


# ---------- word list ----------

def words(db) -> list[dict]:
    return [{"word": w.word, "note": w.note, "active": w.active}
            for w in MaidRepo(db).words()]


def add_words(db, items: list[str], note: str | None) -> int:
    """Upsert normalized words; returns how many distinct words were given."""
    norm = sorted({normalize(w) for w in items if normalize(w)})
    for w in norm:
        if len(w) > 50:
            raise AppError(400, "words.too_long", "每個詞最多 50 字")
    MaidRepo(db).upsert_words(norm, note, now_ms())                  # all at once
    return len(norm)


def delete_word(db, word: str) -> None:
    w = MaidRepo(db).word(normalize(word))
    if w is None:
        raise AppError(404, "words.not_found", "沒有這個詞")
    MaidRepo(db).remove(w)                                           # gone


# ---------- admin: one maid's details (owner 11-29: click the name in a maid list) ----------

def detail(db, maid_id: uuid.UUID) -> dict:
    """Everything about one maid: her data (name in 4 languages, persona, level, stats), her look with each code's
    name (global/traits.json), her outfits with their words, her era and player, and every picture with its record."""
    import json as _json
    from pathlib import Path as _Path
    from controller import player as _player
    m = MaidRepo(db).get(maid_id)
    if m is None:
        raise AppError(404, "maid.not_found", "沒有這位女僕")
    d = m.data or {}
    data_dir = _Path(__file__).resolve().parents[1] / "data" / "global"
    opts = _json.loads((data_dir / "traits.json").read_text(encoding="utf-8"))["female"]["look"]
    look = [{"key": k, "code": v, "name": next((o["name"] for o in opts.get(k, []) if o["id"] == v), None)}
            for k, v in ((d.get("traits") or {}).get("look") or {}).items()]
    outfits = {}
    if m.era_id is None:                                             # not in an era: global/maids.json
        g = _json.loads((data_dir / "maids.json").read_text(encoding="utf-8"))["traits_pool"]["female"]
        n = (d.get("traits") or {}).get("normal") or {}
        where = {x["id"]: (s, x) for s, cities in g["normal"].items() for c in cities.values() for x in c}   # suit id -> (season, suit)
        mine = {s: x for s, x in n.items() if isinstance(x, dict)} if "id" not in n else {where.get(n["id"], ("normal", {}))[0]: n}   # {season: {id}}; older maids: one suit
        for s, x in mine.items():                                    # owner 12-01: one outfit per season
            outfits[s] = {**x, "inner": (where.get(x.get("id")) or (None, {}))[1].get("inner", x.get("inner"))}
        outfits["uniform"] = {"ref_path": (g.get("uniform") or {}).get("ref_path"), "inner": (g.get("uniform") or {}).get("inner")}
    else:
        outfits = {k: v for k, v in (d.get("traits") or {}).items() if k != "look"}
    owner = None
    if m.player_id:
        try:
            p = _player.get(db, m.player_id)
            owner = {"id": str(p.id), "display_name": p.display_name}
        except AppError:
            owner = {"id": str(m.player_id), "display_name": None}
    pics = sorted(asset.search(db, maid_id=m.id, limit=500), key=lambda a: a.created_at, reverse=True)
    return {"id": str(m.id), "kind": m.kind, "status": m.status, "era_id": str(m.era_id) if m.era_id else None,
            "figure_id": m.figure_id, "created_at": m.created_at, "player": owner, "data": d, "look": look, "outfits": outfits,
            "assets": [asset.admin_view(a) for a in pics]}
