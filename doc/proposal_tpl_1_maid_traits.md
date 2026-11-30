# 範本修正 第 1 個檔案：`backend/data/templates/maid/traits.json`（myrealm_04，2026-11-27，等老闆 OK）

## 為什麼要改
本能寺的女僕 look 選項和這份範本**完全一樣**（15 個 key、每個選項的 id、en、weight、cm、rank、hex…都相同），
只差兩件事，而這兩件本能寺是對的、範本是舊的：
1. 語言：範本每個選項只有 `zh`；本能寺是 `name{en, ja, zh_tw, zh_cn}`（老闆第 14 段：每個項目 4 種語言）。
   本能寺的 zh_tw 和範本的 zh 逐字相同，已比對。
2. 範本只有 look；本能寺的女僕 traits 還有 `normal[]`、`battle_suit[]`（老闆第 1、12、13 段）。

## 改什麼（只改格式，不新增、不刪除任何選項）
1. `attributes` 改名 `look`（老闆的用詞：traits 底下是 look、normal、battle_suit）。
2. 每個選項的 `"zh": "嬌小"` 換成本能寺那一份的 `"name": {"en","ja","zh_tw","zh_cn"}`，其他欄位不動。
   例：
   ```jsonc
   // 現在
   {"id": "petite", "zh": "嬌小", "cm": [148, 154], "en": "petite and short", "weight": 10}
   // 改成（name 原樣取自本能寺的 traits_pool.look.height）
   {"id": "petite", "name": {"en": "Petite", "ja": "小柄", "zh_tw": "嬌小", "zh_cn": "娇小"}, "cm": [148, 154], "en": "petite and short", "weight": 10}
   ```
3. 範本有、本能寺沒有的 4 個 accessories 選項（glasses_thin、glasses_round、ear_cuff、monocle）：
   範本保留（範本是全部時代可選的選項，時代可以只用其中幾個）。
   本能寺沒有它們的 4 語言名稱 → `name` 只放 `zh_tw`（＝現在的 zh），其他 3 種語言留空（null），不自己翻。
4. 新增 `normal`、`battle_suit` 的**格式說明**（不放任何服裝，服裝是每個時代自己的）：
   ```jsonc
   "normal":      {"_format": {"suit": "bool：true＝整套一起穿；false＝按部位各自抽",
                               "id": "str", "name": "{en,ja,zh_tw,zh_cn}", "weight": "int",
                               "slots": "suit=true：{部位: en 描述}；suit=false：{部位: [選項]}"}},
   "battle_suit": {"_format": "同 normal"}
   ```
5. `version` 3 → 4；`_comment` 改寫成新格式的說明。

## 改了會壞的程式（這些要接著一個一個提案，不在這一步）
讀這份範本 `zh` 或 `attributes` 的地方：
- `backend/controller/maid.py:75,113,150,225`、`controller/outfit_render.py:158`、`provider/personas.py:33`
- `backend/controller/catalog.py:13-23`（匯入管理網站的選項表，只存 zh）
- `script/personas/gen_personas.py:77,135-148`、`script/seed_modules.py:57`、`backend/tests/test_maid.py:65`
→ 範本改完、這些程式還沒改之前，**不能重啟、不能跑產女僕**。所以實際寫入的順序是：先提案這些程式的改法，全部 OK 後一起寫、一起測。

## 驗證
1. 用程式比對：改後每個選項除了 `zh`→`name` 以外，所有欄位和改前逐字相同；選項數量、順序都不變。
2. 每個 `name.zh_tw` 等於改前的 `zh`。
3. 本能寺 `traits_pool.look` 每個選項的 name 和新範本相同。
