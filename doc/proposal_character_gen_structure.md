# 提案（第 1 步：檔案結構）：character_gen（myrealm_05，2026-11-28，等老闆 OK 才寫程式）

一個入口，type = `reg_maid`／`fig_maid`／`fig_people`／`rift`。流程照交接第四節：
收請求 → 讀時代 universe、global、設定 → 照 type 的 schema 產生 → 範本檢查 → 存 DB（pending）
→ 排產圖（gpu_mgmt、2.5D、透明）→ 登錄 asset、上傳 S3、寫回 `data.media` → 回應。
原則：改舊的、不另建；舊的 `era_maids`（讀舊 era.json 的 outfit、dress_code）由這個入口取代。

## 檔案（依寫入順序）
| # | 檔案 | 新／改 | 做什麼 |
|---|---|---|---|
| 1 | `backend/migrations/versions/0024_maid_made_ahead.py` | 新 | `ck_maid_era_place` 現在規定「有時代就一定有玩家」，事先產好的女僕存不進去；改成「沒指派玩家也可以」 |
| 2 | `backend/data/templates/era/maid.json`、`figure.json` | 改 | `normal`／`battle_suit` 的 `id`、`inner` 標「選填」（suit=true 只有 id；suit=false 只有部位） |
| 3 | `backend/provider/data_json.py` | 新 | 讀 `backend/data` 的 JSON、跟著範本參照走、用範本檢查一筆資料（草稿 `proposal_controller_maid_rewrite.md` 第 3 節的程式，放 provider，跟 `provider/personas.py` 同類） |
| 4 | `backend/model/maid.py` | 改 | `MaidRepo.add`、`by_era`、`set_media` |
| 5 | `backend/model/figure.py` | 改 | `RiftMember` 照 0023：只剩 era/player/site/event/data；`RiftRepo.add`、`set_media` |
| 6 | `backend/model/era.py` | 改 | `Figure` 照 0023：只剩 era_id、data；`EraRepo.add_figure`、`figure_set_media`、讀 `universe` |
| 7 | `backend/controller/character_gen.py` | 新 | `run(db, era_id, type, count)`：4 種 type 各一個產生函式（抽 persona、traits、等級、點數、名字）→ 檢查 → 存 → 排產圖；`set_media(db, type, id, media)`：worker 產完寫回 |
| 8 | `backend/controller/outfit_render.py` | 改 | 刪 `era_maids`、`new_maids`（被 7 取代）；`_push`、`status` 留著共用 |
| 9 | `backend/worker/render.py` | 改 | 加 kind `character`：產圖 → 2.5D → 去背 → 登錄 asset → 上傳 S3 → 呼叫 API 寫回 media |
| 10 | `backend/router/maid.py` | 改 | `POST /admin/eras/{code}/maids` 換成 `POST /admin/eras/{code}/character_gen {type, count}`；加 `PUT /admin/character_gen/{type}/{id}/media`（worker 用） |
| 11 | `backend/tests/test_character_gen.py` | 新 | 4 種 type：產出的每筆用範本檢查 0 錯、DB 讀回、寫回 media 讀回；不叫 gpu_mgmt |

## 寫回位置
reg_maid → `game.maid.data.media`；fig_maid → `game.figure.data.maid.media`；fig_people → `game.figure.data.media`；
rift → `game.rift_member.data.media`（battle_suit 以等級 1–5 為 key；照第 34 段，Rift 最後做）。

## 開工前卡住的一件事
dev 27 個時代的 `game.era.universe` 都是 `{}`；repo 的 `honnoji_1582/era.json` 還是舊格式（outfit、figures 用代碼）。
character_gen 要讀 universe（race、traits_pool、figure、weapon），現在沒有資料可讀。
myrealm_03 留下轉好的草稿：`/media/cctsai/ai-data-02/cctsai/myrealm/era_work_20261127/honnoji_era_gen.json`（我還沒逐欄對範本）。

---
# 第 1 號程式碼：`backend/migrations/versions/0024_maid_made_ahead.py`（新檔，等老闆 OK）
```python
"""ck_maid_era_place (0018): a maid with an era had to have a player. Maids are now made ahead (owner 11-28, 33rd
note): era set, no player, no site, no Event until she is assigned. Once assigned, the old rule still holds."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0024"                                               # this migration
down_revision: Union[str, None] = "0023"                             # after rift_member / figure data
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("ALTER TABLE game.maid DROP CONSTRAINT ck_maid_era_place")   # the 0018 rule
    op.execute("""ALTER TABLE game.maid ADD CONSTRAINT ck_maid_era_place CHECK (
        era_id IS NULL                                                       -- not an era maid
        OR (player_id IS NULL AND site_id IS NULL AND event_id IS NULL)      -- made ahead, not assigned yet
        OR (player_id IS NOT NULL AND figure_id IS NULL
            AND site_id IS NOT NULL AND event_id IS NOT NULL)                -- an assigned regular maid
        OR (player_id IS NOT NULL AND figure_id IS NOT NULL
            AND site_id IS NULL AND event_id IS NULL))""")                   # an assigned figure maid


def downgrade() -> None:
    op.execute("ALTER TABLE game.maid DROP CONSTRAINT ck_maid_era_place")   # the new rule
    op.execute("""ALTER TABLE game.maid ADD CONSTRAINT ck_maid_era_place CHECK (era_id IS NULL OR player_id IS NOT NULL AND (
        (figure_id IS NULL AND site_id IS NOT NULL AND event_id IS NOT NULL) OR
        (figure_id IS NOT NULL AND site_id IS NULL AND event_id IS NULL))) NOT VALID""")   # as 0018 left it (0020 renamed famous_code)
```

---
# 第 2 號：範本的「選填」標記（JSON 不能寫註解，說明寫在值的（…）裡，跟 site_id 的寫法一樣）
根據：`templates/global/traits.json` 的池子裡，suit=false 的項目只有 `inner`，suit=true 的只有 `id`；
每位角色只抽到其中一種，所以另一個欄位一定不存在。

`backend/data/templates/era/maid.json`：`traits.normal`、`traits.battle_suit`（2 處）
`backend/data/templates/era/figure.json`：`maid.traits.normal`、`maid.traits.battle_suit`（2 處）
`backend/data/templates/era/rift.json`：`traits.normal`（1 處；battle_suit 照第 16 段維持 `{}`）
```diff
-    "normal": {
-     "suit": "bool",
-     "id": "str",
-     "inner": "str"
-    },
+    "normal": {
+     "suit": "bool",
+     "id": "str（選填：suit=true 才有）",
+     "inner": "str（選填：suit=false 才有）"
+    },
```
（battle_suit 同樣兩行。）

### 第 2 號補充（老闆 11-28：「if suit=true, then just pick one from the suits」）
- suit=true：從池子裡 suit=true 的套裝抽一套，角色只記 `{"suit": true, "id": <套裝 id>}`。
- suit=false：照範本現有的部位記（範本目前只有 `inner`）；範本沒有的部位不加。
- 所以第 2 號的 diff 不變。

---
# 第 3 號程式碼：`backend/provider/data_json.py`（新檔，等老闆 OK）
來源：`proposal_controller_maid_rewrite.md` 第 3 節的草稿，改 2 處：
(1) 放 provider（跟 `provider/personas.py` 同類，不碰 DB）；
(2) 清單範本有好幾種項目時（例如服裝池 suit=false／suit=true），一筆只要符合其中一種就算對；都不符合時，回報最接近那種的錯。
```python
"""The game's JSON data under backend/data (global/*, templates/*): read a file, follow a template reference
("templates/era/maid.json#maid[0]") and check one record against its template. Files are read on every call,
so an edit applies at once. Template words: "str", "int", "float", "bool"; a note in （…） may follow the type;
"選填" or "null" in the note = the key may be missing or null; every other key is required."""
import json                                                          # the files
import re                                                            # "maid[0]" in a reference
from pathlib import Path                                             # file paths

from helper.errors import AppError                                   # {"code","message"} errors

DATA = Path(__file__).resolve().parents[1] / "data"                  # backend/data
TYPES = {"str": str, "int": int, "float": (int, float), "bool": bool}   # the type words used in templates


def load(rel: str):
    """One JSON file under backend/data, e.g. "global/personas.json"; 500 when it is missing (never guess)."""
    p = (DATA / rel).resolve()                                       # its path
    if DATA not in p.parents or not p.is_file():                     # outside backend/data, or missing
        raise AppError(500, "data.missing", f"缺少資料檔 {rel}")
    return json.loads(p.read_text(encoding="utf-8"))                 # as written


def node(ref: str):
    """A template part: "templates/x.json" = the whole file; "templates/x.json#key[0]" = that part of it."""
    path, _, frag = ref.partition("#")                               # the file and the part inside it
    out = load(path)                                                 # the file
    for key, idx in re.findall(r"(\w+)(?:\[(\d+)\])?", frag):        # "maid[0]" -> ("maid", "0")
        out = out[key]                                               # into the key
        if idx:                                                      # a list position was given
            out = out[int(idx)]                                      # into that item
    return out                                                       # the template part


def _optional(sch) -> bool:
    """A type word whose note says the key may be missing or null."""
    return isinstance(sch, str) and ("選填" in sch or "null" in sch)   # e.g. "str（選填：suit=true 才有）"


def check(rec, sch, path: str = "$") -> list[str]:
    """Every place where rec does not follow sch, as readable lines; an empty list = it follows."""
    if isinstance(sch, str) and sch.startswith("templates/"):        # a reference to another template
        return check(rec, node(sch), path)                           # check against that one
    if isinstance(sch, str):                                         # a type word
        if rec is None:                                              # no value
            return [] if _optional(sch) else [f"{path} 不可為 null"]   # allowed only when the note says so
        word = sch.split("（")[0].strip()                            # "str（…）" -> "str"
        want = TYPES.get(word)                                       # the Python type
        if want is None:                                             # a word this checker does not know
            return [f"{path} 範本的型別 {word} 無法檢查"]              # say so, never pass it silently
        ok = isinstance(rec, want) and not (want is not bool and isinstance(rec, bool))   # True is not an int
        return [] if ok else [f"{path} 應為 {word}，實際 {type(rec).__name__}"]
    if isinstance(sch, list):                                        # a list: each item follows one of the items
        if not isinstance(rec, list):                                # not a list at all
            return [f"{path} 應為清單"]
        errs = []                                                    # all items' errors
        for i, x in enumerate(rec):                                  # every item
            tries = [check(x, s, f"{path}[{i}]") for s in sch]       # against each kind of item
            if tries and all(tries):                                 # no kind fits
                errs += min(tries, key=len)                          # the errors of the closest kind
        return errs
    if isinstance(sch, dict):                                        # an object: the template's keys
        if not isinstance(rec, dict):                                # not an object at all
            return [f"{path} 應為物件"]
        errs = [f"{path}.{k} 範本沒有" for k in rec if k not in sch]   # keys the template does not have
        for k, s in sch.items():                                     # every template key
            if k in rec:                                             # present
                errs += check(rec[k], s, f"{path}.{k}")              # its value
            elif not _optional(s):                                   # missing and required
                errs.append(f"{path}.{k} 缺")
        return errs
    return [f"{path} 範本格式無法檢查"]                                # a number / bool in a template: not used
```

---
# 第 4 號：整份 era.json 存進 DB（老闆 11-28：「Store entire json」）
## 4-1 `backend/migrations/versions/0025_era_data.py`（新檔）
```python
"""game.era.universe (0021) becomes game.era.data: it holds one whole era of templates/era.json (owner 11-28: store
the entire json), like game.maid.data (0020) and game.figure.data / game.rift_member.data (0023). Every row's
universe is still {} on dev, so nothing is lost."""
from typing import Union                                             # alembic's type for down_revision

from alembic import op                                               # schema changes

revision: str = "0025"                                               # this migration
down_revision: Union[str, None] = "0024"                             # after ck_maid_era_place
branch_labels = None                                                 # no branches
depends_on = None                                                    # no cross-branch deps


def upgrade() -> None:
    op.execute("ALTER TABLE game.era RENAME COLUMN universe TO data")   # same jsonb column, new meaning: the whole era


def downgrade() -> None:
    op.execute("ALTER TABLE game.era RENAME COLUMN data TO universe")   # back to the 0021 name
```
## 4-2 `backend/model/era.py` 第 32 行
```diff
-    universe: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # templates/era.json universe (0021)
+    data: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # one whole era of templates/era.json (0025)
```

---
# 第 5 號：API 收整份 era.json → 範本檢查 → 存進 game.era.data
## 5-1 `backend/provider/data_json.py`（新檔＝第 3 號，改 2 處）
- 範本參照指到 `{"site": [...]}` 這種只有一個 key 的檔案時，取裡面那一層（era.json 的 `"sites": "templates/era/site.json"` 對的是地點清單）。
- 範本裡寫死的值（traits.json 的 `"suit": false` / `true`）：資料必須等於它。
```python
def node(ref: str):
    """A template part: "templates/x.json" = the file, or what is inside when the file is one key ({"site": [...]});
    "templates/x.json#key[0]" = that part of the file."""
    path, _, frag = ref.partition("#")                               # the file and the part inside it
    out = load(path)                                                 # the file
    if not frag:                                                     # the whole file
        return next(iter(out.values())) if isinstance(out, dict) and len(out) == 1 else out   # {"site": [...]} -> [...]
    for key, idx in re.findall(r"(\w+)(?:\[(\d+)\])?", frag):        # "maid[0]" -> ("maid", "0")
        out = out[key]                                               # into the key
        if idx:                                                      # a list position was given
            out = out[int(idx)]                                      # into that item
    return out                                                       # the template part
```
`check()` 最後一行改成：
```python
    return [] if rec == sch else [f"{path} 應為 {sch!r}"]              # a value written in the template: must be equal
```
（其他照第 3 號。）

## 5-2 `backend/controller/era.py`（加 2 個函式，加 1 行 import）
```python
from provider import data_json                                       # templates/*.json checks

TEMPLATE = "templates/era.json"                                      # the schema of one whole era


def put_data(db, code: str, data: dict) -> dict:
    """Store one whole era.json (templates/era.json) in game.era.data; 422 with every mismatch, nothing stored."""
    repo = EraRepo(db)                                               # DB access
    e = repo.by_code(Era, code)                                      # the era row (seeded from eras.json)
    if e is None:
        raise AppError(404, "era.not_found", "沒有這個時代")
    if data.get("id") != str(e.id):                                  # era.json id = this row's uuid
        raise AppError(422, "era.id_mismatch", "era.json 的 id 跟這個時代的 id 不同")
    errs = data_json.check(data, TEMPLATE)                           # every place that does not follow the template
    if errs:
        raise AppError(422, "era.schema", f"不符合範本 {len(errs)} 處：" + "；".join(errs[:20]))   # first 20 shown
    e.data = data                                                    # the whole era
    _save(repo, e)                                                   # commit
    return {"code": code, "sites": len(data["sites"]), "events": sum(len(s["events"]) for s in data["sites"])}


def get_data(db, code: str) -> dict:
    """The whole era.json stored for this era ({} until put)."""
    e = EraRepo(db).by_code(Era, code)                               # the era row
    if e is None:
        raise AppError(404, "era.not_found", "沒有這個時代")
    return e.data                                                    # as stored
```
## 5-3 `backend/router/era.py`（加 2 個路由）
```python
@admin_router.put("/eras/{code}/data")                               # one whole era.json
def put_era_data(data: dict[str, Any] = Body(...), code: str = Path(..., pattern=CODE), db: Session = Depends(get_db)) -> dict:
    return era.put_data(db, code, data)


@admin_router.get("/eras/{code}/data")                               # read it back
def get_era_data(code: str = Path(..., pattern=CODE), db: Session = Depends(get_db)) -> dict:
    return era.get_data(db, code)
```
## 5-4 `script/seed_modules.py`（第 54 行後加 3 行）
```python
for era_json in sorted(ERAS.glob("*/era.json")):                     # eras whose era.json follows templates/era.json
    if "universe" in (d := jload(era_json)):                         # the new format (old ones have outfit / thieves)
        call("PUT", f"/eras/{era_json.parent.name}/data", d)         # folder name = game.era.code
```
