# 人物女僕專屬戰鬥服初稿（honnoji_1582，2026-11-27，尚未寫進 era.json）

結論：8 人都沒有可信史料記載她親手作戰。src 寫「一般：…」的與她本人無關。weight 依來源強弱（10 最高），不是史料數字。

## 濃姬
「本能寺持薙刀奮戰」屬傳說與戲劇；另有「安土殿」生存說。
來源：https://en.wikipedia.org/wiki/N%C5%8Dhime 、https://serai.jp/hobby/389687/2
```json
[{"id":"nohime_honnoji_naginata","zh":"本能寺薙刀夜戰","en":"1582 Japanese noblewoman in layered kosode with closed overlapping collar, white tasuki cords tying back sleeves, white hachimaki, holding a naginata, night temple courtyard","weight":5,"src":"傳說／大河劇 信長 KING OF ZIPANGU"},
 {"id":"nohime_uchikake_kaiken","zh":"打掛懷劍","en":"Sengoku lady in formal uchikake over kosode, closed overlapping collar, short kaiken dagger held at the chest in its brocade bag","weight":3,"src":"一般：戰國武家女性懷劍"},
 {"id":"nohime_domaru","zh":"胴丸守城","en":"Sengoku woman in lacquered do-maru armor over a fully covering kosode and hakama, hachimaki, naginata held upright","weight":2,"src":"一般：戰國女性守城"}]
```

## 阿市
1573 小谷城被救出；1583 北之庄城與柴田勝家自盡（軍記）。「小豆袋」是江戶逸話，屬情報，不是戰鬥。
來源：https://president.jp/articles/-/118226 、https://www.pref.fukui.lg.jp/doc/brandeigyou/sengoku/sengokuhiwa02_d/fil/sengokuhiwa01.pdf
```json
[{"id":"oichi_azuki_messenger","zh":"小豆袋密使","en":"1570s Japanese noblewoman in closed-collar kosode and travel uchikake, holding a small cloth bag tied at both ends, castle gate","weight":5,"src":"朝倉義景記（江戶逸話）"},
 {"id":"oichi_kitanosho_white","zh":"北之庄落城白裝","en":"Sengoku lady in plain white kosode with closed overlapping collar, white tasuki, kaiken dagger in hand, burning castle keep behind","weight":4,"src":"柴田合戰記（軍記）"},
 {"id":"oichi_naginata_guard","zh":"薙刀守城","en":"Sengoku woman in indigo kosode and hakama, sleeves tied with tasuki, white hachimaki, naginata at ready on castle wall","weight":2,"src":"一般：戰國女性守城"}]
```

## 細川玉
1582 變後幽禁丹後味土野；1600 拒當人質，家臣小笠原少齋持長刀介錯（霜女覺書）。她本人未持械。
來源：https://ja.wikipedia.org/wiki/細川ガラシャ 、https://ir.lib.fukushima-u.ac.jp/repo/repository/fukuro/R000000118/5-422.pdf
```json
[{"id":"gracia_osaka_last_night","zh":"大坂宅邸最後一夜","en":"1600 Japanese noblewoman in dark formal kosode with closed overlapping collar, small cross rosary in folded hands, calm, burning mansion interior","weight":6,"src":"霜女覺書"},
 {"id":"gracia_midono_hidden","zh":"味土野幽居旅裝","en":"Sengoku lady in plain indigo travel kosode with closed collar, ichime-gasa veiled hat, walking staff, mountain path","weight":5,"src":"味土野幽閉（通說）"},
 {"id":"gracia_kaiken_guard","zh":"懷劍護身","en":"Sengoku noblewoman in layered kosode, closed collar, kaiken dagger held in both hands in a brocade sleeve","weight":3,"src":"一般：戰國武家女性懷劍"}]
```

## 前田松
1583 賤岳後在府中城與秀吉談和；1584 末森城「金銀袋」是後世逸話；1600 到江戶當人質。無穿甲紀錄。
來源：https://ja.wikipedia.org/wiki/芳春院 、https://intojapanwaraku.com/rock/culture-rock/88415/
```json
[{"id":"matsu_suemori_gold","zh":"末森金銀袋","en":"1584 Japanese noblewoman in kosode and uchikake with closed overlapping collar, holding a heavy brocade bag of coins out toward a samurai, castle hall","weight":5,"src":"末森城逸話（後世）"},
 {"id":"matsu_fuchu_envoy","zh":"府中城談和","en":"Sengoku lady in formal dark uchikake, closed collar, kneeling with a folded letter, castle audience room","weight":6,"src":"日文維基：芳春院"},
 {"id":"matsu_naginata_keep","zh":"金澤守城薙刀","en":"Sengoku woman in do-maru armor over full kosode and hakama, white hachimaki, naginata, castle gate","weight":2,"src":"一般：戰國女性守城"}]
```

## 寧寧
1582 本能寺之變時在長濱城，明智方來攻，逃到大吉寺避難。無作戰紀錄。
來源：https://ja.wikipedia.org/wiki/高台院
```json
[{"id":"nene_daikichiji_escape","zh":"大吉寺避難旅裝","en":"1582 Japanese woman in tucked-up kosode with closed collar, kyahan leggings, straw sandals, ichime-gasa hat, short kaiken at sash, mountain temple path","weight":7,"src":"日文維基：高台院"},
 {"id":"nene_nagahama_keep","zh":"長濱留守","en":"Sengoku castle lady in kosode and uchikake, closed collar, white tasuki over sleeves, directing retainers at a castle gate","weight":4,"src":"長濱城留守（日文維基）"},
 {"id":"nene_naginata","zh":"薙刀守城","en":"Sengoku woman in indigo kosode and hakama, tasuki, hachimaki, naginata held upright","weight":2,"src":"一般：戰國女性守城"}]
```

## 山內千代
「笠繩密信」（1600）是流傳說法；「嫁妝買名馬」出自《藩翰譜》，屬逸話。無武裝紀錄。
來源：https://www.mlit.go.jp/tagengo-db/en/H30-00700.html 、https://intojapanwaraku.com/rock/culture-rock/110442/
```json
[{"id":"chiyo_kasa_letter","zh":"笠繩密信","en":"1600 Japanese woman in closed-collar kosode, rolling a thin letter into the cord of a wide sedge kasa hat","weight":5,"src":"笠之緒文（傳說）"},
 {"id":"chiyo_horse_gold","zh":"名馬嫁妝","en":"Sengoku young wife in modest kosode, closed collar, holding a mirror box with gold coins beside a fine horse","weight":4,"src":"藩翰譜（逸話）"},
 {"id":"chiyo_shinobi_travel","zh":"深藍密使旅裝","en":"Sengoku woman in dark indigo travel kosode and tattsuke hakama, closed collar, hood scarf, kaiken at sash","weight":2,"src":"一般：戰國女性密使"}]
```

## 阿鍋之方
寫信向信長求救兒子；本能寺之變後整理信長、信忠遺物，指定崇福寺為牌位所。無作戰紀錄。
來源：https://en.wikipedia.org/wiki/Onabe_no_Kata 、https://intojapanwaraku.com/rock/travel-rock/166773/
```json
[{"id":"onabe_sofukuji_guard","zh":"崇福寺守護","en":"1582 Japanese widow in dark kosode and uchikake, closed collar, holding a handwritten edict scroll at a temple gate","weight":6,"src":"英文維基：Onabe no Kata"},
 {"id":"onabe_gifu_mourning","zh":"岐阜城服喪","en":"Sengoku noblewoman in plain white-and-grey mourning kosode, closed collar, kaiken at sash, castle storehouse","weight":4,"src":"岐阜城整理遺物"},
 {"id":"onabe_naginata","zh":"薙刀守城","en":"Sengoku woman in do-maru armor over full kosode and hakama, hachimaki, naginata","weight":2,"src":"一般：戰國女性守城"}]
```

## 德姬
1579 寫信向信長告發築山殿與信康（十二條訴狀，原件不存）；1580 回織田家。無作戰紀錄。
來源：https://en.wikipedia.org/wiki/Tokuhime_(Oda) 、https://president.jp/articles/-/114909
```json
[{"id":"tokuhime_okazaki_letter","zh":"岡崎密書","en":"1579 young Japanese noblewoman in layered kosode, closed collar, writing a long letter by lamp at Okazaki castle","weight":6,"src":"十二條訴狀（通說）"},
 {"id":"tokuhime_return_travel","zh":"歸鄉旅裝","en":"Sengoku lady in travel uchikake over kosode, closed collar, ichime-gasa veiled hat, palanquin escort","weight":5,"src":"1580 離開岡崎（英文維基）"},
 {"id":"tokuhime_kaiken","zh":"懷劍護身","en":"Sengoku noblewoman in kosode, closed collar, white tasuki, kaiken dagger held ready","weight":2,"src":"一般：戰國武家女性懷劍"}]
```
