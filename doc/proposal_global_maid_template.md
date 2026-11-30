# 提案：不屬於 era 的隨機女僕的範本（myrealm_05，2026-11-29，等老闆 OK）
老闆 11-29：「1. THERE SHOULD BE ONE UNIFORM PICTURE AS THE BASE. 2. PROPOSE A TEMPLATE. FOLLOW THE ERA-BASED MAID LOGIC」

## 對照 era 女僕
| | era 女僕（現有） | 不屬於 era 的女僕（新） |
|---|---|---|
| 範本 | `templates/era.json` → universe.maid {traits_pool, list}；每位 `templates/era/maid.json` | `templates/global/maids.json` {traits_pool, list}（同樣結構） |
| 資料 | `data/eras/<code>/era.json` → DB game.era.data | `data/global/maids.json`（檔名＝範本名） |
| 外觀池 | traits_pool.female.look ＝ global/traits.json | 同左 |
| normal（便服） | traits_pool.female.normal：該時代的衣服（suit / inner） | traits_pool.female.normal：現代便服（suit / inner）；資料要企劃給，沒有就空 |
| 第二套 | battle_suit（戰鬥服池） | **uniform：只有一張制服圖當底**（老闆第 1 點），不是池子 |
| site_id、event_id | 指派時填 | 沒有 |
| weapon | 該時代 universe.weapon | 沒有（沒有不屬於 era 的武器清單） |
| media | normal、battle_suit | normal、uniform |

## 新範本 `/home/cctsai/dev/myrealm/backend/data/templates/global/maids.json`
```json
{
 "traits_pool": {
  "female": {
   "look": "templates/global/traits.json",
   "normal": [{"suit": "bool", "id": "str", "inner": "str"}],
   "uniform": {"asset_id": "str", "url": "str", "inner": "str（制服的文字描述，給提示詞用）"}
  }
 },
 "list": [
  {
   "id": "str",
   "name": {"en": "str", "ja": "str", "zh_tw": "str", "zh_cn": "str"},
   "nickname": {"en": "str", "ja": "str", "zh_tw": "str", "zh_cn": "str"},
   "persona": "templates/global/personas/maid.json 的一筆",
   "level": "int",
   "stats": {"strength": "int", "intelligence": "int", "endurance": "int", "stamina": "int"},
   "traits": {
    "look": {"height": "str", "body_type": "str", "face": "str", "eye_shape": "str", "eye_color": "str", "brows": "str",
             "skin": "str", "hair_length": "str", "hair_texture": "str", "hair_color": "str", "hair_style": "str",
             "mole": "str", "features": "str", "accessories": "str", "signature_color": "str"},
    "normal": {"suit": "bool", "id": "str（選填：suit=true 才有）", "inner": "str（選填：suit=false 才有）"}
   },
   "media": {"normal": "templates/global/media.json", "uniform": "templates/global/media.json"}
  }
 ]
}
```
（實際檔案照現有範本的寫法展開成多行；這裡為了短寫成一行。）

## 出圖怎麼走
- 制服圖：底圖＝traits_pool.female.uniform 那一張；每位女僕用 Qwen-Edit-2511（現有 `templates/render/outfit_edit.json`，ref＝制服圖）
  換上她的外觀，再過 2.5D（`templates/render/style_25d.json`）→ media.uniform。
- 便服圖：跟 era 一般女僕一樣，外觀＋normal 那一套 → txt2img（`templates/render/new_maid.json`）→ media.normal。
- 人數、名字：照 era 的邏輯（script/era_gen_values.py 的做法）；名字來源另外決定。

## 便服池：接上 `doc/street_casual_outfits.md` 的 4 個 Look（老闆 11-29 提供）
放進 `/home/cctsai/dev/myrealm/backend/data/global/maids.json` 的 `traits_pool.female.normal`，格式同 era 的 normal（suit / id / inner）。
inner 只取原提示詞裡「穿的、拿的」那一段，原文照抄；其他部分各有來處，不放進 inner：
| 原提示詞的部分 | 例 | 放哪裡 |
|---|---|---|
| 畫質標籤 | (masterpiece, best quality:1.2), 1girl | 設定 new_maid_prompt（現有） |
| 年齡、國籍 | 20-year-old Taiwanese female | 她的 look（traits.json）＋persona |
| 妝、髮 | subtle natural makeup、messy high bun | 她的 look（hair_style 等） |
| 背景、光線 | outdoor urban coffee shop background, natural daylight | 不用（女僕圖是去背的） |
```json
"normal": [
 {"suit": true, "id": "taipei_zhongshan", "inner": "cropped ribbed white tank top under an oversized beige linen short-sleeve shirt worn open, high-waisted dusty sage pleated wide-leg trousers, chunky gray New Balance sneakers, canvas tote bag, silver minimalist pendant"},
 {"suit": true, "id": "taipei_east_gorpcore", "inner": "dark navy fitted athletic zip-up jacket over a black crop top, light gray technical nylon midi cargo skirt with drawstring toggle cords, silver Salomon XT-6 trail running sneakers, puffy dumpling crossbody bag, over-ear wireless headphones resting around neck"},
 {"suit": true, "id": "tokyo_shibuya_sheer", "inner": "white baby tee under a delicate black sheer tulle ruffle slip vest, ultra wide-leg vintage washed denim jeans with pooled hems, metallic silver ballet flats with strap, quilted metallic silver shoulder bag"},
 {"suit": true, "id": "tokyo_shimokita_vintage", "inner": "oversized faded navy knit polo sweater, flowy olive green tiered maxi skirt, chunky black leather platform loafers with white crew socks, vintage brown leather satchel bag"}
]
```
- 第 3 節的快速標籤不放進池子（不是一整套衣服）。
- 老闆 11-29：品牌、crop top 都照原文保留（「this is not only for Line. i will filter out manually」）。
