# 提案：時代 universe 與 traits 範本格式 v0.01（2026-11-27）

依據：`doc/era_model_owner.md`（你的定義）。這份只談資料格式，不含程式。

## 1. traits 範本：兩份資料、同一種格式
- maid：`data/templates/maid/traits.json`；rift：`data/templates/rift/traits.json`（你決定：各自一份）
- 每位女僕都有 persona；Rift 成員沒有 persona。
```
{
  "look": {                       外觀，沿用現在 maid traits.json 的 15 個屬性
    "<key>": [{"id", "zh", "en", "weight", ...}]       例：hair_color、eye_color、height…
  },
  "normal": {                     便服，分部位
    "<slot>": [{"id", "zh", "en", "weight"}]           slot 例：outer、inner、sash、legs、feet、head、hands
  },
  "battle_suit": {                戰鬥服，跟 normal 一樣分部位
    "<slot>": [{"id", "zh", "en", "weight"}]
  }
}
```
- 範本裡的選項是「沒有時代」時的預設值，例如現代或奇幻的服裝。
- 部位名稱只寫在範本裡，不寫在程式裡。

## 2. 每個時代：`<era>/era.json`
```
{
  "id": "<era code>",
  "sites": [{"code", "events": [...]}],              era → sites → events（內容就是現在的 site.json）
  "universe": {
    "race":   {"allow": {"skin": [id], "hair_color": [id], "eye_color": [id]}, "negative": "..."},
    "maid": {
      "list": [{"id", "name", "site", "event_no", "persona", "look": {"<key>": id}}],   人數 = Event 總數；每位都有 persona
      "traits": {
        "look":        {"<key>": [選項，或只寫 id 表示沿用範本那個選項]},
        "normal":      {"<slot>": [{"id", "zh", "en", "weight"}]},
        "battle_suit": {"<slot>": [{"id", "zh", "en", "weight"}]}
      }
    },
    "rift": {
      "traits": { "look": {...}, "normal": {...}, "battle_suit": {...} },  跟 maid 一樣的結構
      "mask": {                                       Rift 成員 5 個等級的面具，每個時代各自一份
        "<level id>": {"rank": 1..5, "name": {"zh", "en"}, "en": "面具外觀提示詞",
                       "stats": {"strength": [min, max], ...}, "weight", "image"}
      }
    },
    "figure": {
      "<code>": {
        "personas": {...},        她的個性、說話方式，格式比照 personas.json
        "traits": { "look": {"<key>": id}, "normal": {"<slot>": en}, "battle_suit": {"<slot>": en} }
      }
    },
    "weapon": [{"key", "name": {zh_tw, zh_cn, ja, en}, "en", "stat", "weight", "bonus"}]
  }
}
```

## 3. 檢查（產生時代時一定要通過）
- 時代產生時，`sites` 和每個地點的 `events` 要同時存在；缺了就不能產生。
- `universe.maid.list` 的人數 = 所有地點的 Event 總數；每個 Event 剛好一位女僕，不能多、不能少、不能重複。

## 3b. 怎麼用（規則，還不是程式）
- **maid 或 rift 的外觀**：從該時代的 `traits.look` 抽；這個時代沒寫的 key，就用範本的。`race.allow` 會再篩掉不合的選項。
- **maid 或 rift 的服裝**：`normal` 和 `battle_suit` 每個部位各抽一個選項，組成一套。這個時代沒寫的部位，就從範本抽。
- **人物女僕**：
  - 外觀固定用她自己 `traits.look` 的 id。
  - 服裝先照 maid 的規則抽一套；她自己寫了的部位用她的，沒寫的照抽到的。這就是「重疊蓋掉，其他接上」。
- **沒有 `dress_code`**：時代的服裝規範，直接寫在該時代各部位的選項裡，例如 inner 只有「衣領合到脖子」的選項。負面提示詞放在 `race.negative`。

## 4. 現在的東西搬到哪裡（之後才做，一次一項）
| 現在 | 搬到 |
|---|---|
| `templates/maid/traits.json` 的 attributes | 範本的 `look` |
| `rift/templates/traits.json` 的 `person` | 範本的 `look`（跟 maid 合成一份） |
| era.json 的 `race` | `universe.race` |
| era.json 的 `outfit.normal`、`outfit.battle_suits`（整句） | `universe.maid.traits.normal`、`battle_suit`，拆成部位 |
| era.json 的 `figures.<code>.maid`、`outfit.figures` | `universe.figure.<code>.traits` |
| era.json 的 `weapon_pool` | `universe.weapon` |
| era.json 的 `maids.list`（50 位） | `universe.maid.list`，人數 = 這個時代的 Event 總數，每位對應一個 Event（`site`、`event_no`） |
| `figures/rift/templates/levels.json` 的 5 個等級（面具） | `universe.rift.mask`；這份檔案當範本預設，各時代可以改寫 |
| `dress_code`、`thieves`、跟 eras.json 重複的欄位 | 刪掉 |
| `sites/*/site.json` | `era.json` 的 `sites`，或維持分檔，要你決定 |

## 要你回答（一次一題）
第 1 題（已答）：各自一份。
第 2 題（已答）：每位女僕有自己固定的 persona，寫在 `universe.maid.list` 她的資料裡；人物女僕寫在 `universe.figure.<code>.personas`；Rift 沒有。
