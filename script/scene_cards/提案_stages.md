# 提案：backend/data/stages/（地點＝stage）

依企劃書：地點不分組、各自獨立；第一個時代（1582 本能寺之變）有 10 個地點，每個地點 5 個史實。
所以「年代、地區、當地有哪些典型人物、他們穿什麼」都是地點的資料；竊賊表只留全世界共用的部分。

## 檔案
```
backend/data/
├── rift/templates/thief_traits.json   竊賊共用：人物特徵、region（人種）、五級面具、表情。拿掉 outfit、archetypes
└── stages/
    ├── README.md                      每個欄位的說明
    ├── 01_azuchi/stage.json
    ├── 02_sakamoto/stage.json
    ├── ...
    └── 10_yamazaki/stage.json         10 個地點，每個一個資料夾（之後放場景圖清單等）
```

## stage.json（以愛宕山為例，值都是企劃書或史料，未定的留 null）
```json
{
  "id": "04_atago",
  "name": {"zh": "愛宕山", "en": "Mount Atago"},
  "era": {"id": "honnoji_1582", "zh": "本能寺之變", "year": 1582},
  "date": {"calendar": "lunar", "from": "5/27", "to": "5/28"},
  "region": "japan",
  "summary": "抽籤、百句連歌",
  "events": [
    {"no": 1, "title": "…", "altered": "…", "prefer": "intelligence"}
  ],
  "boss": null,
  "maids": {"star5": "…", "star3_4": ["satomura_joha", "…"]},
  "scenes": ["01a.jpg", "02a.jpg", "03.jpg"],
  "thieves": {
    "outfit_pool": {"color": [...], "hairstyle": [...], "headwear": [...], "carry": [...], "footwear": [...]},
    "archetypes": [
      {"id": "renga_guest", "zh": "連歌會賓客", "weight": 10, "gender": ["male"], "age": [25, 60], "...": "..."},
      {"id": "yamabushi", "zh": "山伏", "weight": 8, "...": "..."},
      {"id": "shrine_servant", "zh": "神社雜役", "weight": 8, "...": "..."}
    ]
  }
}
```
- 典型人物照地點各自列：愛宕山＝連歌會賓客、山伏、僧人、神社雜役、參拜者；伊賀山道＝獵人、樵夫、行商；本能寺＝僧人、茶會賓客、侍從……
- 同一年代共用的服裝字彙（顏色、髮型、鞋）先在每個地點各放一份；重複太多再抽成 `stages/_eras/honnoji_1582.json`（之後再說）。

## 抽竊賊
抽籤程式讀 `stages/<id>/stage.json` 的 region 和 thieves，再讀 `rift/templates/thief_traits.json` 的共用特徵。
