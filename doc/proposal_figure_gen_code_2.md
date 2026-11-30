# 提案：第 2 批完整程式碼：產生一個時代的全部女僕（2026-11-26，依最新 era.json 改寫）

依據 CC 11-26 最新的 `honnoji_1582/era.json`，從 Mac 的 `~/Downloads/my_realm/eras/honnoji_1582/era.json` 複製進 repo。
- 人物 `figures` 40 位，其中 8 位有 `maid {}`。
- 一般女僕 `maids.list` 50 位，每個史實一位。
- 58 位女僕的特徵都已經寫在檔案裡，產生時不再另外抽特徵。

## 已經改在 repo 裡的資料（CC 說「複製並開始更新」）
1. `backend/data/eras/honnoji_1582/era.json`：Mac 那份的複本，再加兩項修改：
   - `figures` 改用 uuid 當鍵，代號留在 `id` 欄位（CC 規則）。明智光秀、里村紹巴、威德院行祐保留原本的 uuid，其他 37 位發新的 uuid7。
   - `maids.list` 的 50 位各加一個 `uuid`。
2. `sites/01_azuchi/site.json`：`maids.star5` 從 `akechi_mitsuhide` 改成明智光秀的 uuid。

## 程式碼（暫存區的複本已經測過，repo 還沒放）
在拋棄式資料庫：
- 0017 升級、降級、再升級都成功。
- 全部 65 個測試連跑兩次都通過。
- 後台型別檢查（tsc）通過。
- 真正的新版本能寺之變匯入成功：人物 40 位、人物女僕 8 位、一般女僕 50 位，每位 15 項特徵全部對得上選項，0 個錯誤。

### 怎麼產生（`POST /admin/eras/{code}/maids/generate`）
1. 一般女僕：照 `maids.list` 每位一位，女僕的 id 就是檔案裡的 uuid。
2. 人物女僕：`figures` 裡有 `maid {}` 的每一位各一位。
3. 每一位：
   - 人格從 4 種裡任選一種。
   - 15 項特徵、身高、`level`、`attributes` 全部照檔案。
   - 名字照檔案（小春、濃姬…），另存假名和代號。
4. 服裝：這個時代的女性服裝規範（`dress_code.rule`）。負面提示詞加上 `race.negative` 和 `dress_code.negative`。
5. 順序：先建 DB 列（待產圖）→ maid.json → Redis → 建產圖工作 → 放進佇列 → worker 透過 gpu_mgmt 產圖。
6. 已經產生過的會跳過，重跑不會多產。

### 結構提案以外另外加的（請特別看）
1. 女僕多存 `level`、`attributes`；時代多一欄 `maids`，存匯入後的 `maids.list`，特徵已換成 uuid。
2. 一般新女僕（×4）也改走產圖工作。原本的流程不會改女僕狀態，產出的女僕會永遠停在待產圖。
3. 在素材頁核准或退回女僕自己的立繪，女僕狀態跟著改，並依序寫入 DB → json → Redis。
4. 刪除待審核、已退回的素材時，一併刪掉 ai-02 和 S3 上的圖與同名 JSON。
5. 新增 `DELETE /admin/maids/by-id/{id}`：只能刪沒被選過、不在候選名單、沒有圖的女僕。
6. 刪除時代會連帶刪除它匯入的特徵選項、物品、典型人物、人物。時代必須沒有地點、也沒有女僕。
7. 新增 `GET /admin/maids/by-id/{id}`：一次回傳 DB、maid.json、Redis 三份。
8. 種子順序改成：時代 → 匯入目錄 → 地點。人物要先在，地點頁的人物連結才不會被丟掉。
9. 既有測試改了這些地方：
   - `test_maid.py`：自建的女僕標成已核准；查女僕狀態只查指定的女僕。
   - `test_era.py`：人物連結照資料庫實際有的人物比對。
   - `test_figure_gen.py`：武器名稱照檔案比對（新版是「長槍」）；複製 era.json 時拿掉 `figures`、`maids`。

## 還沒處理
- Mac 上 `01_azuchi`、`02_sakamoto`、`04_atago` 的 site.json 比 repo 新，01_azuchi 是 21:07 改的。這次沒有複製，要不要複製由 CC 決定。

## 完整程式碼（統一差異格式；新檔案整份列出）
```diff
--- a/backend/migrations/versions/0017_era_maids.py
+++ b/backend/migrations/versions/0017_era_maids.py
@@ -0,0 +1,96 @@
+"""Era maids (proposal_figure_gen_files_2, CC 2026-11-26): era.json figures {} keyed by uuid (the figure's own id) with a
+readable code in its own field, all fields for men and women, and maid {} for figures who become maids. Maids: every
+maid has a persona; era_id + era_reg tell the three sources apart (regular / one per event / from a figure).
+era.json maids.list (one regular maid per event, traits already drawn) is kept on the era until generated; every maid
+keeps level and attributes (strength / intelligence / endurance) from the file.
+
+Revision ID: 0017
+Revises: 0016
+Create Date: 2026-11-26
+"""
+from typing import Sequence, Union                                   # alembic header types
+
+from alembic import op                                               # raw SQL, as 0001-0016
+
+revision: str = "0017"                                               # this migration
+down_revision: Union[str, None] = "0016"                             # after the figure-generation tables
+branch_labels: Union[str, Sequence[str], None] = None                # no branches
+depends_on: Union[str, Sequence[str], None] = None                   # no cross-branch deps
+
+
+def upgrade() -> None:
+    op.execute("""
+        DO $$ BEGIN                                                  -- 0016 kinds other than persona never got rows
+          IF EXISTS (SELECT 1 FROM game.maid WHERE kind <> 'persona' OR famous_code IS NOT NULL
+                     OR archetype IS NULL OR personas_version IS NULL OR personality IS NULL) THEN
+            RAISE EXCEPTION 'game.maid has rows without a persona; nothing changed';
+          END IF;
+        END $$""")                                                   # stop before touching anything
+    op.execute("""
+        ALTER TABLE game.figure
+          ADD COLUMN era_id uuid,                                    -- the era.json it came from (NULL: made on the admin site)
+          ADD COLUMN code text,                                      -- readable id; never a key (the uuid is)
+          ADD COLUMN gender text,                                    -- male / female
+          ADD COLUMN data jsonb NOT NULL DEFAULT '{}'::jsonb,        -- every other field of the entry
+          ADD COLUMN maid jsonb,                                     -- figures who become maids: trait key -> trait_option uuid
+          ADD CONSTRAINT ck_figure_gender CHECK (gender IS NULL OR gender IN ('male', 'female')),
+          ADD CONSTRAINT fk_figure_era_id_era FOREIGN KEY (era_id) REFERENCES game.era (id) ON DELETE RESTRICT
+        """)
+    op.execute("CREATE UNIQUE INDEX uq_figure_era_id_code ON game.figure (era_id, code) WHERE code IS NOT NULL")   # one code per era
+    op.execute("""ALTER TABLE game.era ADD COLUMN maids jsonb NOT NULL DEFAULT '[]'::jsonb""")   # era.json maids.list, traits as uuids
+    op.execute("""
+        ALTER TABLE game.maid
+          DROP CONSTRAINT ck_maid_era, DROP CONSTRAINT ck_maid_famous, DROP CONSTRAINT ck_maid_persona,
+          DROP CONSTRAINT ck_maid_kind,                              -- replaced by era_id / era_reg / figure_id
+          DROP COLUMN famous_code, DROP COLUMN kind,
+          ALTER COLUMN archetype SET NOT NULL,                       -- every maid has a persona (CC 11-26)
+          ALTER COLUMN personas_version SET NOT NULL,
+          ALTER COLUMN personality SET NOT NULL,
+          ADD COLUMN era_reg boolean NOT NULL DEFAULT false,         -- true: the era's regular maid of one event
+          ADD COLUMN event_id uuid,                                  -- era_reg: her event
+          ADD COLUMN figure_id uuid,                                 -- from a figure: that figure
+          ADD COLUMN level smallint NOT NULL DEFAULT 1,              -- era.json level
+          ADD COLUMN attributes jsonb NOT NULL DEFAULT '{}'::jsonb,  -- {strength, intelligence, endurance}
+          ADD CONSTRAINT ck_maid_source CHECK (
+            (era_id IS NULL AND NOT era_reg AND event_id IS NULL AND figure_id IS NULL)              -- regular
+            OR (era_id IS NOT NULL AND era_reg AND event_id IS NOT NULL AND figure_id IS NULL)       -- one per event
+            OR (era_id IS NOT NULL AND NOT era_reg AND event_id IS NULL AND figure_id IS NOT NULL)), -- from a figure
+          ADD CONSTRAINT fk_maid_event_id_event FOREIGN KEY (event_id) REFERENCES game.event (id) ON DELETE RESTRICT,
+          ADD CONSTRAINT fk_maid_figure_id_figure FOREIGN KEY (figure_id) REFERENCES game.figure (id) ON DELETE RESTRICT
+        """)
+    op.execute("CREATE UNIQUE INDEX uq_maid_event_id ON game.maid (event_id) WHERE event_id IS NOT NULL")    # one per event
+    op.execute("CREATE UNIQUE INDEX uq_maid_figure_id ON game.maid (figure_id) WHERE figure_id IS NOT NULL")   # one per figure
+    op.execute("CREATE INDEX ix_maid_era_id ON game.maid (era_id)")  # an era's maids
+
+
+def downgrade() -> None:
+    op.execute("""
+        DO $$ BEGIN                                                  -- era maids cannot be kept in 0016's shape
+          IF EXISTS (SELECT 1 FROM game.maid WHERE era_id IS NOT NULL) THEN
+            RAISE EXCEPTION 'game.maid has era maids; delete them first';
+          END IF;
+        END $$""")
+    op.execute("DROP INDEX game.ix_maid_era_id")
+    op.execute("DROP INDEX game.uq_maid_figure_id")
+    op.execute("DROP INDEX game.uq_maid_event_id")
+    op.execute("""
+        ALTER TABLE game.maid
+          DROP CONSTRAINT fk_maid_figure_id_figure, DROP CONSTRAINT fk_maid_event_id_event, DROP CONSTRAINT ck_maid_source,
+          DROP COLUMN attributes, DROP COLUMN level, DROP COLUMN figure_id, DROP COLUMN event_id, DROP COLUMN era_reg,
+          ALTER COLUMN personality DROP NOT NULL, ALTER COLUMN personas_version DROP NOT NULL,
+          ALTER COLUMN archetype DROP NOT NULL,
+          ADD COLUMN kind text NOT NULL DEFAULT 'persona',
+          ADD COLUMN famous_code text,
+          ADD CONSTRAINT ck_maid_kind CHECK (kind IN ('persona', 'commoner', 'famous')),
+          ADD CONSTRAINT ck_maid_persona CHECK (kind <> 'persona'
+            OR (archetype IS NOT NULL AND personas_version IS NOT NULL AND personality IS NOT NULL)),
+          ADD CONSTRAINT ck_maid_famous CHECK ((kind = 'famous') = (famous_code IS NOT NULL)),
+          ADD CONSTRAINT ck_maid_era CHECK (kind <> 'famous' OR era_id IS NOT NULL)
+        """)
+    op.execute("ALTER TABLE game.era DROP COLUMN maids")
+    op.execute("DROP INDEX game.uq_figure_era_id_code")
+    op.execute("""
+        ALTER TABLE game.figure
+          DROP CONSTRAINT fk_figure_era_id_era, DROP CONSTRAINT ck_figure_gender,
+          DROP COLUMN maid, DROP COLUMN data, DROP COLUMN gender, DROP COLUMN code, DROP COLUMN era_id
+        """)
--- a/backend/model/era.py
+++ b/backend/model/era.py
@@ -29,6 +29,7 @@
     women: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {zh}
     race: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # {region, negative, allow: {maid|rift: {key: [uuid]}}} (0016)
     dress_code: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # era.json dress_code as is (0016)
+    maids: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("[]"))   # era.json maids.list, traits as uuids (0017)
 
 
 class Site(IdMixin, AuditMixin, Base):
@@ -80,6 +81,11 @@
     reference_images: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("[]"))   # [{desc, url}]
     full_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.asset.id", ondelete="SET NULL"))   # full body
     bust_crop: Mapped[Optional[Any]] = mapped_column(JSONB)          # {x, y, w, h}
+    era_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.era.id", ondelete="RESTRICT"))   # from era.json (0017)
+    code: Mapped[Optional[str]] = mapped_column(Text)                # readable id, never a key (0017)
+    gender: Mapped[Optional[str]] = mapped_column(Text)              # male / female (0017)
+    data: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=J("{}"))   # every other field (0017)
+    maid: Mapped[Optional[Any]] = mapped_column(JSONB(none_as_null=True))   # becomes a maid: key -> trait_option uuid; None = SQL NULL (0017)
 
 
 class Clash(Exception):
--- a/backend/model/maid.py
+++ b/backend/model/maid.py
@@ -42,23 +42,26 @@
     __tablename__ = "maid"
     __table_args__ = (UniqueConstraint("source_seed", "archetype"), Index("ix_maid_archetype", "archetype"),
                       {"schema": SCHEMA})
-    archetype: Mapped[Optional[str]] = mapped_column(Text)            # persona only (0016: nullable)
+    archetype: Mapped[str] = mapped_column(Text, nullable=False)     # every maid has a persona (0017)
     default_name: Mapped[str] = mapped_column(Text, nullable=False)
     registry_no: Mapped[str] = mapped_column(Text, nullable=False)
     image_seed: Mapped[int] = mapped_column(BigInteger, nullable=False)
     source_seed: Mapped[int] = mapped_column(BigInteger, nullable=False)
     traits_version: Mapped[int] = mapped_column(Integer, nullable=False)
-    personas_version: Mapped[Optional[int]] = mapped_column(Integer)  # persona only (0016: nullable)
+    personas_version: Mapped[int] = mapped_column(Integer, nullable=False)   # every maid (0017)
     height_cm: Mapped[Optional[int]] = mapped_column(SmallInteger)
     signature_hex: Mapped[Optional[str]] = mapped_column(Text)
     rare: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=sql_text("'[]'::jsonb"))
     look: Mapped[Any] = mapped_column(JSONB, nullable=False)
     about: Mapped[Any] = mapped_column(JSONB, nullable=False)
-    personality: Mapped[Optional[Any]] = mapped_column(JSONB)        # persona only (0016: nullable)
+    personality: Mapped[Any] = mapped_column(JSONB, nullable=False)  # every maid (0017)
     profile: Mapped[Any] = mapped_column(JSONB, nullable=False)     # role, age, expression, profile_card, backstory, interview
-    kind: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'persona'"))   # persona / commoner / famous (0016)
     era_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.era.id", ondelete="RESTRICT"))   # her era (0016)
-    famous_code: Mapped[Optional[str]] = mapped_column(Text)          # era.json maids.famous[].id (0016)
+    era_reg: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("false"))   # one per event (0017)
+    event_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.event.id", ondelete="RESTRICT"))   # era_reg: her event (0017)
+    figure_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.figure.id", ondelete="RESTRICT"))   # from a figure (0017)
+    level: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=sql_text("1"))   # era.json level (0017)
+    attributes: Mapped[Any] = mapped_column(JSONB, nullable=False, server_default=sql_text("'{}'::jsonb"))   # strength ... (0017)
     status: Mapped[str] = mapped_column(Text, nullable=False, server_default=sql_text("'pending'"))   # levels.json statuses (0016)
     image_asset_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("game.asset.id", ondelete="SET NULL"))   # full body (0016)
     image_url: Mapped[Optional[str]] = mapped_column(Text)            # /api/v1/assets/<id> (0016)
--- a/backend/model/figure.py
+++ b/backend/model/figure.py
@@ -172,6 +172,66 @@
     def levels(self) -> list[RiftLevel]:
         return list(self.db.scalars(select(RiftLevel).order_by(RiftLevel.rank)))   # 1..5
 
+    def group(self, scope: str, era_id: Optional[uuid.UUID]) -> list[TraitOption]:
+        """Every active option of one group (default template when era_id is None, else one era's words)."""
+        q = select(TraitOption).where(TraitOption.scope == scope, TraitOption.active,
+                                      TraitOption.era_id.is_(None) if era_id is None else TraitOption.era_id == era_id)
+        return list(self.db.scalars(q.order_by(TraitOption.key, TraitOption.code)))   # stable order
+
+    def options_by_id(self, ids: list) -> dict:
+        """uuid -> TraitOption for these ids (a figure's maid {} traits)."""
+        if not ids:                                                  # nothing asked
+            return {}
+        return {o.id: o for o in self.db.scalars(select(TraitOption).where(TraitOption.id.in_(ids)))}   # one query
+
+    def era_events(self, era_id: uuid.UUID) -> list:
+        """Every event of the era's sites, in site then event order."""
+        from model.era import Event, Site                            # era tables (no import cycle at load time)
+        q = (select(Event).join(Site, Site.id == Event.site_id).where(Site.era_id == era_id)
+             .order_by(Site.no, Event.no))                           # 01_azuchi 1..5, 02_sakamoto 1..5 ...
+        return list(self.db.scalars(q))                              # rows
+
+    def era_figures(self, era_id: uuid.UUID) -> list:
+        """The era's figures that become maids (maid {} is set)."""
+        from model.era import Figure                                 # era table
+        q = select(Figure).where(Figure.era_id == era_id, Figure.maid.is_not(None)).order_by(Figure.code, Figure.id)
+        return list(self.db.scalars(q))                              # rows
+
+    def era_maids(self, era_id: uuid.UUID) -> list:
+        """The era's maids (one per event and from figures), oldest first."""
+        from model.maid import Maid                                  # maid table
+        return list(self.db.scalars(select(Maid).where(Maid.era_id == era_id).order_by(Maid.created_at, Maid.id)))
+
+    def job(self, job_id: uuid.UUID) -> Optional[RenderJob]:
+        return self.db.get(RenderJob, job_id)                        # None when missing
+
+    def jobs(self, status: Optional[str], limit: int) -> list[RenderJob]:
+        q = select(RenderJob).order_by(RenderJob.created_at.desc()).limit(limit)   # newest first
+        return list(self.db.scalars(q.where(RenderJob.status == status) if status else q))   # optional filter
+
+    def latest_job(self, maid_id: uuid.UUID) -> Optional[RenderJob]:
+        q = select(RenderJob).where(RenderJob.maid_id == maid_id).order_by(RenderJob.created_at.desc())   # newest
+        return self.db.scalars(q).first()                            # None when none
+
+    def maid_in_use(self, maid_id: uuid.UUID) -> bool:
+        """Taken by a player, or in a candidate set (open or not), or still has pictures."""
+        from model.asset import Asset                                # pictures
+        from model.maid import MaidCandidate, PlayerMaid             # players' links
+        return any(self.db.scalar(select(func.count()).select_from(t).where(t.maid_id == maid_id))
+                   for t in (PlayerMaid, MaidCandidate, Asset))      # any row at all
+
+    def delete_maid(self, maid) -> None:
+        self.db.delete(maid)                                         # render jobs cascade
+        self.db.commit()                                             # gone
+
+    def delete_era_catalog(self, era_id: uuid.UUID) -> None:
+        """An era with no sites and no maids: its imported rows go with it (era.json can import them again)."""
+        from sqlalchemy import delete                                # bulk deletes
+        from model.era import Figure                                 # its figures
+        for t in (Archetype, Item, TraitOption, Figure):             # children before the era
+            self.db.execute(delete(t).where(t.era_id == era_id))     # by era only
+        self.db.flush()                                              # the era delete follows in the same commit
+
     def counts(self) -> dict:
         """Rows per catalog table (the import's answer)."""
         return {t.__tablename__: self.db.scalar(select(func.count()).select_from(t))   # one count per table
--- a/backend/helper/maid_files.py
+++ b/backend/helper/maid_files.py
@@ -9,15 +9,20 @@
 
 COLUMNS = ("id", "archetype", "default_name", "registry_no", "image_seed", "source_seed", "traits_version",
            "personas_version", "height_cm", "signature_hex", "rare", "look", "about", "personality", "profile",
-           "kind", "era_id", "famous_code", "status", "image_asset_id", "image_url",   # 0016
+           "era_id", "era_reg", "event_id", "figure_id", "level", "attributes", "status", "image_asset_id", "image_url",   # 0016, 0017
            "created_at", "updated_at")                               # every game.maid column
 
 
+def row(m) -> dict:
+    """Her game.maid row as JSON-ready data (uuid -> text); maid.json and the Redis cache both hold this."""
+    return {c: (str(v) if isinstance(v := getattr(m, c), UUID) else v) for c in COLUMNS}   # every column
+
+
 def write_maid(m) -> Path:
     """Write (or rewrite) her maid.json from the DB row; atomic, so a reader never sees half a file."""
     d = MAIDS_DIR / str(m.id)                                        # her folder
     d.mkdir(parents=True, exist_ok=True)                             # first time: create it
-    data = {c: (str(v) if isinstance(v := getattr(m, c), UUID) else v) for c in COLUMNS}   # uuid -> text
+    data = row(m)                                                    # same dict as the cache
     tmp = d / "maid.json.tmp"                                        # write beside, then swap
     tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
     os.replace(tmp, d / "maid.json")                                 # atomic on the same disk
@@ -29,3 +34,11 @@
     d = MAIDS_DIR / str(maid_id)                                     # her folder
     return {p.stem: json.loads(p.read_text(encoding="utf-8"))        # one entry per file
             for p in sorted(d.glob("*.json"))} if d.is_dir() else {}  # no folder yet: nothing
+
+
+def remove(maid_id: UUID) -> None:
+    """Her maid.json goes; the folder too when nothing else (chat, notes) is left in it."""
+    d = MAIDS_DIR / str(maid_id)                                     # her folder
+    (d / "maid.json").unlink(missing_ok=True)                        # the copy of her row
+    if d.is_dir() and not any(d.iterdir()):                          # empty now
+        d.rmdir()                                                    # tidy
--- a/backend/helper/figure_cache.py
+++ b/backend/helper/figure_cache.py
@@ -0,0 +1,24 @@
+"""Redis cache of each maid (proposal_figure_gen v2: DB -> json -> Redis). Key maid:<uuid>, value = the same dict as her
+maid.json. Written by the API right after maid.json; read only through the API. Can always be rebuilt from the DB."""
+import json                                                          # values are JSON text
+
+from core.redis import get_redis                                     # one client per process
+from helper import maid_files                                        # the same columns as maid.json
+
+PREFIX = "maid:"                                                     # maid:<uuid>
+
+
+def put_maid(m) -> None:
+    """Write her cache entry from the DB row (after maid.json, never before)."""
+    get_redis().set(PREFIX + str(m.id), json.dumps(maid_files.row(m), ensure_ascii=False))   # whole row, no expiry
+
+
+def get_maid(maid_id) -> dict | None:
+    """Her cache entry, or None when it is not there."""
+    v = get_redis().get(PREFIX + str(maid_id))                      # JSON text or None
+    return json.loads(v) if v else None                              # dict
+
+
+def drop_maid(maid_id) -> None:
+    """Her cache entry goes (she was deleted)."""
+    get_redis().delete(PREFIX + str(maid_id))                       # nothing if absent
--- a/backend/controller/catalog.py
+++ b/backend/controller/catalog.py
@@ -7,12 +7,15 @@
 from uuid_utils.compat import uuid7                                  # time-ordered ids
 
 from helper.errors import AppError                                   # {"code","message"} errors
-from model.era import Era, EraRepo                                   # eras by code
+import uuid                                                          # figure keys are uuids
+
+from model.era import Era, EraRepo, Figure                           # eras by code, figures by uuid
 from model.figure import Archetype, FigureRepo, Item, RiftLevel, TraitOption   # rows + repo; no sqlalchemy here
 
 OPTION_KEYS = ("id", "zh", "en", "weight")                           # option fields with their own column
 ITEM_KEYS = ("id", "zh", "en", "weight", "stat", "bonus", "users", "for")   # item fields with their own column
 ARCH_LISTS = ("gender", "figure", "color", "hairstyle", "headwear", "carry", "footwear")   # archetype lists of codes
+FIGURE_COLS = ("id", "gender", "name", "role", "title", "historical", "design", "reference_images", "maid")   # own columns
 
 
 def _upsert_option(repo: FigureRepo, scope: str, era_id, key: str, o: dict, seen: dict) -> TraitOption:
@@ -97,9 +100,66 @@
     return {"region": race.get("region"), "negative": race.get("negative", ""), "allow": allow}   # stored
 
 
+MAID_STATS = ("height_cm", "level", "attributes")                     # kept as given, next to the traits
+
+
+def _maid_look(maid_opts: dict, src: dict, where: str, unknown: list) -> dict:
+    """One maid of era.json (maids.list entry or a figure's maid {}): every trait code -> trait_option uuid of the
+    default maid template (CC 11-26: values come from templates/maid/traits.json), plus height_cm, level, attributes."""
+    traits = {}                                                      # key -> uuid text
+    for key, opts in maid_opts.items():                              # every trait key of the template
+        if key not in src:                                           # not given: the generator keeps the rolled one
+            continue
+        if src[key] in opts:                                         # known code
+            traits[key] = str(opts[src[key]])                        # as text in JSONB
+        else:
+            unknown.append(f"{where}.{key}:{src[key]}")              # import fails
+    return {"traits": traits, **{k: src[k] for k in MAID_STATS if k in src}}   # + the numbers
+
+
+def _figure(repo: FigureRepo, eras: EraRepo, era: Era, fid: str, f: dict, maid_opts: dict, seen: dict,
+            unknown: list) -> None:
+    """One era.json figure: the key IS its id (uuid, CC 11-26); "id" inside is only its readable code."""
+    try:
+        key = uuid.UUID(fid)                                         # must be a uuid
+    except ValueError:
+        unknown.append(f"{era.code}.figures:{fid}（鍵必須是 uuid）")   # reported, import fails
+        return
+    row = eras.get(Figure, key)                                      # existing?
+    seen["new" if row is None else "updated"] += 1                   # report
+    name = f.get("name")                                             # "織田信長" or {zh, en, ja}
+    name = {"zh": name, "kana": f.get("kana")} if isinstance(name, str) else (name or {})   # always {zh, ...}
+    row = row or Figure(id=key, name=name)                           # first time: the file's uuid, never a new one
+    row.era_id, row.code, row.gender = era.id, f.get("id"), f.get("gender")   # readable code, male / female
+    row.name = name                                                  # {zh, kana}
+    row.title = {"zh": f["role"]} if isinstance(f.get("role"), str) else (f.get("title") or {})   # 身分
+    row.historical, row.design = f.get("historical") or {}, f.get("design") or {}   # facts, look
+    row.reference_images = f.get("reference_images") or []         # [{desc, url}]
+    row.maid = _maid_look(maid_opts, f["maid"], f"{era.code}.figures.{f.get('id') or fid}.maid", unknown) \
+        if f.get("maid") else None                                   # only figures who become maids
+    row.data = {k: v for k, v in f.items() if k not in FIGURE_COLS}  # kana, sites and every other field
+    repo.add(row)                                                    # new or changed
+
+
+def _era_maids(era: Era, maids: dict, maid_opts: dict, unknown: list) -> list[dict]:
+    """era.json maids.list: one regular maid per event, each with her own uuid; traits as uuids."""
+    out = []                                                         # stored on the era until generated
+    for m in maids.get("list") or []:                                # 50 for honnoji_1582
+        where = f"{era.code}.maids.{m.get('id')}"                    # for messages
+        try:
+            mid = str(uuid.UUID(m.get("uuid") or ""))                # her own id (CC 11-26: uuids, never codes)
+        except ValueError:
+            unknown.append(f"{where}（缺 uuid）")                      # import fails
+            continue
+        out.append({"uuid": mid, "code": m.get("id"), "name": m.get("name") or {}, "site": m.get("site"),
+                    "event_no": m.get("event_no"), **_maid_look(maid_opts, m, where, unknown)})
+    return out                                                       # in file order
+
+
 def import_all(db, body: dict) -> dict:
     """POST /admin/catalog/import. body: maid_traits (templates/maid/traits.json), rift_traits
-    (figures/rift/templates/traits.json), levels (levels.json), eras ([era.json]); each part optional."""
+    (figures/rift/templates/traits.json), levels (levels.json), eras ([era.json] with figures and maids);
+    each part optional."""
     repo, eras = FigureRepo(db), EraRepo(db)                         # DB access
     seen = {"new": 0, "updated": 0}                                  # report
     missing: list[str] = []                                          # in the DB, not in the file
@@ -125,6 +185,14 @@
             if era is None:                                          # unknown era
                 unknown.append(f"era:{ej['id']}")                    # reported
                 continue                                             # next era
+            if ej.get("figures") or ej.get("maids"):                 # maids need the default maid template
+                maid_opts: dict = {}                                 # key -> code -> uuid
+                for o in repo.group("maid", None):
+                    maid_opts.setdefault(o.key, {})[o.code] = o.id
+                for fid, f in (ej.get("figures") or {}).items():     # uuid -> figure
+                    if isinstance(f, dict):                          # skip a _comment
+                        _figure(repo, eras, era, fid, f, maid_opts, seen, unknown)   # upsert by its own uuid
+                era.maids = _era_maids(era, ej.get("maids") or {}, maid_opts, unknown)   # kept until generated
             pool = (ej.get("thieves") or {}).get("outfit_pool") or {}   # era words for rift members
             era_tables = _group(repo, "rift", era.id, pool, seen, missing, ej["id"])   # code -> uuid
             repo.flush()                                             # ids visible below
--- a/backend/controller/figure_gen.py
+++ b/backend/controller/figure_gen.py
@@ -0,0 +1,179 @@
+"""Generate every maid of one era (CC 2026-11-26) from its era.json, which already holds each maid's traits:
+- maids.list: one regular maid per event (era_reg), with her own uuid, name, traits, height, level, attributes;
+- figures with maid {}: one maid per figure, traits from her maid {}.
+Every maid gets a persona (any of the 4, CC 11-26); she wears her era's clothes (dress_code.rule).
+Each maid: DB row first (pending) -> maid.json -> Redis -> a render job (DB) -> the queue; the worker draws her
+through gpu_mgmt. Maids already made are skipped, so running it again never makes more."""
+from __future__ import annotations                                   # type hints as text
+
+import json                                                          # queue entries
+import random                                                        # persona pick
+import uuid                                                          # maid {} values are uuid text
+
+from uuid_utils.compat import uuid7                                  # ids
+
+from controller import maid as maid_ctl                              # a roll as a pool row
+from controller import setting                                       # prompt templates
+from controller.outfit_render import LOOK_KEYS, QUEUE                # traits in the prompt, the worker's queue
+from core.redis import get_redis                                     # the queue
+from helper import figure_cache, maid_files                          # Redis copy, maid.json
+from helper.errors import AppError                                   # {"code","message"} errors
+from model.era import Era, EraRepo, Event, Figure, Site              # the era by code, sources, site codes
+from model.figure import FigureRepo, RenderJob                       # catalog reads, job rows
+from provider import personas                                        # the planning team's generator
+
+rng = random.SystemRandom()                                          # never the same picks twice
+
+
+def option_dict(o) -> dict:
+    """A trait_option row in the shape of a traits.json option (as her look holds it) plus its uuid."""
+    return {"id": o.code, "zh": (o.name or {}).get("zh", ""), "en": o.en, **(o.data or {}), "trait_id": str(o.id)}
+
+
+def _stamp(look: dict, defaults: dict) -> dict:
+    """Add trait_id (the default template's uuid) to every rolled trait that does not have one yet."""
+    for key, v in look.items():                                      # height, skin ...
+        if isinstance(v, dict) and "trait_id" not in v and (key, v.get("id")) in defaults:
+            v["trait_id"] = str(defaults[(key, v["id"])])            # by (key, code)
+    return look                                                      # same dict
+
+
+def _roll_one(db):
+    """One maid of a fresh roll: any of the 4 personas (CC 11-26). Not yet in the session."""
+    seed = personas.new_seed()                                       # a new set
+    r = personas.roll_set(seed)                                      # 4 maids, one per persona
+    m = rng.choice(r["maids"])                                       # any persona
+    return maid_ctl._maid_from_roll(m, r, seed, personas.interviews())   # same fields as every pool maid
+
+
+def _prompts(db, look: dict, uniform: str, era: Era) -> tuple[str, str]:
+    """Positive and negative for her picture: settings new_maid_prompt / new_maid_negative, plus the era's rules."""
+    words = ", ".join(v for v in ((look.get(k) or {}).get("en", "") for k in LOOK_KEYS) if v.strip())   # her traits
+    prompt = setting.get(db, "new_maid_prompt").format(look=words, uniform=uniform)   # trigger word + look + clothes
+    neg = [setting.get(db, "new_maid_negative"), (era.race or {}).get("negative", ""),   # base + people of the era
+           (era.dress_code or {}).get("negative", "")]               # + clothing of the era
+    return prompt, ", ".join(n for n in neg if n)                    # skip empty parts
+
+
+def _uniform(era: Era) -> str:
+    """Her clothes: the era's women's clothing rule (CC 11-26: era maids wear their era's clothes)."""
+    return (era.dress_code or {}).get("rule", "")                    # e.g. authentic Sengoku-period ...
+
+
+def queue(db, m, kind: str, prompt: str, negative: str, inputs: dict) -> RenderJob:
+    """A render job row for her picture (status queued), committed, then pushed onto the worker's queue."""
+    job = RenderJob(id=uuid7(), kind=kind, maid_id=m.id, inputs=inputs, prompt=prompt, negative=negative)   # one picture
+    FigureRepo(db).add(job)                                          # DB first
+    db.commit()                                                      # the job exists before the worker can see it
+    get_redis().rpush(QUEUE, json.dumps({"id": str(job.id), "render_job_id": str(job.id), "kind": "new_maid",
+                                         "maid_id": str(m.id), "prompt": prompt, "negative": negative},
+                                        ensure_ascii=False))        # the worker's entry
+    return job                                                       # for the reply
+
+
+def _save_maid(db, m) -> None:
+    """Commit her row, then maid.json, then the cache (DB -> json -> Redis)."""
+    db.add(m)                                                        # pending row
+    db.commit()                                                      # DB first
+    db.refresh(m)                                                    # timestamps from the DB
+    maid_files.write_maid(m)                                         # json
+    figure_cache.put_maid(m)                                         # Redis
+
+
+def _from_file(db, src: dict, chosen: dict, defaults: dict, maid_id=None):
+    """A maid of era.json (maids.list entry or a figure's maid {}): a fresh persona (any of the 4, CC 11-26), then
+    every trait, height, level and attributes exactly as the file says."""
+    m = _roll_one(db)                                                # persona, registry no, seeds
+    if maid_id:                                                      # a maids.list entry keeps its own uuid
+        m.id = uuid.UUID(maid_id)
+    look = _stamp(m.look, defaults)                                  # rolled traits with their uuids (only kept if the file omits one)
+    for key, tid in src["traits"].items():                           # every trait the file gives
+        o = chosen.get(uuid.UUID(tid))                               # the option row
+        if o is None:                                                # deleted since the import
+            raise AppError(409, "era.bad_trait", f"{key} 找不到選項，請重新匯入 era.json")
+        look[key] = option_dict(o)                                   # hers
+    m.look = dict(look)                                              # new dict: SQLAlchemy sees the change
+    m.signature_hex = (look.get("signature_color") or {}).get("hex") or m.signature_hex   # her color
+    m.height_cm = src.get("height_cm") or m.height_cm                # as given
+    m.level, m.attributes = int(src.get("level") or 1), src.get("attributes") or {}   # strength, intelligence, endurance
+    return m
+
+
+def _inputs(m, era: Era, **src) -> dict:
+    """Every uuid in her picture (render_job.inputs, the picture's JSON, asset.ids)."""
+    return {"maid_id": str(m.id), "era_id": str(era.id), **{k: str(v) for k, v in src.items()},
+            "traits": {k: v.get("trait_id") for k, v in m.look.items() if isinstance(v, dict)}}
+
+
+def generate_era(db, code: str) -> dict:
+    """POST /admin/eras/{code}/maids/generate: every era.json maid not made yet: maids.list (one per event) and every
+    figure with maid {}. DB row (pending) -> maid.json -> Redis -> render job -> the queue."""
+    era = EraRepo(db).by_code(Era, code)                             # the era
+    if era is None:
+        raise AppError(404, "era.not_found", "沒有這個時代")
+    repo, eras = FigureRepo(db), EraRepo(db)                         # reads
+    have = repo.era_maids(era.id)                                    # maids already made
+    have_ids = {m.id for m in have}                                  # maids.list uuids already made
+    done_figures = {m.figure_id for m in have if m.figure_id}        # figures that have their maid
+    defaults = {(o.key, o.code): o.id for o in repo.group("maid", None)}   # default template: (key, code) -> uuid
+    events = {}                                                      # (site code, event no) -> event
+    for e in repo.era_events(era.id):
+        events[(eras.get(Site, e.site_id).code, e.no)] = e
+    todo = [x for x in era.maids if uuid.UUID(x["uuid"]) not in have_ids]   # maids.list still to make
+    figures = [f for f in repo.era_figures(era.id) if f.id not in done_figures]
+    tids = [t for x in todo for t in x["traits"].values()] + [t for f in figures for t in f.maid["traits"].values()]
+    chosen = repo.options_by_id([uuid.UUID(t) for t in set(tids)])  # every option named, one query
+    missing = [f"{x['site']}#{x['event_no']}" for x in todo if (x["site"], x["event_no"]) not in events]
+    if missing:                                                      # the event must exist (sites seeded first)
+        raise AppError(409, "era.no_event", "找不到這些史實，請先匯入地點：" + "、".join(missing[:20]))
+    made = []                                                        # what happened
+    for x in todo:                                                   # one per event
+        e = events[(x["site"], x["event_no"])]                       # her event
+        m = _from_file(db, x, chosen, defaults, x["uuid"])           # her persona + the file's traits
+        m.era_id, m.era_reg, m.event_id = era.id, True, e.id         # regular era maid of this event
+        m.default_name = (x.get("name") or {}).get("zh") or m.default_name   # 小春 ...
+        m.profile = {**m.profile, "kana": (x.get("name") or {}).get("kana"), "code": x.get("code")}   # + kana, maid_001
+        _save_maid(db, m)                                            # DB -> json -> Redis
+        prompt, neg = _prompts(db, m.look, _uniform(era), era)       # era clothes
+        job = queue(db, m, "new_maid", prompt, neg, _inputs(m, era, event_id=e.id))
+        made.append({"maid_id": str(m.id), "job_id": str(job.id), "event_id": str(e.id)})
+    for f in figures:                                                # one per figure that becomes a maid
+        m = _from_file(db, f.maid, chosen, defaults)                 # her persona + her maid {}
+        m.era_id, m.figure_id = era.id, f.id                         # her era and figure (era_reg stays false)
+        m.default_name = (f.name or {}).get("zh") or m.default_name  # 濃姬 ...
+        m.profile = {**m.profile, "kana": (f.name or {}).get("kana"), "code": f.code}   # + kana, nohime
+        _save_maid(db, m)                                            # DB -> json -> Redis
+        prompt, neg = _prompts(db, m.look, _uniform(era), era)
+        job = queue(db, m, "famous", prompt, neg, _inputs(m, era, figure_id=f.id))
+        made.append({"maid_id": str(m.id), "job_id": str(job.id), "figure_id": str(f.id)})
+    return {"made": made, "skipped_maids": len(era.maids) - len(todo), "skipped_figures": len(done_figures)}
+
+
+def era_maids(db, code: str) -> list[dict]:
+    """GET /admin/eras/{code}/maids: each maid with her source, status, picture and last job."""
+    era = EraRepo(db).by_code(Era, code)                             # the era
+    if era is None:
+        raise AppError(404, "era.not_found", "沒有這個時代")
+    repo, eras = FigureRepo(db), EraRepo(db)                         # reads
+    out = []
+    for m in repo.era_maids(era.id):                                 # oldest first
+        j = repo.latest_job(m.id)                                    # her newest job
+        src = eras.get(Event, m.event_id) if m.event_id else eras.get(Figure, m.figure_id)   # where she comes from
+        out.append({**maid_files.row(m), "source": ((src.title if m.event_id else src.name) or {}).get("zh", ""),
+                    "job": j and {"id": str(j.id), "status": j.status, "error": j.error}})   # + her last job
+    return out                                                       # rows
+
+
+def delete_maid(db, maid_id) -> None:
+    """DELETE /admin/maids/by-id/{id}: a maid nobody has taken or been offered and with no pictures left
+    (reject + delete them first); her row, maid.json and cache go."""
+    from model.maid import Maid                                      # her row
+    m = db.get(Maid, maid_id)                                        # the row
+    if m is None:
+        raise AppError(404, "maid.not_found", "沒有這位女僕")
+    repo = FigureRepo(db)                                            # DB access
+    if repo.maid_in_use(m.id):                                       # players or pictures still point at her
+        raise AppError(409, "maid.in_use", "這位女僕已被玩家選過、在候選名單裡，或還有圖，不能刪除")
+    repo.delete_maid(m)                                              # DB (render jobs cascade)
+    maid_files.remove(m.id)                                          # json
+    figure_cache.drop_maid(m.id)                                     # Redis
--- a/backend/controller/render_job.py
+++ b/backend/controller/render_job.py
@@ -0,0 +1,82 @@
+"""Render jobs (game.render_job): the worker reports done / failed here; the admin reviews the picture here.
+Done: the picture's JSON gets every id -> the asset row (S3 copy first) -> job done -> her row generated ->
+maid.json -> Redis. Review goes through asset.review, which moves her status the same way."""
+from __future__ import annotations                                   # type hints as text
+
+import json                                                          # the picture's record
+import uuid                                                          # ids
+from pathlib import Path                                             # the picture
+
+from uuid_utils.compat import uuid7                                  # the asset id, made before the row
+
+from controller import asset                                         # register + review
+from helper import figure_cache, maid_files                          # Redis copy, maid.json
+from helper.errors import AppError                                   # {"code","message"} errors
+from model.figure import FigureRepo, RenderJob                       # job rows
+from model.maid import Maid                                          # the owner
+
+DONE_FIELDS = ("model", "seed", "style", "width", "height", "gpu_job_id")   # what the worker reports
+
+
+def _job(db, job_id: uuid.UUID) -> RenderJob:
+    j = FigureRepo(db).job(job_id)                                   # the row
+    if j is None:
+        raise AppError(404, "render.not_found", "沒有這個產圖工作")
+    return j
+
+
+def view(j: RenderJob) -> dict:
+    return {"id": str(j.id), "kind": j.kind, "maid_id": j.maid_id and str(j.maid_id), "status": j.status,
+            "error": j.error, "asset_id": j.asset_id and str(j.asset_id), "seed": j.seed, "inputs": j.inputs,
+            "gpu_job_ids": j.gpu_job_ids, "created_at": j.created_at, "updated_at": j.updated_at}
+
+
+def jobs(db, status: str | None, limit: int) -> list[dict]:
+    return [view(j) for j in FigureRepo(db).jobs(status, min(max(limit, 1), 500))]   # newest first
+
+
+def done(db, job_id: uuid.UUID, data: dict) -> dict:
+    """POST /admin/render/jobs/{id}/done {path, model, seed, style, width, height, gpu_job_id} from the worker."""
+    j = _job(db, job_id)                                             # the job
+    if j.status != "queued":                                         # reported twice / after a failure
+        raise AppError(409, "render.not_queued", f"這個工作是 {j.status}，不能再回報完成")
+    m = db.get(Maid, j.maid_id) if j.maid_id else None               # her row (batch 2: maids only)
+    if m is None:
+        raise AppError(409, "render.no_owner", "這個工作沒有女僕")
+    aid = uuid7()                                                    # the asset id, known before the row
+    p = Path(data["path"])                                           # the picture on ai-02
+    side = p.with_suffix(".json")                                    # its record (the worker wrote it)
+    rec = json.loads(side.read_text(encoding="utf-8")) if side.is_file() else {}   # what the worker knew
+    rec.update(asset_id=str(aid), render_job_id=str(j.id), **j.inputs)   # + every uuid in the picture
+    side.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")   # before the S3 copy
+    a = asset.register(db, {"kind": "full_body", "path": data["path"], "maid_id": m.id, "prompt": j.prompt,
+                            "render_job_id": j.id, "ids": j.inputs, **{k: data.get(k) for k in DONE_FIELDS}},
+                       asset_id=aid)                                 # S3 (png + json) -> the row, pending
+    j.status, j.asset_id, j.seed = "done", a.id, data.get("seed")    # the job is finished
+    j.gpu_job_ids = [x for x in [data.get("gpu_job_id")] if x]       # gpu_mgmt's id
+    m.image_asset_id, m.image_url, m.status = a.id, f"/api/v1/assets/{a.id}", "generated"   # her picture
+    db.commit()                                                      # DB
+    db.refresh(m)                                                    # timestamps
+    maid_files.write_maid(m)                                         # json
+    figure_cache.put_maid(m)                                         # Redis
+    return {**view(j), "maid": maid_files.row(m)}                    # what happened
+
+
+def fail(db, job_id: uuid.UUID, error: str) -> dict:
+    """POST /admin/render/jobs/{id}/fail {error}: the worker gave up; error is an exception type only."""
+    j = _job(db, job_id)                                             # the job
+    if j.status != "queued":
+        raise AppError(409, "render.not_queued", f"這個工作是 {j.status}，不能改成失敗")
+    j.status, j.error = "failed", (error or "")[:100]                # type name, short
+    db.commit()                                                      # her row stays pending
+    return view(j)
+
+
+def review(db, job_id: uuid.UUID, approve: bool, note: str | None) -> dict:
+    """POST /admin/render/jobs/{id}/review: the picture approved / rejected; her status follows (asset.review)."""
+    j = _job(db, job_id)                                             # the job
+    if j.asset_id is None:                                           # nothing drawn yet
+        raise AppError(409, "render.no_asset", "這個工作還沒有圖")
+    asset.review(db, j.asset_id, "approved" if approve else "rejected", note)   # moves her status too
+    m = db.get(Maid, j.maid_id)                                      # read back
+    return {**view(j), "maid": maid_files.row(m)}
--- a/backend/controller/asset.py
+++ b/backend/controller/asset.py
@@ -23,7 +23,7 @@
 HISTORY_KINDS = ("scene", "figure")                                  # owned through the era tables (0013)
 UPLOAD_MAX = 15 * 1024 * 1024                                        # 15 MB per uploaded image
 FIELDS = ("kind", "maid_id", "outfit_id", "mansion_id", "model", "seed", "prompt", "style", "variant",
-          "width", "height", "gpu_job_id")
+          "width", "height", "gpu_job_id", "render_job_id", "ids")   # render_job_id, ids: render_job.done (0016)
 REVIEW_MOVES = {("pending", "approved"), ("pending", "rejected"),    # first review
                 ("approved", "rejected"), ("rejected", "approved")}   # owner 2026-11-24: review can be changed
 
@@ -57,9 +57,10 @@
     return key
 
 
-def register(db, data: dict) -> Asset:
+def register(db, data: dict, asset_id: uuid.UUID | None = None) -> Asset:
     """A new pending asset. The server reads the file and computes sha256 (a given sha256 must match).
-    Order (owner 2026-11-26): the file is on ai-02 -> copied to S3 -> the DB row."""
+    Order (owner 2026-11-26): the file is on ai-02 -> copied to S3 -> the DB row. asset_id: render_job.done makes the
+    id first so the picture's JSON holds it before the S3 copy (never from the API body)."""
     path = Path(data["path"]).resolve()                              # no ../ tricks
     if root() not in path.parents:
         raise AppError(400, "asset.outside_root", f"檔案必須在 {root()} 底下")
@@ -70,8 +71,8 @@
         raise AppError(400, "asset.sha256_mismatch", "sha256 與檔案不符")
     key = to_s3(path)                                                # S3 before the DB row
     s3 = {"storage": "s3", "s3_key": key, "s3_at": now_ms()} if key else {}   # where it is kept
-    a = Asset(id=uuid7(), path=str(path), sha256=digest, origin=origin(db, data), **s3,
-              **{k: data.get(k) for k in FIELDS})
+    a = Asset(id=asset_id or uuid7(), path=str(path), sha256=digest, origin=origin(db, data), **s3,
+              **{k: data[k] for k in FIELDS if data.get(k) is not None})   # unset: the DB default
     try:
         return AssetRepo(db).add(a)                                  # insert + commit
     except Refused as e:
@@ -109,16 +110,46 @@
     if (a.status, status) not in REVIEW_MOVES:                       # e.g. approved -> approved, back to pending
         raise AppError(409, "asset.bad_move", f"素材是 {a.status}，不能改成 {status}")
     try:
-        return AssetRepo(db).set_review(a, status, note, now_ms())
+        a = AssetRepo(db).set_review(a, status, note, now_ms())
     except Refused as e:
         raise AppError(409, "asset.immutable", "素材不能再改") from e
+    _follow(db, a)                                                   # her status follows her picture
+    return a
+
+
+def _follow(db, a: Asset) -> None:
+    """When this is a maid's own picture (maid.image_asset_id), her status becomes the review: DB -> json -> Redis.
+    Outfit pictures of the same maid do not move her status."""
+    from helper import figure_cache, maid_files                      # here: asset is imported by them indirectly
+    from model.maid import Maid                                      # the owner
+    m = db.get(Maid, a.maid_id) if a.maid_id else None               # her row
+    if m is None or m.image_asset_id != a.id:                        # not her own picture
+        return
+    m.status = a.status                                              # approved / rejected
+    db.commit()                                                      # DB
+    db.refresh(m)                                                    # timestamps
+    maid_files.write_maid(m)                                         # json
+    figure_cache.put_maid(m)                                         # Redis
 
 
 def delete(db, asset_id: uuid.UUID) -> None:
+    """Delete a pending / rejected asset: the row, then its files (picture + same-name .json) on S3 and on ai-02."""
     a = get(db, asset_id)
     if a.status == "approved":
         raise AppError(409, "asset.immutable", "已核准的素材不能刪除")
-    AssetRepo(db).delete(a)
+    path, key = Path(a.path), a.s3_key                               # where its files are
+    AssetRepo(db).delete(a)                                          # the row first (the trigger may refuse)
+    side = path.with_suffix(".json")                                 # the picture's record
+    if key:                                                          # copied to the bucket
+        try:
+            store = file_store.s3()                                  # the bucket
+            store.delete(key)                                        # the picture
+            store.delete(side.relative_to(root()).as_posix())        # its record (absent: no error on S3)
+        except Exception as e:  # noqa: BLE001 - boto raises many types; type name only
+            raise AppError(502, "asset.s3_delete_failed", f"S3 刪除失敗：{type(e).__name__}") from e
+    for f in (path, side):                                           # the copies on ai-02
+        if root() in f.resolve().parents:                            # only under ASSET_ROOT
+            f.unlink(missing_ok=True)
 
 
 def search(db, status=None, maid_id=None, mansion_id=None, outfit_id=None, limit: int = 100, kind=None) -> list[Asset]:
--- a/backend/controller/era.py
+++ b/backend/controller/era.py
@@ -84,9 +84,15 @@
 
 
 def delete_era(db, code: str) -> None:
+    """Delete an era with no sites and no maids, together with what the catalog import made for it (0016, 0017)."""
+    from model.figure import FigureRepo                              # its catalog rows
     repo = EraRepo(db)                                               # DB access
+    era = _need(repo.by_code(Era, code), "era")                      # 404 if missing
+    if FigureRepo(db).era_maids(era.id):                             # maids point at it
+        raise AppError(409, "era.has_maids", "這個時代還有女僕，請先刪除女僕")
     try:
-        repo.remove(_need(repo.by_code(Era, code), "era"))           # RESTRICT while it has sites
+        FigureRepo(db).delete_era_catalog(era.id)                    # trait options, items, archetypes, figures
+        repo.remove(era)                                             # RESTRICT while it has sites
     except Clash as e:
         raise AppError(409, "era.in_use", "這個時代底下還有地點") from e
 
--- a/backend/controller/maid.py
+++ b/backend/controller/maid.py
@@ -91,8 +91,9 @@
 
 
 def _available(db: Session, archetype: str, exclude: list[uuid.UUID]) -> list[Maid]:
-    """Maids of an archetype nobody has taken and nobody is being offered; locked, others skip them."""
-    q = (select(Maid).where(Maid.archetype == archetype,
+    """Regular maids (no era) of an archetype, approved, nobody has taken and nobody is being offered; locked, others
+    skip them. Era maids (one per event, from figures) are never offered here (CC 11-26)."""
+    q = (select(Maid).where(Maid.archetype == archetype, Maid.era_id.is_(None), Maid.status == "approved",
                             ~exists().where(PlayerMaid.maid_id == Maid.id),
                             ~exists().where(MaidCandidate.maid_id == Maid.id, MaidCandidate.open))
          .order_by(func.random()).limit(POOL_SCAN).with_for_update(skip_locked=True, of=Maid))
@@ -230,7 +231,8 @@
     if state:
         q = q.where(st == state)
     return [{"id": str(m.id), "archetype": m.archetype, "registry_no": m.registry_no, "default_name": m.default_name,
-             "image_seed": m.image_seed, "source_seed": m.source_seed, "state": state_, "created_at": m.created_at}
+             "image_seed": m.image_seed, "source_seed": m.source_seed, "state": state_, "created_at": m.created_at,
+             "status": m.status, "era_id": m.era_id and str(m.era_id), "era_reg": m.era_reg}   # 0017: era maids too
             for m, state_ in db.execute(q)]
 
 
--- a/backend/controller/outfit_render.py
+++ b/backend/controller/outfit_render.py
@@ -77,13 +77,17 @@
         raise AppError(400, "render.bad_sets", f"組數請填 1 到 {MAX_SETS}")
     prompt, neg = setting.get(db, "new_maid_prompt"), setting.get(db, "new_maid_negative")   # templates from settings
     uniform = personas.gen().load("personas.json")["shared"]["uniform"]["en"]   # the association uniform
+    from controller import figure_gen                                # render jobs (imports this module)
+    from helper import figure_cache                                  # Redis copy
     jobs, made = [], []                                              # queued jobs, new maid ids
     for _ in range(sets):                                            # one roll_set per set
         for m in maid.add_roll(db, personas.new_seed()):             # 4 maids, already in game.maid + maid.json
+            figure_cache.put_maid(m)                                 # DB -> json (add_roll) -> Redis
             look = ", ".join(v for v in (m.look.get(k, {}).get("en", "") for k in LOOK_KEYS) if v.strip())   # her traits
             made.append(str(m.id))                                   # reported
-            jobs.append(_push({"id": str(uuid7()), "kind": "new_maid", "maid_id": str(m.id), "negative": neg,
-                               "prompt": prompt.format(look=look, uniform=uniform)}))   # her picture
+            j = figure_gen.queue(db, m, "new_maid", prompt.format(look=look, uniform=uniform), neg,
+                                 {"maid_id": str(m.id)})             # a render job row, then the queue
+            jobs.append(str(j.id))                                   # reported
     return {"maids": made, "queued": jobs}                           # what happened
 
 
--- a/backend/router/figure.py
+++ b/backend/router/figure.py
@@ -1,13 +1,17 @@
-"""Admin API for figure generation (proposal_figure_gen v2). This batch: the catalog import."""
+"""Admin API for figure generation (proposal_figure_gen v2 + files_2): the catalog import, an era's maids, render jobs."""
+import uuid                                                          # path ids
 from typing import Any, Optional                                     # body types
 
-from fastapi import APIRouter, Depends                               # routes
-from pydantic import BaseModel                                       # body checks
+from fastapi import APIRouter, Depends, Query                        # routes
+from pydantic import BaseModel, Field                                # body checks
 from sqlalchemy.orm import Session                                   # DB session
 
-from controller import catalog                                       # the logic
+from controller import catalog, figure_gen, render_job               # the logic
 from core.database import get_db                                     # session per request
 from dependency.admin import admin                                   # X-Admin-Key or Access
+from helper import figure_cache, maid_files                          # read-back of one maid
+from helper.errors import AppError                                   # 404
+from model.maid import Maid                                          # one maid
 
 router = APIRouter(tags=["figure"])                                  # no player routes yet
 admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin)])   # admin only
@@ -20,6 +24,69 @@
     eras: list[dict[str, Any]] = []                                  # eras/*/era.json
 
 
+class DoneIn(BaseModel):                                             # the worker's report
+    path: str = Field(..., max_length=1000)                          # the picture on ai-02 (under ASSET_ROOT)
+    model: str = Field(..., max_length=200)                          # recorded on the asset
+    seed: Optional[int] = None                                       # KSampler seed
+    style: Optional[str] = Field(None, max_length=100)               # mymaid25d
+    width: Optional[int] = None                                      # 832
+    height: Optional[int] = None                                     # 1216
+    gpu_job_id: Optional[str] = Field(None, max_length=100)          # gpu_mgmt's id
+
+
+class FailIn(BaseModel):
+    error: str = Field("", max_length=100)                           # exception type only
+
+
+class ReviewIn(BaseModel):
+    approve: bool                                                    # true: approved, false: rejected
+    note: Optional[str] = Field(None, max_length=1000)               # why
+
+
 @admin_router.post("/catalog/import")
 def import_catalog(body: CatalogIn, db: Session = Depends(get_db)) -> dict:
     return catalog.import_all(db, body.model_dump())                 # new / updated / not_in_file / counts
+
+
+@admin_router.post("/eras/{code}/maids/generate")                    # one per event + one per figure, not made yet
+def generate_era_maids(code: str, db: Session = Depends(get_db)) -> dict:
+    return figure_gen.generate_era(db, code)
+
+
+@admin_router.get("/eras/{code}/maids")                              # the era's maids
+def era_maids(code: str, db: Session = Depends(get_db)) -> list[dict]:
+    return figure_gen.era_maids(db, code)
+
+
+@admin_router.get("/maids/by-id/{maid_id}")                          # one maid: DB row, maid.json, Redis side by side
+def maid_copies(maid_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
+    m = db.get(Maid, maid_id)                                        # the row
+    if m is None:
+        raise AppError(404, "maid.not_found", "沒有這位女僕")
+    return {"db": maid_files.row(m), "json": maid_files.load(m.id).get("maid"), "cache": figure_cache.get_maid(m.id)}
+
+
+@admin_router.delete("/maids/by-id/{maid_id}")                       # not taken, not offered, no pictures left
+def delete_maid(maid_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
+    figure_gen.delete_maid(db, maid_id)
+    return {"ok": True}
+
+
+@admin_router.get("/render/jobs")                                    # newest first
+def render_jobs(status: Optional[str] = Query(None), limit: int = 100, db: Session = Depends(get_db)) -> list[dict]:
+    return render_job.jobs(db, status, limit)
+
+
+@admin_router.post("/render/jobs/{job_id}/done")                     # the worker: picture saved on ai-02
+def render_done(job_id: uuid.UUID, body: DoneIn, db: Session = Depends(get_db)) -> dict:
+    return render_job.done(db, job_id, body.model_dump())
+
+
+@admin_router.post("/render/jobs/{job_id}/fail")                     # the worker gave up
+def render_fail(job_id: uuid.UUID, body: FailIn, db: Session = Depends(get_db)) -> dict:
+    return render_job.fail(db, job_id, body.error)
+
+
+@admin_router.post("/render/jobs/{job_id}/review")                   # approve / reject her picture
+def render_review(job_id: uuid.UUID, body: ReviewIn, db: Session = Depends(get_db)) -> dict:
+    return render_job.review(db, job_id, body.approve, body.note)
--- a/backend/worker/render.py
+++ b/backend/worker/render.py
@@ -117,10 +117,16 @@
               "steps": steps, "pass_prompt": job.get("pass_prompt"),   # edit + 2.5D pass, each with its gpu job id
               "created_at": int(time.time() * 1000)}             # every id and setting of this picture
     p.with_suffix(".json").write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")   # next to it
-    r = httpx.post(f"{API}/api/v1/admin/assets", headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, timeout=120,
-                   json={"path": str(p), "kind": "full_body", "maid_id": job["maid_id"], "prompt": job["prompt"],
-                         "model": model, "seed": seed, "style": STYLE[kind], "width": 832, "height": 1216,
-                         "gpu_job_id": out.get("job_id")})       # pending; the API copies it (and the .json) to S3
+    H = {"X-Admin-Key": os.environ["ADMIN_KEY"]}                 # admin API key (env_run)
+    if job.get("render_job_id"):                                 # a render_job row (new maids, era maids; 0016)
+        r = httpx.post(f"{API}/api/v1/admin/render/jobs/{job['render_job_id']}/done", headers=H, timeout=120,
+                       json={"path": str(p), "model": model, "seed": seed, "style": STYLE[kind], "width": 832,
+                             "height": 1216, "gpu_job_id": out.get("job_id")})   # ids into the JSON -> S3 -> DB -> json -> Redis
+    else:                                                        # outfit jobs (batch 5 moves them to render_job)
+        r = httpx.post(f"{API}/api/v1/admin/assets", headers=H, timeout=120,
+                       json={"path": str(p), "kind": "full_body", "maid_id": job["maid_id"], "prompt": job["prompt"],
+                             "model": model, "seed": seed, "style": STYLE[kind], "width": 832, "height": 1216,
+                             "gpu_job_id": out.get("job_id")})   # pending; the API copies it (and the .json) to S3
     r.raise_for_status()                                         # registered
     log.info("job %s (%s) maid %s: registered", job["id"], kind, job["maid_id"])   # ids only
 
@@ -140,6 +146,12 @@
             run_one(job)                                             # do it
         except Exception as e:  # noqa: BLE001 - one bad job must not stop the worker
             get_redis().rpush(FAILED, json.dumps({**job, "error": type(e).__name__}))   # kept for the admin
+            if job.get("render_job_id"):                             # its DB row says failed too
+                try:
+                    httpx.post(f"{API}/api/v1/admin/render/jobs/{job['render_job_id']}/fail", timeout=30,
+                               headers={"X-Admin-Key": os.environ["ADMIN_KEY"]}, json={"error": type(e).__name__})
+                except httpx.HTTPError as e2:                        # API down: the Redis list still has it
+                    log.warning("job %s: fail not recorded: %s", job["id"], type(e2).__name__)
             log.warning("job %s failed: %s", job["id"], type(e).__name__)   # type only, never values
         finally:
             get_redis().delete(CURRENT)                              # not running any more
--- a/backend/data/eras/README.md
+++ b/backend/data/eras/README.md
@@ -42,6 +42,9 @@
 | `weapon_pool` | 這個時代可撿、可練的武器 `{id, zh, en, stat, users[maid/bandit], weight, bonus}`；地點決定後女僕從這裡隨機拿 1 把，竊賊產生時也從這裡抽 |
 | `special_move_pool` | 這個時代能學的必殺技（預設空） |
 | `thieves` | 這個時代的竊賊：典型人物 `archetypes`（性別、年齡、可用體型、服裝、顏色、髮型、頭部、手上東西、鞋）與服裝字詞 `outfit_pool` |
+| `figures` | 這個時代的人物，**鍵是人物的 uuid**（就是 `game.figure.id`；site.json 的頁面、`maids.star5` 也用它指向人物）。英文代號放在 `id` 欄位，不當鍵。每位：`id`、`name`、`kana`、`role`、`historical`、`design`、`reference_images`、`sites`，其他欄位照樣保存 |
+| `figures.<uuid>.maid` | 只有會成為女僕的人物才有：女僕的 15 項特徵（鍵與取值同 `templates/maid/traits.json`，髮色、瞳色、膚色依 `race` 限制）、`height_cm`、`level`、`attributes {strength, intelligence, endurance}`；代號對不上就整批匯入失敗。人格在產生時 4 選 1 |
+| `maids.list` | 這個時代的一般女僕，每個地點的每個 Event 各一位：`uuid`（她的 id）、`id`（代號 maid_001）、`name {zh, kana}`、`site`、`event_no`、15 項特徵、`height_cm`、`level`、`attributes`。人格在產生時 4 選 1 |
 
 ## site.json（每個地點）
 
--- a/script/seed_modules.py
+++ b/script/seed_modules.py
@@ -47,15 +47,15 @@
 for e in jload(ERAS / "eras.json")["eras"]:                          # 27 eras, appendix order
     call("PUT", f"/eras/{e['id']}", {k: e[k] for k in ("no", "region", "region_zh", "name", "years", "summary",
                                                          "women")})   # upsert by code
+DATA = ERAS.parent                                                   # backend/data
+call("POST", "/catalog/import", {                                    # every catalog row gets its uuid7 here; figures keep
+    "maid_traits": jload(DATA / "templates" / "maid" / "traits.json"),   # their own uuid (before the sites: pages
+    "rift_traits": jload(DATA / "figures" / "rift" / "templates" / "traits.json"),   # point at figures by uuid)
+    "levels": jload(DATA / "figures" / "rift" / "templates" / "levels.json"),   # 5 levels
+    "eras": [jload(p) for p in sorted(ERAS.glob("*/era.json"))],     # 27 eras: words, weapons, race, figures, maids
+})
 for era_json in sorted(ERAS.glob("*/era.json")):                     # eras that have sites
     for site_json in sorted((era_json.parent / "sites").glob("*/site.json")):   # 01_azuchi ... 10_yamazaki
         s = jload(site_json)                                         # one site with its events
         call("PUT", f"/sites/{s['id']}", {k: v for k, v in s.items() if k not in ("_comment", "id")})   # upsert
 
-DATA = ERAS.parent                                                   # backend/data
-call("POST", "/catalog/import", {                                    # every catalog row gets its uuid7 here
-    "maid_traits": jload(DATA / "templates" / "maid" / "traits.json"),   # default maid traits
-    "rift_traits": jload(DATA / "figures" / "rift" / "templates" / "traits.json"),   # default rift traits
-    "levels": jload(DATA / "figures" / "rift" / "templates" / "levels.json"),   # 5 levels
-    "eras": [jload(p) for p in sorted(ERAS.glob("*/era.json"))],     # 27 eras: words, weapons, suits, moves, race
-})
--- a/web/apps/admin/src/components/EraMaids.tsx
+++ b/web/apps/admin/src/components/EraMaids.tsx
@@ -0,0 +1,70 @@
+'use client';
+// One era's maids (CC 2026-11-26): one per event (era_reg) and one per figure with maid {}. 產生 makes the missing ones;
+// each row shows her source, persona, status and picture; approve / reject once her picture exists.
+import { useCallback, useEffect, useState } from 'react';
+import { useTranslations } from 'next-intl';
+import { api } from '@/lib/api';
+
+type Job = { id: string; status: 'queued' | 'done' | 'failed'; error: string | null } | null;
+type Row = { id: string; archetype: string; default_name: string; era_reg: boolean; event_id: string | null;
+             figure_id: string | null; status: string; image_asset_id: string | null; source: string; job: Job };
+
+export default function EraMaids({ code }: { code: string }) {
+  const t = useTranslations('eraMaids');                             // labels
+  const [rows, setRows] = useState<Row[]>([]);                       // this era's maids
+  const [msg, setMsg] = useState('');                                // last result
+  const [error, setError] = useState('');                            // last API error
+  const [busy, setBusy] = useState(false);                           // generating
+
+  const load = useCallback(() => {                                   // read the list
+    api<Row[]>(`/eras/${code}/maids`).then((r) => { setRows(r); setError(''); }).catch((e) => setError(e.message));
+  }, [code]);
+  useEffect(() => { load(); setMsg(''); }, [load]);                  // on open / another era
+
+  const generate = async () => {                                     // 產生這個時代的女僕
+    setBusy(true); setError(''); setMsg('');
+    try {
+      const r = await api<{ made: unknown[]; skipped_maids: number; skipped_figures: number }>(
+        `/eras/${code}/maids/generate`, { method: 'POST' });
+      setMsg(t('made', { n: r.made.length, e: r.skipped_maids, f: r.skipped_figures }));   // e.g. 新增 3 位，略過 0、0
+      load();                                                        // the new rows (pending)
+    } catch (e) { setError((e as Error).message); }
+    finally { setBusy(false); }
+  };
+
+  const review = (r: Row, approve: boolean) =>                       // approve / reject her picture
+    api(`/render/jobs/${r.job!.id}/review`, { method: 'POST', body: JSON.stringify({ approve }) })
+      .then(load).catch((e) => setError(e.message));
+
+  return (
+    <div className="space-y-2 rounded border bg-white p-3">
+      <div className="flex items-center gap-3">
+        <span className="font-bold">{t('title')}</span>
+        <span className="text-slate-500">{t('count', { n: rows.length })}</span>
+        <button onClick={generate} disabled={busy} className="ml-auto rounded bg-sky-700 px-3 py-1 text-white disabled:opacity-50">
+          {busy ? t('generating') : t('generate')}</button>
+      </div>
+      {msg && <div className="text-green-700">{msg}</div>}
+      {error && <div className="rounded bg-red-50 p-2 text-red-700">{error}</div>}
+      <div className="grid grid-cols-2 gap-2 md:grid-cols-4 xl:grid-cols-6">
+        {rows.map((r) => (
+          <div key={r.id} data-maid={r.id} className="space-y-1 rounded border p-2 text-xs">
+            {r.image_asset_id
+              ? <img src={`/api/v1/admin/assets/${r.image_asset_id}/file`} alt="" className="h-40 w-full rounded object-contain" />
+              : <div className="flex h-40 items-center justify-center rounded border border-dashed text-slate-400">
+                  {r.job?.status === 'failed' ? t('failed', { e: r.job.error ?? '' }) : t('drawing')}</div>}
+            <div className="font-bold">{r.era_reg ? t('fromEvent') : t('fromFigure')}：{r.source}</div>
+            <div>{r.default_name}・{r.archetype}</div>
+            <div>{t(`status.${r.status}`)}</div>
+            {r.job?.status === 'done' && <div className="flex gap-1">
+              <button onClick={() => review(r, true)} disabled={r.status === 'approved'}
+                      className="rounded bg-green-700 px-2 text-white disabled:opacity-40">{t('approve')}</button>
+              <button onClick={() => review(r, false)} disabled={r.status === 'rejected'}
+                      className="rounded bg-red-700 px-2 text-white disabled:opacity-40">{t('reject')}</button>
+            </div>}
+          </div>))}
+      </div>
+      {rows.length === 0 && <div className="text-slate-500">{t('empty')}</div>}
+    </div>
+  );
+}
--- a/web/apps/admin/src/app/[locale]/sites/page.tsx
+++ b/web/apps/admin/src/app/[locale]/sites/page.tsx
@@ -5,6 +5,7 @@
 import { useLocale, useTranslations } from 'next-intl';
 import { api } from '@/lib/api';
 import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › section › page
+import EraMaids from '@/components/EraMaids';                        // the era's maids: generate, review
 
 type T = { zh?: string | null; en?: string | null };
 type Era = { id: string; code: string; no: number; region_zh: string; name: T; years: string; summary: T; women: T };
@@ -53,6 +54,7 @@
           <div className="text-slate-500">{t('women')}：{era.women.zh}</div>
           <div className="text-xs text-slate-400">{t('eraHint')}</div>
         </div>}
+        {era && has(era.id) && <EraMaids code={era.code} />}          {/* only eras with sites have events */}
         <table className="w-full bg-white">
           <thead className="text-left text-slate-500">
             <tr>{['no', 'name', 'date', 'summary', 'events', 'status'].map((c) => <th key={c} className="border-b p-2">{t(c)}</th>)}</tr>
--- a/web/apps/admin/src/app/[locale]/maids/page.tsx
+++ b/web/apps/admin/src/app/[locale]/maids/page.tsx
@@ -6,7 +6,8 @@
 import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › section › page
 
 type Maid = { id: string; archetype: string; registry_no: string; default_name?: string | null; image_seed: number;
-              source_seed?: string | null; state: 'available' | 'offered' | 'taken'; created_at: number };
+              source_seed?: string | null; state: 'available' | 'offered' | 'taken'; created_at: number;
+              status: string; era_id: string | null; era_reg: boolean };       // picture review, era maids (0017)
 const STATES = ['', 'available', 'offered', 'taken'] as const;
 
 export default function MaidsPage() {
@@ -36,7 +37,7 @@
       {error && <div className="mb-3 rounded bg-red-50 p-2 text-sm text-red-700">{error}</div>}
       <table className="w-full bg-white text-sm">
         <thead className="text-left text-slate-500">
-          <tr>{['registry', 'archetype', 'name', 'stateCol', 'created'].map((c) => <th key={c} className="border-b p-2">{t(c)}</th>)}</tr>
+          <tr>{['registry', 'archetype', 'name', 'source', 'review', 'stateCol', 'created'].map((c) => <th key={c} className="border-b p-2">{t(c)}</th>)}</tr>
         </thead>
         <tbody>
           {rows.map((m) => (
@@ -44,6 +45,8 @@
               <td className="p-2 font-mono">No.{m.registry_no}</td>
               <td className="p-2">{m.archetype}</td>
               <td className="p-2">{m.default_name || '—'}</td>
+              <td className="p-2">{t(m.era_id ? (m.era_reg ? 'src.event' : 'src.figure') : 'src.regular')}</td>
+              <td className="p-2">{t(`status.${m.status}`)}</td>
               <td className="p-2">{t(`state.${m.state}`)}</td>
               <td className="p-2">{new Date(m.created_at).toLocaleString()}</td>
             </tr>))}
--- a/web/apps/admin/src/i18n/locales/zh-TW.json
+++ b/web/apps/admin/src/i18n/locales/zh-TW.json
@@ -72,7 +72,21 @@
     "archetype": "原型",
     "name": "預設名",
     "stateCol": "狀態",
-    "created": "建立時間"
+    "created": "建立時間",
+    "source": "來源",
+    "review": "立繪",
+    "src": {
+      "regular": "一般女僕",
+      "event": "時代女僕（史實）",
+      "figure": "時代女僕（人物）"
+    },
+    "status": {
+      "pending": "待產圖",
+      "generated": "待審核",
+      "approved": "已核准",
+      "rejected": "已退回",
+      "disabled": "停用"
+    }
   },
   "era": {
     "title": "時代・地點・Event",
@@ -163,5 +177,26 @@
       "draft": "草稿",
       "approved": "已核准"
     }
+  },
+  "eraMaids": {
+    "title": "這個時代的女僕",
+    "count": "共 {n} 位",
+    "generate": "產生這個時代的女僕",
+    "generating": "產生中…",
+    "made": "新增 {n} 位（已產生而略過：一般女僕 {e} 位、人物女僕 {f} 位）",
+    "drawing": "產圖中",
+    "failed": "產圖失敗：{e}",
+    "fromEvent": "史實",
+    "fromFigure": "人物",
+    "approve": "核准",
+    "reject": "退回",
+    "empty": "還沒有女僕",
+    "status": {
+      "pending": "待產圖",
+      "generated": "已產圖，待審核",
+      "approved": "已核准",
+      "rejected": "已退回",
+      "disabled": "停用"
+    }
   }
 }
--- a/web/apps/admin/src/i18n/locales/zh-CN.json
+++ b/web/apps/admin/src/i18n/locales/zh-CN.json
@@ -72,7 +72,21 @@
     "archetype": "原型",
     "name": "默认名",
     "stateCol": "状态",
-    "created": "创建时间"
+    "created": "创建时间",
+    "source": "来源",
+    "review": "立绘",
+    "src": {
+      "regular": "一般女仆",
+      "event": "时代女仆（史实）",
+      "figure": "时代女仆（人物）"
+    },
+    "status": {
+      "pending": "待产图",
+      "generated": "待审核",
+      "approved": "已核准",
+      "rejected": "已退回",
+      "disabled": "停用"
+    }
   },
   "era": {
     "title": "时代・地点・Event",
@@ -163,5 +177,26 @@
       "draft": "草稿",
       "approved": "已核准"
     }
+  },
+  "eraMaids": {
+    "title": "这个时代的女仆",
+    "count": "共 {n} 位",
+    "generate": "产生这个时代的女仆",
+    "generating": "产生中…",
+    "made": "新增 {n} 位（已产生而略过：一般女仆 {e} 位、人物女仆 {f} 位）",
+    "drawing": "产图中",
+    "failed": "产图失败：{e}",
+    "fromEvent": "史实",
+    "fromFigure": "人物",
+    "approve": "核准",
+    "reject": "退回",
+    "empty": "还没有女仆",
+    "status": {
+      "pending": "待产图",
+      "generated": "已产图，待审核",
+      "approved": "已核准",
+      "rejected": "已退回",
+      "disabled": "停用"
+    }
   }
 }
--- a/web/apps/admin/src/i18n/locales/en.json
+++ b/web/apps/admin/src/i18n/locales/en.json
@@ -72,7 +72,21 @@
     "archetype": "Archetype",
     "name": "Default name",
     "stateCol": "State",
-    "created": "Created"
+    "created": "Created",
+    "source": "Source",
+    "review": "Picture",
+    "src": {
+      "regular": "Regular",
+      "event": "Era (event)",
+      "figure": "Era (figure)"
+    },
+    "status": {
+      "pending": "Waiting",
+      "generated": "To review",
+      "approved": "Approved",
+      "rejected": "Rejected",
+      "disabled": "Disabled"
+    }
   },
   "era": {
     "title": "Eras · Sites · Events",
@@ -163,5 +177,26 @@
       "draft": "Draft",
       "approved": "Approved"
     }
+  },
+  "eraMaids": {
+    "title": "Maids of this era",
+    "count": "{n} maids",
+    "generate": "Generate this era's maids",
+    "generating": "Generating…",
+    "made": "Added {n} (already made, skipped: {e} regular, {f} from figures)",
+    "drawing": "Drawing",
+    "failed": "Drawing failed: {e}",
+    "fromEvent": "Event",
+    "fromFigure": "Figure",
+    "approve": "Approve",
+    "reject": "Reject",
+    "empty": "No maids yet",
+    "status": {
+      "pending": "Waiting for picture",
+      "generated": "Drawn, to review",
+      "approved": "Approved",
+      "rejected": "Rejected",
+      "disabled": "Disabled"
+    }
   }
 }
--- a/web/apps/admin/src/i18n/locales/ja.json
+++ b/web/apps/admin/src/i18n/locales/ja.json
@@ -72,7 +72,21 @@
     "archetype": "タイプ",
     "name": "初期名",
     "stateCol": "状態",
-    "created": "作成日時"
+    "created": "作成日時",
+    "source": "出自",
+    "review": "立ち絵",
+    "src": {
+      "regular": "通常メイド",
+      "event": "時代メイド（史実）",
+      "figure": "時代メイド（人物）"
+    },
+    "status": {
+      "pending": "作画待ち",
+      "generated": "審査待ち",
+      "approved": "承認済み",
+      "rejected": "差し戻し",
+      "disabled": "停止"
+    }
   },
   "era": {
     "title": "時代・場所・Event",
@@ -163,5 +177,26 @@
       "draft": "下書き",
       "approved": "承認済み"
     }
+  },
+  "eraMaids": {
+    "title": "この時代のメイド",
+    "count": "{n} 人",
+    "generate": "この時代のメイドを生成",
+    "generating": "生成中…",
+    "made": "{n} 人追加（作成済みのため省略：通常 {e} 人、人物 {f} 人）",
+    "drawing": "作画中",
+    "failed": "作画失敗：{e}",
+    "fromEvent": "史実",
+    "fromFigure": "人物",
+    "approve": "承認",
+    "reject": "差し戻し",
+    "empty": "まだメイドがいません",
+    "status": {
+      "pending": "作画待ち",
+      "generated": "作画済み・審査待ち",
+      "approved": "承認済み",
+      "rejected": "差し戻し",
+      "disabled": "停止"
+    }
   }
 }
--- a/backend/tests/test_era_maids.py
+++ b/backend/tests/test_era_maids.py
@@ -0,0 +1,216 @@
+"""Era maids (CC 2026-11-26): era.json figures keyed by uuid, maids.list (one per event, traits already drawn); generate
+makes each maid with a persona (any of 4) and exactly the file's traits; DB -> json -> Redis at every step; done / fail /
+review; never offered to players. Throwaway DB, a fake Redis, a fake picture under tmp ASSET_ROOT; own rows only."""
+import json                                                          # files
+import uuid                                                          # figure keys
+
+import pytest                                                        # fixtures
+from fastapi.testclient import TestClient                            # call the API in-process
+from sqlalchemy import delete, select                                # cleanup, reads
+
+from conftest import tkey                                            # unique codes
+from core.database import SessionLocal                               # read-back / cleanup
+from helper import maid_files                                        # her folder
+from main import api                                                 # the app
+from model.asset import Asset                                        # her picture row
+from model.era import Era, Event, Figure, Site                       # test era tree
+from model.figure import RenderJob, TraitOption                      # jobs, words
+from model.maid import Maid                                          # her row
+
+client = TestClient(api)                                             # one client
+A = "/api/v1/admin"                                                  # admin prefix
+
+
+class FakeRedis:                                                     # set / get / rpush, nothing else is used here
+    def __init__(self):
+        self.kv, self.lists = {}, {}                                 # strings, lists
+
+    def set(self, k, v, ex=None):
+        self.kv[k] = v
+
+    def get(self, k):
+        return self.kv.get(k)
+
+    def rpush(self, k, v):
+        self.lists.setdefault(k, []).append(v)
+
+    def delete(self, k):
+        self.kv.pop(k, None)
+
+
+@pytest.fixture
+def red(monkeypatch):                                                # never the real Redis
+    r = FakeRedis()
+    from controller import figure_gen                                # users of get_redis
+    from helper import figure_cache
+    monkeypatch.setattr(figure_gen, "get_redis", lambda: r)
+    monkeypatch.setattr(figure_cache, "get_redis", lambda: r)
+    return r
+
+
+@pytest.fixture
+def era(admin_h, put_setting, red):
+    """A test era with one site (2 events) and the era.json shape of 11-26: figures keyed by uuid (one becomes a maid),
+    maids.list with one maid per event; traits use two test keys of the default maid template. Deleted afterwards."""
+    put_setting("new_maid_prompt", "mm25d, {look}, wearing {uniform}")   # test templates
+    put_setting("new_maid_negative", "lowres")
+    code, scode, k1, k2 = tkey("e"), tkey("s"), tkey("k"), tkey("k")  # era, site, two trait keys
+    assert client.put(f"{A}/eras/{code}", json={"no": 997, "region": "japan", "name": {"zh": "測試時代"}},
+                      headers=admin_h).status_code == 200
+    assert client.put(f"{A}/sites/{scode}", headers=admin_h, json={
+        "era": {"id": code}, "no": 1, "name": {"zh": "測試地點"},
+        "events": [{"no": 1, "title": {"zh": "事件一"}}, {"no": 2, "title": {"zh": "事件二"}}]}).status_code == 200
+    she, he = str(uuid.uuid4()), str(uuid.uuid4())                   # figure keys are uuids (CC 11-26)
+    m1, m2 = str(uuid.uuid4()), str(uuid.uuid4())                    # maids.list uuids
+    opt = lambda c, en: {"id": c, "zh": c, "en": en, "weight": 1}    # noqa: E731 - one template option
+    body = {"maid_traits": {"attributes": {k1: [opt("a1", "era hair"), opt("a2", "other hair")],
+                                           k2: [opt("b1", "blue eyes"), opt("b2", "grey eyes")]}},
+            "eras": [{"id": code,
+                      "race": {"negative": "blonde hair"}, "dress_code": {"rule": "era rule", "negative": "zipper"},
+                      "figures": {she: {"id": "oichi_t", "name": "測試阿市", "kana": "おいち", "role": "測試身分",
+                                        "sites": [scode], "maid": {k1: "a2", k2: "b2", "height_cm": 158, "level": 5,
+                                                                   "attributes": {"strength": 81}}},
+                                  he: {"id": "nobu_t", "name": "測試信長", "kana": "のぶなが", "role": "天下人"}},
+                      "maids": {"list": [
+                          {"uuid": m1, "id": "maid_t1", "name": {"zh": "小春", "kana": "こはる"}, "site": scode,
+                           "event_no": 1, k1: "a1", k2: "b1", "height_cm": 150, "level": 1, "attributes": {"strength": 16}},
+                          {"uuid": m2, "id": "maid_t2", "name": {"zh": "千早", "kana": "ちはや"}, "site": scode,
+                           "event_no": 2, k1: "a2", k2: "b1", "height_cm": 170, "level": 1, "attributes": {"strength": 20}}]}}]}
+    r = client.post(f"{A}/catalog/import", json=body, headers=admin_h)
+    assert r.status_code == 200, r.text
+    yield {"code": code, "k1": k1, "k2": k2, "she": she, "he": he, "m1": m1, "m2": m2, "body": body}
+    with SessionLocal() as db:                                       # cleanup, only ours
+        e = db.scalars(select(Era).where(Era.code == code)).one()    # our era
+        ids = [x.id for x in db.scalars(select(Maid).where(Maid.era_id == e.id))]   # our maids
+        db.execute(delete(Maid).where(Maid.id.in_(ids)))             # jobs cascade; assets are detached
+        db.execute(delete(Figure).where(Figure.era_id == e.id))      # our figures
+        db.execute(delete(Site).where(Site.era_id == e.id))          # events cascade
+        db.execute(delete(TraitOption).where((TraitOption.era_id == e.id) | TraitOption.key.in_([k1, k2])))
+        db.delete(e)
+        db.commit()
+    for i in ids:                                                    # their maid.json folders
+        maid_files.remove(i)
+
+
+def test_figures_keep_their_uuid_and_traits_resolve(era, admin_h):
+    with SessionLocal() as db:
+        f = db.get(Figure, uuid.UUID(era["she"]))                    # the file's uuid is the id
+        assert f.code == "oichi_t" and f.name == {"zh": "測試阿市", "kana": "おいち"} and f.title == {"zh": "測試身分"}
+        t = f.maid["traits"]                                         # codes -> uuids
+        opts = {o.id: (o.key, o.code) for o in db.scalars(select(TraitOption).where(TraitOption.id.in_(
+            [uuid.UUID(v) for v in t.values()])))}
+        assert sorted(opts.values()) == sorted([(era["k1"], "a2"), (era["k2"], "b2")])
+        assert f.maid["level"] == 5 and f.maid["height_cm"] == 158 and f.data["sites"]
+        assert db.get(Figure, uuid.UUID(era["he"])).maid is None     # not a maid
+        e = db.scalars(select(Era).where(Era.code == era["code"])).one()
+        assert [x["uuid"] for x in e.maids] == [era["m1"], era["m2"]] and e.maids[0]["name"]["zh"] == "小春"
+    r = client.post(f"{A}/catalog/import", json=era["body"], headers=admin_h)   # again: same ids, nothing new
+    assert r.status_code == 200 and r.json()["new"] == 0
+
+
+def test_bad_keys_or_codes_fail_the_import(era, admin_h):
+    b = json.loads(json.dumps(era["body"]))
+    b["eras"][0]["figures"] = {"oichi": {"id": "x", "name": "x"}}    # a code as the key
+    r = client.post(f"{A}/catalog/import", json=b, headers=admin_h)
+    assert r.status_code == 400 and "uuid" in r.json()["detail"]["message"]
+    b = json.loads(json.dumps(era["body"]))
+    b["eras"][0]["maids"]["list"][0][era["k1"]] = "nope"             # unknown trait code
+    del b["eras"][0]["maids"]["list"][1]["uuid"]                     # a maid without her uuid
+    r = client.post(f"{A}/catalog/import", json=b, headers=admin_h)
+    msg = r.json()["detail"]["message"]
+    assert r.status_code == 400 and f"{era['k1']}:nope" in msg and "maid_t2（缺 uuid）" in msg
+
+
+def test_generate_from_the_file_then_skip(era, admin_h, red):
+    r = client.post(f"{A}/eras/{era['code']}/maids/generate", headers=admin_h)
+    assert r.status_code == 200, r.text
+    made = r.json()["made"]
+    assert [x["maid_id"] for x in made[:2]] == [era["m1"], era["m2"]] and made[2]["figure_id"] == era["she"]
+    want = {era["m1"]: ("a1", "b1", 150, 1, "小春"), era["m2"]: ("a2", "b1", 170, 1, "千早"),
+            made[2]["maid_id"]: ("a2", "b2", 158, 5, "測試阿市")}
+    with SessionLocal() as db:
+        for x in made:
+            m = db.get(Maid, uuid.UUID(x["maid_id"]))
+            k1, k2, cm, lv, name = want[x["maid_id"]]
+            assert m.look[era["k1"]]["id"] == k1 and m.look[era["k2"]]["id"] == k2   # exactly the file's traits
+            assert m.look[era["k1"]]["trait_id"] and m.height_cm == cm and m.level == lv and m.default_name == name
+            assert m.status == "pending" and m.archetype in ("cand1", "cand2", "cand3", "cand4") and m.personality
+            if "event_id" in x:                                      # one per event
+                assert m.era_reg and str(m.event_id) == x["event_id"] and m.figure_id is None
+            else:                                                    # from a figure
+                assert not m.era_reg and str(m.figure_id) == era["she"] and m.attributes == {"strength": 81}
+            j = db.get(RenderJob, uuid.UUID(x["job_id"]))
+            assert j.status == "queued" and j.maid_id == m.id                # her own job
+            assert "wearing era rule" in j.prompt and "blonde hair" in j.negative and "zipper" in j.negative
+            assert j.inputs["traits"][era["k1"]] == m.look[era["k1"]]["trait_id"]
+            copies = client.get(f"{A}/maids/by-id/{m.id}", headers=admin_h).json()   # DB, json, Redis
+            assert copies["db"] == copies["json"] == copies["cache"]
+    q = [json.loads(v) for v in red.lists["render:outfit"]]          # the worker's queue
+    assert [v["render_job_id"] for v in q] == [x["job_id"] for x in made]
+    again = client.post(f"{A}/eras/{era['code']}/maids/generate", headers=admin_h).json()
+    assert again["made"] == [] and again["skipped_maids"] == 2 and again["skipped_figures"] == 1
+
+
+def test_done_review_and_never_offered(era, admin_h, tmp_path, monkeypatch, players):
+    monkeypatch.setenv("ASSET_ROOT", str(tmp_path))                  # pictures go here
+    monkeypatch.setenv("MEDIA_STORAGE", "local")                     # no S3 in tests
+    x = client.post(f"{A}/eras/{era['code']}/maids/generate", headers=admin_h).json()["made"][0]
+    d = tmp_path / "maids" / x["maid_id"]
+    d.mkdir(parents=True)
+    p = d / f"new_maid_{x['job_id']}.png"                            # what the worker saves
+    p.write_bytes(b"\x89PNG\r\n\x1a\n" + uuid.uuid4().bytes)
+    p.with_suffix(".json").write_text(json.dumps({"image": p.name, "seed": 7}), encoding="utf-8")
+    body = {"path": str(p), "model": "m", "seed": 7, "style": "mymaid25d", "width": 832, "height": 1216, "gpu_job_id": "G1"}
+    r = client.post(f"{A}/render/jobs/{x['job_id']}/done", json=body, headers=admin_h)
+    assert r.status_code == 200, r.text
+    rec = json.loads(p.with_suffix(".json").read_text())             # every id in the picture's JSON
+    assert rec["render_job_id"] == x["job_id"] and rec["maid_id"] == x["maid_id"] and rec["event_id"] == x["event_id"]
+    assert rec["asset_id"] and rec["traits"][era["k1"]] and rec["seed"] == 7
+    with SessionLocal() as db:
+        m = db.get(Maid, uuid.UUID(x["maid_id"]))
+        a = db.get(Asset, uuid.UUID(rec["asset_id"]))
+        assert m.status == "generated" and m.image_asset_id == a.id and m.image_url == f"/api/v1/assets/{a.id}"
+        assert str(a.render_job_id) == x["job_id"] and a.ids["event_id"] == x["event_id"] and a.status == "pending"
+        assert db.get(RenderJob, uuid.UUID(x["job_id"])).status == "done"
+    c = client.get(f"{A}/maids/by-id/{x['maid_id']}", headers=admin_h).json()
+    assert c["db"] == c["json"] == c["cache"] and c["cache"]["status"] == "generated"
+    assert client.post(f"{A}/render/jobs/{x['job_id']}/done", json=body, headers=admin_h).status_code == 409   # once
+    for approve, st in ((False, "rejected"), (True, "approved")):    # review moves her status, all three copies
+        r = client.post(f"{A}/render/jobs/{x['job_id']}/review", json={"approve": approve}, headers=admin_h)
+        assert r.status_code == 200 and r.json()["maid"]["status"] == st
+        c = client.get(f"{A}/maids/by-id/{x['maid_id']}", headers=admin_h).json()
+        assert c["db"]["status"] == c["json"]["status"] == c["cache"]["status"] == st
+    h, _ = players()                                                 # an approved era maid is still never offered
+    got = [c["maid_id"] for c in client.get("/api/v1/maid/candidates", headers=h).json()["candidates"]]
+    assert x["maid_id"] not in got
+
+
+def test_fail_and_errors(era, admin_h):
+    x = client.post(f"{A}/eras/{era['code']}/maids/generate", headers=admin_h).json()["made"][0]
+    r = client.post(f"{A}/render/jobs/{x['job_id']}/fail", json={"error": "GpuUnavailable"}, headers=admin_h)
+    assert r.status_code == 200 and r.json()["status"] == "failed" and r.json()["error"] == "GpuUnavailable"
+    c = client.get(f"{A}/maids/by-id/{x['maid_id']}", headers=admin_h).json()
+    assert c["db"]["status"] == "pending"                            # she waits for a new picture
+    assert client.post(f"{A}/render/jobs/{x['job_id']}/review", json={"approve": True}, headers=admin_h).status_code == 409
+    assert client.post(f"{A}/eras/nope_{uuid.uuid4().hex[:6]}/maids/generate", headers=admin_h).status_code == 404
+    assert client.post(f"{A}/eras/{era['code']}/maids/generate").status_code == 401   # admin only
+
+
+def test_delete_maid_asset_files_and_era(era, admin_h, tmp_path, monkeypatch, red):
+    """Cleanup through the API: picture (row + files), maid (row + maid.json + cache), then the era with its catalog."""
+    monkeypatch.setenv("ASSET_ROOT", str(tmp_path))
+    monkeypatch.setenv("MEDIA_STORAGE", "local")
+    x = client.post(f"{A}/eras/{era['code']}/maids/generate", headers=admin_h).json()["made"][0]
+    p = tmp_path / "maids" / x["maid_id"] / f"new_maid_{x['job_id']}.png"
+    p.parent.mkdir(parents=True)
+    p.write_bytes(b"\x89PNG\r\n\x1a\n" + uuid.uuid4().bytes)
+    a = client.post(f"{A}/render/jobs/{x['job_id']}/done", json={"path": str(p), "model": "m"},
+                    headers=admin_h).json()["asset_id"]
+    assert client.delete(f"{A}/maids/by-id/{x['maid_id']}", headers=admin_h).status_code == 409   # still has a picture
+    assert client.post(f"{A}/render/jobs/{x['job_id']}/review", json={"approve": False}, headers=admin_h).status_code == 200
+    assert client.delete(f"{A}/assets/{a}", headers=admin_h).status_code == 200
+    assert not p.exists() and not p.with_suffix(".json").exists()    # its files went with the row
+    assert client.delete(f"{A}/maids/by-id/{x['maid_id']}", headers=admin_h).status_code == 200
+    assert client.get(f"{A}/maids/by-id/{x['maid_id']}", headers=admin_h).status_code == 404
+    assert not (maid_files.MAIDS_DIR / x["maid_id"] / "maid.json").exists() and red.get(f"maid:{x['maid_id']}") is None
+    assert client.delete(f"{A}/eras/{era['code']}", headers=admin_h).status_code == 409   # site and 2 maids remain
--- a/backend/tests/test_maid.py
+++ b/backend/tests/test_maid.py
@@ -217,10 +217,13 @@
 
 
 def _state(maid_ids):
+    """available / offered / taken of these maids only (the admin pool list stops at 1000 rows; a test DB that kept
+    the maids of earlier runs has more)."""
+    ids = [uuid.UUID(str(m)) for m in maid_ids]                      # text or uuid
     with SessionLocal() as db:
-        from controller import maid as mc
-        st = {r["id"]: r["state"] for r in mc.pool(db, None, 1_000_000)}
-    return [st[str(m)] for m in maid_ids]
+        taken = set(db.scalars(select(PlayerMaid.maid_id).where(PlayerMaid.maid_id.in_(ids))))
+        offered = set(db.scalars(select(MaidCandidate.maid_id).where(MaidCandidate.maid_id.in_(ids), MaidCandidate.open)))
+    return ["taken" if m in taken else "offered" if m in offered else "available" for m in ids]
 
 
 def test_pool_reuse_taken_and_freed(players, put_setting, monkeypatch, fake_line):
@@ -237,6 +240,10 @@
     assert _state(olds) == ["available"] * 4                          # back in the pool
     assert _state([c["maid_id"] for c in second["candidates"]]) == ["offered"] * 4
 
+    with SessionLocal() as db:                                       # only approved maids are offered (0017): ours only
+        for mid in olds:
+            db.get(Maid, mid).status = "approved"                    # as if their pictures were approved
+        db.commit()
     real = mc._available                                             # put A's old four first in B's pool scan
     monkeypatch.setattr(mc, "POOL_SCAN", 1_000_000)
     monkeypatch.setattr(mc, "_available", lambda db, arc, ex: sorted(real(db, arc, ex), key=lambda m: m.id not in olds))
--- a/backend/tests/test_era.py
+++ b/backend/tests/test_era.py
@@ -4,12 +4,13 @@
 import base64                                                        # upload body
 import json                                                          # read the real seed data
 import struct                                                        # build a tiny PNG
+import uuid                                                          # figure ids
 import zlib                                                          # PNG data / checksums
 from pathlib import Path                                             # repo paths
 
 import pytest                                                        # fixtures
 from fastapi.testclient import TestClient                            # call the API in-process
-from sqlalchemy import delete                                        # cleanup
+from sqlalchemy import delete, select                                # cleanup, linked figures
 
 from conftest import tkey                                            # unique codes
 from core.database import SessionLocal                               # cleanup session
@@ -73,12 +74,19 @@
     e0, s0 = v["events"][0], src["events"][0]                        # 愛宕山連歌會
     assert e0["title"] == s0["title"] and e0["altered"] == s0["altered"]   # text kept
     assert [p["kind"] for p in e0["pages"]] == [p["kind"] for p in s0["pages"]]   # page order
-    assert e0["pages"][1]["figure_ids"] == []                       # placeholder names are not figure ids
-    assert set(s0["pages"][1]["characters"]) <= set(v["unlinked"])  # ... and are reported back
+    chars = s0["pages"][1]["characters"]                             # figure uuids on this page (era.json figures)
+    with SessionLocal() as db:                                       # which of them exist in this DB (imported or not)
+        known = {str(f) for f in db.scalars(select(Figure.id).where(Figure.id.in_([uuid.UUID(c) for c in chars])))}
+    assert e0["pages"][1]["figure_ids"] == [c for c in chars if c in known]   # existing figures are linked
+    assert {c for c in chars if c not in known} <= set(v["unlinked"])   # ... the others are reported back
     assert e0["pages"][0]["scene"] == s0["pages"][0]["scene"]        # scene object kept
     assert e0["mission_fee"] == s0["mission_fee"] and e0["sources"] == s0["sources"]   # new fields copied
     assert [r["text"] for r in e0["risks"]] == [r["text"] for r in s0["risks"]]   # risk texts kept
-    assert all(r["character_ids"] == [] for r in e0["risks"])        # placeholder names are not figure ids
+    for got, want in zip(e0["risks"], s0["risks"]):                  # risk figures: only those that exist are kept
+        with SessionLocal() as db:
+            ok = {str(f) for f in db.scalars(select(Figure.id).where(Figure.id.in_(
+                [uuid.UUID(c) for c in want["character_ids"] if len(c) == 36])))}
+        assert got["character_ids"] == [c for c in want["character_ids"] if c in ok]
     r = client.put(f"{A}/sites/{sc}", json={**{k: v2 for k, v2 in src.items() if k not in ("_comment", "id")},
                                             "era": {**src["era"], "id": v["era"]["code"]}}, headers=admin_h)
     assert r.status_code == 200 and len(r.json()["events"]) == len(src["events"])   # again: upsert, no dupes
--- a/backend/tests/test_figure_gen.py
+++ b/backend/tests/test_figure_gen.py
@@ -45,6 +45,7 @@
     m["levels"].append(lv)                                           # cleanup
     era = json.loads(json.dumps(HONNOJI))                            # deep copy
     era["id"] = m["era"]                                             # our test era
+    era.pop("figures", None), era.pop("maids", None)                 # fixed uuids: test_era_maids covers them
     for w in era["weapon_pool"] + era["battle_suits"]:               # item codes are global: make them ours
         w["id"] = f"{m['era']}.{w['id']}"                            # unique per test
     era["thieves"]["archetypes"] = [{**era["thieves"]["archetypes"][0], "gender": [], "figure": [],
@@ -73,7 +74,9 @@
         items = db.query(Item).filter_by(era_id=era.id).all()        # weapons + suits
         assert len(items) == len(HONNOJI["weapon_pool"]) + len(HONNOJI["battle_suits"])   # 14 + 2
         yari = next(i for i in items if i.code == f"{made['era']}.honnoji_1582.yari")   # one weapon
-        assert (yari.kind, yari.name, yari.stat, sorted(yari.users)) == ("weapon", {"zh": "槍"}, "strength", ["bandit", "maid"])
+        src_yari = next(w for w in HONNOJI["weapon_pool"] if w["id"] == "honnoji_1582.yari")   # what the file says
+        assert (yari.kind, yari.name, yari.stat, sorted(yari.users)) == (
+            "weapon", {"zh": src_yari["zh"]}, src_yari["stat"], sorted(src_yari["users"]))
         suit = next(i for i in items if i.kind == "battle_suit")     # a battle suit
         assert suit.users == ["maid"]                                # from "for"
         a = db.query(Archetype).filter_by(era_id=era.id).one()       # the one archetype
--- a/script/e2e/era_maids.py
+++ b/script/e2e/era_maids.py
@@ -0,0 +1,142 @@
+"""E2E: one era's maids through the real dev domain (Cloudflare Access service token): a throwaway era (e2e_<hex>) with
+one site (2 events), maids.list (one per event) and 2 figures keyed by uuid (1 becomes a maid) -> the sites page -> 產生這個時代的女僕 -> the worker draws
+3 pictures on the GPUs (gpu_mgmt) -> approve / reject in the page -> every write read back (DB, maid.json, Redis).
+Cleanup through the API: our pictures (rejected, then deleted with their files on ai-02 and S3), maids, figures, site,
+era (with its imported trait words).
+python script/env_run.py envs/.env.dev ~/anaconda3/envs/qt/bin/python -I script/e2e/era_maids.py <screenshot_dir>"""
+import os                                                            # settings from env_run
+import sys                                                           # argv, exit code
+import time                                                          # waiting for the worker
+import uuid                                                          # throwaway codes, figure keys
+
+import httpx                                                         # setup + read-back through the dev domain
+from playwright.sync_api import sync_playwright                      # headless Chromium
+
+HOST = "https://mymaid-admin-dev1.yoii.ai"                           # the dev admin domain (never localhost)
+API = HOST + "/api/v1/admin"                                         # same-origin admin API behind Access
+H = {"CF-Access-Client-Id": os.environ["CF_ACCESS_E2E_ID"],          # service token: only ever sent to HOST
+     "CF-Access-Client-Secret": os.environ["CF_ACCESS_E2E_SECRET"]}
+OUT = sys.argv[1]                                                    # where screenshots go
+CODE, SITE = "e2e_" + uuid.uuid4().hex[:10], "e2e_" + uuid.uuid4().hex[:10]   # our era and site
+SHE, HE = str(uuid.uuid4()), str(uuid.uuid4())                       # figure keys are uuids (CC 11-26)
+WAIT_S = 1800                                                        # 3 pictures may queue behind other projects
+results: list[tuple[bool, str]] = []                                 # (passed, what)
+c = httpx.Client(base_url=API, headers=H, timeout=60)                # read-back client
+
+
+def check(ok, what: str) -> None:                                    # one verified fact
+    results.append((bool(ok), what))
+    print(("通過 " if ok else "失敗 ") + what, flush=True)
+
+
+def copies(mid: str) -> dict:                                        # DB, maid.json, Redis of one maid
+    return c.get(f"/maids/by-id/{mid}").json()
+
+
+rows: list[dict] = []                                                # our maids (for cleanup)
+try:
+    check(c.put(f"/eras/{CODE}", json={"no": 990, "region": "japan", "name": {"zh": "測試時代"}}).status_code == 200,
+          f"建立測試時代 {CODE}")
+    check(c.put(f"/sites/{SITE}", json={"era": {"id": CODE}, "no": 1, "name": {"zh": "測試地點"},
+                                        "events": [{"no": 1, "title": {"zh": "測試史實一"}},
+                                                   {"no": 2, "title": {"zh": "測試史實二"}}]}).status_code == 200,
+          "建立測試地點（2 個史實）")
+    look = {"height": "average", "body_type": "slim", "face": "oval", "eye_shape": "almond", "eye_color": "black",
+            "brows": "soft_arch", "skin": "porcelain", "hair_length": "waist", "hair_texture": "straight",
+            "hair_color": "jet_black", "hair_style": "low_pony", "mole": "none", "features": "none",
+            "accessories": "none", "signature_color": "navy"}           # codes of templates/maid/traits.json
+    r = c.post("/catalog/import", json={"eras": [{"id": CODE,
+        "dress_code": {"rule": "authentic Sengoku-period Japanese clothing, kimono-style garments only",
+                       "negative": "modern clothes"},
+        "figures": {SHE: {"id": "e2e_she", "name": "測試人物甲", "kana": "てすと", "role": "測試",
+                          "maid": {**look, "height_cm": 158, "level": 5, "attributes": {"strength": 81}}},
+                    HE: {"id": "e2e_he", "name": "測試人物乙", "kana": "てすと", "role": "測試"}},
+        "maids": {"list": [{"uuid": str(uuid.uuid4()), "id": f"e2e_{n}", "name": {"zh": f"測試女僕{n}"}, "site": SITE,
+                            "event_no": n, **look, "height_cm": 160, "level": 1, "attributes": {"strength": 10}}
+                           for n in (1, 2)]}}]})
+    check(r.status_code == 200, f"匯入 2 位一般女僕與 2 位人物（{r.status_code}）")
+    check(c.get(f"/figures/{SHE}").json().get("id") == SHE, "人物用檔案裡的 uuid 當 id")
+
+    with sync_playwright() as p:
+        b = p.chromium.launch()                                      # headless
+        ctx = b.new_context(viewport={"width": 1400, "height": 1000}, locale="zh-TW")
+        ctx.route("**/*", lambda rt: rt.continue_(headers={**rt.request.headers, **H})
+                  if rt.request.url.startswith(HOST) else rt.continue_())   # token only for the admin host
+        pg = ctx.new_page()
+        errs: list[str] = []                                         # console errors
+        pg.on("console", lambda m: m.type == "error" and errs.append(m.text))
+        pg.goto(f"{HOST}/zh-TW/sites?era={CODE}", wait_until="networkidle")
+        panel = pg.locator("div.rounded.border.bg-white", has=pg.get_by_text("這個時代的女僕", exact=True)).first
+        check(panel.get_by_text("還沒有女僕").count() == 1, "時代女僕區塊顯示「還沒有女僕」")
+        with pg.expect_response(lambda x: x.url.endswith("/maids/generate")) as w:
+            panel.get_by_role("button", name="產生這個時代的女僕").click()
+        made = w.value.json()["made"]
+        pg.wait_for_timeout(1500)
+        check(len(made) == 3 and panel.locator("[data-maid]").count() == 3, "按「產生」：新增 3 位（2 個史實＋1 位人物）")
+        check(panel.get_by_text("新增 3 位").count() == 1, "畫面顯示新增 3 位")
+        rows = c.get(f"/eras/{CODE}/maids").json()
+        check(all(x["status"] == "pending" for x in rows), "3 位都是待產圖")
+        check(all(copies(x["id"])["db"] == copies(x["id"])["json"] == copies(x["id"])["cache"] for x in rows),
+              "DB、maid.json、Redis 三份一致")
+        pg.screenshot(path=f"{OUT}/01_generated.png", full_page=True)
+
+        t0 = time.time()                                             # the worker draws them through gpu_mgmt
+        while time.time() - t0 < WAIT_S:
+            rows = c.get(f"/eras/{CODE}/maids").json()
+            if all((x["job"] or {}).get("status") in ("done", "failed") for x in rows):
+                break
+            print(f"等待產圖：{sum((x['job'] or {}).get('status') == 'done' for x in rows)}/3，{int(time.time() - t0)} 秒", flush=True)
+            time.sleep(60)
+        check(all(x["job"]["status"] == "done" and x["status"] == "generated" for x in rows),
+              f"3 張立繪都產好，女僕改成待審核（{int(time.time() - t0)} 秒）")
+        for x in rows:                                               # every id in each picture's record
+            a = c.get(f"/assets/{x['image_asset_id']}").json()
+            check(a.get("render_job_id") == x["job"]["id"] and a.get("ids", {}).get("maid_id") == x["id"],
+                  f"{x['source']}：資產記著產圖工作與女僕 id")
+        pg.reload(wait_until="networkidle")
+        pg.wait_for_timeout(2000)
+        check(panel.locator("[data-maid] img").count() == 3, "畫面上看到 3 張立繪")
+        pg.screenshot(path=f"{OUT}/02_drawn.png", full_page=True)
+
+        first = panel.locator(f"[data-maid='{rows[0]['id']}']")       # approve, then reject (approved -> rejected allowed)
+        with pg.expect_response(lambda x: x.url.endswith("/review")):
+            first.get_by_role("button", name="核准").click()
+        pg.wait_for_timeout(800)
+        cp = copies(rows[0]["id"])
+        check(cp["db"]["status"] == cp["json"]["status"] == cp["cache"]["status"] == "approved", "按「核准」：三份都是已核准")
+        for x in rows:                                               # reject all three (cleanup can then delete them)
+            card = panel.locator(f"[data-maid='{x['id']}']")
+            with pg.expect_response(lambda y: y.url.endswith("/review")):
+                card.get_by_role("button", name="退回").click()
+            pg.wait_for_timeout(800)
+            cp = copies(x["id"])
+            check(cp["db"]["status"] == cp["json"]["status"] == cp["cache"]["status"] == "rejected", f"{x['source']}：按「退回」三份都是已退回")
+        pg.screenshot(path=f"{OUT}/03_reviewed.png", full_page=True)
+        with pg.expect_response(lambda x: x.url.endswith("/maids/generate")) as w:
+            panel.get_by_role("button", name="產生這個時代的女僕").click()
+        check(w.value.json()["made"] == [], "再按一次「產生」：不會多產")
+        check(not errs, f"瀏覽器主控台沒有錯誤（{errs[:3]}）")
+        b.close()
+except Exception as e:                                               # a control not found / timed out
+    import traceback
+    traceback.print_exc(limit=3)
+    check(False, f"中途停下：{type(e).__name__}")
+finally:                                                             # only our own rows, through the API
+    got = c.get(f"/eras/{CODE}/maids")                               # our maids
+    for x in (got.json() if got.status_code == 200 else []):
+        if x.get("image_asset_id"):                                  # her picture: rejected, then deleted (files too)
+            if c.get(f"/assets/{x['image_asset_id']}").json().get("status") == "approved":
+                c.post(f"/assets/{x['image_asset_id']}/reject", json={})
+            check(c.delete(f"/assets/{x['image_asset_id']}").status_code == 200, f"刪除測試立繪 {x['image_asset_id'][:8]}（含 ai-02、S3 檔案）")
+        check(c.delete(f"/maids/by-id/{x['id']}").status_code == 200, f"刪除測試女僕 {x['id'][:8]}")
+    for f in (SHE, HE):                                              # our figures
+        c.delete(f"/figures/{f}")
+    s = c.get("/sites").json()                                       # our site
+    for x in s:
+        if x["code"] == SITE:
+            c.delete(f"/sites/by-id/{x['id']}")
+    check(c.delete(f"/eras/{CODE}").status_code == 200 and c.get(f"/eras/{CODE}/maids").status_code == 404,
+          "刪除測試時代（連同匯入的特徵、人物），讀回 404")
+    bad = [w for ok, w in results if not ok]
+    print(f"結果：{len(results) - len(bad)} 通過，{len(bad)} 失敗")
+    sys.exit(1 if bad else 0)
```
