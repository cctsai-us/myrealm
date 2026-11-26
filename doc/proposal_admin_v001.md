# 提案：後台管理網站 v0.01 實作（第 1 步：檔案結構）

來源：老闆 Mac `~/Downloads/myrealm_admin_v0.01.doc`（2026-11-26，後台管理網站規格）。
這一步只列檔案和資料夾，不寫程式；老闆 OK 後，第 2 步逐檔附完整程式（每行註解）。

## 0. 現況（已讀碼確認）

- 後台網站 `web/apps/admin`：只有「素材」「女僕」兩頁能用；選單另列 6 項「即將推出」。
- 後端：每個模組都是 `model/`、`controller/`、`router/` 三個檔，管理 API 在 `/api/v1/admin/...`。
  權限只有一把共用的 `X-Admin-Key`，沒有管理員帳號。
- 數值存在 `game.setting`（key → JSON 值）。範本 json 放在 `backend/data/templates/`，經由 API 匯入。
- migration 目前到 0012。
- 沿用的規則：所有數值、清單、提示詞都放 DB，可在後台修改，程式裡不寫死。

## 1. 規格和現有程式衝突的地方（第 2 步之前要老闆決定，一次問一項）

0. **三層名稱**（老闆 2026-11-26 決定）：era（時代）→ site（地點）→ event（史實）。資料在 `backend/data/eras/`。
1. **女僕**（老闆 2026-11-26 決定）：合併成同一張 `game.maid`。歷史人物女僕比一般女僕多一些屬性。
2. **管理員權限與修改紀錄**（4-6）：老闆 2026-11-26 說「i am the only one using it now. focus on the functionality now.」
   先不做，維持一把共用的 `X-Admin-Key`，先做功能。
3. **財務**（六）：目前還沒有付費、廣告、退款資料表，報表只能等付費模組做完再接。

## 2. 檔案結構（新增 ＝ 🆕，修改 ＝ ✏️）

```
backend/
├─ migrations/versions/
│  ├─ 🆕 0013_rift.py          斷紋：面具 5 級、特徵範圍、招式池、成員庫、成員審核
│  ├─ 🆕 0013_eras.py          era、site、event、史實頁面、修復等級、主要人物（程式見 proposal_admin_v001_1_eras.md）
│  ├─ 🆕 0015_maid_history.py  ✏️ 擴充 game.maid：加入稀有度、三項屬性與上限、突破、羈絆、紀念日、必殺技；
│  │                            歷史人物多的屬性（出身地點、出身史實、史實資料）另放（欄位第 2 步提案）
│  ├─ 🆕 0016_economy.py       拉霸符號與賠率、包袱扭蛋、商品與優惠層、機率公開紀錄
│  └─ 🆕 0017_npc_guild.py     NPC 主人、公會、每週目標
├─ model/      🆕 rift.py  era.py  economy.py  npc.py   ✏️ maid.py（同一張表，加新欄位）
├─ controller/
│  ├─ 🆕 rift.py       成員批次生成：抽特徵、配招式、送 ComfyUI、4 選 1、審核入庫
│  ├─ 🆕 era.py        匯入、編輯、上線檢查；沒有出處不能上線
│  ├─ ✏️ maid.py       同一份女僕資料：一般女僕和歷史人物女僕都走這裡
│  ├─ 🆕 economy.py    改機率時自動更新公開機率頁並留紀錄
│  ├─ 🆕 npc.py
│  └─ ✏️ setting.py    加入數值範圍檢查
├─ router/     🆕 rift.py  era.py  economy.py  npc.py   ✏️ maid.py
├─ data/
│  ├─ rift/templates/       🆕 masks.json  traits.json  moves.json（斷紋初始資料，經由 API 匯入）
│  ├─ eras/    已有：eras.json（27 個時代）、honnoji_1582/era.json、sites/*/site.json（era → site → event）
│  └─ templates/settings/   🆕 battle.json  stamina.json  notify.json  social.json  economy.json
│                              （第 4、3 章的單一數值，匯入 game.setting）
└─ tests/      🆕 test_rift.py  test_era.py  test_economy.py   ✏️ test_maid.py

web/apps/admin/src/
├─ app/[locale]/
│  ├─ ✏️ layout.tsx        選單改成規格的六大類：角色、地點與史實、經濟、系統設定、遊戲內、財務
│  ├─ ✏️ maids/             女僕（1-1）：現有頁面加入歷史人物女僕的欄位與篩選
│  ├─ 🆕 rift/              斷紋：面具、特徵範圍、招式池、成員庫、批次生成與審核（1-2、2-3）
│  ├─ 🆕 figures/           主要人物（1-3）
│  ├─ 🆕 sites/         地點列表＋[id]/ 史實編輯、手機三頁預覽、場景圖拖曳裁切（2-1、2-2、2-4）
│  ├─ 🆕 economy/           拉霸、出擊、包袱扭蛋、成長費用、商品、機率公開（3-1～3-6）
│  ├─ 🆕 system/            戰鬥、體力、通知、社交、LINE 句子庫（4-1～4-5）
│  ├─ 🆕 npc/  guilds/  players/  pbl/   遊戲內（5-1～5-4）
│  └─ 🆕 finance/           財務報表（六，等付費模組）
├─ components/ 🆕 SettingForm.tsx（數值表單共用）  OddsTable.tsx  CropBox.tsx  PhonePreview.tsx
└─ i18n/locales/ ✏️ zh-TW.json en.json ja.json zh-CN.json（新選單與欄位名稱）
```

## 3. 建議的施作順序（老闆決定）

1. 0013 era → site → event＋主要人物：愛宕山已有資料，可以端到端驗證。
2. 0013 斷紋。
3. 0015 女僕（擴充現有的 `game.maid`）。
4. 0016 經濟。
5. 系統設定（只用 `game.setting`，不用新表）。
6. 0017 NPC 與公會。
7. 財務（等付費模組）。

規格「尚未決定」的 11 項（必殺技、扣體力公式、鬼面機率…）一律做成後台欄位，先留空，不寫預設值。
