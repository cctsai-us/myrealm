# 提案：My Maid（我的女僕）LINE MINI App 架構

2026-11-22。只是提案，還沒寫任何程式。資料夾和檔案的分法照 yoii 現有的架構：backend 用 MVC，web 是 Next.js 多 app，script、docker、envs、doc 各自一個資料夾。

## 0. 定位

- **使用者端**：玩家在 LINE 裡打開 My Maid（LINE MINI App，底層是 LIFF SDK）。用 LINE 帳號直接登入，不另外註冊。
- **後端**：FastAPI，連自己的 Postgres 和 Redis。
- **AI 全部經過 gpu_mgmt，不用任何付費 API**：
  - 產圖、產影片：ComfyUI（Z-Image-Turbo、Qwen-Image-2512、Wan 2.2）
  - 女僕聊天：Gemma 3 12B
  - 配音：BreezyVoice、Qwen3-TTS（gpu_mgmt 還要先加一個 tts 端點，見第 6 節）
- **資料**：女僕角色、提示詞範本、流程圖範本全部存在資料庫，可在後台編輯，程式裡不寫死任何資料。

## 1. 目錄架構

```
myrealm/
├── backend/                         FastAPI；conda env myrealm（Python 3.12）
│   ├── main.py                      app 進入點：掛 router、啟動時把設定載入記憶體
│   ├── core/                        config.py（讀 env）、database.py、redis.py
│   ├── model/                       SQLAlchemy 資料表（第 2 節）
│   ├── controller/                  商業邏輯（router 不直接碰資料庫）
│   │   ├── player.py                玩家：LINE 登入後建立／讀取
│   │   ├── maid.py                  女僕角色：設定、好感度、解鎖
│   │   ├── chat.py                  和女僕聊天（Gemma，依角色設定說話）
│   │   ├── media/                   ★ 產圖與產影片模組
│   │   │   ├── templates.py         流程圖範本：填入提示詞、尺寸、種子、參考圖
│   │   │   ├── jobs.py              建立工作 → 送 gpu_mgmt → 查狀態 → 存檔
│   │   │   └── library.py           素材庫：審核、上架、指定給哪個女僕或場景
│   │   └── voice.py                 台詞配音（gpu_mgmt 有 tts 端點後才做）
│   ├── router/                      API：/api/v1/player、/maid、/chat、/media、/admin/*
│   ├── dependency/auth/             驗證 LINE ID token（同 yoii 的 custom/tech0050/controller/liff.py）→ 自己的 session
│   ├── provider/
│   │   ├── line.py                  LINE token 驗證、推播訊息
│   │   ├── gpu_mgmt.py              呼叫 gpu_mgmt（金鑰、長輪詢、錯誤處理）
│   │   └── file_store.py            素材存放：dev 放在 19 TB 硬碟，prod 放 S3
│   ├── worker/
│   │   └── media.py                 背景程序：把排隊的產圖／產影片工作送出、收結果、存檔
│   ├── migrations/                  alembic；種子資料用 script 呼叫 API 建立，不寫死在 migration
│   └── tests/                       pytest；假的 gpu_mgmt 和假的 LINE，不花錢
├── web/
│   ├── apps/
│   │   ├── miniapp/                 ★ 玩家端：Next.js 16 + next-intl（繁中、日、英）+ @line/liff
│   │   │   └── app/[locale]/        首頁、女僕列表、女僕房間（立繪、影片、聊天）、相簿、設定
│   │   └── admin/                   營運後台：女僕設定、提示詞範本、產圖工作台、素材審核
│   └── packages/ui/                 共用元件
├── docker/                          compose：postgres、redis、api、worker、web；Caddy
├── script/                          ci_backend.sh、env_run.py、seed_*.py（透過 API 建資料）
├── envs/.env.example                只放欄位名稱，真正的值放在 git-ignored 的 envs/.env.dev
└── doc/                             這份提案、API 文件、流程說明
```

## 2. 資料表

| 資料表 | 用途 |
|---|---|
| `player` | 玩家：LINE user id、顯示名稱、語言、建立時間 |
| `maid` | 女僕角色：名字（三語）、個性設定（聊天用）、外觀提示詞、配音參考音檔、是否上架 |
| `player_maid` | 玩家和女僕的關係：好感度、已解鎖的素材、最後互動時間 |
| `media_template` | 流程圖範本：名稱、類型（圖／影片）、ComfyUI 流程圖 JSON、可填的欄位 |
| `media_job` | 產圖／產影片工作：範本、填入的值、gpu_mgmt 工作 id、狀態、耗時、錯誤 |
| `media_asset` | 素材：檔案位置、類型、尺寸、屬於哪個女僕、審核狀態（待審、上架、退回） |
| `chat_message` | 聊天紀錄：玩家、女僕、內容、時間 |
| `setting` | 其他可調整的設定（例如每日聊天上限） |

主鍵一律用 UUID，時間一律存 epoch 毫秒，和 yoii、gpu_mgmt 一樣。

## 3. 產圖／產影片模組的流程

1. **後台建立工作**：選女僕、選範本（立繪、表情、場景、圖轉影片），系統自動帶入女僕的外觀提示詞，可以一次產很多張。
2. **送出**：`controller/media/jobs.py` 寫入 `media_job`（狀態 queued），由 `worker/media.py` 送到 gpu_mgmt 的 `POST /jobs`，最多同時 2 件（ai-02 只有兩張卡給 ComfyUI）。
3. **完成**：worker 用長輪詢拿到結果，把 base64 解開存檔，建立 `media_asset`（狀態「待審」）。
4. **審核**：後台列出縮圖，營運人員選擇上架或退回。只有上架的素材玩家看得到（你要先看過才能公開）。
5. **參考圖**：
   - 女僕的定裝立繪存好後，之後產影片或換表情時，把它當參考圖。
   - gpu_mgmt 要先支援「把圖一起送進 ComfyUI」，見第 6 節。
6. **開發時順便傳到你的 Mac**：開發環境可以加 `send_to=ms`，方便直接看圖。

## 4. LINE 登入與 MINI App

- 前端用 `liff.init()` 取得 ID token，後端呼叫 LINE 的 verify API 確認身分，再發自己的 session cookie。
- LINE 對每個 token 只查一次，結果存在記憶體（和 yoii 的 0050 新聞頁同一種做法），開頁時不查資料庫。
- LINE MINI App 要在 LINE Developers 建立一個 **LINE MINI App channel**，dev、qa、prod 各一個，各有自己的網址。
- 網址照現有規則：`mymaid-dev1.yoii.ai`（走 Cloudflare Tunnel）。正式網址等你決定。

## 5. 開發順序（每一步都在 dev 上實測過，才做下一步）

| 階段 | 內容 |
|---|---|
| P0 | 骨架：backend、miniapp、admin、docker、CI；LINE 登入；在 LINE 裡打開看得到自己的名字 |
| P1 | 產圖模組：範本、工作、素材庫、審核；用剛才的 4 位候選女僕實測 |
| P2 | 玩家端：女僕列表、女僕房間（立繪＋影片）、相簿 |
| P3 | 聊天：Gemma 依女僕個性回話；好感度 |
| P4 | 配音：台詞產生語音（先做台灣腔中文）；影片和 Live2D 擇一或兩者 |

## 6. 需要 gpu_mgmt 先補的功能（另外提案）

1. **工作帶參考圖**：輸入多一個 `images: {"ref.png": "<base64 或網址>"}`。node 先上傳到 ComfyUI 的 `/upload/image` 再跑流程圖。
2. **tts 端點**：讓 BreezyVoice 和 Qwen3-TTS 也由 gpu_mgmt 排程。目前只在 CPU 上測試。
3. **取消工作 API**：大量產圖時，可以撤回還在排隊的工作。

## 7. 要你決定的事

1. 資料庫：在 ai-02 的 docker 裡跑一個新的 Postgres，還是放進現有的 shared-pg？
2. 網址：dev 用 `mymaid-dev1.yoii.ai` 可以嗎？正式網址和品牌名稱是什麼？
3. 收費：要不要內購？用 ECPay 還是 LINE Pay？或者先不做？
4. 女僕動起來：先做影片（全自動），還是 Live2D（要人工在 Cubism 綁骨架）？
5. 語言：介面三語（繁中、日、英）一開始就做，還是先做繁中？
