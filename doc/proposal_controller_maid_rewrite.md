# 提案：重寫 controller/maid.py（myrealm_04，2026-11-28，等老闆 OK 才寫）

拿掉候選女僕（4 選 1、重抽、選定）與玩家取名。女僕本身只剩：事先產生一般女僕、顯示、列表、刪除。
每一筆女僕的 `data` = 一整筆 `templates/era/maid.json` 格式，存進 `game.maid`。

## 要動的檔案（依寫入順序）
| # | 檔案 | 動作 |
|---|---|---|
| 1 | `backend/migrations/versions/0022_maid_pool_check.py` | 新增：改約束 `ck_maid_era_place`，允許「有時代、還沒指派玩家」的女僕 |
| 2 | `backend/data/templates/era/maid.json` | 改：`traits.normal`、`traits.battle_suit` 的 `id`、`inner` 標成選填（suit=true 只有 id；suit=false 只有部位） |
| 3 | `backend/helper/data_json.py` | 新增：讀 `backend/data` 的 JSON；用範本檢查一筆資料 |
| 4 | `backend/model/maid.py` | 改：`MaidRepo` 加 `by_era` |
| 5 | `backend/controller/maid.py` | 重寫（下面完整程式碼） |
| 6 | `backend/controller/player_maid.py` | 新增：把「玩家的女僕、信任度、聊天、服裝」原樣搬出來（邏輯不改，之後另提案改） |
之後另提案：`router/maid.py`、`router/admin.py`（拿掉 words、候選 API）、`controller/maid_chat.py`、`controller/outfit_render.py`（拿掉 add_roll）、測試。

## 1. migration 0022
現在的約束：`era_id` 不是空的時候，`player_id` 一定要有，而且一般女僕一定要有 site、event。事先產好的一般女僕三者都是空的，會被擋。
```python
"""ck_maid_era_place: a maid of an era may wait without a player (made ahead); once she has a player, a regular
maid has her site and Event and a figure maid has neither."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0022"                                               # this migration
down_revision: Union[str, None] = "0021"                             # after era.universe
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("ALTER TABLE game.maid DROP CONSTRAINT ck_maid_era_place")   # the old rule
    op.execute("""ALTER TABLE game.maid ADD CONSTRAINT ck_maid_era_place CHECK (
        era_id IS NULL OR player_id IS NULL                                   -- no era, or not assigned yet
        OR (figure_id IS NULL AND site_id IS NOT NULL AND event_id IS NOT NULL)   -- an assigned regular maid
        OR (figure_id IS NOT NULL AND site_id IS NULL AND event_id IS NULL))""")  # an assigned figure maid


def downgrade() -> None:
    op.execute("ALTER TABLE game.maid DROP CONSTRAINT ck_maid_era_place")   # the new rule
    op.execute("""ALTER TABLE game.maid ADD CONSTRAINT ck_maid_era_place CHECK (
        era_id IS NULL OR (player_id IS NOT NULL AND (
        (figure_id IS NULL AND site_id IS NOT NULL AND event_id IS NOT NULL)
        OR (figure_id IS NOT NULL AND site_id IS NULL AND event_id IS NULL)))) NOT VALID""")   # as 0018 left it
```

## 2. templates/era/maid.json
```json
"normal":      {"suit": "bool", "id": "str（選填：suit=true 才有）", "inner": "str（選填：suit=false 才有）"},
"battle_suit": {"suit": "bool", "id": "str（選填：suit=true 才有）", "inner": "str（選填：suit=false 才有）"}
```

## 3. backend/helper/data_json.py
```python
"""The game's JSON data under backend/data (global/*, templates/*): read a file, follow a template reference
("templates/era/maid.json#maid[0]") and check one instance against its template. Read on every call."""
import json                                                          # the files
import re                                                            # "maid[0]" in a reference
from pathlib import Path                                             # file paths

from helper.errors import AppError                                   # {"code","message"} errors

DATA = Path(__file__).resolve().parents[1] / "data"                  # backend/data
TYPES = {"str": str, "int": int, "float": (int, float), "bool": bool}   # the type words used in templates


def load(rel: str):
    """One JSON file under backend/data, e.g. "global/personas.json"; 500 when it is missing (never guess)."""
    p = DATA / rel                                                   # its path
    if not p.is_file():                                              # missing
        raise AppError(500, "data.missing", f"缺少資料檔 {rel}")
    return json.loads(p.read_text(encoding="utf-8"))                 # as written


def node(ref: str):
    """A template node: "templates/x.json" = the whole file; "templates/x.json#key[0]" = that part of it."""
    path, _, frag = ref.partition("#")                               # file and the part inside
    out = load(path)                                                 # the file
    for key, idx in re.findall(r"(\w+)(?:\[(\d+)\])?", frag):        # e.g. maid[0] -> ("maid", "0")
        out = out[key]                                               # into the key
        if idx:
            out = out[int(idx)]                                      # into the list item
    return out


def check(inst, sch, path: str = "$") -> list[str]:
    """Every place where inst does not follow sch (empty list = it follows). Template words: "str", "int",
    "float", "bool", "float %", a note in （…） after the type; "選填" or "null" in the note = may be null/missing."""
    if isinstance(sch, str) and sch.startswith("templates/"):        # a reference to another template
        return check(inst, node(sch), path)                          # check against that one
    if isinstance(sch, str):                                         # a type word
        optional = "選填" in sch or "null" in sch                     # may be null
        if inst is None:
            return [] if optional else [f"{path} 不可為 null"]       # null allowed?
        want = TYPES.get(sch.split("（")[0].split(" ")[0])           # "float %" -> float
        ok = want is None or (isinstance(inst, want) and not (want is int and isinstance(inst, bool)))
        return [] if ok else [f"{path} 應為 {sch.split('（')[0]}，實際 {type(inst).__name__}"]
    if isinstance(sch, list):                                        # a list: every item like the first schema item
        if not isinstance(inst, list):
            return [f"{path} 應為清單"]
        return [e for i, x in enumerate(inst) for e in (check(x, sch[0], f"{path}[{i}]") if sch else [])]
    if isinstance(sch, dict):                                        # an object: the same keys
        if not isinstance(inst, dict):
            return [f"{path} 應為物件"]
        errs = [f"{path}.{k} 範本沒有" for k in inst if k not in sch]   # extra keys
        for k, s in sch.items():                                     # every template key
            if k in inst:
                errs += check(inst[k], s, f"{path}.{k}")             # its value
            elif not (isinstance(s, str) and ("選填" in s or "null" in s)):
                errs.append(f"{path}.{k} 缺")                        # a required key is missing
        return errs
    return []                                                        # nothing else in templates
```

## 4. backend/model/maid.py（MaidRepo 加一個方法）
```python
    def by_era(self, era_id: uuid.UUID, limit: int) -> list[Maid]:
        """Admin: the maids of one era, newest first."""
        q = select(Maid).where(Maid.era_id == era_id).order_by(Maid.created_at.desc()).limit(limit)   # one era
        return list(self.db.scalars(q))                              # rows
```

## 5. backend/controller/maid.py（整個重寫）
```python
"""Maids (game.maid; data = one maid of templates/era/maid.json). Regular maids are made ahead for an era (generate)
and assigned to a player later; site_id, event_id and player_id stay empty until then. Every option comes from the
era's universe, global/personas.json and the admin settings; nothing about any era is written here. All DB reads
and writes go through EraRepo / MaidRepo; no sqlalchemy here."""
from __future__ import annotations                                   # type hints as text

import random                                                        # draws
import uuid                                                          # ids

from uuid_utils.compat import uuid7                                  # time-ordered ids

from controller import asset, setting                                # approved pictures, admin settings
from helper import data_json, maid_files                             # data files + template check, her folder
from helper.errors import AppError                                   # {"code","message"} errors
from model.era import Era, EraRepo                                   # the era (universe)
from model.maid import Maid, MaidRepo                                # rows; every read and write through MaidRepo

MAID_TEMPLATE = "templates/era/maid.json#maid[0]"                    # one maid
LANGS = ("en", "ja", "zh_tw", "zh_cn")                               # 4 languages
GEN_MAX = 500                                                        # most maids made in one call (one transaction)


def _pick(rng: random.Random, options: list):
    """One option at random (no weight: the owner removed it)."""
    if not options:                                                  # nothing to pick from: the data is incomplete
        raise AppError(409, "era.no_options", "時代的 traits_pool 缺少選項")
    return rng.choice(options)                                       # equal chance


def _look(rng: random.Random, pool: dict, allow: dict) -> dict:
    """Her look: one option id per attribute of the era's female pool; race.allow limits skin / hair / eyes;
    hair_style must fit the hair length (min_rank / max_rank)."""
    out, rank = {}, None                                             # ids so far; the drawn hair length rank
    for key, opts in pool.items():                                   # every attribute, in the pool's order
        ok = [o for o in opts if key not in allow or o["id"] in allow[key]]   # only what the era allows
        if key == "hair_style" and rank is not None:                 # style must fit the length
            ok = [o for o in ok if o.get("min_rank", 1) <= rank <= o.get("max_rank", rank)]
        o = _pick(rng, ok)                                           # one option
        out[key] = o["id"]                                           # store the id
        if key == "hair_length":
            rank = o.get("rank")                                     # for hair_style
    return out


def _outfit(rng: random.Random, entries: list) -> dict:
    """Owner rule (11-27 #13): suit=true first, one at random; else one suit=false entry. Stored as the template
    says: {"suit": true, "id"} or {"suit": false, <parts>}."""
    suits = [e for e in entries if e.get("suit")]                    # whole suits
    e = _pick(rng, suits or [e for e in entries if not e.get("suit")])   # a suit, else a parts entry
    return {"suit": True, "id": e["id"]} if e.get("suit") else dict(e)   # as stored


def _one(rng: random.Random, era: Era, personas: list, lv: int, stat_range: list, stamina: int) -> dict:
    """One regular maid as templates/era/maid.json; not assigned yet."""
    u = era.universe                                                 # the era's universe
    pool = u["maid"]["traits_pool"]["female"]                        # maids are women
    lo, hi = stat_range                                              # new_stat_range
    return {
        "id": str(uuid7()),                                          # her id (also the row id)
        "name": {k: "" for k in LANGS},                              # no source yet: empty
        "nickname": {k: "" for k in LANGS},                          # no source yet: empty
        "site_id": None, "event_id": None,                           # filled when assigned
        "persona": rng.choice(personas),                             # one whole persona (owner 11-27 #22)
        "level": lv,                                                 # new_maid_level.reg_maid
        "stats": {"strength": rng.randint(lo, hi), "intelligence": rng.randint(lo, hi),
                  "endurance": rng.randint(lo, hi), "stamina": stamina},   # owner 11-27 #10
        "weapon": [],                                                # no rule yet: empty
        "traits": {"look": _look(rng, pool["look"], u["race"]["allow"]),
                   "normal": _outfit(rng, pool["normal"]), "battle_suit": _outfit(rng, pool["battle_suit"])},
        "media": {"normal": {"images": [], "videos": []}, "battle_suit": {"images": [], "videos": []}},   # no pictures yet
    }


def generate(db, era_code: str, count: int, seed: int | None = None) -> dict:
    """Make `count` regular maids of an era ahead of time; each one is checked against the template before
    anything is stored; all or nothing."""
    if not 1 <= count <= GEN_MAX:                                    # one transaction stays small
        raise AppError(422, "maid.count", f"一次 1～{GEN_MAX} 位")
    era = EraRepo(db).by_code(Era, era_code)                         # the era
    if era is None:
        raise AppError(404, "era.not_found", "沒有這個時代")
    if not (era.universe or {}).get("maid"):                         # its universe is not loaded yet
        raise AppError(409, "era.no_universe", "這個時代還沒有 universe")
    rng = random.Random(seed)                                        # a seed makes a run repeatable (tests)
    personas = data_json.load("global/personas.json")["personas"]   # every persona
    lv = setting.get(db, "new_maid_level")["reg_maid"]               # admin settings
    stat_range, stamina = setting.get(db, "new_stat_range"), setting.get(db, "stamina_initial")
    sch = data_json.node(MAID_TEMPLATE)                              # the maid template
    rows = []                                                        # made here, stored below
    for _ in range(count):
        d = _one(rng, era, personas, lv, stat_range, stamina)        # one maid
        errs = data_json.check(d, sch)                               # follows the template?
        if errs:                                                     # never store a broken maid
            raise AppError(500, "maid.schema", "；".join(errs[:5]))
        rows.append(Maid(id=uuid.UUID(d["id"]), kind="commoner", era_id=era.id, data=d))   # not assigned
    r = MaidRepo(db)                                                 # every write through the Repo
    r.add(*rows)                                                     # staged
    r.commit()                                                       # all or nothing
    return {"era": era_code, "made": len(rows), "ids": [str(m.id) for m in rows]}   # what was made


def maid_view(db, m: Maid) -> dict:
    """One maid as stored, with her approved pictures."""
    return {"id": str(m.id), "kind": m.kind, "status": m.status, "era_id": m.era_id and str(m.era_id),
            "player_id": m.player_id and str(m.player_id), "figure_id": m.figure_id,
            "data": m.data, "images": [asset.public(a) for a in asset.approved(db, maid_id=m.id)]}


def pool(db, era_code: str, limit: int = 100) -> list[dict]:
    """Admin: the maids of one era, newest first."""
    era = EraRepo(db).by_code(Era, era_code)                         # the era
    if era is None:
        raise AppError(404, "era.not_found", "沒有這個時代")
    return [maid_view(db, m) for m in MaidRepo(db).by_era(era.id, min(max(limit, 1), 1000))]   # bounded


def delete(db, maid_id: uuid.UUID) -> dict:
    """Admin removes one maid that no player has."""
    r = MaidRepo(db)                                                 # every read and write through the Repo
    m = r.get(maid_id)                                               # her row, or None
    if m is None:
        raise AppError(404, "maid.not_found", "沒有這位女僕")
    if m.player_id is not None or r.is_taken(maid_id):               # assigned to a player
        raise AppError(409, "maid.taken", "這位女僕已指派給玩家，不能刪")
    r.delete(m)                                                      # staged
    r.commit()                                                       # Clash after a rollback if the DB refuses
    maid_files.remove(maid_id)                                       # her folder, only after the DB delete
    return {"deleted": str(maid_id)}                                 # what happened
```
- 錯誤訊息的中文：現有 controller 都這樣寫（交接文件 C7 列為待處理），這次照現有做法，不另外改。
- `kind="commoner"`：DB 約束現有的三種是 persona／commoner／famous，一般女僕用 commoner（企劃書「★1–2 市井」）。

## 6. backend/controller/player_maid.py
`controller/maid.py` 第 294–428 行（active、mine、view、chat_persona、get_player_maid、adjust_trust、trust_history、
put_outfit、outfit_view、_outfit、_wear、grant_outfit、wear）原樣搬過來，只改 import。它們用到已刪的欄位
（personality、profile…），搬過來之後仍然是壞的，下一步另外提案改。

## 驗證
1. 拋棄式 DB 跑到 0022；測試：自己建一個時代並寫入 universe（測試資料），generate 3 位 → 從 DB 讀回 →
   每筆 `data` 用範本檢查為 0 錯誤、`site_id`／`event_id`／`player_id` 為空；delete 一位 → 讀回 404。
2. dev 等老闆執行 0022。
