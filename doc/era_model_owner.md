# 時代資料模型：老闆的定義（2026-11-27 起記錄，逐字＋整理）

## 老闆原話
> 1) era has sites which have events. 2) each era has its own universe {} - race, maid, rift, figure, weapon . there is no 'dress_code' like the current shit. maid has the traits {} which has both normal{} and battle_suit{}, rift has same traits {}. figure {} has each figure's peraonas and traits {}     all traits should be based on the template {} which needs to be updated.

## 整理（照原話，不加東西）
```
era
├─ sites[]
│   └─ events[]
└─ universe {}                    每個時代各自一份
    ├─ race
    ├─ maid
    │   └─ traits {}
    │       ├─ normal {}
    │       └─ battle_suit {}
    ├─ rift
    │   └─ traits {}              跟 maid 一樣的 traits 結構
    ├─ figure {}
    │   └─ <每位人物>: personas、traits {}
    └─ weapon
```
- 沒有現在這種 `dress_code`。
- 所有 traits 都以一份 template {} 為基礎；這份 template 要更新。

## 之後的話（照時間往下記）

### 2026-11-27（第 2 段）
> each era, when generated, should have both sites and events. # of maids in maids.list should match the event count
- 每個時代產生時，就要同時有 sites 和 events。
- maids.list 的女僕人數，要等於這個時代的 Event 總數（一個 Event 一位女僕）。

### 2026-11-27（第 3 段）
> there's another {} in rift : mask {} for the 5 levels of rift gang members
- rift 底下還有 mask {}：Rift 成員 5 個等級的面具。

### 2026-11-27（第 4 段）
> both have their own. rift members have no personas. every maid has their persona
- maid 和 rift 的範本選項資料各自一份，格式相同。
- Rift 成員沒有 persona。
- 每位女僕都有自己的 persona。

- （我的理解）persona 固定寫在每位女僕自己的資料裡，不是隨機抽。

### 2026-11-27（第 5 段）
> FIGURE SHOULD NOT CHANGE. ONLY THINGS CHANGED EVERYTIME ARE 1) REG-M, AND 2) RIFT. DO THIS - THERE SHOULD BE ONE RIFT EVERY EVENT, LIKE THE MAID. AND THE DISTRIBUTIONS OF MASKS SHOULD BE FROM ADMIN SETTINGS. READ WHERE/HOW THE DIST OF MAIDS' LEVEL VS SCORES AND PROPOSE. BY DEFAULT - LEVEL 1 (LOWEST): 25, L2: 13, L3: 7, L4: 4, L5: 1
- 人物（figure）固定不變。每次都會變的只有：一般女僕（reg-m）、Rift。
- 每個 Event 一位 Rift，跟女僕一樣。
- 面具等級的分布來自管理網站的設定；預設 L1:25、L2:13、L3:7、L4:4、L5:1（共 50 = Event 數）。
- 要先讀女僕「等級 vs 分數」的分布放在哪裡、怎麼做，再照同樣方式提案。

### 2026-11-27（第 6 段）
> maids and rifts should have the same schema - both should have stamina. both have 5 levels, and 3 attr (str...) + stamina. ... the count of normal maids and rifts are the same = events counts in every era!!!!
- 女僕和 Rift 用同一份 schema：都有 5 個等級，都有 3 個屬性（strength…）+ stamina。
- 每個時代：一般女僕人數 = Rift 人數 = Event 數。

### 2026-11-27（第 7 段）
- 等級分布 L1:25、L2:13、L3:7、L4:4、L5:1 是 **Rift 的**，而且是 **每個時代各自一份**（per era），放在管理設定。女僕的等級分布不是這個。

### 2026-11-27（第 8 段）女僕和 Rift 都用這張表
| 屬性 | Lv 1（E） | Lv 2（D） | Lv 3（C） | Lv 4（B） | Lv 5（A） |
|---|---|---|---|---|---|
| 力量 | 0～100 | 0～100 | 0～100 | 0～100 | 0～100 |
| 智慧 | 0～100 | 0～100 | 0～100 | 0～100 | 0～100 |
| 耐力 | 0～100 | 0～100 | 0～100 | 0～100 | 0～100 |
- 等級 1–5 對應 E、D、C、B、A（跟 repair_minutes_by_grade 的 A–E 同一套）。

### 2026-11-27（第 9 段）
> stamina is the energy level for fighting. 0-100. it varies during the day. when a maid /rift is gen'd. it's 60. (configurable in admin)
- stamina 是戰鬥用的體力，範圍 0～100，一天之中會變動。
- 女僕或 Rift 產生時，stamina = 60（可在管理網站設定）。

### 2026-11-27（第 10 段）
> for all new reg-maids and rifts, and not-in-era maids, the default level = 1, and default points = random[0,20] for all att (range also managed on admin), stamina needs a default (managed) too. for all new fig-maids, same algo for points, but level=4 (not 5)
- 新的一般女僕、Rift、不屬於時代的女僕：等級預設 1；每個屬性的點數 = 隨機 [0,20]（範圍在管理網站設定）；stamina 有預設值（在管理網站設定）。
- 新的人物女僕：點數用同樣算法，但等級 = 4（不是 5）。

### 2026-11-27（第 11 段）
> rift gets a Level, that is also the mask he gets
- Rift 的等級就是他的面具。新 Rift 的等級（＝面具）照該時代的 `rift_level_dist` 分配，不是一律 1。

### 2026-11-27（第 12 段）
> THEN YOU SHOULD CHANGE TO 'normal':[ {'suit':false, {'inner':....}}, {'suit':true, {'id':....}}]
- normal（和 battle_suit）是一串項目，每項有 `suit` 旗標：true = 一整套一起穿；false = 單件，按部位各自搭配。

### 2026-11-27（第 13 段）抽法
> 1) always look for suit=true first. if so, randomly pick one. 2) else use suit=false
- 先找 suit=true 的項目；有的話，隨機抽一套。
- 沒有 suit=true，才用 suit=false 那一項（按部位抽）。

### 2026-11-27（第 14 段）
> every item MUST ALWAYS HAVE 4 LANGS: EN, JP, ZH-TW, AND ZH-CN
- 每一個項目都要有 4 種語言：en、ja、zh_tw、zh_cn。

### 2026-11-27（第 15 段）
> ALSO, THE NARRATIVES AND CONTENT IN EACH EVENT
- 每個 Event 的敘事和內容也都要有 4 種語言。

### 2026-11-27（第 16 段）
> leave empty. in battles, just put on the mask
- Rift 的 battle_suit 留空。打鬥時，Rift 穿原本的便服（偽裝），只是戴上面具。

### 2026-11-27（第 17 段）
> there should be a media {} for events (3 images per event), maids, figures, and rifts. for m and r, there should be both normal and battle suits (rift=mas on)
- 每個 Event、女僕、人物、Rift 都有 media {}。
- Event：3 張圖。
- 女僕和 Rift：normal 和 battle_suit 各一張；Rift 的 battle_suit = 戴上面具。

### 2026-11-27（第 18 段）
- site 的 boss、maids 兩個欄位移除。

### 2026-11-27（第 19 段）
> EVERY ITEM IN MEDIA{} IMAGES/VIDEOS/ETC. MUST HAVE AN ORDER INT
- media 裡的每一個項目（圖、影片等）都要有 order（整數）。

### 2026-11-27（第 20 段）
- 時代可抽的選項叫 traits_pool（maid.traits_pool、rift.traits_pool）；每位女僕／Rift 自己的叫 traits。

### 2026-11-27（第 21 段）
> THEN ERA'S SHOULD OVERRITE THEM
- 時代的 race.allow 蓋過女僕自己的 look：膚色、髮色、瞳色不在 allow 裡的，一律換成 allow 裡的值。

### 2026-11-27（第 22 段）
> ALL MAIDS GETS PERSONAS IN THE SAME WAY. RANDOMLY PICK ONE
- 所有女僕（一般女僕、人物女僕、不屬於時代的女僕）都用同一種方式取得 persona：從 persona 範本隨機抽一個。
- persona 範本要在管理網站管理。

### 2026-11-27（第 23 段）時代定義的流程
> WHEN AN ERA IS DEFINED, 1) SITES, EVENTS, FIG INCL FIG-MAIDS, RACE, WEAPONS SHOULD BE CREATED FIRST. 2) CODE TO GEN REG VALUES FOR REG-MAIDS, RIFTS, AND FIG-MAIDS (IF NEEDED), 3) GEN NORMAL AND BATTLE SUIT IMAGES FOR ALL MAIDS AND RITS, UPLOAD TO S3, THEN UPDATE JSON WITH MEDIA URLS. 4) CHECK IN ADMIN PAGE IF THEY ALL SHOW UP CORRECTLY. ... DO THEM NOW

### 2026-11-27（第 24 段）
> always transparent
- 所有角色圖（女僕、人物、Rift）背景一律透明。

### 2026-11-27（第 25 段）
> rift masks are not era dependent
- Rift 的 5 級面具不分時代，所有時代共用一份（不放在各時代的 era.json）。

### 2026-11-27（第 26 段）
- Rift 戴面具這一步例外：拿已經 2.5D 的便服圖戴面具，之後只去背、不再做 2.5D（2.5D 會把面具改掉）。但成品一定要有 2.5D 的樣子、要夠好看。

### 2026-11-27（第 27 段，myrealm_04 記錄，老闆回 OK）
- 人物女僕：人物的 `traits.look` 優先（第 5 段 figure 不變），女僕不另抽 look；normal、battle_suit 照女僕的抽法（先 suit=true，再 suit=false）。
- 範本：`templates/era/figure.json` 的 `maid` 指向 `templates/era/maid.json`，人物女僕和一般女僕同一份 schema。

### 2026-11-27（第 28 段）
- page 的 `figure_ids`：這一頁出現哪幾位人物，是 Event／頁面內容的一部分。頁面實作時會再改，現在先這樣。
- risks：只有文字，描述女僕失敗時會發生什麼事；沒有人物 id。

### 2026-11-27（第 29 段）產生順序
> AFTER SITE AND EVENTS ARE DONE, THEN GEN REG- AND FIG-M, RIFTS, AND FIG'S
- 先完成 sites 和 events；之後才產生一般女僕、人物女僕、Rift、人物。

### 2026-11-27（第 30 段）
> FIGS AND FIG-MAIDS ARE THE SAME NO MATTER THE PLAYERS. FOR REG-MAIDS AND RIFTS, I'D LIKE THE PLAYERS SEE MORE VARIETIES
- 人物和人物女僕：所有玩家都一樣。
- 一般女僕和 Rift：希望玩家看到更多變化（不是所有玩家同一批）。

### 2026-11-27（第 31 段）
> IN THIS CASE, THE PLAYER ID SHOULD NOT BE A MANDATORY KEY
- （這句是針對「先產好一個池」的做法說的。）

### 2026-11-27（第 32 段）
> NO. THE GAME WILL NAME THE MAID. PLAYERS CAN'T CHANGE THEM
- 女僕的名字由遊戲決定，玩家不能改名。
- 沒有「多位玩家共用同一位女僕」這種事：老闆指出池的做法會讓一位女僕被發給多位玩家，這是錯的（myrealm_04 誤記，已更正）。

### 2026-11-28（第 33 段）
> EVERY PLAYER WHEN ON ONE EVENT, PICKS 50 REG-M, 50 RIFT, AND FIGURES (MEN AND FIG-M). THIS MEANS ALL PRE-GEN'D MAIDS AND RIFTS, ETC. MUST HAVE ALL SCHEMAS READY TO BE INSERTED INTO ERA JSON WHEN ASSIGNED
- 一般女僕、Rift、人物（男性人物、人物女僕）都事先產好。
- 玩家進到時代時，為他挑出 50 位一般女僕、50 位 Rift，加上人物，放進他那一份 era JSON。
- 所以事先產好的每一筆，都要已經完全符合 era 的 schema，指派時直接放進去，不用再轉換。
- Rift 的 level 指派時才知道（老闆 11-28）；site_id、event_id 也是指派時填。
- Rift 事先產好時就產 5 種面具的圖（media.battle_suit 以等級 1–5 為 key），指派時直接用該等級的圖（老闆 11-28：指派時沒時間產圖）。

### 2026-11-28（第 34 段）
> RIFTS MASKS STILL ARE NOT STABLE. I'D LIKE TO GEN THE MAIDS AND FIGS FIRST
- Rift 面具還不穩定；先產生女僕和人物，Rift 之後再做。

### 2026-11-28（第 35 段）
> all data files must have the same file names as the tempaltes
- 每一個資料檔的檔名，都要跟它的範本檔名一樣（例如範本 `templates/era.json` → 資料 `eras/honnoji_1582/era.json`；
  `templates/era/site.json` → `site.json`；`templates/global/traits.json` → `global/traits.json`）。

### 2026-11-28（第 36 段）
> era file (and children) should have the full data for maids, figs, and rifts. then the pool will read the data, for example, rift #15, then render N diff images and put in the pool
- era.json（和它底下的檔案）要有一般女僕、人物（含人物女僕）、Rift 的完整資料。
- 池子讀這些資料：例如讀 Rift #15，產 N 張不同的圖，放進池子。

### 2026-11-28（第 37 段）
> not uuid. too long. just use a 12-letter alphabets (up+lower cases mixed)
- era.json 裡的 id（一般女僕、人物、Rift、頁面）不用 uuid，改用 12 個英文字母、大小寫混合（例如 `kQzRtWbnaLpe`）。
- （取代 11-26「人物一律用 uuid 當 key」。）

### 2026-11-28（第 38 段）
> NO LIMITE IN WEAPONS
- 武器沒有使用者限制：一般女僕、人物女僕、Rift 都可以拿時代裡的任何一件武器（舊資料的 users：maid / bandit 不再使用）。

### 2026-11-28（第 39 段）
> JUST RANDOMLY GANE GENDER FOR RIFT
- Rift 的性別隨機產生（female / male），再依性別從該時代 rift.traits_pool 抽外觀和便服。
- （同時說明第 33 段：Rift 指派前不知道等級，所以 media.battle_suit 先產好 1–5 五種面具的圖；每位玩家的 era 裡 Rift 有了等級，就顯示那一級的面具圖。）
- 第 3 項（人物沒有男性外觀）老闆：「CREATE IT」；第 4 項（男性人物也要 female 外觀和 maid）老闆：「NO」。

### 2026-11-28（第 40 段）
> EVERY FIG MUST HAVE THEIR OWN
- 每位人物（含人物女僕）的外觀都用他／她自己的資料（舊 design），不從女僕池或 Rift 池抽代碼。
- global/traits.json 的 male.look 是 Rift 用的，不能拿來套人物（老闆 11-28：「THOSE ARE FOR RIFT」）。

### 2026-11-28（第 41 段）
> ACTUALLY GEN PERSONAS FOR RIFTS TOO
- Rift 也要有 persona（取代第 4 段「Rift 成員沒有 persona」）。

### 2026-11-28（第 42 段）
> 1 BUT MAKE SURE TO SPECIFY THE ERA TO GET ONLY POPULAR NAMES OF THAT TIME
- 一般女僕和 Rift 的名字由本機 Gemma 產生；提示詞一定要指定時代（名稱、年份、地區），只要那個時代流行的名字。

### 2026-11-28（第 43 段）
> THEN MAKE UP NAMES
- 那個時代真實流行的名字不夠用時，可以自己創造名字，但要符合那個時代、地點的命名風格。

### 2026-11-28（第 44 段）
> THEN JUST PICK 1) 1 WORD FOR FEMALE, 2) 2 WORDS FOR MALE. QUICK!!!!
- 名字字數：女性 1 個字、男性 2 個字（設定 `char_name_len`）。

### 2026-12-04（第 45 段）三種女僕
> non-era maids gets everything except for outfits from global. they use the outfit and battle suits from era!!!!!
- 一般女僕（reg-maid）：era.json `universe.maid.list`，每個 Event 一位（老闆 12-01 用語）。
- 人物女僕（fig-maid）：era.json `universe.figure[].maid`（老闆 12-01 用語）。
- 非時代女僕（non-era maid）：除了服裝以外，全部從 global 來（外觀、persona、名字、能力值）；一般服裝和戰鬥服用所在時代的（era.json `universe.maid.traits_pool.<性別>.normal` / `battle_suit`）。
