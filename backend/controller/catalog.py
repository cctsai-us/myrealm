"""Catalog import (proposal_figure_gen v2, CC 2026-11-26): trait options, items, archetypes, rift levels and each
era's race / dress code, from the json bodies the seed sends. Every row gets a uuid7 once; a re-import updates by
code and never issues a new id. Codes in archetypes and race are turned into trait_option uuids. One transaction:
an unknown code fails the whole import. Rows missing from the files are listed, never switched off here."""
from __future__ import annotations                                   # type hints as text

from uuid_utils.compat import uuid7                                  # time-ordered ids

from helper.errors import AppError                                   # {"code","message"} errors
from model.era import Era, EraRepo                                   # eras by code
from model.figure import Archetype, FigureRepo, Item, RiftLevel, TraitOption   # rows + repo; no sqlalchemy here

OPTION_KEYS = ("id", "zh", "en", "weight")                           # option fields with their own column
ITEM_KEYS = ("id", "zh", "en", "weight", "stat", "bonus", "users", "for")   # item fields with their own column
ARCH_LISTS = ("gender", "figure", "color", "hairstyle", "headwear", "carry", "footwear")   # archetype lists of codes


def _upsert_option(repo: FigureRepo, scope: str, era_id, key: str, o: dict, seen: dict) -> TraitOption:
    """One option row by (scope, era, key, code): new uuid7 the first time, updated after."""
    row = repo.option(scope, era_id, key, o["id"])                   # existing?
    seen["new" if row is None else "updated"] += 1                   # report
    row = row or TraitOption(id=uuid7(), scope=scope, era_id=era_id, key=key, code=o["id"])   # first time: new id
    row.name = {"zh": o.get("zh", "")}                               # display name
    row.en = o.get("en", "")                                         # prompt words
    row.weight = float(o.get("weight", 1))                           # draw weight
    row.data = {k: v for k, v in o.items() if k not in OPTION_KEYS}  # cm, years, hex, gender, allow ...
    repo.add(row)                                                    # new or changed
    return row                                                       # for the code -> uuid map


def _group(repo: FigureRepo, scope: str, era_id, groups: dict, seen: dict, missing: list, where: str) -> dict:
    """All options of {key: [option]} in one group; returns {key: {code: uuid}}; lists DB rows not in the file."""
    out = {key: {o["id"]: _upsert_option(repo, scope, era_id, key, o, seen).id for o in opts}   # code -> uuid
           for key, opts in groups.items()}                         # every key in the file
    for row in repo.options(scope, era_id, list(groups)):            # what the DB has for these keys
        if row.code not in out[row.key]:                             # dropped from the file
            missing.append(f"{where}.{row.key}.{row.code}")          # admin decides
    return out                                                       # {key: {code: uuid}}


def _ids(codes, table: dict, where: str, unknown: list) -> list[str]:
    """Codes -> uuid text through one key's table; unknown codes go to the error list."""
    out = []                                                         # uuids in order
    for c in codes:                                                  # each code
        if c in table:                                               # known
            out.append(str(table[c]))                                # as text in JSONB
        else:
            unknown.append(f"{where}:{c}")                           # reported, import fails
    return out                                                       # resolved ones


def _item(repo: FigureRepo, kind: str, era_id, w: dict, seen: dict) -> Item:
    """One weapon / battle suit by (kind, code)."""
    row = repo.item(kind, w["id"])                                   # existing?
    seen["new" if row is None else "updated"] += 1                   # report
    row = row or Item(id=uuid7(), kind=kind, code=w["id"])           # first time: new id
    row.era_id = era_id                                              # its era
    row.name = {"zh": w.get("zh", "")}                               # display name
    row.en = w.get("en", "")                                         # prompt words
    row.stat = w.get("stat")                                         # weapons only
    row.bonus = w.get("bonus")                                       # NULL until designed
    row.users = w.get("users") or ([w["for"]] if w.get("for") else [])   # battle suits say "for": "maid"
    row.weight = float(w.get("weight", 1))                           # draw weight
    row.data = {k: v for k, v in w.items() if k not in ITEM_KEYS}    # key ...
    repo.add(row)                                                    # new or changed
    return row                                                       # done


def _archetype(repo: FigureRepo, era: Era, a: dict, tables: dict, seen: dict, unknown: list) -> Archetype:
    """One rift archetype; its code lists become option uuids (era words first, then the default template)."""
    row = repo.archetype(era.id, "rift", a["id"])                    # existing?
    seen["new" if row is None else "updated"] += 1                   # report
    row = row or Archetype(id=uuid7(), era_id=era.id, scope="rift", code=a["id"])   # first time: new id
    row.name = {"zh": a.get("zh", "")}                               # display name
    row.weight = float(a.get("weight", 1))                           # draw weight
    row.allow = {k: _ids(a[k], tables.get(k, {}), f"{era.code}.{a['id']}.{k}", unknown)   # codes -> uuids
                 for k in ARCH_LISTS if k in a}                      # only the lists it has
    row.bias = {k: {str(tables[k][c]): f for c, f in v.items() if c in tables.get(k, {})}   # skin_bias -> skin
                for k, v in (("skin", a.get("skin_bias") or {}),)}   # the only bias in the files today
    bad = [c for c in (a.get("skin_bias") or {}) if c not in tables.get("skin", {})]   # unknown bias codes
    unknown.extend(f"{era.code}.{a['id']}.skin_bias:{c}" for c in bad)   # reported
    row.data = {k: v for k, v in a.items() if k not in ARCH_LISTS + ("id", "zh", "weight", "skin_bias")}   # age, clothes
    repo.add(row)                                                    # new or changed
    return row                                                       # done


def _race(race: dict, tables: dict, unknown: list, era_code: str) -> dict:
    """era.json race with allow codes turned into uuids for both scopes (maid and rift trait tables)."""
    allow = {}                                                       # scope -> key -> [uuid]
    for scope in ("maid", "rift"):                                   # commoner maids and rift members
        allow[scope] = {}                                            # this scope's keys
        for key, codes in (race.get("allow") or {}).items():         # skin, hair_color, eye_color
            known = tables[scope].get(key, {})                       # this scope's codes for the key
            allow[scope][key] = [str(known[c]) for c in codes if c in known]   # resolved
            if scope == "rift":                                      # race codes are rift codes (era.json comment)
                unknown.extend(f"{era_code}.race.{key}:{c}" for c in codes if c not in known)   # must exist
    return {"region": race.get("region"), "negative": race.get("negative", ""), "allow": allow}   # stored


def import_all(db, body: dict) -> dict:
    """POST /admin/catalog/import. body: maid_traits (templates/maid/traits.json), rift_traits
    (figures/rift/templates/traits.json), levels (levels.json), eras ([era.json]); each part optional."""
    repo, eras = FigureRepo(db), EraRepo(db)                         # DB access
    seen = {"new": 0, "updated": 0}                                  # report
    missing: list[str] = []                                          # in the DB, not in the file
    unknown: list[str] = []                                          # codes that point nowhere
    tables = {"maid": {}, "rift": {}}                                # scope -> key -> code -> uuid (defaults)
    try:
        if body.get("maid_traits"):                                  # default maid template
            tables["maid"] = _group(repo, "maid", None, body["maid_traits"]["attributes"], seen, missing, "maid")
        if body.get("rift_traits"):                                  # default rift template
            tables["rift"] = _group(repo, "rift", None, body["rift_traits"]["person"], seen, missing, "rift")
        repo.flush()                                                 # ids visible below
        for lv in (body.get("levels") or {}).get("levels", []):      # 5 levels
            row = repo.level(lv["id"])                               # existing?
            seen["new" if row is None else "updated"] += 1           # report
            row = row or RiftLevel(id=uuid7(), code=lv["id"], rank=lv["rank"], mask_prompt=lv["en"])   # new id
            row.rank, row.mask_prompt = lv["rank"], lv["en"]         # order, mask words
            row.name = {"zh": lv.get("zh", ""), "en": lv.get("en_name", "")}   # names
            row.mask_image, row.stats = lv.get("mask_image"), lv.get("stats") or {}   # file, ranges
            row.weight = float(lv.get("weight", 1))                  # chance (%)
            repo.add(row)                                            # new or changed
        for ej in body.get("eras") or []:                            # each era.json
            era = eras.by_code(Era, ej["id"])                        # seeded by PUT /eras first
            if era is None:                                          # unknown era
                unknown.append(f"era:{ej['id']}")                    # reported
                continue                                             # next era
            pool = (ej.get("thieves") or {}).get("outfit_pool") or {}   # era words for rift members
            era_tables = _group(repo, "rift", era.id, pool, seen, missing, ej["id"])   # code -> uuid
            repo.flush()                                             # ids visible below
            lookup = {**tables["rift"], **era_tables}                # era words first, then default
            outfit = ej.get("outfit") or {}                          # normal + battle_suits + dress_code (era.json outfit {})
            for kind, src in (("weapon", ej.get("weapon_pool")), ("battle_suit", outfit.get("battle_suits")),
                              ("normal", outfit.get("normal")),   # everyday era clothes, same item rows
                              ("special_move", ej.get("special_move_pool"))):   # the era's four pools
                codes = {_item(repo, kind, era.id, w, seen).code for w in src or []}   # upsert each
                missing.extend(f"{ej['id']}.{kind}.{i.code}" for i in repo.items(era.id)
                               if i.kind == kind and i.code not in codes)   # dropped from the file
            arch = {_archetype(repo, era, a, lookup, seen, unknown).code   # upsert each
                    for a in (ej.get("thieves") or {}).get("archetypes") or []}
            missing.extend(f"{ej['id']}.archetype.{a.code}" for a in repo.archetypes(era.id, "rift")
                           if a.code not in arch)                    # dropped from the file
            if ej.get("race"):                                       # people of this era
                era.race = _race(ej["race"], tables, unknown, ej["id"])   # codes -> uuids (needs rift_traits)
            if outfit.get("dress_code"):                             # clothing rules
                era.dress_code = {k: v for k, v in outfit["dress_code"].items() if k != "_comment"}   # as is
            repo.add(era)                                            # changed
        if unknown:                                                  # something points nowhere
            raise AppError(400, "catalog.unknown_code", "找不到這些代號：" + "、".join(unknown[:50]))
        repo.commit()                                                # all or nothing
    except Exception:
        repo.rollback()                                              # nothing of this import stays
        raise                                                        # AppError or DB error as is
    return {**seen, "not_in_file": missing, "counts": repo.counts()}   # what happened
