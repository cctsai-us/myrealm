# 提案：era 服裝池（一般服 + 戰鬥服），一般女僕與人物女僕都用（honnoji_1582）

狀態：提案，尚未改任何檔案。2026-11-27 myrealm_02。

## 1. 網路查到的資料（摘要）

- 1582 年前後的平民：男女都以「小袖」為主。平民常只穿一件小袖、繫一條細腰帶（著流し）；勞動時把下擺端折起來、用襷綁袖子。
  武家女性夏季正裝會用「腰卷」（把一件小袖圍在腰間）。男子：小袖加袴，或小袖加股引、脚絆，武士再加肩衣。
- 女武者：屬武家，主要武器是薙刀；有一套傳為鶴姬所穿、照女性身形做的 16 世紀具足。資料裡沒有頭巾和襷的細節。
- 忍者：戰國時代沒有黑衣。手冊建議夜裡穿深藍；黑衣和面罩是 1615 年以後才出現的形象。
  他們主要靠「扮成當地人」：商人、藝人、山伏、女子。女忍者的實際服裝沒有可靠記載。

來源：
- [sengokudaimyo 女子服裝](https://sengokudaimyo.com/garb/womens-garments)
- [sengokudaimyo 男子服裝](https://sengokudaimyo.com/garb/mens-garments)
- [Wikipedia Kosode](https://en.wikipedia.org/wiki/Kosode)
- [Wikipedia Onna-musha](https://en.wikipedia.org/wiki/Onna-musha)
- [Live Science：忍者實際穿什麼](https://www.livescience.com/archaeology/what-did-ninjas-actually-wear)
- [國交省 伊賀忍者 服裝](https://www.mlit.go.jp/tagengo-db/en/R1-01583.html)
- [Skeptoid 509](https://skeptoid.com/episodes/509)
- [忍者博物館 七方出](https://www.ninja-museum.com/ninja-database-en/?p=430)
- [國會圖書館 Shōninki](https://ndl.go.jp/kaleido/e/entry/33/3.html)
- [Met 辻が花](https://www.metmuseum.org/art/collection/search/901858)
- [京都國立博物館 小袖](https://www.kyohaku.go.jp/eng/collection/meihin/senshoku/item03)
- [Columbia JAANUS 片身替](https://projects.mcah.columbia.edu/jaanus/node/3292)
- [koryu.com 女武者](https://www.koryu.com/library/wwj2.html)
- [Wikipedia Miko（日文語料）](https://japanese-wiki-corpus.github.io/Shinto/Miko.html)

## 2. era.json `outfit {}` 新結構

`normal` 是新增的一項。`battle_suits` 整組換掉（myrealm_01 原本寫的 2 套刪除）。`dress_code` 和 `figures` 不動。

```json
"outfit": {
  "normal": [
    {"id": "kosode_kinagashi", "for": "maid", "weight": 10, "zh": "町家小袖（著流し）", "src": "sengokudaimyo, Wikipedia Kosode",
     "en": "ankle-length kosode of plain or simply dyed cotton, narrow obi sash, white under-kosode collar, closed overlapping collar, zori sandals"},
    {"id": "kosode_work", "for": "maid", "weight": 6, "zh": "勞動小袖（端折、襷）", "src": "sengokudaimyo",
     "en": "ankle-length kosode tucked up to mid-calf with hashori, tasuki cord tying back the sleeves, narrow obi, katsura-zutsumi headcloth, waraji sandals"},
    {"id": "kosode_travel", "for": "maid", "weight": 4, "zh": "旅裝（市女笠）", "src": "era.json dress_code.women",
     "en": "kosode tucked up for travel, kyahan shin wraps, waraji sandals, ichime-gasa wide hat with a sheer veil"},
    {"id": "kosode_tsujigahana", "for": "maid", "weight": 4, "zh": "富商女子 辻が花小袖", "src": "Met, 京都國立博物館",
     "en": "ankle-length silk kosode with tsujigahana tie-dyed flowers and ink-painted details, narrow obi, closed collar, zori"},
    {"id": "kosode_katamigawari", "for": "maid", "weight": 3, "zh": "片身替小袖（左右異色）", "src": "Columbia JAANUS",
     "en": "ankle-length kosode in katamigawari style, left and right halves in two different colors and patterns, narrow obi, closed collar"},
    {"id": "buke_koshimaki", "for": "maid", "weight": 3, "zh": "武家女子腰卷（夏季正裝）", "src": "sengokudaimyo",
     "en": "silk kosode with a patterned koshimaki outer kosode wrapped around the hips, its sleeves hanging at the waist, closed collar"},
    {"id": "buke_uchikake", "for": "maid", "weight": 2, "zh": "武家女子打掛（冬季正裝）", "src": "era.json dress_code.women",
     "en": "long silk uchikake outer robe worn open over a closed kosode, floor-length, patterned brocade"},
    {"id": "miko", "for": "maid", "weight": 3, "zh": "巫女", "src": "Wikipedia Miko（白拍子源自巫女舞）",
     "en": "white kosode with closed collar, long red hakama, white tabi, hair tied back low with a paper ribbon"},
    {"id": "ama", "for": "maid", "weight": 1, "zh": "尼（出家女性）", "src": "Shōninki 出家",
     "en": "plain grey-black Buddhist nun robe over white kosode, white head cloth covering the hair, juzu prayer beads"},
    {"id": "man_kosode_hakama", "for": "man", "weight": 10, "zh": "小袖＋袴", "src": "sengokudaimyo", "en": "kosode with hakama, zori"},
    {"id": "man_work", "for": "man", "weight": 8, "zh": "小袖＋股引＋脚絆", "src": "sengokudaimyo", "en": "short kosode, momohiki work trousers, kyahan, waraji"},
    {"id": "man_kataginu", "for": "man", "weight": 4, "zh": "武士肩衣袴", "src": "sengokudaimyo", "en": "kosode with kataginu shoulder vest and hakama"},
    {"id": "man_dofuku", "for": "man", "weight": 2, "zh": "胴服（武將便服外衣）", "src": "京都國立博物館 胴服", "en": "kosode and hakama under a loose dofuku coat"},
    {"id": "man_merchant", "for": "man", "weight": 5, "zh": "商人", "src": "Shōninki 商人", "en": "plain kosode, short haori, tenugui, furoshiki bundle on the back"}
  ],
  "battle_suits": [
    {"id": "onna_musha_light", "for": "maid", "weight": 8, "zh": "女武者輕裝", "src": "Wikipedia Onna-musha（薙刀）",
     "en": "kosode tucked up with hashori, tasuki cord tying back the sleeves, white hachimaki headband, kyahan shin wraps, waraji, holding a naginata"},
    {"id": "onna_musha_gusoku", "for": "maid", "weight": 4, "zh": "女武者具足", "src": "鶴姬具足（女性身形 16 世紀）",
     "en": "laced do-maru armor over a kosode, kote armored sleeves, suneate shin guards, white hachimaki, no helmet, holding a naginata"},
    {"id": "onna_musha_bright", "for": "maid", "weight": 2, "zh": "武將夫人華麗具足", "src": "koryu.com（武將夫人穿華麗盔甲率女眾）",
     "en": "brightly laced ornate do-maru armor with colored silk lacing over a patterned kosode, kote, suneate, white hachimaki, holding a naginata"},
    {"id": "castle_lady", "for": "maid", "weight": 4, "zh": "守城侍女", "src": "Wikipedia Onna-musha（市川局率武裝侍女守城）",
     "en": "ankle-length kosode, white tasuki tying back the sleeves, white hachimaki, short sword tucked in the obi, holding a naginata"},
    {"id": "onna_musha_archer", "for": "maid", "weight": 2, "zh": "女弓手", "src": "Wikipedia Onna-musha（暮歸繪詞 持薙刀與弓的武裝女性）",
     "en": "kosode with tasuki, a single yugake archery glove, light do-maru chest armor, quiver at the hip, holding a long yumi bow"},
    {"id": "shinobi_night", "for": "maid", "weight": 5, "zh": "女忍・夜行（深藍）", "src": "Skeptoid 509（夜裡穿深藍、非黑）",
     "en": "dark indigo kosode tucked up, tasuki, narrow obi, kyahan shin wraps, dark indigo tenugui headcloth, waraji, closed collar"},
    {"id": "shinobi_merchant", "for": "maid", "weight": 3, "zh": "女忍・行商變裝", "src": "Shōninki 七方出：商人",
     "en": "plain commoner kosode tucked up for travel, kyahan, waraji, ichime-gasa wide hat, a small furoshiki bundle"},
    {"id": "shinobi_aruki_miko", "for": "maid", "weight": 3, "zh": "女忍・步き巫女變裝", "src": "Shōninki 七方出（傳說，未證實）",
     "en": "white kosode and red hakama tucked up for travel, kyahan, waraji, wide straw hat, a small bell staff"},
    {"id": "shinobi_hokashi", "for": "maid", "weight": 2, "zh": "女忍・放下藝人變裝", "src": "Shōninki 七方出：放下師",
     "en": "bright patterned kosode, tasuki, colorful headcloth, juggling balls and a small drum, waraji"},
    {"id": "shinobi_farm", "for": "maid", "weight": 2, "zh": "女忍・農婦變裝", "src": "忍者博物館 七方出：常の形",
     "en": "faded cotton kosode tucked up, tasuki, tenugui headcloth, kyahan, waraji, a basket on the back"}
  ],
  "dress_code": { "…不動…" },
  "figures":    { "…不動，人物女僕的招牌服…" }
}
```

說明：
- `for: "man"` 那 3 套是給路人和竊賊用的，不進女僕的池子。
- 所有 `en` 都是封閉衣領、全身包覆，符合普遍級。
- 上面的 `zh`、`en`、`weight` 都是我根據查到的資料寫的初稿，請您改，或交給內容 session 改。

## 3. 池子怎麼用

| 女僕 | 一般服池 | 戰鬥服池 | 基本立繪 |
|---|---|---|---|
| 一般女僕 | `normal` 中 `for=maid` 的全部 | `battle_suits` 中 `for=maid` 的全部 | 從一般服池照 weight 抽一套 |
| 人物女僕 | 自己的 `figures.<code>` + `normal` 中 `for=maid` 的全部 | 同上 | 穿自己的 `figures.<code>.en`（認得出是誰） |

- 池子不另外存：女僕有 `era_id`，池子就是該 era 的清單，改 era.json 就跟著改。
- 戰鬥服池給之後的戰鬥姿勢用，這次不畫。

## 4. 程式改動（既有檔案，只改這些行）

`backend/controller/catalog.py:133`：import 時，一般服也像戰鬥服一樣進 `game.item`。
```python
for kind, src in (("weapon", ej.get("weapon_pool")), ("battle_suit", outfit.get("battle_suits")),
                  ("normal", outfit.get("normal")),            # everyday era clothes, same item row as battle suits
```

`backend/controller/outfit_render.py:106-108, 142-144`：
```python
normal = [x for x in outfit.get("normal") or [] if x.get("for") == "maid"]        # everyday pool, every era maid
battle = [x for x in outfit.get("battle_suits") or [] if x.get("for") == "maid"]  # warrior / shinobi pool
if not normal or not battle:                                                      # both pools required, never guess
    raise AppError(409, "era.no_outfit", "era.json 的 outfit.normal 或 outfit.battle_suits 沒有給女僕的服裝")
...
else:                                                                             # regular maid: base portrait
    s = random.choices(normal, weights=[x.get("weight", 1) for x in normal])[0]    # one everyday outfit by weight
    suit, wear = s["id"], s["en"]
```
- 人物女僕的分支不變（第 140–141 行）。
- 回傳內容加上 `"pools": {"normal": [id…], "battle": [id…]}`，讓您看得到每位女僕的池子。

其他檔案：
- `backend/data/eras/README.md`：加一列 `outfit.normal`。
- `backend/tests/test_maid.py`：
  - fixture 加 normal 和 battle 兩個池子；
  - 新測試：一般女僕穿的是 normal 的；人物女僕穿自己的；少了任一個池子就回 409；`for=man` 的不會被女僕抽到。

## 5. 步驟

1. 您確認或修改第 2 節的內容與第 4 節的程式。
2. 改 era.json 與程式，跑測試，回報結果。
3. 只產出 prompt（dry run，不畫圖）給您看。
4. 等您說畫，才畫圖。


## 6. 人物女僕專屬戰鬥服初稿（`outfit.figures.<code>.battle_suits`，尚未寫進 era.json）

查證結論：8 人都沒有可信史料記載她親手作戰。濃姬「本能寺持薙刀奮戰」是傳說與戲劇。
src 寫「一般：…」的，是戰國女性的一般做法，與她本人無關；weight 依來源強弱給（10 最高）。
注意：部分初稿的 en 含場景（城門、燃燒的城、寺院），立繪是白背景，建議寫進 era.json 前刪掉場景字詞；有些是情境服（書信、服喪）而非戰鬥服，請您取捨。

| 人物 | id | zh | weight | src |
|---|---|---|---|---|
| 濃姬 | nohime_honnoji_naginata | 本能寺薙刀夜戰 | 5 | 傳說／大河劇 |
| 濃姬 | nohime_uchikake_kaiken | 打掛懷劍 | 3 | 一般：武家女性懷劍 |
| 濃姬 | nohime_domaru | 胴丸守城 | 2 | 一般：戰國女性守城 |
| 阿市 | oichi_azuki_messenger | 小豆袋密使 | 5 | 朝倉義景記（江戶逸話） |
| 阿市 | oichi_kitanosho_white | 北之庄落城白裝 | 4 | 柴田合戰記（軍記） |
| 阿市 | oichi_naginata_guard | 薙刀守城 | 2 | 一般：戰國女性守城 |
| 細川玉 | gracia_osaka_last_night | 大坂宅邸最後一夜 | 6 | 霜女覺書 |
| 細川玉 | gracia_midono_hidden | 味土野幽居旅裝 | 5 | 味土野幽閉（通說） |
| 細川玉 | gracia_kaiken_guard | 懷劍護身 | 3 | 一般：武家女性懷劍 |
| 前田松 | matsu_suemori_gold | 末森金銀袋 | 5 | 末森城逸話（後世） |
| 前田松 | matsu_fuchu_envoy | 府中城談和 | 6 | 日文維基 芳春院 |
| 前田松 | matsu_naginata_keep | 金澤守城薙刀 | 2 | 一般：戰國女性守城 |
| 寧寧 | nene_daikichiji_escape | 大吉寺避難旅裝 | 7 | 日文維基 高台院 |
| 寧寧 | nene_nagahama_keep | 長濱留守 | 4 | 日文維基 |
| 寧寧 | nene_naginata | 薙刀守城 | 2 | 一般：戰國女性守城 |
| 山內千代 | chiyo_kasa_letter | 笠繩密信 | 5 | 笠之緒文（傳說） |
| 山內千代 | chiyo_horse_gold | 名馬嫁妝 | 4 | 藩翰譜（逸話） |
| 山內千代 | chiyo_shinobi_travel | 深藍密使旅裝 | 2 | 一般：戰國女性密使 |
| 阿鍋之方 | onabe_sofukuji_guard | 崇福寺守護 | 6 | 英文維基 |
| 阿鍋之方 | onabe_gifu_mourning | 岐阜城服喪 | 4 | 岐阜城整理遺物 |
| 阿鍋之方 | onabe_naginata | 薙刀守城 | 2 | 一般：戰國女性守城 |
| 德姬 | tokuhime_okazaki_letter | 岡崎密書 | 6 | 十二條訴狀（通說） |
| 德姬 | tokuhime_return_travel | 歸鄉旅裝 | 5 | 英文維基 |
| 德姬 | tokuhime_kaiken | 懷劍護身 | 2 | 一般：武家女性懷劍 |

完整 en 與來源網址：doc/figure_battle_suits_draft.md
