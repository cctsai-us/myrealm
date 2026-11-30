# 提案：修 era.json 範本與產生程式 v0.01（myrealm_04，2026-11-27，等老闆一項一項說 OK）

問題清單見 `doc/era_json_audit_20261127.md`。原則：
- 修程式和 schema，**所有時代一起適用**，不改單一時代的資料來補洞；
- 沒有來源的資料一律留空（null 或 `{}`），不自己編；
- 範本和產生結果都要能用 repo 裡的程式重做出來；
- 一次做一項：先給檔案清單 → 老闆說 OK → 給完整程式碼（每行註解）→ 老闆說 OK → 寫、測、讀回。

## 第 1 步：範本放進 repo，schema 寫清楚（不動 DB）
```
backend/data/eras/README.md                 改：era.json 換成老闆的新格式（sites→events、universe{race,maid,rift,figure,weapon}、
                                                traits_pool、suit 旗標、media{order}、4 語言）；舊的 outfit/dress_code/thieves 說明拿掉
backend/data/eras/honnoji_1582/era.json     換成 01 的範本 honnoji_era_proposed.json（原樣搬進來，不改內容）
backend/helper/era_schema.py                新增：檢查一份 era.json 是否照 README（缺 key、少語言、media 沒 order、數量不等於 Event 數）
backend/tests/test_era_schema.py            新增：27 個時代的 era.json 都跑一次檢查
```
- 待老闆決定：範本放這個位置嗎？（brief 寫本能寺資料歸 myrealm_03）

## 第 2 步：Rift 的 traits 範本（照第 4 段「maid 和 rift 各一份，格式相同」）
```
backend/data/templates/rift/traits.json     新增：把 figures/rift/templates/traits.json 的 person 選項原樣搬過來
                                                （不新增、不改選項），格式改成和 templates/maid/traits.json 一樣
backend/data/figures/rift/templates/        竊賊時期的範本：提案移除（照 no-thieves，等老闆說）
```

## 第 3 步：`script/era_gen_values.py` 改程式（所有時代適用）
| # | 改什麼 | 修的問題 |
|---|---|---|
| 3a | Rift 先抽 gender，再只從「沒標 gender 或 gender 相同」的髮型、服裝選項裡抽 | 21 個髮型、28 處服裝性別錯 |
| 3b | Rift 一律有 `traits.battle_suit: {}`，和女僕同一套 key | Rift 沒有 battle_suit |
| 3c | 每位 Rift 有 `id`（uuid，照 figure-uuid-keys 規則） | Rift 沒有 id |
| 3d | Rift look 改讀第 2 步的 `templates/rift/traits.json` | 讀竊賊範本 |
| 3e | 人物女僕的服裝被她自己的部位蓋掉時，記下 `own: [被蓋掉的部位]`，`id` 保留抽到的那套 | id 和內容對不上 |
| 3f | 女僕 persona 存**整份內容**，不是 `cand1` 這種代號；來源改成 persona 範本（第 4 步） | persona 只有代號 |

## 第 4 步：persona 範本（管理網站，`admin_managed.md` A 表）
```
DB 設定或新表：persona 範本（內容欄位照 personas.json 現有的：個性、說話方式、背景…，4 語言）
管理網站：persona 頁（列表、新增、修改）
```
- 第 3f 步要等這一步做完。

## 第 5 步：要老闆給來源或規則（沒有就留空）
1. 32 位男性人物的 traits：放哪些欄位？design 裡有 height_cm、weight_kg 和中文描述，沒有 4 語言。
2. 40 位人物的 personas：內容從哪裡來？
3. 武器怎麼分給女僕／Rift？
4. 女僕的 `height_cm` 和 look 的 `height`：留哪一個，還是兩個都留？

## 第 6 步（之後）：寫回 media 網址、寫進 DB
- 上傳 S3 並登錄 asset 後，把網址寫回 media 的程式。
- migration → model Repo → controller → admin API，把時代、女僕、Rift 寫進 DB（照 MVC）。
