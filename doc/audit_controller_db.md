# Controller 直接呼叫 DB 稽核（2026-11-27）

規則：controller 只能透過 model 的 Repo 存取 DB，不能自己 db.get / db.scalars / select / insert / add / flush / commit。
方法：grep backend/controller/*.py 的 db.get|scalars|scalar|execute|add|add_all|flush|commit|delete|close、select(、insert(、text(。

| controller | 直接呼叫 | 行號 | 來源 |
|---|---|---|---|
| maid.py | 54 | 37 45 50 51 77 100 101 110 116 163 164 166 168 178 180 193 195 213 215 244 249 265 275 278 283 286 296 307 308 321 327 337 341 342 347 359 362 363 367 376 383 385 386 393 396 400 408 411 419 429 432 437 440 441 | 已提交 9ea60e3；第 100 行 db.add_all 是這次我加的；model/maid.py 沒有 Repo |
| pbl.py | 44 | 25 35 37 38 42 50 51 67 72 76 81 88 89 95 97 111 113 114 122 134 139 141 142 151 154 160 163 164 169 189 191 193 194 202 209 210 219 220 223 245 255 272 274 277 | 已提交；model/pbl.py 沒有 Repo；含 text() 原生 SQL |
| outfit_render.py | 10 | 70 108 111 139 148 152 160 161 166 170 | 全部是我這次加的（HEAD 為 0） |
| line_webhook.py | 1 | 25 SessionLocal() / 42 db.close() | 自己開關 session，不走 dependency |
| asset / catalog / era / line_auth / maid_chat / mansion / player / setting | 0 | — | 都走 Repo |

現有 Repo：AssetRepo、SettingRepo、ChatRepo（model/chat.py）、FigureRepo、MansionRepo、EraRepo、PlayerRepo。
缺 Repo：model/maid.py（Maid、PlayerMaid、MaidCandidate、Outfit…）、model/pbl.py。

outfit_render.py 可直接改用現有方法：
- 108 era by code → EraRepo.by_code(Era, code)
- 111 player → PlayerRepo / EraRepo.get(Player, id)
- 160 site by code → EraRepo.by_code 不分 era；161 event → EraRepo.event_by_no(site_id, no)（已存在）
- 148 / 152 sid 查詢、70 / 139 Maid、166 / 170 女僕已存在 → 現有 Repo 沒有，需要在 EraRepo 加方法、或 model/maid.py 加 Repo
