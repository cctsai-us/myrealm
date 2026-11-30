# 提案：backend/data/templates/ 各範本的內容 v0.01（2026-11-27）

依據：`doc/era_model_owner.md`。只寫格式（欄位和型別），不放資料。核准前不建立、不修改任何檔案。

## era/era.json
```json
{"id": "string",
 "sites": ["site"],
 "universe": {"race": "race", "maid": "maid", "rift": "rift", "figure": "figure", "weapon": ["weapon"]}}
```

## site/site.json
```json
{"id": "string", "no": "int", "name": {"zh": "string", "en": "string"}, "era": "string",
 "date": {"calendar": "string", "from": "string", "to": "string"},
 "summary": {"zh": "string"}, "letter": {"zh": "string"},
 "boss": {"name": {"zh": "string"}, "hp": "int", "appears_at_level": "int"},
 "maids": {"star5": "string", "star3_4": ["string"], "star1_2": ["string"]},
 "events": ["event"]}
```
拿掉：`thieves`；`region`（註解寫的是「竊賊人種」）。

## event/event.json
```json
{"no": "int", "title": {"zh": "string"}, "date": "string", "altered": {"zh": "string"},
 "prefer": "string", "repair_lines": [{"zh": "string"}], "mission_fee": "int",
 "sources": [{"title": "string", "url": "string"}], "risks": [{"text": "string", "character_ids": ["string"]}],
 "pages": [{"no": "int", "kind": "string", "scene": {}, "narrative": {"zh": "string", "status": "string"}}]}
```

## traits/traits.json
```json
{"look":        {"<look key>": [{"id": "string", "zh": "string", "en": "string", "weight": "number"}]},
 "normal":      {"<slot>":     [{"id": "string", "zh": "string", "en": "string", "weight": "number"}]},
 "battle_suit": {"<slot>":     [{"id": "string", "zh": "string", "en": "string", "weight": "number"}]}}
```

## race/race.json
```json
{"allow": {"<look key>": ["string"]}, "negative": "string"}
```

## maid/maid.json
```json
{"list": [{"id": "string", "name": {"zh": "string", "kana": "string"}, "site": "string", "event_no": "int",
           "persona": "persona", "traits": {"look": {"<look key>": "string"}}}],
 "traits": "traits"}
```
`list` 的長度 = 這個時代的 Event 總數。

## maid/personas.json
```json
{"default_name": "string", "role": "string", "personality": "string", "profile_card": {}, "backstory": "string",
 "interview": [], "age": "string", "expression": "string", "archetype": "string", "about": "string"}
```
欄位照現在 personas.json 裡每個 persona 的欄位。

## rift/rift.json
```json
{"traits": "traits",
 "mask": {"<level id>": {"rank": "int", "name": {"zh": "string", "en": "string"}, "en": "string",
                         "stats": {"<stat>": ["int", "int"]}, "weight": "number", "image": "string"}}}
```
沒有 persona。

## figure/figure.json
```json
{"<figure code>": {"name": {"zh": "string", "kana": "string"}, "personas": "persona",
                   "traits": {"look": {"<look key>": "string"}, "normal": {"<slot>": "string"},
                              "battle_suit": {"<slot>": "string"}}}}
```

## weapon/weapon.json
```json
{"key": "string", "name": {"zh_tw": "string", "zh_cn": "string", "ja": "string", "en": "string"},
 "en": "string", "stat": "string", "weight": "number", "bonus": "object | null"}
```

## 寫法
- 值是 `"string"`、`"int"`、`"number"`、`{}` 時，表示那一格要填的型別。
- 值是另一份範本的名字（`"site"`、`"event"`、`"traits"`、`"persona"`、`"race"`、`"maid"`、`"rift"`、`"figure"`、`"weapon"`）時，表示那一格的格式照那份範本。
