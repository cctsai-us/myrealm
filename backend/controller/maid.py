"""Maids for the admin (owner 12-04): the pool list, one maid's details, deleting a maid, outfits, and the word list
that blocks bad names. A maid = one game.maid row (id = maid_id); each player's version of her = game.player_maid (0055).
The old chooser (offer four, reroll, choose, trust, wear) was removed 12-04: its tables were archived in 0022."""
from __future__ import annotations

import json                                                          # global/maids.json
import unicodedata
from pathlib import Path                                             # data files

from controller import asset, setting                                # pictures, settings
from helper import maid_files
from helper.errors import AppError
from helper.time import now_ms
from model.asset import AssetRepo                                    # her pictures (delete)
from model.era import Clash                                          # a refused write (Repo rolled back)
from model.maid import MaidRepo, Outfit                              # reads and writes through MaidRepo
from provider import file_store                                      # S3 signed URLs (outfit photos)

NAME_DB_MAX = 20                                                     # the DB check; the game limit is a setting




def pool(db, limit: int = 100) -> list[dict]:
    """Admin: every maid with her labels, newest first."""
    from controller import label as _label
    labs = _label.of_maids(db)                                       # maid id -> label ids
    return [{"id": m.id, "registry_no": m.id,                                              # her 12-letter id (0055: = id)
             "archetype": ((m.data or {}).get("persona") or {}).get("id"),               # her persona
             "default_name": ((m.data or {}).get("name") or {}).get("zh_tw") or None,    # empty until named
             "labels": labs.get(m.id, []),                                                # label ids (owner 11-29)
             "image_seed": None, "source_seed": None, "created_at": m.created_at}
            for m in MaidRepo(db).pool(min(max(limit, 1), 1000))]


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


def delete(db, maid_id: str) -> dict:
    """An admin removes one maid with everything of hers (owner 11-29): her assets of any status (rows, files on
    ai-02, S3), her row, her folder, and her global/maids.json entry when she is not in an era (era.json is shared)."""
    r = MaidRepo(db)                                                 # reads and writes through the Repos
    m = r.get(maid_id)                                               # her row, or None
    if m is None:
        raise AppError(404, "maid.not_found", "沒有這位女僕")
    if r.players_of(maid_id):                                        # 0055: players have their own version of her
        raise AppError(409, "maid.held", "有玩家雇用這位女僕，不能刪")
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
    return {"deleted": maid_id, "assets": len(rows), **n, "json": False if in_era else _drop_global(cid)}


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


# ---------- the chosen maid ----------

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

def detail(db, maid_id: str) -> dict:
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
    players = []                                                     # every player who has her (0055: one row each)
    for pm in MaidRepo(db).players_of(m.id):
        try:
            p = _player.get(db, pm.player_id)
            players.append({"id": str(p.id), "display_name": p.display_name, "left_at": pm.left_at})
        except AppError:
            players.append({"id": str(pm.player_id), "display_name": None, "left_at": pm.left_at})
    pics = sorted(asset.search(db, maid_id=m.id, limit=500), key=lambda a: a.created_at, reverse=True)
    return {"id": m.id, "kind": m.kind, "status": m.status, "era_id": str(m.era_id) if m.era_id else None,
            "figure_id": m.figure_id, "created_at": m.created_at, "players": players, "data": d, "look": look, "outfits": outfits,
            "assets": [asset.admin_view(a) for a in pics]}
