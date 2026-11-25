# 提案：女僕在 LINE 聊天室裡和玩家對話（2026-11-22，等老闆說「可以」才動手）

LINE 官方帳號的 Messaging API 還沒啟用（OA Manager「設定」出錯，老闆在處理）。這份先把我方做好，LINE 一通就接上。

## 1. 流程
```
玩家在聊天室打字 ──LINE──> POST /api/v1/line/webhook（驗簽章）
  → 找到或建立玩家（同一個 Provider，LINE 使用者 ID 和 MINI App 相同）
  → 存訊息 game.chat_message（in）
  → 背景工作：組女僕的提示詞（候選人＋{女僕名}＋已發生劇情＋最近 20 則對話）→ gpu_mgmt gemma3_12b_chat
  → 存回覆（out）→ LINE reply API（用 replyToken，免費、不算推播則數）
玩家在遊戲按「回聊天室」→ liff.openWindow("https://line.me/R/oaMessage/@<OA 基本 ID>/")
```
- LINE 規定 webhook 要在幾秒內回 200，所以先回 200、背景再回覆；replyToken 有效時間有限，Gemma 太慢就改用推播（會算則數，老闆決定上限）。

## 2. 檔案
| 檔案 | 內容 |
|---|---|
| `backend/migrations/versions/0002_chat.py` | `game.chat_message`、`game.maid_prompt`（提示詞範本，存 DB 可改，不寫死） |
| `backend/controller/line_webhook.py` | 驗簽章（HMAC-SHA256，channel secret）、解析事件（message、follow、unfollow） |
| `backend/controller/maid_chat.py` | 組提示詞、呼叫 gpu_mgmt、存訊息 |
| `backend/provider/gpu_mgmt.py` | 照 yoii `backend/provider/llm/` 的寫法呼叫 gpu_mgmt |
| `backend/provider/line_messaging.py` | reply / push API |
| `backend/router/line.py` | `POST /api/v1/line/webhook` |
| `backend/worker/chat.py` | 背景送回覆（照 yoii worker 寫法） |
| `web/apps/maid/src/app/[locale]/page.tsx` | 加「回聊天室」按鈕 |
| `backend/tests/test_chat.py` | 用假的 LINE 事件與假的 gpu_mgmt 測：簽章錯 401、follow 建玩家、訊息→回覆存 DB |

## 3. 主要程式
```python
# controller/line_webhook.py
def verify(body: bytes, signature: str) -> bool:
    mac = hmac.new(os.environ["LINE_OA_SECRET"].encode(), body, hashlib.sha256).digest()   # LINE signs the raw body
    return hmac.compare_digest(base64.b64encode(mac).decode(), signature or "")           # constant-time compare

# router/line.py
@router.post("/line/webhook")
async def webhook(request: Request, x_line_signature: str = Header("")):
    body = await request.body()                                          # raw bytes: needed for the signature
    if not line_webhook.verify(body, x_line_signature):
        raise HTTPException(401, detail={"code": "line.bad_signature", "message": "簽章錯誤"})
    line_webhook.enqueue(json.loads(body)["events"])                     # store + queue, reply in the worker
    return {"ok": True}                                                  # LINE wants 200 fast
```
```sql
CREATE TABLE game.chat_message (
  id uuid PRIMARY KEY, player_id uuid NOT NULL REFERENCES game.player(id) ON DELETE CASCADE,
  direction text NOT NULL CHECK (direction IN ('in','out')),           -- player -> maid / maid -> player
  text text NOT NULL, line_message_id text, status text NOT NULL DEFAULT 'stored',   -- stored queued sent failed
  at bigint NOT NULL DEFAULT sys.now_ms(), detail jsonb NOT NULL DEFAULT '{}'::jsonb);
```

## 4. 規則
- 提示詞範本存 `game.maid_prompt`，用 API 建；故事內容從 `doc/story` 整理後由老闆確認再放進去。
- 一般級：Gemma 的系統提示寫明不可有性暗示、不可用罪惡感留人；回覆過濾後才送。
- 預錄語音不說 {女僕名}；文字可以。
- 不存身分證、地址、電話等；玩家主動打出來的也不另外抽取。

## 5. 要老闆決定
1. 回覆太慢（超過 replyToken 時限）時：改用推播（算則數），還是只回「女僕正在想…」？
2. 每位玩家每天主動推播的上限。
