"""玩家 › 分配非時代女僕 (owner 12-02): the admin gives a player non-era maids (era.json universe.starter.list) of one era:
picks them or draws N at random, each with this player's own version (player_maid), exactly like maid_life.starting.
Unticking a maid deletes this player's version of her only if she was never used in the game (MaidRepo.used, or
trained); her own row stays (other players may have her, 0055). Every DB read / write: MaidRepo, EraRepo."""
import uuid                                                          # ids

from controller import asset, era as era_c, maid_life, player as player_c, setting   # pictures, era.json, start-maid rules, the player, settings
from helper.errors import AppError                                   # 4xx
from helper.time import now_ms                                       # hired_at
from model.era import Era, EraRepo                                   # era row
from model.maid import Maid, MaidRepo, PlayerMaid                    # her row, this player's version of her
from model.player_era import PlayerEraRepo                           # her picture set (read only)


def _listed(db, era: str) -> list[dict]:
    """The era's non-era maids (era.json universe.starter.list)."""
    return (((era_c.get_data(db, era) or {}).get("universe") or {}).get("starter") or {}).get("list") or []


def _pic(db, k: int | None, sid: str) -> str | None:
    """Head picture for the list: her approved era_front of this player's set k, else of any set (newest)."""
    ok = [a for a in asset.approved(db, figure_code=sid) if a.variant.endswith("_era_front")]   # every set's front
    a = next((a for a in reversed(ok) if k and a.variant == f"s{k}_era_front"), None) \
        or (ok[-1] if ok else None)                                  # her set first, else the newest of any set
    return f"/api/v1/admin/assets/{a.id}/thumb?size=96&crop=head" if a else None   # the assets page head crop


def _trained(pm: PlayerMaid, src: dict | None) -> bool:
    """In a class now, or a level above the one she started with (in this player's game)."""
    return pm.training_to is not None or (src is not None and int((pm.data or {}).get("level") or 0) > int(src.get("level") or 0))


def eras(db) -> list[dict]:
    """Eras that have non-era maids (the picker's first step): code + 4-language name."""
    return [{"code": e["code"], "name": e.get("name")} for e in era_c.eras(db) if _listed(db, e["code"])]


def summary(db, player_id: uuid.UUID) -> list[dict]:
    """The players list column: one entry per era, era_name (X)."""
    names = {e["code"]: e.get("name") for e in era_c.eras(db)}
    codes = {str(e.id): e.code for e in EraRepo(db).eras()}           # era uuid -> code
    out: dict[str, int] = {}
    for _pm, m in MaidRepo(db).personas(player_id):
        c = codes.get(str(m.era_id))                                 # None: an old maid with no era (super player's 54)
        if c:
            out[c] = out.get(c, 0) + 1                               # count per era
    return [{"era": c, "name": names.get(c), "count": n} for c, n in sorted(out.items())]


def _sets(db, era: str) -> int:
    """How many picture sets the era has (setting era_image_sets, by era code or "default")."""
    s = setting.get(db, "era_image_sets")
    return int(s.get(era, s["default"]))


def view(db, player_id: uuid.UUID, era: str, k: int | None = None) -> dict:
    """The picker: every non-era maid of the era (owner 12-02: all listed, picture or not); held ones first (checked),
    each with can_untick = not used. Default count = setting starting_maids. Reads only (no picture set drawn)."""
    p = player_c.get(db, player_id)                                  # 404 if missing
    held = {m.id: pm for pm, m in MaidRepo(db).personas(p.id)}      # maid_id -> this player's version of her
    pe = PlayerEraRepo(db).get(p.id, era)                            # her picture set; None = never entered this era
    k = k or (pe.k if pe else 1)                                     # owner 12-02: picked set, else hers, else set 1
    rows = []
    for x in _listed(db, era):
        pic = _pic(db, k, x["id"])                                   # the set's head, else any set (owner 12-02: head pic)
        ok = asset.approved(db, figure_code=x["id"])                 # every approved picture of her
        pm = held.get(x["id"])
        used = bool(pm) and (MaidRepo(db).used(p.id, pm.maid_id) or _trained(pm, x))
        rows.append({"id": x["id"], "name": x.get("name"), "level": x.get("level"), "pic": pic,
                     "held": bool(pm), "can_untick": not used,        # used ones stay ticked
                     "pics_set": sum(a.variant.startswith(f"s{k}_") for a in ok),   # what the game shows
                     "pics_all": len(ok)})                           # every set
    rows.sort(key=lambda r: not r["held"])                           # owner 12-02: selected always on top
    return {"era": era, "k": k, "sets": _sets(db, era), "default_count": int(setting.get(db, "starting_maids")), "maids": rows}


def save(db, player_id: uuid.UUID, era: str, ids: list[str], k: int) -> dict:
    """確定: ticked = held. New ticks are given (copies, as starting(), picture or not); unticked held ones are deleted when unused,
    refused (409, with their names) when used. The picture set k is saved with them (owner 12-02). All or nothing."""
    p = player_c.get(db, player_id)
    if not 1 <= k <= _sets(db, era):
        raise AppError(400, "assign.bad_set", "沒有這一套圖片")
    r, listed = MaidRepo(db), {x["id"]: x for x in _listed(db, era)}
    held = {m.id: pm for pm, m in r.personas(p.id) if m.id in listed}   # this era's: maid_id -> this player's version
    want = set(ids)
    if not want <= set(listed):
        raise AppError(400, "assign.unknown_maid", "有女僕不在這個時代的非時代女僕清單裡")
    drop = [pm for mid, pm in held.items() if mid not in want]
    busy = [pm for pm in drop if r.used(p.id, pm.maid_id) or _trained(pm, listed.get(pm.maid_id))]
    if busy:                                                         # owner 12-02: used maids cannot be deleted
        raise AppError(409, "assign.used", "已在遊戲中使用，不能刪除：" + "、".join((pm.data or {}).get("name", {}).get("zh_tw", "") or pm.maid_id for pm in busy))
    e, now = EraRepo(db).by_code(Era, era), now_ms()
    PlayerEraRepo(db).set_k(p.id, era, k)                            # her picture set (staged)
    for pm in drop:
        r.delete(pm)                                                 # never used: this player's version of her is gone
    for sid in want - set(held):
        x = listed[sid]                                              # owner 12-02: ticked = given, picture or not
        maid_life.hire(r, p.id, Maid(id=sid, kind="persona", status="approved", era_id=e.id,
                                     data=maid_life.maid_data(x)), now, "assigned", {"era": era})   # as starting(); first wage tomorrow
    r.commit()                                                       # all or none (set + maids)
    return view(db, player_id, era)
