# 提案：刪除女僕的 API v0.02（2026-11-27，照 MVC）

## 分層
- **router**：只處理 HTTP，接到請求後呼叫一個 controller 函式。
- **controller**：只放判斷邏輯；不 import sqlalchemy 或 core.database，也不呼叫任何 `db.*`，讀寫一律透過 MaidRepo。
- **model**：資料表和 Repo；查詢、刪除、commit 只會出現在這一層。

## 現況（dev DB 唯讀查過）
- dev 上有 20 位女僕沒有主人。她們不在任何候選名單裡（`maid_candidate` 0 筆），也沒有被玩家選走（`player_maid` 0 筆）。
- 她們有 28 張圖。刪掉女僕後，這些圖的 `maid_id` 會由資料庫自動改成空值（SET NULL），圖本身留著。
- 她們的產圖紀錄 `render_job` 會跟著刪掉（CASCADE）。

## 1. model：`backend/model/maid.py`（加在 MaidRepo 裡）
```python
    def is_taken(self, maid_id: uuid.UUID) -> bool:
        """She is in someone's candidate set or was chosen by a player: never removed."""
        return self.db.scalars(select(exists().where(MaidCandidate.maid_id == maid_id))).one() \
            or self.db.scalars(select(exists().where(PlayerMaid.maid_id == maid_id))).one()   # either table

    def delete(self, m: Maid) -> None:
        """Remove her row, staged; assets keep their files (maid_id SET NULL), render jobs go (CASCADE)."""
        self.db.delete(m)                                            # committed by commit()
```
`exists`、`select` 和 `commit()` 都是 model/maid.py 原本就有的，不用新增 import。

## 2. controller：`backend/controller/maid.py`
```python
def delete(db, maid_id: uuid.UUID) -> dict:                          # an admin removes one maid
    r = MaidRepo(db)                                                 # every read and write through the Repo
    m = r.get(maid_id)                                               # her row, or None
    if m is None:                                                    # no such maid
        raise AppError(404, "maid.not_found", "沒有這位女僕")
    if r.is_taken(maid_id):                                          # a player's candidate or chosen maid
        raise AppError(409, "maid.taken", "這位女僕在玩家的候選或已被選走，不能刪")
    r.delete(m)                                                      # staged
    r.commit()                                                       # Clash after a rollback if the DB refuses
    return {"deleted": str(maid_id)}                                 # what happened
```
這個檔案現有的 import（MaidRepo、AppError、uuid）已經夠用，不新增任何 import。

## 3. router：`backend/router/maid.py`
```python
@admin_router.delete("/maids/{maid_id}")                             # remove one maid (admin only)
def delete_maid(maid_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    return maid.delete(db, maid_id)                                  # 404 / 409 / {"deleted": id}
```

## 4. 測試：`backend/tests/test_maid.py`
```python
def test_delete_maid_keeps_assets(client, db, admin_headers, new_maid_with_asset):   # her picture survives
    m, a = new_maid_with_asset                                       # a maid + one asset row
    assert client.delete(f"/api/v1/admin/maids/{m.id}", headers=admin_headers).status_code == 200
    assert client.delete(f"/api/v1/admin/maids/{m.id}", headers=admin_headers).status_code == 404   # gone
    assert AssetRepo(db).get(a.id).maid_id is None                   # asset row and file kept, link cleared

def test_delete_chosen_maid_refused(client, admin_headers, chosen_maid):   # a player's maid is never removed
    assert client.delete(f"/api/v1/admin/maids/{chosen_maid.id}", headers=admin_headers).status_code == 409
```
寫測試前，我會先照現有 tests/ 的 fixture 名稱改寫。

## 執行（核准後）
1. 跑完整測試。
2. 用 dev API 一位一位刪 20 位：`DELETE /api/v1/admin/maids/{id}`，每刪一位就用 GET 確認她已經不在。
3. 唯讀查 DB 驗證：沒有主人的女僕是 0 位，28 張圖都還在。

## 5. 資料夾一起刪（你回答：DELETE）
`backend/helper/maid_files.py`：
```python
import shutil                                                        # remove a folder tree

def remove(maid_id: UUID) -> None:
    """Delete her folder (maid.json, notes, chat log) after her row is gone; missing folder: nothing to do."""
    shutil.rmtree(MAIDS_DIR / str(maid_id), ignore_errors=True)      # only under MAIDS_DIR, by her uuid
```
在 controller 的 `delete()` 裡，`r.commit()` 之後加一行：
```python
    maid_files.remove(maid_id)                                       # her folder, only after the DB delete succeeded
```
測試再加一條：刪除後 `MAIDS_DIR/<id>` 不存在。
