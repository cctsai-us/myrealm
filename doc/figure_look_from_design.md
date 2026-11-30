# 人物外觀：舊 design 文字 → 外觀代碼（myrealm_05，2026-11-28，等老闆看過）
來源：舊 era.json `figures.<人物>.design`（age_look、height_cm、figure、detail.face / eyes / eyebrows / skin / hair / expression），
備份在 `/tmp/claude-1000/-home-cctsai-dev-myrealm/95467d7f-b3c4-49e6-b595-5b16fbf5d2fc/scratchpad/era.json.before`。
選項：`/home/cctsai/dev/myrealm/backend/data/global/traits.json`（male.look 14 項、female.look 15 項）。
規則（我定的，請你看）：
- 年齡「X0 多歲」取中間值落在哪一級：20 多→18_25、30 多→26_35、40 多→36_45、40 多後半→46_55、50 多→46_55、60 多→56_65。
- 身高照 height_cm 落在 traits.json 的 cm 範圍。
- 文字沒寫的欄位：eye_color、hair_color 從 race.allow 隨機；mole、features＝none；其他標「未寫→隨機」。
- 「無合適」＝選項裡沒有接近的（例如月代、光頭、溫和的表情），寫出最接近的並標 ⚠。

## A. 32 位男性人物（look.male）
| 人物 | age | height | figure | face | eye_shape | brows | skin | hair_length / texture | expression |
|---|---|---|---|---|---|---|---|---|---|
| 織田信長 | 46_55（40 多後半） | average（168） | lanky（高而瘦） | long（細長臉） | phoenix（鳳眼） | thin_angled（細直略揚） | warm_fair（偏白） | short / straight ⚠ 茶筅髷 | smirk（帶點冷笑） |
| 明智光秀 | 46_55（50 多） | short（162） | slim（清瘦） | v_shape（瓜子臉） | droopy（眼尾下垂） | worried（略向下彎） | warm_fair（偏白略黃） | short / straight ⚠ 烏帽子 | ⚠ 無合適（平靜帶心事） |
| 德川家康 | 36_45（40 左右） | short（159） | stocky（不高、結實厚實） | round（圓臉） | round（圓眼） | straight_thick（粗而平） | natural（健康偏黃） | short / straight ⚠ 烏帽子 | scheming（眼神深藏心思） |
| 羽柴秀吉 | 36_45（40 多） | very_short（150） | slim（矮小精瘦） | v_shape（小而尖） | round（大而圓） | thin_angled（稀疏上揚） | tan（曬黑） | short / straight ⚠ 茶筅髷 | scheming（笑容滿面、精明） |
| 穴山梅雪 | 36_45（40 左右） | short（160） | average（中等、精悍） | soft_square（方臉） | phoenix（銳利細眼） | straight_thick（濃而上揚） | natural（偏黃） | short ⚠ 光頭 | suspicious（略帶戒心） |
| 里村紹巴 | 56_65（57） | short（158） | hunched（略駝背） | long（圓中帶長） | hooded（細眼帶笑） | worried（眉尾下垂） | warm_fair（偏白） | short ⚠ 光頭 | scheming（親切又精明） |
| 威德院行祐 | 36_45（40 多） | short（160） | slim（結實精瘦） | long（方中帶長） | almond（雙眼皮、有神） | straight_thick（濃黑粗眉） | tan（曬黑） | short ⚠ 剃髮 | smug（沉著自信） |
| 丹羽長秀 | 46_55（40 多後半） | short（163） | average（中等） | soft_square（方臉） | hooded（細眼溫厚） | 未寫→隨機 | 未寫→race 隨機 | short ⚠ 烏帽子 | ⚠ 無合適（溫厚） |
| 堀秀政 | 26_35（20 多後半） | average（165） | lanky（修長俐落） | oval（鵝蛋臉） | almond（杏眼） | 未寫→隨機 | 未寫→race 隨機 | short ⚠ 月代 | smug（機敏自信） |
| 長谷川秀一 | 18_25（20 多） | average（164） | lanky（修長） | 未寫→隨機 | round（圓眼） | 未寫→隨機 | 未寫→race 隨機 | short ⚠ 月代 | ⚠ 無合適（親切） |
| 蒲生賢秀 | 46_55（40 多後半） | short（162） | stocky（結實） | soft_square（方臉） | round（圓眼） | straight_thick（濃眉） | 未寫→race 隨機 | short ⚠ 烏帽子 | cold_stare（嚴肅） |
| 明智秀滿 | 26_35（30 多） | average（168） | lanky（高挑精悍） | long（長臉） | cat（銳利） | 未寫→隨機 | 未寫→race 隨機 | short ⚠ 月代 | cold_stare（堅毅） |
| 齋藤利三 | 46_55（40 多後半） | average（165） | muscular（結實老將） | soft_square（方臉） | cat（銳利） | 未寫→隨機 | 未寫→race 隨機 | short ⚠ 月代 | cold_stare（剛毅沉默） |
| 森蘭丸 | 18_25（17）⚠ 選項最小 18 | average（165） | lanky（修長） | oval（鵝蛋臉） | almond（細長杏眼） | 未寫→隨機 | 未寫→race 隨機 | short ⚠ 前髮 | ⚠ 無合適（恭謹專注） |
| 彌助 | 18_25（20 多） | tall（182） | muscular（高大強壯） | 未寫→隨機 | round（大眼） | 未寫→隨機 | ⚠ dark（深色皮膚；race.allow 沒有，要你決定是否例外） | short / curly（短捲髮） | ⚠ 無合適（沉穩忠誠） |
| 織田信忠 | 18_25（25） | average（167） | lanky（修長） | long（細長臉） | phoenix（細長眼） | 未寫→隨機 | 未寫→race 隨機 | short ⚠ 烏帽子 | cold_stare（認真凜然） |
| 村井貞勝 | 56_65（60 多） | short（158） | skinny（清瘦老吏） | long（清瘦長臉） | hooded（細眼精明） | 未寫→隨機 | 未寫→race 隨機 | short ⚠ 光頭 | suspicious（謹慎） |
| 誠仁親王 | 26_35（30） | short（162） | average（文雅） | oval（鵝蛋臉） | droopy（柔和） | 未寫→隨機 | warm_fair（白皙） | short ⚠ 戴冠 | ⚠ 無合適（文雅穩重） |
| 吉田兼見 | 46_55（40 多後半） | short（160） | average（文人） | long（長臉） | hooded（細眼溫和） | 未寫→隨機 | 未寫→race 隨機 | short ⚠ 烏帽子 | ⚠ 無合適（溫和） |
| 服部半藏 | 36_45（40） | average（165） | slim（精悍） | long（瘦削） | phoenix（銳利細眼） | 未寫→隨機 | 未寫→race 隨機 | short ⚠ 月代 | cold_stare（警覺冷靜） |
| 本多忠勝 | 26_35（30 多） | average（170） | muscular（高大強壯） | soft_square（方臉） | round（大眼） | straight_thick（粗眉） | 未寫→race 隨機 | short ⚠ 月代 | ⚠ 無合適（勇猛） |
| 茶屋四郎次郎 | 26_35（30 多） | short（160） | chubby（圓潤） | round（圓臉） | hooded（笑眯眯） | 未寫→隨機 | 未寫→race 隨機 | short ⚠ 月代 | scheming（和氣精明） |
| 清水宗治 | 36_45（40 多） | short（163） | average（端正） | long（長臉） | 未寫→隨機 | 未寫→隨機 | 未寫→race 隨機 | short ⚠ 月代 | ⚠ 無合適（平靜凜然） |
| 黑田官兵衛 | 26_35（30 多） | short（162） | slim（清瘦） | long（清瘦） | hooded（深沉） | 未寫→隨機 | 未寫→race 隨機 | short ⚠ 月代 | scheming（深沉冷靜） |
| 羽柴秀長 | 36_45（40 左右） | short（160） | average（中等） | round（圓臉） | 未寫→隨機 | 未寫→隨機 | 未寫→race 隨機 | short ⚠ 月代 | ⚠ 無合適（溫和穩重） |
| 安國寺惠瓊 | 36_45（40 多） | short（160） | chubby（圓潤） | round（圓臉） | 未寫→隨機 | 未寫→隨機 | 未寫→race 隨機 | short ⚠ 光頭 | scheming（精明善辯） |
| 細川藤孝 | 46_55（40 多後半） | average（165） | lanky（修長） | long（長臉） | phoenix（細長） | 未寫→隨機 | 未寫→race 隨機 | short ⚠ 烏帽子 | ⚠ 無合適（文雅深思） |
| 細川忠興 | 18_25（19） | average（168） | lanky（修長精悍） | 未寫→隨機 | cat（銳利） | 未寫→隨機 | 未寫→race 隨機 | short ⚠ 月代 | smug（剛烈自負） |
| 筒井順慶 | 26_35（30 多） | short（162） | average（中等） | round（圓臉） | 未寫→隨機 | 未寫→隨機 | 未寫→race 隨機 | short ⚠ 光頭 | suspicious（猶豫謹慎） |
| 中川清秀 | 36_45（40） | average（166） | stocky（結實） | soft_square（方臉） | cat（銳利） | 未寫→隨機 | 未寫→race 隨機 | short ⚠ 月代 | ⚠ 無合適（勇猛） |
| 高山右近 | 26_35（30） | average（165） | lanky（修長端正） | oval（鵝蛋臉） | almond（清澈） | 未寫→隨機 | 未寫→race 隨機 | short ⚠ 月代 | ⚠ 無合適（虔誠堅定） |
| 織田信孝 | 18_25（24） | average（166） | lanky（修長） | long（細長臉） | cat（銳利） | 未寫→隨機 | 未寫→race 隨機 | short ⚠ 月代 | ⚠ 無合適（激動悲憤） |
其他欄位：eye_color、hair_color → race.allow 隨機（black / brown / dark_gray；jet_black / blue_black）；mole、features → none。
⚠ 男性 expression 的 8 個選項都是反派表情（狡猾冷笑、冷眼、輕蔑、算計、陰沉、得意、嘲笑、面無表情），32 位裡 14 位找不到合適的。
⚠ 髮型：男性池沒有 hair_style，也沒有月代、髷、光頭、烏帽子，32 位都只能填 short。

## B. 8 位人物女僕（look.female）：舊代碼（01 的提案）對 design 文字
| 人物 | 跟文字不同的地方（舊 → 照文字） |
|---|---|
| 濃姬 | 全部相符 |
| 阿市 | brows soft_arch → thin_angled（細長的眉） |
| 細川玉 | face oval → v_shape（瓜子臉）；eye_shape almond → round（大而清澈）；brows soft_arch → thin_angled；skin warm_fair → porcelain（白皙）；hair_style half_up → low_pony（垂髮在背後束起）；hair_length chest → waist（長黑髮） |
| 阿松 | brows straight_thick → soft_arch（略粗、彎）；skin natural → warm_fair（健康偏白）；hair_style high_pony → low_pony；hair_length chest → waist |
| 寧寧 | hair_style bun → low_pony；hair_length chest → waist；hair_texture slight_wave → straight（文字沒寫捲） |
| 千代 | hair_style side_braid → low_pony；hair_length shoulder → waist；accessories hairpins → none（文字沒寫） |
| 阿鍋之方 | body_type curvy → slim（纖細）；brows worried → 未寫；hair_style down → low_pony |
| 德姬 | face v_shape → long（細長的臉）；eye_shape cat → phoenix（鳳眼）；hair_style blunt_bangs → low_pony |
