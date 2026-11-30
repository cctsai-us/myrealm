# 本能寺草稿 vs 新範本（myrealm_04，2026-11-27）

比對：`/media/.../era_work_20261127/honnoji_era_gen.json`（01 產生後的版本）對 `backend/data/templates/era.json` + `templates/era/*.json` + `templates/global/*.json`。只列結果，沒改任何檔案。

## 一、改名就好（值有，名字不同）
| 草稿 | 範本 | 筆數 |
|---|---|---|
| maid / rift 的 `site` | `site_id` | 50 + 50 |
| maid / rift 的 `event_no` | `event_id`（Event 也要有 id） | 50 + 50 |
| figure 的 `sites` | `site_ids` | 40 |
| weapon 的 `key` | `id` | 14 |
| weapon 的 `en` | `prompt` | 14 |
| 服裝的 `slots: {inner…}` | 部位直接放在項目裡，加 `suit` | maid 50×2、rift 50 |

## 二、範本沒有，要刪
| 草稿欄位 | 筆數 |
|---|---|
| `name.kana`（maid、figure） | 90 |
| maid `height_cm` | 50 |
| sites `no`、events `no`、pages `no` | 10、50、150 |
| sites `era`（每個地點重複寫一次時代） | 10 |
| weapon `stat`、`weight`、`bonus` | 14 各 |
| figure `historical`、`design`、`reference_images` | 40 各（老闆沒核准） |
| figure `personas`（全部 null） | 40 |

## 三、範本有，草稿沒有（要補值或留空）
| 欄位 | 筆數 | 來源 |
|---|---|---|
| Event、page 的 `id` | 50、150 | 程式產生 |
| maid、rift 的 `nickname` | 50、50 | 沒有來源 → 留空 |
| maid、rift 的 `weapon` | 50、50 | 分配規則老闆還沒給 → 留空 |
| maid 的 `persona` 要放一整筆 persona（現在只有 `cand1` 字串） | 50 | `global/personas.json` |
| rift 的 `id`、`name`、`gender`（gender 現在在 look 裡） | 50 | id 程式產生；name 沒有來源 → 留空 |
| rift 的 `traits.battle_suit: {}` | 50 | 第 16 段：留空 |
| figure 的 `gender`、`persona`、`traits` | 40 | 沒有來源 → 留空（男性人物的外觀只有 design 的中文描述） |
| 所有 media 項目的 `status` | 290 | 圖都還沒登錄 asset → 留空 |
| pages `characters`、scene `reference` | 100、149 | 有些頁沒有，是選填還是必填要定 |

## 四、範本自己的問題（我做錯的）
- `templates/era/figure.json` 的 `maid` 指向 `templates/era/maid.json`，但那份檔案最外層是清單；人物只有一位女僕，應該指向清單裡的一筆。
- `traits_pool`：範本（`templates/global/traits.json`）分 `female`、`male` 兩組；本能寺草稿的 `maid.traits_pool`、`rift.traits_pool` 沒分組（look、normal、battle_suit 直接放）。Rift 的 pool 男女混在一起，靠每個選項的 `gender` 標記。
