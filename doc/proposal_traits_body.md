# 給企劃端的建議：身材選項與短版制服描述（2026-11-22，草稿）

`traits.json` 與 `personas.json` 由企劃端維護；以下是產圖端建議修改的文字，採不採用由企劃端決定。
問題：10 位候選女僕畫出來都很瘦、身材沒有差異；原因之一是 `body_type` 的英文太含蓄，模型幾乎不改身形。

## 1. `traits.json` 的 `body_type`（全部一般級、不帶性暗示）

| id | zh | 現在的 en | 建議的 en |
|---|---|---|---|
| slim | 纖細 | slim small frame | very slim, narrow shoulders, thin arms and legs, small delicate frame |
| slender | 纖瘦修長 | slender long-limbed figure | slender with noticeably long legs and arms, long neck, lean frame |
| balanced | 勻稱 | well-balanced figure | average build, neither thin nor heavy, natural proportions |
| curvy | 豐腴 | full, curvy, well-proportioned figure | plump soft build, round face and cheeks, fuller arms and thighs, wider hips, visibly heavier than average |
| athletic | 健美 | toned athletic figure | sturdy athletic build, broad shoulders, muscular arms and legs, strong posture |

建議新增（權重由企劃決定）：

| id | zh | 建議的 en |
|---|---|---|
| sturdy | 骨架大 | big-boned sturdy frame, broad shoulders and wide waist, solid and strong-looking |
| chubby | 圓潤 | chubby and round, soft round face, short thick arms and legs |
| lanky | 瘦高骨感 | lanky and bony, angular shoulders, long thin limbs |

## 2. `personas.json` 的 `shared.uniform` 加一個 `short_en`

制服之後會用參考圖，提示詞只要幾個字；程式已改成「有 `short_en` 就用它，沒有才用長的 `en`」。建議：

```json
"short_en": "wearing a dusty mauve maid dress with a white lace apron"
```

## 3. 身高

單人立繪的畫面都一樣大，151 公分和 175 公分看起來一樣高。建議由程式在產圖後依公分數縮放到同一張畫布（例如 180 公分 = 畫布高度的 95%），
合照與卡片並排時才看得出差異。這不需要改定義檔。
