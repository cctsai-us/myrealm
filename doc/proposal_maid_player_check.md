# 提案：每個女僕呼叫都檢查有效的玩家 id（2026-11-27，未動）

「有效」= game.player 有這個 id，而且 status = 'active'（不是 suspended / left）。
現有 `controller/player.get()` 只查「存在」；`current_player`（LINE 登入）連 status 都不查。

## 1. 唯一的檢查點：改現有 controller/player.py 的 get()（不新增函式）
```python
def get(db, player_id: uuid.UUID, active: bool = False) -> Player:   # one player or 404; active: also refuse suspended / left
    p = PlayerRepo(db).get(player_id)                                # the row
    if p is None:                                                    # no such player
        raise AppError(404, "player.not_found", "沒有這位玩家")       # same code as before
    if active and p.status != "active":                              # suspended / left: no maid calls
        raise AppError(403, "player.inactive", "這位玩家目前不能使用")   # (error text: see the content rule note)
    return p                                                         # found
```

## 2. 每個女僕 API 現況與改法
| API | 現在有沒有玩家 id | 改法 |
|---|---|---|
| GET /maid/candidates、POST /maid/candidates/reroll、POST /maid/choose、GET /maid、PUT /maid/outfit | 有（LINE 登入的玩家），不查 status | controller 開頭 `player.get(db, p.id, active=True)` |
| POST /admin/eras/{code}/maids | 有 player_id，只查存在 | outfit_render 第 111 行改 `player.get(db, player_id, active=True)` |
| POST /admin/maids/{player_maid_id}/outfits、POST/GET /admin/maids/{player_maid_id}/trust | 沒有 | body / query 加必填 `player_id`；`player.get(…, active=True)`，且 player_maid.player_id 必須等於它，否則 404 maid.not_found |
| POST /admin/maids/render | 沒有 | body 加必填 `player_id`；每個 maid_id 都必須是這位玩家的（maid.player_id），否則 404 |
| POST /admin/maids/roll、POST /admin/maids/new、GET /admin/maids | 沒有：這是「還沒有玩家」的共用候選池 | **需要你決定**（見第 3 節） |

## 3. 共用候選池與規則衝突
roll / new 產生的女僕沒有玩家（player_id 空），玩家在 /maid/candidates 抽到、/maid/choose 締約後才屬於他（player_maid）。
這跟「每位女僕都綁玩家」「每個女僕呼叫都要有效玩家 id」衝突。
我的建議：roll / new 也必須帶有效 player_id，產生的女僕直接 player_id = 他（等於只做這位玩家的候選）；GET /admin/maids 加 `player_id` 篩選。
這會改變候選池的設計（不再共用），所以要你點頭。

## 4. 順帶發現
router/maid.py:144 `GET /admin/outfits` 在 router 裡直接 `db.scalars(select(Outfit)…)`，也是 DB 放錯地方 → 改用 MaidRepo.outfits()（第 4 項後一起提）。

## 5. 驗證
test_maid.py / test_chat.py 加：不存在的 player → 404；suspended → 403；別人的 player_maid / maid → 404；全部測試在 test DB 通過；dev 網域打每個 API 的錯誤路徑（不產生女僕）。
