# 提案：時代細節頁 `/{locale}/eras/<code>`（myrealm_05，2026-11-29，等老闆 OK）
老闆 11-28：「FOR EACH ON THE LIST THERE IS EDIT」「TO GO TO DETAILS」。資料只來自 DB 的 game.era.data（整份 era.json）。

## 畫面
```
後台 › 時代 › 本能寺之變（1582）                                              [儲存]
[地點・Event 10/50] [一般女僕 50] [人物 40] [Rift 50] [武器 14] [種族]          ← 分頁
┌──────────────┬──────────────────────────────────────────────────────────────┐
│ 列表（左）     │ 點到的那一筆（右）：整筆 JSON，可直接改                          │
│ 01 安土城      │ {"id": "EblZIzVFcTCl", "name": {"en": "Yari", "ja": "槍", …},  │
│  ├ Event 1    │  "prompt": "a Japanese yari spear"}                          │
│ 02 坂本城      │                                                              │
└──────────────┴──────────────────────────────────────────────────────────────┘
```
- 分頁與列表的每一列都是 data 裡現有的東西，列表顯示 name.zh_tw（Event 顯示 title.zh_tw）。
- 右邊改完按 [儲存]：整份 data 經 `PUT /api/v1/admin/eras/<code>/data` 存回，再用 `GET …/data` 讀回顯示。
- JSON 格式錯（解析不了）就不送，顯示錯在哪一行。
- 不改 repo 的 `backend/data/eras/<code>/era.json`；DB 改過之後再按列表頁的 [匯入] 會被 repo 檔蓋回。

## 各分頁讀 data 的哪裡
| 分頁 | 列表來源 | 每一列 |
|---|---|---|
| 地點・Event | `data.sites[]`，底下 `events[]` | 地點 name／Event title |
| 一般女僕 | `data.universe.maid.list[]` | name、level、persona |
| 人物 | `data.universe.figure[]` | name、role、gender、是否人物女僕（有 maid） |
| Rift | `data.universe.rift.list[]` | name、gender、persona |
| 武器 | `data.universe.weapon[]` | name |
| 種族 | `data.universe.race`（allow、negative） | 只有一筆 |
（maid／rift 的 traits_pool 也放在各自分頁最上面一列「選項池」。）

## 檔案
| # | 檔案 | 新／改 |
|---|---|---|
| 1 | `/home/cctsai/dev/myrealm/web/apps/admin/src/app/[locale]/eras/[code]/page.tsx` | 新：細節頁 |
| 2 | `/home/cctsai/dev/myrealm/web/apps/admin/src/i18n/locales/{zh-TW,zh-CN,ja,en}.json` | 改：`eraDetail` 區塊的字 |
後端不用改：`GET`／`PUT /eras/{code}/data` 已經在 `/home/cctsai/dev/myrealm/backend/router/era.py`。
舊的 `/home/cctsai/dev/myrealm/web/apps/admin/src/app/[locale]/sites/[id]/page.tsx` 改的是 game.site 表，不是 era.data，所以不沿用。

OK 之後我再貼 page.tsx 完整程式碼（每行註解）。
