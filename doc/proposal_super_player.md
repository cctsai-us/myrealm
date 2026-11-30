# 提案：超級管理員玩家（2026-11-27，未動）

目的：管理端產生女僕（roll / new / render / 時代女僕）沒帶 player_id 時，預設歸這位超級玩家；
「每個女僕呼叫都檢查有效玩家 id」照樣成立（他是 game.player 裡 status=active 的真玩家）。

## 現況（已查）
- 沒有建立玩家的 API；玩家只由 LINE 登入 / webhook 的 sign_in() 產生。
- game.player 沒有「一定要有 LINE / Facebook 帳號」的限制，可以有一位兩者皆空的玩家（不能從 LINE 登入，只給管理端用）。

## 1. 誰是超級玩家：存在 DB 設定，不寫死
設定 `super_player_id`（game.setting，現有表、現有 PUT /admin/settings/{key}），值 = 他的 uuid。
不加欄位、不需要 migration。程式只 `setting.get(db, "super_player_id")`。

## 2. 建立他：一支新的管理端 API（現在沒有，只能新增）
router/player.py
```python
class NewPlayerIn(BaseModel):                                        # POST /admin/players
    display_name: str = Field(..., min_length=1, max_length=50)      # shown in the admin list

@admin_router.post("/players")                                       # a player without LINE / Facebook (admin use only)
def create_player(body: NewPlayerIn, db: Session = Depends(get_db)) -> dict:
    return player.view(db, player.create(db, body.display_name))     # the new player (existing view)
```
controller/player.py
```python
def create(db, display_name: str) -> Player:                         # no sign-in account: only the admin side uses this player
    return PlayerRepo(db).add(Player(id=uuid7(), display_name=display_name))   # status active by default
```
model/player.py（PlayerRepo）
```python
    def add(self, p: Player) -> Player:
        self.db.add(p)                                               # new row
        self.db.commit()                                             # saved
        self.db.refresh(p)                                           # joined_at / status from the DB
        return p                                                     # what the DB holds
```
controller/player.py search() 的 provider：兩個帳號都空時回 null（現在會誤寫成 "facebook"）。

## 3. 預設用他
女僕呼叫的 player_id 改成選填；沒帶時 = `setting.get(db, "super_player_id")`；之後一律 `player.get(db, pid, active=True)`。
沒設這個設定又沒帶 player_id → 400 `player.required`（不猜）。

## 4. 一次性步驟（你點頭後我執行，都走 dev 網域 API）
1. POST /admin/players {"display_name": 你給的名字} → 讀回 id。
2. PUT /admin/settings/super_player_id {"value": 那個 id}。
3. GET /admin/players?q=那個 id、GET /admin/settings/super_player_id 讀回確認。

## 5. 驗證
test_player.py：建立 → 讀回、provider null、status active；test_maid.py：不帶 player_id → 女僕歸超級玩家；設定不存在 → 400；全部測試通過。
