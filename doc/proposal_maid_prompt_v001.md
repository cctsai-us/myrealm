# 女僕提示詞：現況調查與提案 v0.02（2026-11-27）

## 原則
- `era.json` 是每個時代共用的範本，欄位格式寫在 `backend/data/eras/README.md`，還在驗證中。
- 所以每項修正都要改在程式和範本格式上，對 27 個時代都一樣生效；**不改任何一個時代自己的資料**。
- 目前只有 honnoji_1582 填了女僕的服裝和名單。另外 26 個時代的 `outfit.normal`、`battle_suits`、`dress_code`、`maids` 都是空的，產女僕會回 409，沒有猜任何資料。

## 三種女僕，現況與提案

### 1. 不屬於任何時代的女僕（`new_maids()`）
- **現況**：
  - 外觀從 `templates/maid/traits.json` 抽。
  - 衣服只有一套協會制服（`personas.json` 的 `shared.uniform`）。
  - 沒有便服池：dev 的 `game.outfit` 是 0 筆。
  - **沒有戰鬥服**。
- **提案**：在 `templates/maid/` 加預設服裝池，格式比照 era.json 的 `outfit`：`uniform`、`normal`、`battle_suits`，每件都是 `{id, zh, en, for, weight}`。內容和件數由你決定。

### 2. 時代的一般女僕（reg-m），每個時代都一樣
- **外觀**：用該時代 `maids.list` 的屬性。這點我確認過，程式本來就是這樣。
- **便服**：從該時代 `outfit.normal` 中 `for=maid` 的服裝，依權重抽。
- **戰鬥服**：從該時代 `outfit.battle_suits` 中 `for=maid` 的服裝抽。
- **要修的地方（程式）**：README 寫「`dress_code` 所有人物的 prompt 都自動套用」，但程式只套了 `negative`，沒套 `rule`。改成每個時代都把 `rule` 加進提示詞。

### 3. 人物女僕（fig-m），每個時代都一樣
- **便服**：先跟 reg-m 一樣，從 `outfit.normal` 抽一件；她在 `outfit.figures.<code>` 有自己的服裝，就用她自己的蓋掉。
- **戰鬥服**：跟 reg-m 一樣。
- **跟現在不同的地方**：現在沒有自己服裝的人物女僕會整個不建；改成用抽到的那件。

## 程式提案（`controller/outfit_render.py` 的 `draw()`，你說 OK 才改）
```python
rule = (outfit.get("dress_code") or {}).get("rule")                  # any era's dress rule (README: applied to all)

def draw(m: Maid) -> None:                                           # one picture of an era maid
    fo = figs.get(m.famous_code) if m.famous_code else None          # a figure maid's own outfit, if any
    age = {"age": fo["age"]} if fo and fo.get("age") else {}          # her age from era.json, else her persona's
    look = personas.gen().look_prompt({"look": m.look, **m.profile, **age})   # her looks
    s = random.choices(normal, weights=[x.get("weight", 1) for x in normal])[0]   # every maid: one normal dress by weight
    suit, wear = s["id"], s["en"]                                    # the picked dress
    if fo and fo.get("en"):                                          # a figure maid with her own outfit
        suit, wear = None, fo["en"]                                  # hers overrides the picked one
    own = [m.famous_code] if fo and fo.get("en") else []             # her own outfit joins her pool
    pools[str(m.id)] = {"normal": own + [x["id"] for x in normal], "battle": [x["id"] for x in battle]}   # same battle pool
    wear = ", ".join(x for x in (wear, rule) if x)                   # + the era's dress rule
    jobs.append(_push({"id": str(uuid7()), "kind": "new_maid", "maid_id": str(m.id), "negative": neg,
                       "suit": suit, "prompt": prompt.format(look=look, uniform=wear)}))   # her picture
```
另外刪掉兩處，讓沒有自己服裝的人物女僕也能建、能重畫：
- 「人物女僕沒有服裝就跳過不建」（第 171–172 行）；
- 「重畫時沒有服裝就回 409」（第 145–146 行）。

## 要你回答（一次一題）
第 1 題：人物女僕的「override」是哪一種？
- **整件換成她自己的服裝**：上面的程式就是這樣寫的。
- **抽到的那件保留**，只把她自己的描述加在後面。
