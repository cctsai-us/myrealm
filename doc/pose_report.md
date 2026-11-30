# 姿勢產圖：老闆的要求、做過的事、現在的問題（2026-11-27，myrealm_02）

## 一、老闆的要求
1. 女僕擺出指定姿勢：先要「格鬥架式」，後改為「身體微微側身、插腰、擺拍姿勢」。
2. 一定要全身入鏡（"IT MUST BE FULL BODY"）。
3. 跟她的立繪是同一個人：臉、髮型、髮色、眼睛顏色、配件、服裝都不能變（"hair changed" 是錯；"why can't you persist the traits"；"force the code to use the same maid full body file"）。
4. 一定要是 2.5D 質感（"but 2.5d is lost"；標準是 11-22 核准的 style_ref_head.png）。
5. 全年齡分級：不能暴露（短下擺露大腿也不行）。
6. 姿勢要能在管理網站新增、編輯、管理；找出一組所有姿勢都能共用的參數。
7. 管理網站可以多選女僕、裂隙成員、人物（figures = 男性與女僕），選一個姿勢產圖。
8. 產圖後更新 maids／rifts／figures 的 JSON 裡的 media{}。
9. 預設擁有者是 cctsai_super。
10. 一律 DB → JSON → Redis（照現有程式的做法）。
11. 4 位女僕的隊伍姿勢（同 team.webp：4 人並排、中間最大）。
12. 先 hack 到證實可行，再談正式做法；一張不算證實。

## 二、做過的事
### 安裝
- 0050tech 在 ai-02 #2（:8102）、#3（:8101）裝了 Anima-Control-Pose（Claquasse，Preview-2）；權重 anima_pose_preview2.safetensors。

### 新增的試跑檔（都還沒 commit；產品程式沒改）
| 檔案 | 用途 |
|---|---|
| backend/data/templates/render/battle_pose.json | Anima + mymaid25d + 骨架控制的流程範本（現在三個值被改成：姿勢字＝插腰、骨架控制 0.0、姿勢 LoRA 0.0） |
| script/examples/battle_pose_probe.py | 純文字產圖＋骨架控制試跑 |
| backend/data/templates/render/pose_edit_probe.json | 換姿勢的文字、姿勢清單（hands_on_hips、team_turn_right、team_front、team_turn_left）、隊伍版面、風格圖設定 |
| script/examples/pose_edit_probe.py | 拿已核准立繪換姿勢：Qwen-Edit-2511 Lightning（ai-02/0）＋ 2.5D 修飾（style_25d.json，denoise 0.55，ai-02/2）；`--asset` 模式不登錄 |
| script/examples/team_compose.py | 4 張去背圖照版面合成隊伍圖 |

### 試跑結果（圖都在 /media/cctsai/ai-data-02/cctsai/myrealm_probes/，也都傳了 Mac）
| 試跑 | 做法 | 結果 |
|---|---|---|
| 1 | 純文字產圖＋骨架控制（凜，參考圖抓骨架） | 骨架沒有腳（參考圖腿被 UI 擋住）、正方形骨架被拉長；姿勢只照一部分；**下擺短到大腿** |
| 2 | 同上、不加控制 | 一樣短下擺 → 原因是姿勢 LoRA |
| 3 | 純文字產圖、插腰、關掉姿勢 LoRA（凜 4 張） | 姿勢對、全身、長和服；**頭髮變短、和服顏色每張不同**（沒有鎖住長相） |
| 4 | 拿凜的立繪換姿勢（Qwen-Edit＋2.5D） | 姿勢對、全身、頭髮對；表情變笑、滾邊紅→金 |
| 5 | 同 4，再 4 位不同女僕＋凜 2 張（共 6 張） | 姿勢 6/6 對；每張都有細節跑掉（配件多出、綁帶變釦子、顏色改、表情變） |
| 6 | 隊伍圖第 1 版（4 位各換姿勢＋合成） | 長相大致保留；版面擠、凜太大 |
| 7 | 隊伍圖第 2 版（只調版面） | 4 人都看得到；**2.5D 質感沒有**（原圖就是偏平的 2D） |
| 8 | 隊伍圖第 3 版（Qwen-Edit 加 2.5D 標準圖當第 2 張） | **失敗**：髮色、眼睛被風格圖帶走（銀髮→藍髮等） |
| 9 | 隊伍圖第 4 版（風格圖放第 1 張、指令列出她的外觀） | 顏色保住；**髮型跑掉 2/4**（雙馬尾→短馬尾、盤髮→放下）；2.5D 只小幅改善 |

## 三、現在的問題（全部未解決）
1. **特徵守不住**：程式有送她同一張全身圖，但 Qwen-Edit 和 2.5D 修飾（denoise 0.55）都是整張重畫，原圖只是參考；髮型、配件、顏色、表情會跑掉。
2. **2.5D 質感沒有**：dev 上已核准的立繪本身是偏平的 2D；換姿勢不會讓它變立體；加風格圖會破壞特徵。
3. **姿勢 LoRA 造成短下擺**（違反全年齡分級）；骨架控制要全身骨架來源，目前沒有。
4. **能測的對象很少**：dev 上已核准的全身圖 18 張，只有凜的女僕資料還在；其餘的女僕已被刪（asset.maid_id 為空）；裂隙成員、時代人物沒有已核准全身圖，完全沒測。
5. 深藍髮那位：DB 特徵寫「worn down」，但核准的立繪是盤髮 → 立繪與 DB 特徵不一致。
6. 「換姿勢＋2.5D」**沒有證實可行**；所以姿勢管理、多選產圖、media{} 的正式做法都還沒做（提案 doc/proposal_poses.md 只是結構，未核准）。
7. 凜這次登錄了 3 張 pending 的姿勢圖（asset 01a21f48-c220…、以及 outfit_01a21f5a…、outfit_01a21f5c… 兩張），都沒審核、沒刪。
